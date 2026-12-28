"""Measure WhoBrokeKit on real bugs taken from open-source history.

Each bug is a real fix commit with its source files put back to the previous version,
so the fix's own test fails again. Run:

    python benchmarks/accuracy.py find      # pick bugs and write cases.json
    python benchmarks/accuracy.py run       # analyze them and write results.json
"""
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

PROJECTS = ["pallets/click", "pallets/itsdangerous", "pallets/markupsafe", "more-itertools/more-itertools",
            "jpadilla/pyjwt", "mahmoud/boltons", "pytoolz/toolz"]
HERE = Path(__file__).parent
WORK = Path(tempfile.gettempdir()) / "whobroke-bench"
PER_PROJECT = 5
BUDGET = float(sys.argv[2]) if len(sys.argv) > 2 else 1e9  # seconds, to run in pieces


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), "-c", "user.name=bench", "-c", "user.email=b@b.invalid", *args],
                          check=True, capture_output=True, text=True, encoding="utf-8").stdout.strip()


def clone(project):
    path = WORK / project.split("/")[1]
    if not path.exists():
        WORK.mkdir(exist_ok=True)
        subprocess.run(["git", "clone", "-q", f"https://github.com/{project}", str(path)], check=True)
    return path


def is_test(name):
    return name.endswith(".py") and ("test" in name)


def is_source(name):
    return name.endswith(".py") and "test" not in name and not name.startswith(("docs/", "examples/", "setup"))


def failing(repo, ref, files):
    """(passed any, set of failed test ids) for some test files at a commit."""
    with tempfile.TemporaryDirectory() as tmp:
        tree = Path(tmp) / "t"
        git(repo, "worktree", "add", "-q", "--detach", str(tree), ref)
        try:
            env_path = f"{tree / 'src'}{':' if sys.platform != 'win32' else ';'}{tree}"
            done = subprocess.run([sys.executable, "-m", "pytest", "-q", "-rf", "-p", "no:cacheprovider", *files],
                                  cwd=tree, capture_output=True, text=True, timeout=60,
                                  env={**__import__("os").environ, "PYTHONPATH": env_path})
        except subprocess.TimeoutExpired:
            return False, {"timeout"}
        finally:
            git(repo, "worktree", "remove", "--force", str(tree))
    failed = {line[7:].split(" - ")[0] for line in done.stdout.splitlines() if line.startswith("FAILED ")}
    return done.returncode in (0, 1), failed


def commit_on(repo, parent, changes):
    """A new commit: `parent` with files replaced by the given text. Your branches are untouched."""
    with tempfile.TemporaryDirectory() as tmp:
        tree = Path(tmp) / "t"
        git(repo, "worktree", "add", "-q", "--detach", str(tree), parent)
        try:
            for name, data in changes.items():
                (tree / name).write_bytes(data)
            git(tree, "add", "--", *changes)
            git(tree, "commit", "-q", "--no-verify", "-m", "benchmark")
            return git(tree, "rev-parse", "HEAD")
        finally:
            git(repo, "worktree", "remove", "--force", str(tree))


def blob(repo, ref, name):
    return subprocess.run(["git", "-C", str(repo), "show", f"{ref}:{name}"], check=True, capture_output=True).stdout


def find():
    path = HERE / "cases.json"
    cases = json.loads(path.read_text()) if path.exists() else []
    start = time.time()
    for project in PROJECTS:
        repo = clone(project)
        mine = [c for c in cases if c["project"] == project]
        seen = {c["fix"] for c in mine}
        for sha in git(repo, "log", "--no-merges", "--format=%H", "-n", "600", "-i", "--grep=fix").split():
            if len(mine) >= PER_PROJECT or time.time() - start > BUDGET:
                break
            changed = git(repo, "diff", "--name-only", "--diff-filter=M", f"{sha}^", sha).splitlines()
            tests, source = [f for f in changed if is_test(f)], [f for f in changed if is_source(f)]
            if sha in seen or not tests or not 1 <= len(source) <= 3:
                continue
            ran, good_failed = failing(repo, sha, tests)
            if not ran:
                continue
            bug = commit_on(repo, sha, {f: blob(repo, f"{sha}^", f) for f in source})
            ran, bug_failed = failing(repo, bug, tests)
            new = sorted(bug_failed - good_failed)
            if not ran or not new:
                continue
            # A harmless edit elsewhere, so finding the right file is not automatic.
            others = [f for f in git(repo, "ls-tree", "-r", "--name-only", sha).splitlines() if is_source(f) and f not in source]
            noise = others[0] if others else None
            edit = (lambda ref: {noise: blob(repo, ref, noise) + b"\n# harmless edit\n"}) if noise else (lambda ref: {})
            if noise:
                bug = commit_on(repo, bug, edit(bug))
            case = {"project": project, "fix": sha, "test": new[0], "source": source, "noise": noise,
                    "good": sha, "bug": bug,
                    "later": commit_on(repo, bug, {tests[0]: blob(repo, bug, tests[0]) + b"\n# later edit\n"}),
                    "harmless": commit_on(repo, sha, edit(sha) or {tests[0]: blob(repo, sha, tests[0]) + b"\n#\n"})}
            cases.append(case)
            mine.append(case)
            path.write_text(json.dumps(cases, indent=1))
        print(project, len(mine), flush=True)


def analyze(repo, test, base, head):
    done = subprocess.run([sys.executable, "-m", "whobroke.cli", "analyze", "--repo", str(repo), f"--test={test}",
                           "--base", base, "--head", head, "--runs", "2", "--timeout", "60", "--json",
                           "--python", sys.executable], capture_output=True, text=True, timeout=250)
    try:
        return json.loads(done.stdout)
    except ValueError:
        return {"verdict": "error", "culprits": [], "reason": done.stderr[-200:]}


def run():
    cases = json.loads((HERE / "cases.json").read_text())
    path = HERE / "results.json"
    results = json.loads(path.read_text()) if path.exists() else []
    start = time.time()
    for case in cases[len(results):]:
        if time.time() - start > BUDGET:
            break
        repo = clone(case["project"])
        row = {"project": case["project"], "fix": case["fix"][:10], "test": case["test"]}
        # (name, base, head, correct answer)
        for name, base, head, expected in (("introduced", "good", "bug", "related"),
                                           ("already_failing", "bug", "later", "unrelated"),
                                           ("harmless", "good", "harmless", "unsure")):
            answer = analyze(repo, case["test"], case[base], case[head])
            row[name] = {"expected": expected, "got": answer["verdict"], "reason": answer["reason"]}
            if name == "introduced":
                files = {c.split(":")[0].replace(" (deleted)", "") for c in answer["culprits"]}
                row["lines"] = "right" if files and files <= set(case["source"]) else "none" if not files else "wrong"
        results.append(row)
        path.write_text(json.dumps(results, indent=1))
    print(f"{len(results)}/{len(cases)} cases done")


if __name__ == "__main__":
    {"find": find, "run": run}[sys.argv[1]]()
