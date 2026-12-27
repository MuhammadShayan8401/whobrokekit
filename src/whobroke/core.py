"""Run one pytest, Vitest or Jest test on two commits and compare the results."""
import os
import re
import shutil
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

from . import cache
from .config import SetupError, load_config, run_commands
from .ignored import copy_files, ignored_files
from .javascript import link_modules, run_js, unlink_modules
from .outcome import Outcome
from .pytest_dirs import pytest_dir


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], check=True,
                          capture_output=True, text=True).stdout.strip()


@contextmanager
def checkout(repo, ref, test, config=None, extra=()):
    """Temporary copy of the repo at `ref`; your working folder is not touched."""
    config = config or load_config(git(repo, "rev-parse", "--show-toplevel"))
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        path = Path(tmp) / "tree"
        git(repo, "worktree", "add", "--detach", str(path), ref)
        links = []
        try:
            if not is_python(test) and config["link"]:
                links = link_modules(repo, path, test.partition("::")[0])
            copy_files(git(repo, "rev-parse", "--show-toplevel"), path, [*config["copy"], *extra])
            run_commands(config["run"], path, config)
            yield path
        finally:
            try:
                run_commands(config["teardown"], path, config)
            finally:
                unlink_modules(links)  # first, so removal never touches the real packages
                subprocess.run(["git", "-C", str(repo), "worktree", "remove", "--force", str(path)],
                               capture_output=True)
    git(repo, "worktree", "prune")


def snapshot(repo):
    """A commit holding your uncommitted work. Your branch and staging area stay as they are."""
    root = git(repo, "rev-parse", "--show-toplevel")
    with tempfile.TemporaryDirectory() as tmp:
        index = Path(tmp) / "index"
        real = Path(root) / git(root, "rev-parse", "--git-path", "index")
        if real.exists():
            shutil.copy2(real, index)  # keep the time, or Git can miss same-size edits
        env = dict(os.environ, GIT_INDEX_FILE=str(index), GIT_AUTHOR_NAME="whobroke",
                   GIT_AUTHOR_EMAIL="whobroke@localhost", GIT_COMMITTER_NAME="whobroke",
                   GIT_COMMITTER_EMAIL="whobroke@localhost")

        def run(*args):
            return subprocess.run(["git", "-C", root, *args], check=True, env=env,
                                  capture_output=True, text=True).stdout.strip()

        run("add", "-A")
        tree = run("write-tree")
        if tree == run("rev-parse", "HEAD^{tree}"):
            raise ValueError("there are no uncommitted changes")
        return run("commit-tree", tree, "-p", "HEAD", "-m", "uncommitted work")


def is_python(test):
    return test.partition("::")[0].endswith(".py")


def run_test(tree, test, python, timeout):
    if not is_python(test):
        return run_js(tree, test, timeout)
    # Run from the folder with the pytest settings, as the project's own CI does.
    file, separator, name = test.partition("::")
    folder = pytest_dir(tree, file)
    cwd = tree / folder
    test = Path(file).relative_to(folder).as_posix() + separator + name
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1",
               PYTHONPATH=os.pathsep.join([str(cwd / "src"), str(cwd), str(tree / "src"), str(tree)]))
    try:
        done = subprocess.run([python, "-m", "pytest", test, "-q", "-p", "no:cacheprovider"],
                              cwd=cwd, env=env, capture_output=True, text=True,
                              errors="replace", timeout=timeout)
    except subprocess.TimeoutExpired:
        return Outcome("error", f"Timed out after {timeout} seconds.")
    # pytest: 0 passed, 1 tests failed, anything else means it did not run properly
    status = {0: "pass", 1: "fail"}.get(done.returncode, "error")
    outcome = Outcome(status, done.stdout + done.stderr, pytest_signature(done.stdout, tree))
    # The test file itself cannot be imported, e.g. the change broke an import.
    outcome.collection = done.returncode == 2 and "error" in done.stdout.lower() and "collecting" in done.stdout
    outcome.absent = done.returncode == 4 and "not found" in done.stdout + done.stderr
    return outcome


def pytest_signature(output, tree):
    """The error lines, without details that change between checkouts."""
    lines = [line for line in output.splitlines() if line.startswith("E ")]
    return [re.sub(r"0x[0-9a-fA-F]+", "0x", line.replace(str(tree), "")) for line in lines]


OPTIONS = {"cache": False, "progress": False}  # set by the command line


