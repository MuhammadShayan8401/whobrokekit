"""Gitignored files, such as .env, are not part of a temporary checkout."""
import shutil
import subprocess
from pathlib import Path

# Generated folders and files that tests do not normally read.
NOISE = {"node_modules", ".venv", "venv", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache",
         "dist", "build", "coverage", ".next", ".idea", ".vscode", ".DS_Store", ".coverage"}


def ignored_files(root):
    out = subprocess.run(["git", "-C", str(root), "ls-files", "-z", "--others", "--ignored",
                          "--exclude-standard", "--directory"],
                         check=True, capture_output=True).stdout.decode(errors="replace")
    found = []
    for name in filter(None, out.split("\0")):
        path = Path(name)
        if (NOISE.isdisjoint(path.parts) and path.suffix not in (".pyc", ".log")
                and not name.rstrip("/").endswith(".egg-info")
                and not (Path(root) / path / "pyvenv.cfg").exists()):
            found.append(name)
    return found


def inside(root, name):
    """False for links that point outside the project: those are never copied."""
    return Path(root).resolve() in (Path(root) / name).resolve().parents


def copy_files(root, tree, names):
    """Copy the files listed in setup.copy into a temporary checkout."""
    root = Path(root).resolve()
    for name in names:
        source = (root / name).resolve()
        if root not in source.parents or not source.exists():
            raise ValueError(f"whobroke.toml: cannot copy {name}: it must exist inside the project")
        target = tree / source.relative_to(root)
        target.parent.mkdir(parents=True, exist_ok=True)
        if source.is_dir():
            shutil.copytree(source, target, dirs_exist_ok=True)
        else:
            shutil.copy2(source, target)
