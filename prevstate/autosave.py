"""Opt-in crash-recovery auto-save. NOT a daemon you get by default: run `prevstate autosave` yourself
(or from Task Scheduler / a login item). Each tick is one cheap collect pass; a file is written only when
the layout actually changed, and old autosaves are rotated."""
import hashlib
import json
import time
from datetime import datetime

from . import store
from .snapshot import collect_snapshot

PREFIX = "autosave-"


def fingerprint(snap):
    """Hash of what matters for restoring: app exe+geometry (NOT titles, which change constantly),
    terminal cwd/env, tab URLs, editor paths. Same layout -> same hash -> no write."""
    parts = {
        "apps": sorted((a.get("name", ""), tuple(a.get("rect", []))) for a in snap.get("apps", [])),
        "terms": sorted((t.get("cwd", ""), t.get("venv", ""), t.get("conda", "")) for t in snap.get("terminals", [])),
        "tabs": sorted(t["url"] for t in snap.get("chrome", {}).get("tabs", []) + snap.get("firefox", {}).get("tabs", [])),
        "editors": sorted((e.get("editor", ""), e.get("path", "")) for e in snap.get("editors", [])),
    }
    return hashlib.sha256(json.dumps(parts, sort_keys=True, default=list).encode()).hexdigest()[:16]


def list_autosaves():
    return sorted(store.snapshot_dir().glob(f"{PREFIX}*.json"), reverse=True)


def last_fingerprint():
    for p in list_autosaves()[:1]:
        try:
            return json.loads(p.read_text(encoding="utf-8")).get("fingerprint")
        except Exception:
            return None
    return None


def tick(last_fp=None, keep=5, collect=collect_snapshot):
    """One cycle. Returns (new_fingerprint, saved_path_or_None)."""
    snap = collect(ai=False)
    fp = fingerprint(snap)
    if fp == last_fp:
        return fp, None
    snap["fingerprint"] = fp
    snap["autosave"] = True
    path = store.save(snap, f"{PREFIX}{datetime.now().strftime('%Y%m%d-%H%M%S')}.json")
    for old in list_autosaves()[keep:]:
        try:
            old.unlink()
        except Exception:
            pass
    return fp, path


def run(interval=300, keep=5, once=False, say=print, sleep=time.sleep, stop=lambda: False, collect=collect_snapshot):
    fp = last_fingerprint()
    while True:
        fp, path = tick(fp, keep, collect)
        if path:
            say(f"autosaved -> {path.name}")
        if once or stop():
            return fp
        sleep(max(30, interval))  # floor: never hammer the machine
