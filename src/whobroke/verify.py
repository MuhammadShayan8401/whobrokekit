"""`whobroke verify`: is it really fixed, and did the fix break anything else?"""
from .core import git, run_many, snapshot
from .discover import find_failures


def verify(repo, tests, python, runs, timeout, suite_timeout, base=None):
    try:
        after = snapshot(repo)
        base = base or "HEAD"
    except ValueError:  # nothing uncommitted
        after = git(repo, "rev-parse", "HEAD")
        base = base or "HEAD~1"
    # Each named test must really run and pass: a deleted or skipped test is not a fix.
    still = [t for t in tests if set(run_many(repo, after, t, runs, python, timeout)) != {"pass"}]
    failing = [t for t in find_failures(repo, after, python, suite_timeout) if t not in tests]
    old = set(find_failures(repo, base, python, suite_timeout)) if failing else set()
    new = [t for t in failing if t not in old]
    return {"fixed": not still and not new, "still_failing": still, "newly_broken": new,
            "already_failing": [t for t in failing if t in old]}