def run_many(repo, ref, test, runs, python, timeout, extra=()):
    try:
        root = git(repo, "rev-parse", "--show-toplevel")
        stored = None
        if OPTIONS["cache"] and not extra and not load_config(root)["copy"]:
            stored = cache.cache_file(root, git, ref, test, runs, python, timeout, load_config(root))
            remembered = cache.load(stored)
            if remembered:
                progress(f"{test} on {ref[:8]}: cached")
                return remembered
        with checkout(repo, ref, test, extra=extra) as tree:
            missing = frozenset(n for n in ignored_files(root) if not (tree / n).exists())
            results = []
            for number in range(1, runs + 1):
                progress(f"{test} on {ref[:8]}: run {number}/{runs}")
                results.append(run_test(tree, test, python, timeout))
            for result in results:
                result.missing = missing
            if stored:
                cache.save(stored, results)
            return results
    except SetupError as e:
        return [Outcome("error", str(e))] * runs


def progress(message):
    if OPTIONS["progress"]:
        print(f"  ... {message}", file=sys.stderr, flush=True)


def missing_files(base, head):
    return sorted(set().union(*(getattr(r, "missing", ()) for r in base + head)))


def verdict(base, head):
    b, h = set(base), set(head)
    if b == {"pass"} and h == {"error"} and all(getattr(r, "collection", False) for r in head):
        return "related", "The test file loads before the change and fails to load after it."
    if h == {"fail"} and all(getattr(r, "absent", False) for r in base):
        return "unsure", "This test does not exist before the change, so there is nothing to compare."
    if "error" in b | h:
        return "unsure", "The test could not run properly on one of the commits."
    if len(h) > 1 or len(b) > 1:
        return "flaky", "The same code gave different results."
    if h == {"pass"}:
        return "unsure", "The failure did not reproduce on the new commit."
    if b == {"fail"}:
        before, after = (set().union(*(getattr(r, "signature", ()) for r in runs))
                         for runs in (base, head))
        if before and after and before.isdisjoint(after):
            return "unsure", "Fails before and after, but with different errors."
        missing = missing_files(base, head)
        if missing:
            names = ", ".join(missing[:5]) + (" and more" if len(missing) > 5 else "")
            return "unsure", ("Fails before and after, but the temporary copies lack these gitignored "
                              f"files: {names}. Rerun with --copy-ignored to test with them, "
                              "or list the ones needed under setup.copy in whobroke.toml.")
    if b == {"pass"}:
        return "related", "Passes before the change and fails after it."
    return "unrelated", "Already failing before the change."


def split_hunks(repo, base, head):
    """Return the change as a list of (file_header, hunk) byte pairs."""
    diff = subprocess.run(
        ["git", "-C", str(repo), "diff", "--no-color", "--no-ext-diff", "--no-renames",
         "--src-prefix=a/", "--dst-prefix=b/", "-U0", base, head],
        check=True, capture_output=True).stdout
    hunks = []
    for block in re.split(rb"(?m)^(?=diff --git )", diff):
        header, *parts = re.split(rb"(?m)^(?=@@ )", block)
        hunks += [(header, part) for part in parts]
    return hunks


def build_patch(hunks):
    patch, last = b"", None
    for header, hunk in hunks:
        if header != last:
            patch += header
            last = header
        patch += hunk
    return patch


def location(header, hunk):
    name = header.split(b"\n")[0].split(b" b/")[-1].decode(errors="replace")
    line = re.match(rb"@@ -\S+ \+(\d+)", hunk).group(1).decode()
    return f"{name}:{line}"


def passes_without(tree, paths, hunks, test, runs, python, timeout):
    """Undo `hunks` in a clean copy of the new code. True only if every run passes."""
    git(tree, "reset", "--hard", "-q")
    git(tree, "clean", "-fdq", "--", *paths)  # only changed files, so setup results survive
    done = subprocess.run(["git", "-C", str(tree), "apply", "-R", "--unidiff-zero", "-"],
                          input=build_patch(hunks), capture_output=True)
    if done.returncode:
        return False
    return all(run_test(tree, test, python, timeout) == "pass" for _ in range(runs))


def find_culprits(repo, base, head, test, runs, python, timeout, extra=()):
    """Smallest set of changes (found greedily) whose removal makes the test pass."""
    culprits = split_hunks(repo, base, head)
    paths = git(repo, "diff", "--name-only", "--no-renames", base, head).splitlines()
    with checkout(repo, head, test, extra=extra) as tree:
        if not culprits or not passes_without(tree, paths, culprits, test, runs, python, timeout):
            return []
        for hunk in list(culprits):
            rest = [h for h in culprits if h is not hunk]
            if rest and passes_without(tree, paths, rest, test, runs, python, timeout):
                culprits = rest
    return [location(*h) for h in culprits]


def resolve_python(python):
    """Absolute path, because tests run from a temporary folder."""
    found = shutil.which(python)
    return os.path.abspath(found) if found else None
