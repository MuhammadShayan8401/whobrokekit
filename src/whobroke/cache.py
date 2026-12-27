"""Opt-in cache of clear test results, kept inside .git for one day."""
import hashlib
import json
import time
from pathlib import Path

from . import __version__
from .outcome import Outcome


def cache_file(repo, git, ref, *parts):
    """One file per exact code tree and settings."""
    tree = git(repo, "rev-parse", f"{ref}^{{tree}}")
    key = hashlib.sha256(json.dumps([__version__, tree, *parts], default=str).encode()).hexdigest()
    return Path(repo) / git(repo, "rev-parse", "--git-path", "whobroke-cache") / f"{key}.json"


def load(path):
    try:
        if time.time() - path.stat().st_mtime > 86400:
            return None
        results = []
        for item in json.loads(path.read_text(encoding="utf-8")):
            result = Outcome(item["status"], item["output"], item["signature"])
            result.missing = frozenset(item["missing"])
            results.append(result)
        return results
    except (OSError, ValueError, KeyError):
        return None


def save(path, results):
    # Flaky results and errors are never remembered.
    if set(results) not in ({"pass"}, {"fail"}):
        return
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps([{"status": str(r), "output": r.output, "signature": sorted(r.signature),
                                     "missing": sorted(r.missing)} for r in results]), encoding="utf-8")
    except OSError:
        pass
