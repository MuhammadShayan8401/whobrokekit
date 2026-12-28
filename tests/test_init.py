from test_discover import repo_with

from whobroke.cli import main
from whobroke.hints import next_step
from whobroke.outcome import Outcome


def test_init_creates_files_and_keeps_existing_ones(tmp_path, capsys):
    repo_with(tmp_path, {"requirements.txt": "x\n", "app.py": ""})
    (tmp_path / "whobroke.toml").write_text("# mine\n")
    assert main(["init", "--repo", str(tmp_path)]) == 0
    workflow = (tmp_path / ".github" / "workflows" / "whobroke.yml").read_text()
    assert "pip install -r requirements.txt" in workflow and "pull_request_target" not in workflow
    assert (tmp_path / "whobroke.toml").read_text() == "# mine\n"


def test_next_step():
    result = {"verdict": "unsure", "reason": "The failure did not reproduce on the new commit.",
              "base": [Outcome("pass")], "head": [Outcome("pass")]}
    assert "--base main" in next_step(result)
    assert next_step(dict(result, verdict="related")) == ""
