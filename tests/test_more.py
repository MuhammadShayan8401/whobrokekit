import json
import subprocess
import sys

from test_discover import repo_with

from whobroke.cli import main
from whobroke.javascript import only_exact
from whobroke.jssuite import failed_tests

GOOD = "def total(a, b):\n    return a + b\n"
BAD = "def total(a, b):\n    return a - b\n"
TEST = "from app import total\n\ndef test_total():\n    assert total(2, 3) == 5\n"
OTHER = "from app import total\n\ndef test_other():\n    assert total(2, 0) == 2\n"
NAME = "test_app.py::test_total"


def run(command, path, capsys, *extra):
    code = main([command, "--repo", str(path), "--python", sys.executable, "--runs", "1", "--json", *extra])
    return code, json.loads(capsys.readouterr().out)


def test_blame_finds_the_commit(tmp_path, capsys):
    commits = [{"app.py": GOOD, "test_app.py": TEST}, {"a.txt": "1"}, {"app.py": BAD}]
    repo_with(tmp_path, *commits, {"b.txt": "1"}, {"c.txt": "1"}, {"d.txt": "1"})
    code, data = run("blame", tmp_path, capsys, "--test", NAME)
    assert (code, data["about"].rsplit(": ", 1)[1], data["passed_before"]) == (0, "2", True)


def test_verify(tmp_path, capsys):
    repo_with(tmp_path, {"app.py": BAD, "test_app.py": TEST, "test_other.py": OTHER})
    code, data = run("verify", tmp_path, capsys, "--test", NAME)
    assert (code, data["still_failing"]) == (1, [NAME])
    (tmp_path / "app.py").write_text("def total(a, b):\n    return 5\n")  # cheats
    code, data = run("verify", tmp_path, capsys, "--test", NAME)
    assert (code, data["newly_broken"]) == (1, ["test_other.py::test_other"])
    (tmp_path / "app.py").write_text(GOOD)
    assert run("verify", tmp_path, capsys, "--test", NAME)[1]["fixed"]
    (tmp_path / "test_app.py").write_text("")  # deleting the test is not a fix
    assert not run("verify", tmp_path, capsys, "--test", NAME)[1]["fixed"]


def test_cache_reuses_results(tmp_path, capsys):
    repo_with(tmp_path, {"app.py": GOOD, "test_app.py": TEST}, {"app.py": BAD})
    args = ["analyze", "--repo", str(tmp_path), "--test", NAME, "--python", sys.executable,
            "--runs", "1", "--cache"]
    assert main(args) == 1
    capsys.readouterr()
    assert main(args) == 1
    assert capsys.readouterr().err.count("cached") == 2


def test_javascript_report_parsing(tmp_path):
    report = {"testResults": [{"name": str(tmp_path / "src" / "a.test.js"), "status": "failed", "assertionResults": [
        {"fullName": "adds", "status": "passed"}, {"fullName": "adds negatives", "status": "failed"}]}]}
    assert failed_tests(report, tmp_path) == ["src/a.test.js::adds negatives"]
    assert only_exact(report, "adds")["numFailedTests"] == 0
