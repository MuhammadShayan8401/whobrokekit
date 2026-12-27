"""Run the whole pytest suite on the new code and list what fails."""
import json
import os
import subprocess
import tempfile
from pathlib import Path

from .config import SetupError
from .core import checkout, git
from .isolation import remapped
from .pytest_dirs import pytest_dir
from .jssuite import find_js_failures, js_packages

# Loaded into the project's own pytest, so it must not import whobroke.
PLUGIN = """
import json, os

FAILED = []

def pytest_runtest_logreport(report):
    if report.failed:
        FAILED.append(report.nodeid)

def pytest_collectreport(report):
    if report.failed:
        FAILED.append(report.nodeid)

def pytest_sessionfinish(session):
    with open(os.environ["WHOBROKE_FAILED"], "w", encoding="utf-8") as f:
        json.dump(FAILED, f)
"""


def find_pytest_failures(repo, ref, python, timeout, files):
    with tempfile.TemporaryDirectory() as tmp, checkout(repo, ref, "suite.py") as tree:
        Path(tmp, "_whobroke_collect.py").write_text(PLUGIN, encoding="utf-8")
        folders = sorted({pytest_dir(tree, f) for f in files} or {Path(".")})
        failures = []
        for number, folder in enumerate(folders):
            report = Path(tmp, f"failed{number}.json")
            cwd = tree / folder
            env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", WHOBROKE_FAILED=str(report),
                       PYTHONPATH=os.pathsep.join([tmp, *remapped(python, git(repo, "rev-parse", "--show-toplevel"),
                                                                  tree),
                                                   str(cwd / "src"), str(cwd), str(tree / "src"), str(tree)]))
            command = [python, "-m", "pytest", "-q", "--tb=short", "-p", "no:cacheprovider",
                       "-p", "_whobroke_collect", "--continue-on-collection-errors"]
            # Folders with their own settings get their own run.
            command += [f"--ignore={other.relative_to(folder).as_posix()}"
                        for other in folders if other != folder and folder in other.parents]
            try:
                done = subprocess.run(command, cwd=cwd, env=env, capture_output=True, text=True,
                                      errors="replace", timeout=timeout)
            except subprocess.TimeoutExpired:
                raise SetupError(f"The test suite took over {timeout} seconds. Raise --suite-timeout.")
            failed = json.loads(report.read_text(encoding="utf-8")) if report.exists() else []
            # 0 all passed, 1 some failed, 5 no tests found.
            if not failed and done.returncode not in (0, 5):
                tail = "\n".join((done.stdout + done.stderr).strip().splitlines()[-15:])
                raise SetupError(f"pytest could not run the suite in {folder.as_posix()}:\n{tail}")
            failures += [(folder / f).as_posix() if folder.parts else f for f in failed]
        return list(dict.fromkeys(failures))


def find_failures(repo, ref, python, timeout):
    """Failures from every kind of suite the project has."""
    packages = js_packages(repo)
    root = git(repo, "rev-parse", "--show-toplevel")
    python_tests = git(root, "ls-files", "--", "test_*.py", "*/test_*.py", "*_test.py")
    failures = []
    if python_tests or not packages:
        if not python:
            raise SetupError("Python not found. Pass --python.")
        failures += find_pytest_failures(repo, ref, python, timeout, python_tests.splitlines())
    for folder in packages:
        failures += find_js_failures(repo, ref, folder, timeout)
    return failures
