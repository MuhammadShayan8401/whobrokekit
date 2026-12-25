import json
import subprocess
import sys

import pytest

from whobroke.cli import main
from whobroke.core import verdict

TEST = "from app import total, name\n\ndef test_total():\n    assert total(2, 3) == 5\n"
GOOD = "def total(a, b):\n    return a + b\n\n\n\ndef name():\n    return 'x'\n"


def make_repo(path, after):
    def git(*args):
        subprocess.run(["git", "-C", str(path), *args], check=True, capture_output=True)
    git("init", "-q")
    git("config", "user.email", "t@example.com")
    git("config", "user.name", "t")
    (path / "test_app.py").write_text(TEST)
    for message, code in (("before", GOOD), ("after", after)):
        (path / "app.py").write_text(code)
        git("add", ".")
        git("commit", "-qm", message, "--allow-empty")


def analyze(path, capsys):
    code = main(["analyze", "--repo", str(path), "--test", "test_app.py::test_total",
                 "--runs", "1", "--python", sys.executable, "--json"])
    return code, json.loads(capsys.readouterr().out)


def test_finds_only_the_breaking_line(tmp_path, capsys):
    make_repo(tmp_path, GOOD.replace("a + b", "a - b").replace("'x'", "'y'"))
    code, result = analyze(tmp_path, capsys)
    assert (code, result["verdict"], result["culprits"]) == (1, "related", ["app.py:2"])


def test_harmless_change(tmp_path, capsys):
    make_repo(tmp_path, GOOD.replace("'x'", "'y'"))
    code, result = analyze(tmp_path, capsys)
    assert (code, result["verdict"]) == (2, "unsure")


@pytest.mark.parametrize("base, head, expected", [
    (["fail"], ["fail"], "unrelated"),
    (["pass", "pass"], ["pass", "fail"], "flaky"),
    (["pass"], ["error"], "unsure"),
])
def test_verdict(base, head, expected):
    assert verdict(base, head)[0] == expected


def test_different_errors_are_not_called_unrelated(tmp_path, capsys):
    broken = "def total(a, b):\n    raise KeyError('new')\n\n\ndef name():\n    return 'x'\n"
    make_repo(tmp_path, broken)
    (tmp_path / "app.py").write_text(broken.replace("KeyError('new')", "TypeError('newer')"))
    subprocess.run(["git", "-C", str(tmp_path), "commit", "-qam", "other"], check=True)
    code, result = analyze(tmp_path, capsys)
    assert (code, result["verdict"]) == (2, "unsure")
    assert "TypeError" in result["output"]["head"]
