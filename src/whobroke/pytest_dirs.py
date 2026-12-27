"""Find the folder that holds the pytest settings for a test file, e.g. backend/."""
from pathlib import Path

CONFIGS = {"pytest.ini": "", ".pytest.ini": "", "pyproject.toml": "[tool.pytest",
           "tox.ini": "[pytest]", "setup.cfg": "[tool:pytest]"}


def has_settings(folder):
    for name, section in CONFIGS.items():
        file = folder / name
        if file.is_file() and section in file.read_text(encoding="utf-8", errors="replace"):
            return True
    return False


def pytest_dir(tree, file):
    """Nearest folder above `file` with pytest settings, or the top folder."""
    for folder in Path(file).parents:
        if has_settings(Path(tree) / folder):
            return folder
    return Path(".")
