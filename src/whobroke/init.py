"""`whobroke init`: create the workflow and an example config. Existing files are never changed."""
from pathlib import Path

from . import __version__
from .core import git

WORKFLOW = """name: WhoBrokeKit
on: pull_request
permissions:
  contents: read
  pull-requests: write
jobs:
  whobroke:
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0
          persist-credentials: false
{steps}      - uses: MuhammadShayan8401/whobrokekit@v{version}
"""

CONFIG = """# WhoBrokeKit settings. Everything here is optional: remove the # to use a line.

# [setup]
# copy = [".env"]                 # gitignored files your tests need
# run = ["{install}"]             # commands to run in each temporary copy
# teardown = []

# [env]
# EXAMPLE_VARIABLE = "value"      # do not put real secrets in a committed file
"""


def detect(root):
    """(workflow steps, install command) from the files in the project."""
    steps, install = [], "pip install -r requirements.txt"
    requirements = [p for p in git(root, "ls-files", "--", "requirements*.txt", "*/requirements*.txt").splitlines()]
    packages = git(root, "ls-files", "--", "package.json", "*/package.json").splitlines()
    python = requirements or git(root, "ls-files", "--", "*.py")
    if python:
        lines = [f"pip install -r {p}" for p in requirements]
        if not lines and (Path(root) / "pyproject.toml").exists():
            lines = ["pip install ."]
        install = lines[0] if lines else install
        steps.append('      - uses: actions/setup-python@v5\n        with:\n          python-version: "3.13"\n')
        steps += [f"      - run: {line}\n" for line in [*lines, "pip install pytest"]]
    if packages:
        steps.append('      - uses: actions/setup-node@v4\n        with:\n          node-version: "22"\n')
        for package in packages:
            folder = Path(package).parent.as_posix()
            where = "" if folder == "." else f"\n        working-directory: {folder}"
            steps.append(f"      - run: npm ci{where}\n")
        if not python:
            install = "npm ci"
            steps.append('      - uses: actions/setup-python@v5\n        with:\n          python-version: "3.13"\n')
    return "".join(steps), install


def init(repo):
    root = Path(git(repo, "rev-parse", "--show-toplevel"))
    steps, install = detect(root)
    files = {".github/workflows/whobroke.yml": WORKFLOW.format(steps=steps, version=__version__),
             "whobroke.toml": CONFIG.format(install=install)}
    for name, text in files.items():
        path = root / name
        if path.exists():
            print(f"kept     {name} (already exists)")
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        print(f"created  {name}")
    print("\nCheck the install steps in the workflow, then commit both files.")
    return 0
