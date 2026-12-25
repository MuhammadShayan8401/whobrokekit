"""Run a Vitest test inside a temporary checkout."""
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
    # all passed but Vitest still failed: an unhandled error, which also fails CI
    return "pass" if returncode == 0 else "fail"


def failure_messages(report):
    messages = []
    for suite in report.get("testResults", []):
        failed = [m for t in suite.get("assertionResults", []) for m in t.get("failureMessages") or []]
        messages += failed or ([suite["message"]] if suite.get("message") else [])
    return messages


def run_vitest(tree, test, timeout):
    file, _, name = test.partition("::")
    folder = project_dir(tree, file)
    cwd = tree / folder
    entry = next((d / "node_modules/vitest/vitest.mjs" for d in (cwd, tree)
                  if (d / "node_modules/vitest/vitest.mjs").exists()), None)
    node = shutil.which("node")
    if not entry or not node:
        return Outcome("error", "Node.js or Vitest not found. Run `npm install` first.")
    with tempfile.TemporaryDirectory() as tmp:
        output = Path(tmp) / "report.json"
        command = [node, str(entry), "run", Path(file).relative_to(folder).as_posix(),
                   "--reporter=json", f"--outputFile={output}"]
        if name:
            command += ["-t", re.sub(r"([.*+?^${}()|\[\]\\])", r"\\\1", name)]
        try:
            done = subprocess.run(command, cwd=cwd, capture_output=True, timeout=timeout,
                                  text=True, encoding="utf-8", errors="replace",
                                  env=dict(os.environ, CI="1", NO_COLOR="1"))
            report = json.loads(output.read_text(encoding="utf-8"))
        except subprocess.TimeoutExpired:
            return Outcome("error", f"Timed out after {timeout} seconds.")
        except (OSError, ValueError):
            text = done.stdout + done.stderr if "done" in locals() else "Vitest could not start."
            return Outcome("error", text)
    status = classify(done.returncode, report)
    messages = failure_messages(report)
    text = "\n".join(messages) or done.stderr or done.stdout
    text = "\n".join(line for line in text.splitlines()  # drop stack traces and report noise
                     if not line.lstrip().startswith("at ") and "JSON report written" not in line)
    if status == "error" and not messages:
        text = "No test ran. Check the file path and test name.\n" + text
    return Outcome(status, text, [m.splitlines()[0] for m in messages if m.strip()])
