import json
import subprocess
import sys

from whobroke.cli import main


def repo_with(path, *commits):
    def git(*args):
        subprocess.run(["git", "-C", str(path), *args], check=True, capture_output=True)
    git("init", "-q")
    git("config", "user.email", "t@example.com")
    git("config", "user.name", "t")
    for number, files in enumerate(commits):
        for name, text in files.items():
            (path / name).write_text(text, encoding="utf-8")
        git("add", ".")
        git("commit", "-qm", str(number))


def analyze(path, capsys):
    code = main(["analyze", "--repo", str(path), "--runs", "1", "--python", sys.executable, "--json"])
    return code, json.loads(capsys.readouterr().out)


def verdicts(data):
    return {r["test"]: r["verdict"] for r in data["results"]}


TESTS = """import pytest
from app import total

def test_total():
    assert total(2, 3) == 5

def test_old():
    assert False

@pytest.mark.parametrize("word", ["a - b"])
def test_word(word):
    assert total(1, 1) == 2
"""


def test_sorts_new_and_old_failures(tmp_path, capsys):
    repo_with(tmp_path, {"app.py": "def total(a, b):\n    return a + b\n", "test_app.py": TESTS},
              {"app.py": "def total(a, b):\n    return a - b\n"})
    code, data = analyze(tmp_path, capsys)
    assert code == 1
    assert verdicts(data) == {"test_app.py::test_total": "related", "test_app.py::test_old": "unrelated",
                              "test_app.py::test_word[a - b]": "related"}


def test_broken_import_is_related(tmp_path, capsys):
    repo_with(tmp_path, {"app.py": "X = 1\n", "test_app.py": "from app import X\n\ndef test_x():\n    assert X\n"},
              {"app.py": "Y = 1\n"})
    code, data = analyze(tmp_path, capsys)
    assert (code, verdicts(data)) == (1, {"test_app.py": "related"})


def test_nothing_failing(tmp_path, capsys):
    repo_with(tmp_path, {"test_ok.py": "def test_ok():\n    pass\n"}, {"note.txt": "x"})
    assert analyze(tmp_path, capsys) == (0, {"results": [], "not_checked": []})
