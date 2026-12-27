import json
import subprocess
import sys

from test_discover import repo_with

from whobroke.cli import main

ADD = "def add(a, b):\n    return a + b\n"
BAD = ADD.replace("a + b", "a - b")
TEST = "from app import add\n\ndef test_add():\n    assert add(2, 3) == 5\n"
NAME = "test_app.py::test_add"


def git(path, *args):
    subprocess.run(["git", "-C", str(path), *args], check=True, capture_output=True)


def commit(path, name, text):
    (path / name).write_text(text, encoding="utf-8")
    git(path, "add", ".")
    git(path, "commit", "-qm", name)


def analyze(path, capsys, *extra, test=NAME, repo=None):
    code = main(["analyze", "--repo", str(repo or path), "--test", test, "--runs", "1", "--json",
                 "--python", sys.executable, *extra])
    return code, json.loads(capsys.readouterr().out)


def test_base_uses_the_split_point(tmp_path, capsys):
    repo_with(tmp_path, {"app.py": BAD, "test_app.py": TEST})
    git(tmp_path, "branch", "-M", "main")
    git(tmp_path, "checkout", "-qb", "feature")
    commit(tmp_path, "note.txt", "docs")
    git(tmp_path, "checkout", "-q", "main")
    commit(tmp_path, "app.py", ADD)
    git(tmp_path, "checkout", "-q", "feature")
    assert analyze(tmp_path, capsys, "--base", "main")[1]["verdict"] == "unrelated"


def test_code_is_not_taken_from_the_working_folder(tmp_path, capsys, monkeypatch):
    (tmp_path / "lib").mkdir()
    repo_with(tmp_path, {"lib/calc_in_lib.py": ADD,
                         "test_app.py": TEST.replace("from app", "from calc_in_lib")},
              {"lib/calc_in_lib.py": BAD})
    monkeypatch.setattr("whobroke.isolation.import_paths", lambda python: (str(tmp_path / "lib"),))
    code, result = analyze(tmp_path, capsys)
    assert (code, result["culprits"]) == (1, ["lib/calc_in_lib.py:2"])


def test_leaked_import_is_unsure(tmp_path, capsys):
    leak = "import sys\nsys.path.insert(0, {!r})\n".format(str(tmp_path))
    repo_with(tmp_path, {"app.py": ADD, "test_app.py": leak + TEST}, {"app.py": BAD})
    code, result = analyze(tmp_path, capsys)
    assert (code, result["verdict"]) == (2, "unsure")
    assert "working folder" in result["output"]["head"]


def test_syntax_error_and_hang_are_related(tmp_path, capsys):
    repo_with(tmp_path, {"app.py": ADD, "test_app.py": TEST}, {"app.py": "def add(a, b)\n"})
    assert analyze(tmp_path, capsys)[1]["verdict"] == "related"
    commit(tmp_path, "app.py", ADD)
    commit(tmp_path, "app.py", "import time\ntime.sleep(60)\n" + ADD)
    assert analyze(tmp_path, capsys, "--timeout", "8")[1]["verdict"] == "related"


def test_missing_variable_is_unsure(tmp_path, capsys):
    test = TEST.replace("    assert", "    import os\n    os.environ['NOT_SET_HERE']\n    assert")
    repo_with(tmp_path, {"app.py": ADD, "test_app.py": test}, {"app.py": BAD})
    code, result = analyze(tmp_path, capsys)
    assert code == 2 and "NOT_SET_HERE" in result["reason"]


def test_subfolder_path_unicode_and_deleted_file(tmp_path, capsys):
    (tmp_path / "pkg").mkdir()
    repo_with(tmp_path, {"pkg/donn\u00e9es.py": ADD,
                         "pkg/test_app.py": TEST.replace("from app", "from donn\u00e9es")},
              {"pkg/donn\u00e9es.py": BAD})
    code, result = analyze(tmp_path, capsys, repo=tmp_path / "pkg")
    assert (result["test"], result["culprits"]) == ("pkg/" + NAME, ["pkg/donn\u00e9es.py:2"])
    commit(tmp_path, "pkg/donn\u00e9es.py", ADD)
    git(tmp_path, "rm", "-q", "pkg/donn\u00e9es.py")
    git(tmp_path, "commit", "-qm", "delete")
    assert analyze(tmp_path, capsys, test="pkg/" + NAME)[1]["culprits"] == ["pkg/donn\u00e9es.py (deleted)"]


def test_single_commit_has_a_clear_error(tmp_path, capsys):
    repo_with(tmp_path, {"app.py": ADD, "test_app.py": TEST})
    assert main(["analyze", "--repo", str(tmp_path), "--test", NAME, "--python", sys.executable]) == 3
    assert "no earlier commit" in capsys.readouterr().err
