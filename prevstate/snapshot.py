"""Orchestrator: runs providers in order. Collect is single-pass; restore goes through a Runner."""
import platform
import sys
from collections import Counter
from datetime import datetime, timezone
from urllib.parse import urlparse

from . import config
from .providers import Context, Runner, default_providers

SCHEMA_VERSION = 2


def collect_snapshot(providers=None, cfg=None, note="", ai=False):
    ctx = Context(cfg if cfg is not None else config.load(), note=note, ai=ai)
    snap = {"version": SCHEMA_VERSION, "taken_at": datetime.now(timezone.utc).isoformat(),
            "host": platform.node(), "platform": sys.platform}
    errors = {}
    for p in providers if providers is not None else default_providers():
        try:
            snap.update(p.collect(snap, ctx) or {})
        except Exception as e:  # one broken provider must not lose the whole snapshot
            errors[p.name] = f"{type(e).__name__}: {e}"
    if errors:
        snap["errors"] = errors
    base = build_summary(snap.get("apps", []), snap.get("chrome", {}), snap.get("terminals", []))
    base.update(snap.get("summary") or {})  # summarizer provider fills doing/done/todo (+note/mode)
    if note:
        base["note"] = note
    snap["summary"] = base
    return snap


def build_summary(apps, chrome_data, terms):
    top = Counter(a.get("name") or a.get("exe") for a in apps).most_common(8)
    cwds = sorted({t["cwd"] for t in terms if t.get("cwd")})[:10]
    venvs = sorted({t["venv"] or t["conda"] for t in terms if t.get("venv") or t.get("conda")})[:10]
    domains = Counter()
    for t in chrome_data.get("tabs", []):
        try:
            domains[urlparse(t["url"]).netloc] += 1
        except Exception:
            continue
    lines = []
    if top:
        lines.append("Apps: " + ", ".join(f"{n or '?'}({c})" for n, c in top))
    if cwds:
        lines.append("Terminal cwds: " + "; ".join(cwds))
    if venvs:
        lines.append("Envs: " + "; ".join(venvs))
    if domains:
        lines.append("Tabs: " + ", ".join(f"{d}({c})" for d, c in domains.most_common(6)))
    return {"auto": " | ".join(lines)[:2000], "doing": "", "done": "", "todo": ""}


def restore_snapshot(snap, move_windows=True, open_terminals=True, open_chrome=True,
                     dry_run=False, say=None, providers=None, cfg=None, **extra):
    """Best-effort relaunch. Returns report dict (legacy keys kept for the UI) + 'actions'."""
    ctx = Context(cfg if cfg is not None else config.load())
    run = Runner(dry_run=dry_run, say=say)
    opts = {"move_windows": move_windows, "open_terminals": open_terminals,
            "open_chrome": open_chrome, **extra}
    report = {"chrome": "skipped", "terminals": [], "window_moves": 0}
    if extra.get("teardown"):
        report["closed"] = _teardown(ctx, run)
    ordered = sorted(providers if providers is not None else default_providers(),
                     key=lambda p: getattr(p, "restore_order", 50))
    for p in ordered:
        try:
            report.update(p.restore(snap, ctx, run, opts) or {})
        except Exception as e:
            report.setdefault("errors", {})[p.name] = f"{type(e).__name__}: {e}"
    report["actions"] = run.log
    return report


def _teardown(ctx, run):
    import time

    from . import teardown as td
    from . import windows as windows_mod

    meta = ctx.pid_meta()
    wins = [{**w, "name": meta.get(w["pid"], {}).get("name", "")} for w in windows_mod.enum_windows()]
    closed = td.teardown(wins, run, ctx.cfg)
    if closed and not run.dry_run:
        time.sleep(2)  # let apps exit before restore relaunches (and before pid_meta goes stale)
        ctx._pm = None
    return closed
