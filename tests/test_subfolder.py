import json
import sys

from test_discover import repo_with

from whobroke.cli import main

TEST = "from calc import total\n\ndef test_total():\n    assert total(2, 3) == 5\n"


def test_tests_in_a_subfolder(tmp_path, capsys):
    (tmp_path / "backend" / "tests").mkdir(parents=True)
    repo_with(tmp_path,
              {"backend/pytest.ini": "[pytest]\npythonpath = .\n",
               "backend/calc.py": "def total(a, b):\n    return a + b\n", "backend/tests/test_calc.py": TEST,
               "test_top.py": "def test_top():\n    pass\n"},
              {"backend/calc.py": "def total(a, b):\n    return a - b\n"})
    code = main(["analyze", "--repo", str(tmp_path), "--runs", "1", "--python", sys.executable, "--json"])
    results = json.loads(capsys.readouterr().out)["results"]
    assert code == 1
    assert [(r["test"], r["verdict"], r["culprits"]) for r in results] == [
        ("backend/tests/test_calc.py::test_total", "related", ["backend/calc.py:2"])]
