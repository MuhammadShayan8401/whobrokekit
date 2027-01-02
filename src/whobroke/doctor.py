"""`whobroke doctor`: say what is ready and what is missing."""
import shutil
import subprocess
from pathlib import Path

from .config import load_config
from .core import git, resolve_python
from .javascript import RUNNERS


def works(*command):
    try:
        return subprocess.run(command, capture_output=True).returncode == 0
    except OSError:
        return False


def doctor(repo, python):
    ok = True

    def check(passed, name, hint, required=True):
        nonlocal ok
        ok = ok and (passed or not required)
        mark = "ok     " if passed else "MISSING" if required else "note   "
        print(f"{mark}  {name}" + ("" if passed else f": {hint}"))
        return passed

    if not check(works("git", "--version"), "Git", "install Git"):
        return False
    if not check(works("git", "-C", repo, "rev-parse", "--git-dir"), "Git repository",
                 "run this inside your project, or pass --repo"):
        return False
    check(works("git", "-C", repo, "rev-parse", "--verify", "HEAD~1"), "Two commits",
          "needed unless you use --uncommitted", required=False)
    root = git(repo, "rev-parse", "--show-toplevel")
    check(not git(repo, "status", "--porcelain"), "Everything committed",
          "use --uncommitted to include your latest edits", required=False)
    try:
        load_config(root)
        check(True, "whobroke.toml (optional)", "")
    except ValueError as e:
        check(False, "whobroke.toml", str(e).removeprefix("whobroke.toml: "))
    found = resolve_python(python)
    has_pytest = bool(found) and works(found, "-m", "pytest", "--version")
    check(has_pytest, "pytest (Python tests)", f"{python} -m pip install pytest", required=False)
    has_js = bool(shutil.which("node")) and any(
        (folder / script).exists()
        for folder in (Path(root), Path(repo))
        for script in RUNNERS.values())
    check(has_js, "Node with Vitest or Jest (JavaScript tests)", "run `npm install`", required=False)
    check(has_pytest or has_js, "At least one test runner", "install pytest, Vitest or Jest")
    return ok
