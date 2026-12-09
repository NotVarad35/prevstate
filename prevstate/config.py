"""User config (TOML). Location: %APPDATA%/prevstate/config.toml or ~/.config/prevstate/config.toml."""
import os
import sys
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:  # py<3.11
    import tomli as tomllib

DEFAULTS = {
    "clap": {
        "device": -1,            # input device index; -1 = default mic
        "double": "restore",     # action on 2 claps: restore | intro | none
        "triple": "none",
    },
    "restore": {"snapshot": "latest", "chrome": True, "terminals": True, "move_windows": True},
    "summary": {"model": "", "threads": 0, "max_tokens": 150},
    "ignore": {"defaults": True, "names": [], "titles": []},
    "intro": {"volume": 70, "audio": "", "playlist": "", "urls": [], "wsl_command": ""},
}


def config_path():
    if os.name == "nt":
        base = Path(os.environ.get("APPDATA") or Path.home())
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return base / "prevstate" / "config.toml"


def load():
    cfg = {k: dict(v) for k, v in DEFAULTS.items()}
    p = config_path()
    if p.exists():
        with open(p, "rb") as f:
            user = tomllib.load(f)
        for section, vals in user.items():
            if isinstance(vals, dict):
                cfg.setdefault(section, {}).update(vals)
            else:
                cfg[section] = vals  # arrays of tables, e.g. [[services]]
    return cfg
