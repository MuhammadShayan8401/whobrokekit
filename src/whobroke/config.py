"""Optional whobroke.toml: commands to run in each checkout."""
import os
import subprocess
import tempfile
from pathlib import Path

try:
    import tomllib
except ImportError:  # Python 3.10
    import tomli as tomllib


class SetupError(Exception):
    pass


def load_config(root):
    path = Path(root) / "whobroke.toml"
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    except tomllib.TOMLDecodeError as exc:
        raise ValueError(f"{path.name}: {exc}") from exc
    setup = data.get("setup", {})
    config = {"run": setup.get("run", []), "teardown": setup.get("teardown", []), "copy": setup.get("copy", []),
              "timeout": setup.get("timeout", 600),
              "link": setup.get("use_installed_node_modules"), "env": data.get("env", {})}
    for key in ("run", "teardown", "copy"):
        if not isinstance(config[key], list) or not all(isinstance(c, str) for c in config[key]):
            raise ValueError(f"whobroke.toml: setup.{key} must be a list of strings")
    if config["link"] is None:
        # Linking by default next to `npm ci` would let it empty your real node_modules.
        config["link"] = not config["run"]
    config["env"] = {k: str(v) for k, v in config["env"].items()}
    return config


def run_commands(commands, tree, config):
    env = dict(os.environ, WHOBROKE_TREE=str(tree), **config["env"])
    for command in commands:
        # Output goes to a file: a pipe would hang if the command leaves a service running.
        with tempfile.TemporaryFile() as log:
            try:
                code = subprocess.run(command, shell=True, cwd=tree, env=env, stdout=log,
                                      stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                      timeout=config["timeout"]).returncode
            except subprocess.TimeoutExpired:
                raise SetupError(f"Setup command timed out: {command}")
            if code:
                log.seek(0)
                raise SetupError(f"Setup command failed: {command}\n" + log.read().decode(errors="replace"))
