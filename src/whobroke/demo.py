"""Build a tiny broken project in a temporary folder, for `whobroke demo`."""
import subprocess
import tempfile
from contextlib import contextmanager
from pathlib import Path

TEST = "from app import total\n\ndef test_total():\n    assert total(2, 3) == 5\n"


@contextmanager
def demo_repo():
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)

        def git(*args):
            subprocess.run(["git", "-C", tmp, "-c", "user.name=demo",
                            "-c", "user.email=demo@example.com",
                            "-c", "commit.gpgsign=false", *args],
                           check=True, capture_output=True)

        git("init", "-q")
        (path / "test_app.py").write_text(TEST)
        for op, message in (("+", "good"), ("-", "bad")):
            (path / "app.py").write_text(f"def total(a, b):\n    return a {op} b\n")
            git("add", ".")
            git("commit", "-qm", message)
        yield tmp
