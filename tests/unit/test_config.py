import pytest

from pyslobs.config import ConnectionConfig, config_from_ini


@pytest.fixture
def dirs(tmp_path, monkeypatch):
    """
    Use empty temporary folders as the current and home directories, so
    the developer's real pyslobs.ini is never read.
    """
    cwd = tmp_path / "cwd"
    home = tmp_path / "home"
    cwd.mkdir()
    home.mkdir()
    monkeypatch.chdir(cwd)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    return cwd, home


def test_no_ini_file_gives_none(dirs):
    assert config_from_ini() is None


def test_valid_file_is_read(dirs):
    cwd, _ = dirs
    (cwd / "pyslobs.ini").write_text(
        "[connection]\ntoken=abc\ndomain=example\nport=1234\n"
    )
    assert config_from_ini() == ConnectionConfig("abc", "example", 1234)


@pytest.mark.parametrize(
    "content, message",
    [
        ("[other]\ntoken=abc\n", "no 'connection' section"),
        ("[connection]\nport=1\n", "no 'token' value"),
        ("[connection]\ntoken=abc\nport=x\n", "not an integer"),
    ],
)
def test_bad_file_raises_value_error_naming_it(dirs, content, message):
    cwd, _ = dirs
    (cwd / "pyslobs.ini").write_text(content)
    with pytest.raises(ValueError, match=message) as raised:
        config_from_ini()
    assert "pyslobs.ini" in str(raised.value)


def test_first_file_found_wins(dirs):
    cwd, home = dirs
    (cwd / ".pyslobs").write_text("[connection]\ntoken=near\n")
    (home / "pyslobs.ini").write_text("[connection]\ntoken=far\nport=1234\n")
    # The home file's port is not merged in.
    assert config_from_ini() == ConnectionConfig("near")
