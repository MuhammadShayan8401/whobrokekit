"""Run the whole pytest suite on the new code and list what fails."""
import json
import os
import subprocess
import tempfile
from pathlib import Path

from .config import SetupError
from .core import checkout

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


def find_failures(repo, ref, python, timeout):
    with tempfile.TemporaryDirectory() as tmp, checkout(repo, ref, "suite.py") as tree:
        Path(tmp, "_whobroke_collect.py").write_text(PLUGIN, encoding="utf-8")
        report = Path(tmp, "failed.json")
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", WHOBROKE_FAILED=str(report),
                   PYTHONPATH=os.pathsep.join([tmp, str(tree / "src"), str(tree)]))
        command = [python, "-m", "pytest", "-q", "--tb=short", "-p", "no:cacheprovider",
                   "-p", "_whobroke_collect", "--continue-on-collection-errors"]
        try:
            done = subprocess.run(command, cwd=tree, env=env, capture_output=True, text=True,
                                  errors="replace", timeout=timeout)
        except subprocess.TimeoutExpired:
            raise SetupError(f"The test suite took over {timeout} seconds. Raise --suite-timeout.")
        # 0 all passed, 1 some failed. 5 means no tests were found.
        failed = json.loads(report.read_text(encoding="utf-8")) if report.exists() else []
        if not failed and done.returncode != 0:
            tail = "\n".join((done.stdout + done.stderr).strip().splitlines()[-15:])
            raise SetupError("pytest could not run the suite:\n" + tail)
        return list(dict.fromkeys(failed))
