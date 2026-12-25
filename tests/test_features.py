import subprocess
import sys

from test_whobroke import GOOD, make_repo

from whobroke.cli import main

BAD = GOOD.replace("a + b", "a - b")


def run(path, *extra):
    return main(["analyze", "--repo", str(path), "--test", "test_app.py::test_total",
                 "--runs", "1", "--python", sys.executable, *extra])


def status(path):
    return subprocess.run(["git", "-C", str(path), "status", "--porcelain"],
                          check=True, capture_output=True, text=True).stdout


def test_uncommitted_work_and_report(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    make_repo(repo, GOOD)
    (repo / "app.py").write_text(BAD)
    before = status(repo)
    report = tmp_path / "report.md"
    assert run(repo, "--uncommitted", "--report", str(report)) == 1
    assert "app.py:2" in report.read_text()
    assert status(repo) == before  # nothing was staged or committed


def test_setup_commands_run_in_each_checkout(tmp_path):
    make_repo(tmp_path, BAD)
    (tmp_path / "test_app.py").write_text(
        "import os\nfrom app import total\n\ndef test_total():\n"
        "    assert os.path.exists('ready') and total(2, 3) == 5\n")
    subprocess.run(["git", "-C", str(tmp_path), "commit", "-qam", "needs setup"], check=True)
    (tmp_path / "app.py").write_text(GOOD)
    subprocess.run(["git", "-C", str(tmp_path), "commit", "-qam", "fix"], check=True)
    (tmp_path / "app.py").write_text(BAD)
    subprocess.run(["git", "-C", str(tmp_path), "commit", "-qam", "break"], check=True)
    (tmp_path / "whobroke.toml").write_text('[setup]\nrun = ["echo ok > ready"]\n')
    assert run(tmp_path) == 1


def test_failing_setup_is_unsure(tmp_path, capsys):
    make_repo(tmp_path, BAD)
    (tmp_path / "whobroke.toml").write_text('[setup]\nrun = ["exit 7"]\n')
    assert run(tmp_path) == 2
    assert "Setup command failed" in capsys.readouterr().out


def test_doctor(tmp_path):
    make_repo(tmp_path, BAD)
    assert main(["doctor", "--repo", str(tmp_path), "--python", sys.executable]) == 0
