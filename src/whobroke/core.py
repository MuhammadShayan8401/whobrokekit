"""Run one pytest or Vitest test on two commits and compare the results."""
import os
import re
import shutil
import subprocess
import tempfile
from contextlib import contextmanager
from pathlib import Path

from .outcome import Outcome
from .vitest import link_modules, run_vitest, unlink_modules


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], check=True,
                          capture_output=True, text=True).stdout.strip()


@contextmanager
def checkout(repo, ref, test):
    """Temporary copy of the repo at `ref`; your working folder is not touched."""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "tree"
        git(repo, "worktree", "add", "--detach", str(path), ref)
        links = []
        try:
            if not is_python(test):
                links = link_modules(repo, path, test.partition("::")[0])
            yield path
        finally:
            unlink_modules(links)  # first, so removal never touches the real packages
            git(repo, "worktree", "remove", "--force", str(path))


def is_python(test):
    return test.partition("::")[0].endswith(".py")


def run_test(tree, test, python, timeout):
    if not is_python(test):
        return run_vitest(tree, test, timeout)
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1",
               PYTHONPATH=os.pathsep.join([str(tree / "src"), str(tree)]))
    try:
        done = subprocess.run([python, "-m", "pytest", test, "-q", "-p", "no:cacheprovider"],
                              cwd=tree, env=env, capture_output=True, text=True,
                              errors="replace", timeout=timeout)
    except subprocess.TimeoutExpired:
        return Outcome("error", f"Timed out after {timeout} seconds.")
    # pytest: 0 passed, 1 tests failed, anything else means it did not run properly
    status = {0: "pass", 1: "fail"}.get(done.returncode, "error")
    return Outcome(status, done.stdout + done.stderr, pytest_signature(done.stdout, tree))


def pytest_signature(output, tree):
    """The error lines, without details that change between checkouts."""
    lines = [line for line in output.splitlines() if line.startswith("E ")]
    return [re.sub(r"0x[0-9a-fA-F]+", "0x", line.replace(str(tree), "")) for line in lines]


def run_many(repo, ref, test, runs, python, timeout):
    with checkout(repo, ref, test) as tree:
        return [run_test(tree, test, python, timeout) for _ in range(runs)]


def verdict(base, head):
    b, h = set(base), set(head)
    if "error" in b | h:
        return "unsure", "The test could not run properly on one of the commits."
    if len(h) > 1 or len(b) > 1:
        return "flaky", "The same code gave different results."
    if h == {"pass"}:
        return "unsure", "The failure did not reproduce on the new commit."
    if b == {"fail"}:
        before, after = (set().union(*(getattr(r, "signature", ()) for r in runs))
                         for runs in (base, head))
        if before and after and before.isdisjoint(after):
            return "unsure", "Fails before and after, but with different errors."
    if b == {"pass"}:
        return "related", "Passes before the change and fails after it."
    return "unrelated", "Already failing before the change."


def split_hunks(repo, base, head):
    """Return the change as a list of (file_header, hunk) byte pairs."""
    diff = subprocess.run(
        ["git", "-C", str(repo), "diff", "--no-color", "--no-ext-diff", "--no-renames",
         "--src-prefix=a/", "--dst-prefix=b/", "-U0", base, head],
        check=True, capture_output=True).stdout
    hunks = []
    for block in re.split(rb"(?m)^(?=diff --git )", diff):
        header, *parts = re.split(rb"(?m)^(?=@@ )", block)
        hunks += [(header, part) for part in parts]
    return hunks


def build_patch(hunks):
    patch, last = b"", None
    for header, hunk in hunks:
        if header != last:
            patch += header
            last = header
        patch += hunk
    return patch


def location(header, hunk):
    name = header.split(b"\n")[0].split(b" b/")[-1].decode(errors="replace")
    line = re.match(rb"@@ -\S+ \+(\d+)", hunk).group(1).decode()
    return f"{name}:{line}"


def passes_without(tree, hunks, test, runs, python, timeout):
    """Undo `hunks` in a clean copy of the new code. True only if every run passes."""
    git(tree, "reset", "--hard", "-q")
    git(tree, "clean", "-fdq", "-e", "node_modules")
    done = subprocess.run(["git", "-C", str(tree), "apply", "-R", "--unidiff-zero", "-"],
                          input=build_patch(hunks), capture_output=True)
    if done.returncode:
        return False
    return all(run_test(tree, test, python, timeout) == "pass" for _ in range(runs))


def find_culprits(repo, base, head, test, runs, python, timeout):
    """Smallest set of changes (found greedily) whose removal makes the test pass."""
    culprits = split_hunks(repo, base, head)
    with checkout(repo, head, test) as tree:
        if not culprits or not passes_without(tree, culprits, test, runs, python, timeout):
            return []
        for hunk in list(culprits):
            rest = [h for h in culprits if h is not hunk]
            if rest and passes_without(tree, rest, test, runs, python, timeout):
                culprits = rest
    return [location(*h) for h in culprits]


def resolve_python(python):
    """Absolute path, because tests run from a temporary folder."""
    found = shutil.which(python)
    return os.path.abspath(found) if found else None
