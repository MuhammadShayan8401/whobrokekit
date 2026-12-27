"""Make sure a temporary checkout really runs its own code, not your working folder."""
import json
import os
import subprocess
import tempfile
from functools import lru_cache
from pathlib import Path

# Loaded into the project's own pytest, so it must not import whobroke.
PLUGIN = """
import json, os, sys

def pytest_sessionfinish(session):
    root = os.path.normcase(os.path.realpath(os.environ["WHOBROKE_ROOT"])) + os.sep
    leaked = []
    for module in list(sys.modules.values()):
        file = getattr(module, "__file__", None)
        if not file:
            continue
        path = os.path.normcase(os.path.realpath(file))
        installed = "site-packages" in path or path.startswith(os.path.normcase(os.path.realpath(sys.prefix)) + os.sep)
        if path.startswith(root) and not installed:
            leaked.append(os.path.relpath(path, root))
    with open(os.environ["WHOBROKE_LEAKS"], "w", encoding="utf-8") as f:
        json.dump(sorted(leaked)[:5], f)
"""


@lru_cache(maxsize=None)
def import_paths(python):
    """sys.path of the project's Python, which includes editable installs."""
    with tempfile.TemporaryDirectory() as tmp:
        try:
            done = subprocess.run([python, "-c", "import json, sys; print(json.dumps(sys.path))"],
                                  cwd=tmp, capture_output=True, text=True, timeout=60)
            return tuple(json.loads(done.stdout.strip().splitlines()[-1]))
        except (OSError, ValueError, IndexError, subprocess.TimeoutExpired):
            return ()


def remapped(python, root, tree):
    """Folders inside the project that Python imports from, moved into the checkout."""
    root = Path(root).resolve()
    paths = []
    for entry in import_paths(python):
        path = Path(entry).resolve() if entry else None
        if path and "site-packages" not in path.parts and (path == root or root in path.parents):
            paths.append(str(tree / path.relative_to(root)))
    return paths
