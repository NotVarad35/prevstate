"""Teardown: ask the current workspace's windows to close (WM_CLOSE / wmctrl -ic), never kill.
Apps with unsaved work still get their own "save changes?" prompt."""
import os
import shutil
import subprocess
import sys

from . import ignore as ignore_mod

KEEP_DEFAULT = {"explorer.exe", "claude.exe", "dwm.exe"}


def own_ancestor_pids():
    """This process and every parent: the terminal running us must not be closed."""
    pids = set()
    try:
        import psutil

        p = psutil.Process(os.getpid())
        while p is not None:
            pids.add(p.pid)
            p = p.parent()
    except Exception:
        pids.add(os.getpid())
    return pids


def plan(windows, cfg=None, protect_pids=()):
    """windows = [{hwnd,title,pid,name}] -> those to close. Pure; unit-testable."""
    rules = ignore_mod.build(cfg)
    keep = {n.lower() for n in (cfg or {}).get("teardown", {}).get("keep", [])} | KEEP_DEFAULT
    out = []
    for w in windows:
        if w["pid"] in protect_pids or (w.get("name") or "").lower() in keep:
            continue
        if ignore_mod.is_ignored(w, rules):
            continue
        out.append(w)
    return out


def close_window(hwnd):
    if sys.platform == "win32":
        try:
            import win32con
            import win32gui

            win32gui.PostMessage(hwnd, win32con.WM_CLOSE, 0, 0)
            return True
        except Exception:
            return False
    if shutil.which("wmctrl"):
        return subprocess.run(["wmctrl", "-i", "-c", hex(hwnd)]).returncode == 0
    return False


def teardown(windows, run, cfg=None, protect_pids=None):
    targets = plan(windows, cfg, own_ancestor_pids() if protect_pids is None else protect_pids)
    for w in targets:
        run.do(f"close '{w['title'][:50]}' ({w.get('name', '?')})", close_window, w["hwnd"])
    return [w["title"] for w in targets]
