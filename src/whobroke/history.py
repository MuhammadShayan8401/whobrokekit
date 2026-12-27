"""`whobroke blame`: find the commit where a failing test started to fail."""
from .core import git, run_many


class Unknown(Exception):
    pass


def find_breaking_commit(repo, test, runs, python, timeout, head="HEAD", limit=200):
    """Search back in growing steps, then halve. Returns (sha, description, exact)."""
    commits = git(repo, "rev-list", "--first-parent", f"--max-count={limit}", head).split()
    seen = {}

    def state(index):
        if index not in seen:
            results = run_many(repo, commits[index], test, runs, python, timeout)
            found = set(results)
            if found == {"pass"} or found == {"fail"}:
                seen[index] = found.pop()
            elif all(getattr(r, "absent", False) for r in results):
                seen[index] = "absent"
            else:
                raise Unknown(f"the result at {commits[index][:8]} is flaky or the test could not run")
        return seen[index]

    if state(0) != "fail":
        raise Unknown("the test is not failing on this commit")
    bad, step, good = 0, 1, None
    while good is None and bad < len(commits) - 1:
        probe = min(bad + step, len(commits) - 1)
        if state(probe) == "fail":
            bad, step = probe, step * 2
        else:
            good = probe
    if good is None:
        raise Unknown(f"it was already failing {len(commits) - 1} commits back (see --max-commits)")
    while good - bad > 1:
        middle = (good + bad) // 2
        if state(middle) == "fail":
            bad = middle
        else:
            good = middle
    sha = commits[bad]
    # "absent" before it means the commit added the test already failing.
    return sha, git(repo, "show", "-s", "--format=%an, %ad: %s", "--date=short", sha), state(good) == "pass"
