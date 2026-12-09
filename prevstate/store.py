"""Snapshot store: atomic writes, rotation. stdlib only."""
import json
import os
import tempfile
from datetime import datetime
from pathlib import Path

RETAIN = 20


def snapshot_dir(create=True):
    if os.environ.get("LOCALAPPDATA"):
        d = Path(os.environ["LOCALAPPDATA"]) / "prevstate"
    else:  # Linux/macOS: XDG data dir
        d = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share") / "prevstate"
    if create:
        d.mkdir(parents=True, exist_ok=True)
    return d


def legacy_dir():
    """Pre-rename dir; read-only fallback so old snapshots aren't lost."""
    base = os.environ.get("LOCALAPPDATA") or str(Path.home())
    return Path(base) / "previousstate"


def snapshot_path(name=None):
    d = snapshot_dir()
    if name:
        p = Path(name)
        return p if p.is_absolute() else d / p
    ts = datetime.now().strftime("%Y%m%d-%H%M%S")
    return d / f"snapshot-{ts}.json"


def save(data, name=None):
    path = snapshot_path(name)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        os.replace(tmp, path)
    except Exception:
        try:
            os.unlink(tmp)
        except Exception:
            pass
        raise
    prune()
    return path


def load(name_or_path):
    p = snapshot_path(name_or_path)
    if not p.exists():
        # Try legacy pre-rename location.
        legacy = legacy_dir() / Path(name_or_path).name
        if legacy.exists():
            p = legacy
    with open(p, "r", encoding="utf-8") as f:
        return json.load(f), p


def list_snapshots():
    files = []
    for d in (snapshot_dir(), legacy_dir()):
        try:
            files.extend(d.glob("snapshot-*.json"))
        except Exception:
            continue
    # De-dupe by name (new dir wins), newest first.
    seen = {}
    for f in files:
        seen.setdefault(f.name, f)
    return sorted(seen.values(), reverse=True)


def prune(retain=RETAIN):
    files = list_snapshots()
    for old in files[retain:]:
        try:
            old.unlink()
        except Exception:
            pass


def delete(name_or_path):
    """Delete one snapshot. Returns True if a file was removed."""
    p = snapshot_path(name_or_path)
    targets = [p, legacy_dir() / Path(name_or_path).name]
    removed = False
    for t in targets:
        try:
            if t.is_file():
                t.unlink()
                removed = True
        except Exception:
            continue
    return removed


# ---- named profiles + latest + markdown companion ----
import re  # noqa: E402

_PROFILE_RE = re.compile(r"^[A-Za-z0-9._-]{1,40}$")


def profile_filename(name):
    if not _PROFILE_RE.match(name or ""):
        raise ValueError("profile names: letters, digits, . _ - (max 40)")
    return f"profile-{name}.json"


def list_profiles():
    return sorted(p.name[len("profile-"):-len(".json")] for p in snapshot_dir().glob("profile-*.json"))


def resolve(name=None, profile=None):
    """Pick a snapshot path: profile > explicit name ('latest' or None = newest)."""
    if profile:
        return snapshot_dir() / profile_filename(profile)
    if name == "autosave":  # newest crash-recovery autosave
        found = sorted(snapshot_dir().glob("autosave-*.json"), reverse=True)
        if not found:
            raise FileNotFoundError("no autosaves yet - run `prevstate autosave`")
        return found[0]
    if name and name != "latest":
        return snapshot_path(name)
    snaps = list_snapshots()
    if not snaps:
        raise FileNotFoundError("no snapshots yet - run `prevstate save` first")
    return snaps[0]


def save_markdown(json_path, text):
    p = Path(json_path).with_suffix(".md")
    p.write_text(text, encoding="utf-8")
    return p
