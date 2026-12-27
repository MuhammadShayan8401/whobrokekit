"""Pick the two commits to compare, and fix up a test path given from a subfolder."""
import subprocess
from pathlib import Path

from .core import git


def commit_exists(repo, ref):
    try:
        git(repo, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}")
        return True
    except subprocess.CalledProcessError:
        return False


def starting_point(repo, base, head):
    """With --base main, compare with where your branch left main, not main's latest commit."""
    before = base or "HEAD~1"
    if not commit_exists(repo, before):
        if base:
            raise ValueError(f"no such commit or branch: {base}")
        raise ValueError("there is no earlier commit to compare with. Use --uncommitted, or commit again.")
    if not base:
        return before
    try:
        return git(repo, "merge-base", base, head)
    except subprocess.CalledProcessError:
        raise ValueError(f"{base} shares no history with your code. In CI, fetch full history.")


def from_root(repo, test):
    """Accept a test path written relative to the folder you are in."""
    file, separator, name = test.partition("::")
    root = Path(git(repo, "rev-parse", "--show-toplevel"))
    if not (root / file).is_file() and (Path(repo) / file).is_file():
        file = Path(repo).resolve().relative_to(root.resolve()).joinpath(file).as_posix()
    return file.replace("\\", "/") + separator + name
