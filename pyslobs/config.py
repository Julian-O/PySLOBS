from pathlib import Path
import configparser
from dataclasses import dataclass

DEFAULT_DOMAIN = "localhost"
DEFAULT_PORT = 59650


@dataclass
class ConnectionConfig:
    """Information required to connect to StreamLabs Desktop."""

    token: str
    domain: str = DEFAULT_DOMAIN
    port: int = DEFAULT_PORT


def config_from_ini() -> ConnectionConfig | None:
    """Read ConnectionConfig from ini files.
    Looks in these places, in order, and uses only the first file found:
        - <current dir>/pyslobs.ini
        - <current dir>/.pyslobs
        - <home dir>/pyslobs.ini
        - <home dir>/.pyslobs
    May return None if no ini file is found.
    """
    ini_file_paths = [
        Path.cwd() / "pyslobs.ini",
        Path.cwd() / ".pyslobs",
        Path.home() / "pyslobs.ini",
        Path.home() / ".pyslobs",
    ]
    parser = configparser.ConfigParser()
    # Use only the first file found, so a file in the current directory
    # replaces (rather than merges with) one in the home directory.
    files_read = []
    for ini_file_path in ini_file_paths:
        files_read = parser.read(ini_file_path)
        if files_read:
            break
    if not files_read:
        # No ini file
        return None
    files_description = files_read[0]
    if "connection" not in parser.sections():
        raise ValueError(
            "Ini file contains no 'connection' section: %s" % files_description
        )
    if "token" not in parser["connection"]:
        raise ValueError("Ini file contains no 'token' value: %s" % files_description)
    token = parser["connection"]["token"]
    domain = parser["connection"].get("domain", DEFAULT_DOMAIN)
    try:
        port = int(parser["connection"].get("port", DEFAULT_PORT))
    except ValueError:
        raise ValueError(
            "Port in ini file is not an integer: %s" % files_description
        ) from None

    return ConnectionConfig(token, domain, port)


def config_from_ini_else_stdin() -> ConnectionConfig:
    """Read ConnectionConfig from ini files, but if they are absent,
    ask for API token on StdIn."""
    return config_from_ini() or ConnectionConfig(input("API Token: "))
