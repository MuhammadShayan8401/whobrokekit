"""Run a Vitest or Jest test inside a temporary checkout."""
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from .outcome import Outcome


def project_dir(repo, test_file):
    """Nearest folder above the test file that has a package.json (handles monorepos)."""
    folder = Path(test_file).parent
    while folder != Path(".") and not (Path(repo) / folder / "package.json").exists():
        folder = folder.parent
    return folder


def link_modules(repo, tree, test_file):
    """Reuse the installed packages. Returns the links so they can be removed safely."""
    links = []
    for folder in {Path("."), project_dir(repo, test_file)}:
        source = Path(repo).resolve() / folder / "node_modules"
        target = tree / folder / "node_modules"
        if source.is_dir() and target.parent.is_dir() and not target.exists():
            if os.name == "nt":
                import _winapi  # a junction needs no administrator rights
                _winapi.CreateJunction(str(source), str(target))
            else:
                os.symlink(source, target, target_is_directory=True)
            links.append(target)
    return links


def unlink_modules(links):
    for link in links:
        (os.rmdir if os.name == "nt" else os.unlink)(link)


def classify(returncode, report):
    passed = report.get("numPassedTests", 0)
    if report.get("numFailedTests", 0):
        return "fail"
    if not passed:  # nothing ran: wrong name, or the file did not load
        return "error"
    # all passed but the runner still failed: an unhandled error, which also fails CI
    return "pass" if returncode == 0 else "fail"


def failure_messages(report):
    messages = []
    for suite in report.get("testResults", []):
        failed = [m for t in suite.get("assertionResults", []) for m in t.get("failureMessages") or []]
        messages += failed or ([suite["message"]] if suite.get("message") else [])
    return messages


def only_exact(report, name):
    """If a test has exactly this full name, ignore others that merely contain it."""
    exact = [dict(suite, assertionResults=[a for a in suite.get("assertionResults", [])
                                           if a.get("fullName", "").strip() == name])
             for suite in report.get("testResults", [])]
    found = [a for suite in exact for a in suite["assertionResults"]]
    if not name or not found:
        return report
    return {"testResults": exact, "numPassedTests": sum(a["status"] == "passed" for a in found),
            "numFailedTests": sum(a["status"] == "failed" for a in found)}


RUNNERS = {"vitest": "node_modules/vitest/vitest.mjs", "jest": "node_modules/jest/bin/jest.js"}


def find_runner(root, folder):
    """(name, script) for the runner installed in the package or at the repo root."""
    for directory in (root / folder, root):
        for name, script in RUNNERS.items():
            if (directory / script).exists():
                return name, directory / script
    return None, None


def run_js(tree, test, timeout):
    file, _, name = test.partition("::")
    folder = project_dir(tree, file)
    runner, entry = find_runner(tree, folder)
    node = shutil.which("node")
    if not runner or not node:
        return Outcome("error", "Node.js, Vitest or Jest not found. Run `npm install` first.")
    relative = Path(file).relative_to(folder).as_posix()
    with tempfile.TemporaryDirectory() as tmp:
        output = Path(tmp) / "report.json"
        if runner == "vitest":
            command = [node, str(entry), "run", relative, "--reporter=json"]
        else:
            command = [node, str(entry), "--runTestsByPath", relative, "--json", "--ci"]
        command.append(f"--outputFile={output}")
        if name:
            command += ["-t", re.sub(r"([.*+?^${}()|\[\]\\])", r"\\\1", name)]
        try:
            done = subprocess.run(command, cwd=tree / folder, capture_output=True, timeout=timeout,
                                  text=True, encoding="utf-8", errors="replace",
                                  env=dict(os.environ, CI="1", NO_COLOR="1", FORCE_COLOR="0"))
            report = json.loads(output.read_text(encoding="utf-8"))
        except subprocess.TimeoutExpired:
            outcome = Outcome("error", f"Timed out after {timeout} seconds.")
            outcome.timed_out = True
            return outcome
        except (OSError, ValueError):
            text = done.stdout + done.stderr if "done" in locals() else f"{runner} could not start."
            return Outcome("error", text)
    report = only_exact(report, name)
    status = classify(done.returncode, report)
    messages = failure_messages(report)
    text = "\n".join(messages) or done.stderr or done.stdout
    text = "\n".join(line for line in text.splitlines()  # drop stack traces and report noise
                     if not line.lstrip().startswith("at ") and "report written" not in line
                     and "results written" not in line)
    if status == "error" and not messages:
        text = "No test ran. Check the file path and test name.\n" + text
    return Outcome(status, text, [m.splitlines()[0] for m in messages if m.strip()])
