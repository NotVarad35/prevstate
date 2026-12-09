"""Handoff summary. Step 1: collect a tiny, pre-filtered context (~300 tokens). Step 2: either render it
deterministically (--no-ai) or let a local sub-1.2B model phrase it (see llm.py)."""
import os
import re
from urllib.parse import urlparse

NOISE_DOMAINS = ("youtube.com", "youtu.be", "spotify.com", "netflix.com", "twitch.tv", "music.youtube.com",
                 "instagram.com", "facebook.com", "web.whatsapp.com", "newtab")
TITLE_SUFFIX = re.compile(r"\s*[-—|]\s*(Google Chrome|Mozilla Firefox|Microsoft Edge|YouTube|Spotify)\s*$", re.I)
MAX_CHARS = 1200  # ~300 tokens


def clean_tabs(snap, limit=8):
    """Distinct, de-noised tab titles from every browser in the snapshot."""
    seen, out = set(), []
    tabs = list(snap.get("chrome", {}).get("tabs", [])) + list(snap.get("firefox", {}).get("tabs", []))
    for t in tabs:
        url, title = t.get("url", ""), (t.get("title") or "").strip()
        host = urlparse(url).netloc.lower()
        if any(n in host for n in NOISE_DOMAINS):
            continue
        title = TITLE_SUFFIX.sub("", title) or host
        if not title or title.lower() in ("new tab", "untitled"):
            continue
        key = title.lower()
        if key not in seen:
            seen.add(key)
            out.append(title[:70])
    return out[:limit]


def _recent_commands(snap, per_term=3, limit=6):
    cmds = []
    for t in snap.get("terminals", []):
        for c in (t.get("scrollback") or [])[-per_term:]:
            c = c.strip()
            if c and c not in cmds:
                cmds.append(c[:80])
    return cmds[-limit:]


def facts(snap):
    """Structured clues used by both summary modes."""
    git = snap.get("git", [])
    return {
        "projects": [os.path.basename(e["path"].rstrip("\\/")) or e["path"] for e in snap.get("editors", [])
                     if e.get("editor") != "explorer"][:4],
        "folders": sorted({os.path.basename((t.get("cwd") or "").rstrip("\\/")) for t in snap.get("terminals", [])
                           if t.get("cwd")} - {""})[:5],
        "tabs": clean_tabs(snap),
        "commands": _recent_commands(snap),
        "git": [{"repo": os.path.basename(g["root"]), "branch": g["branch"], "dirty": g["dirty"],
                 "files": [re.sub(r"^\s*\S+\s+", "", s) for s in g["status"][:5]],
                 "diff": g.get("diff_stat", ""), "commits": g["commits"][:3]} for g in git[:3]],
        "services": [s["name"] for s in snap.get("services", [])][:4],
    }


def build_context(snap, note="", max_chars=MAX_CHARS):
    f = facts(snap)
    lines = []
    if note:
        lines.append(f"User note: {note.strip()}")
    if f["projects"]:
        lines.append("Editor projects: " + ", ".join(f["projects"]))
    if f["folders"]:
        lines.append("Terminal folders: " + ", ".join(f["folders"]))
    for g in f["git"]:
        s = f"Git {g['repo']} on {g['branch']}: {g['dirty']} uncommitted"
        if g["files"]:
            s += " (" + ", ".join(g["files"]) + ")"
        if g["diff"]:
            s += "; " + g["diff"]
        lines.append(s)
        if g["commits"]:
            lines.append("Recent commits: " + " | ".join(g["commits"]))
    if f["commands"]:
        lines.append("Recent shell commands: " + "; ".join(f["commands"]))
    if f["tabs"]:
        lines.append("Open tabs: " + "; ".join(f["tabs"]))
    if f["services"]:
        lines.append("Running services: " + ", ".join(f["services"]))
    return "\n".join(lines)[:max_chars]


def no_ai_summary(snap, note=""):
    """Deterministic three-section handoff. Instant, no model."""
    f = facts(snap)
    doing = []
    if note:
        doing.append(note.strip())
    where = f["projects"] or f["folders"]
    if where:
        doing.append("Working in " + ", ".join(where))
    if f["tabs"]:
        doing.append("Reading/researching: " + "; ".join(f["tabs"][:4]))
    done = []
    for g in f["git"]:
        if g["commits"]:
            done.append(f"{g['repo']} recent commits: " + " | ".join(g["commits"]))
        if g["files"]:
            done.append(f"{g['repo']} touched: " + ", ".join(g["files"]))
    if f["commands"]:
        done.append("Last commands: " + "; ".join(f["commands"][-4:]))
    todo = []
    for g in f["git"]:
        if g["dirty"]:
            todo.append(f"Review/commit {g['dirty']} uncommitted change(s) in {g['repo']} ({g['branch']})")
    if f["services"]:
        todo.append("Restart: " + ", ".join(f["services"]))
    if not todo and note:
        todo.append("Continue from the note above")
    return {"doing": _bullets(doing), "done": _bullets(done), "todo": _bullets(todo), "mode": "no-ai"}


def _bullets(items):
    return "\n".join(f"- {i}" for i in items)
