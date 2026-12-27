"""Find failing Vitest and Jest tests."""
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from .config import SetupError
from .core import checkout, git
from .javascript import find_runner


def js_packages(repo):
    """Folders with their own package.json and an installed test runner."""
    root = Path(git(repo, "rev-parse", "--show-toplevel"))
    files = git(root, "ls-files", "--", "package.json", "*/package.json").splitlines()
    packages = []
    for folder in (Path(f).parent for f in files):
        _, script = find_runner(root, folder)
        manifest = (root / folder / "package.json").read_text(encoding="utf-8", errors="replace")
        if script and ("vitest" in manifest or "jest" in manifest):
            packages.append(folder)
    return packages


def failed_tests(report, tree):
    found = []
    tree = os.path.realpath(tree)
    for suite in report.get("testResults", []):
        file = Path(os.path.relpath(os.path.realpath(suite["name"]), tree)).as_posix()
        names = [a["fullName"].strip() for a in suite.get("assertionResults", []) if a.get("status") == "failed"]
        if names:
            found += [f"{file}::{name}" for name in names]
        elif suite.get("status") == "failed":
            found.append(file)
    return list(dict.fromkeys(found))


def find_js_failures(repo, ref, folder, timeout):
    with checkout(repo, ref, (folder / "package.json").as_posix()) as tree:
        runner, entry = find_runner(tree, folder)
        node = shutil.which("node")
        if not runner or not node:
            raise SetupError("Node.js, Vitest or Jest not found. Run `npm install` first.")
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "report.json"
            options = ["run", "--reporter=json"] if runner == "vitest" else ["--json", "--ci"]
            try:
                done = subprocess.run([node, str(entry), *options, f"--outputFile={output}"], cwd=tree / folder,
                                      capture_output=True, text=True, encoding="utf-8", errors="replace",
                                      timeout=timeout, env=dict(os.environ, CI="1", NO_COLOR="1"))
                report = json.loads(output.read_text(encoding="utf-8"))
            except subprocess.TimeoutExpired:
                raise SetupError(f"The test suite took over {timeout} seconds. Raise --suite-timeout.")
            except (OSError, ValueError):
                raise SetupError(f"{runner} could not run the suite.")
        failures = failed_tests(report, tree)
        if not failures and done.returncode:
            raise SetupError(f"{runner} failed without a failing test, for example an unhandled error.\n"
                             + "\n".join(done.stderr.strip().splitlines()[-10:]))
        return failures
