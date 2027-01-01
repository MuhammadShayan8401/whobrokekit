import pytest

from whobroke.config import load_config, tomllib


def test_broken_toml_names_the_file_and_keeps_the_parse_error(tmp_path):
    broken = "[setup]\nrun = ]\n"
    (tmp_path / "whobroke.toml").write_text(broken, encoding="utf-8")
    with pytest.raises(tomllib.TOMLDecodeError) as original:
        tomllib.loads(broken)
    with pytest.raises(ValueError) as error:
        load_config(tmp_path)
    assert str(error.value) == f"whobroke.toml: {original.value}"
