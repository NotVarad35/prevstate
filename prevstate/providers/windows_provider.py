"""Window inventory + geometry + smart reuse (never spawn a second instance of a running app)."""
import os
import time

from .. import ignore as ignore_mod
from .. import windows as windows_mod
from .base import Provider

# Launched by their own providers (browser/terminal/editor) or unsafe/pointless to relaunch.
NEVER_LAUNCH = {
    "explorer.exe", "applicationframehost.exe", "conhost.exe", "wslhost.exe", "python.exe", "pythonw.exe",
    "chrome.exe", "msedge.exe", "firefox.exe", "code.exe", "cursor.exe", "vscodium.exe",
    "windowsterminal.exe", "wt.exe", "openconsole.exe", "powershell.exe", "pwsh.exe", "cmd.exe",
    "wsl.exe", "bash.exe", "claude.exe",
}


def app_label(title, rect):
    try:
        x0, y0, x1, y1 = rect
        return f"{title} — {x1 - x0}x{y1 - y0} @ {x0},{y0}"[:300]
    except Exception:
        return title[:300]


def plan_launches(saved, running_names, never=NEVER_LAUNCH):
    """Saved apps to launch: one per exe, only if no process of that name runs, exe path exists."""
    seen, out = set(), []
    for a in saved:
        name = (a.get("name") or "").lower()
        exe = a.get("exe") or ""
        if not name or name in seen or name in never or name in running_names:
            continue
        seen.add(name)
        if exe and os.path.isabs(exe) and os.path.isfile(exe):
            out.append(a)
    return out


class WindowsProvider(Provider):
    name = "windows"
    restore_order = 100  # last: other providers spawn windows that we then position

    def __init__(self, settle_s=8.0, poll_s=0.5):
        self.settle_s, self.poll_s = settle_s, poll_s

    def current_windows(self, ctx):
        meta = ctx.pid_meta()
        out = []
        for w in windows_mod.enum_windows():
            m = meta.get(w["pid"], {})
            out.append({**w, "exe": m.get("exe", ""), "name": m.get("name", "")})
        return out

    def collect(self, snap, ctx):
        rules = ignore_mod.build(ctx.cfg)
        apps = [{"title": w["title"], "rect": w["rect"], "pid": w["pid"], "exe": w["exe"],
                 "name": w["name"], "label": app_label(w["title"], w["rect"])}
                for w in self.current_windows(ctx) if not ignore_mod.is_ignored(w, rules)]
        return {"apps": apps, "monitors": windows_mod.monitors()}

    def _running_names(self, ctx):
        return {(m.get("name") or "").lower() for m in ctx.pid_meta().values()}

    def restore(self, snap, ctx, run, opts):
        report = {"window_moves": 0, "launched": []}
        saved = snap.get("apps", [])
        if opts.get("launch_apps", True):
            for a in plan_launches(saved, self._running_names(ctx)):
                run.spawn([a["exe"]], f"launch {a['name']} (not running)")
                report["launched"].append(a["name"])
        if not opts.get("move_windows", True):
            return report
        mons = windows_mod.monitors()
        placed = set()
        deadline = time.time() + (self.settle_s if (report["launched"] or opts.get("settle")) and not run.dry_run else 0)
        while True:
            pairs = windows_mod.match_windows(saved, self.current_windows(ctx))
            for s, cur in pairs:
                if cur["hwnd"] in placed:
                    continue
                rect = windows_mod.clamp_rect(s["rect"], mons)
                placed.add(cur["hwnd"])
                if rect == list(cur["rect"]):
                    continue
                run.do(f"move '{cur['title'][:40]}' ({cur['name']}) -> {rect}",
                       windows_mod.move_hwnd, cur["hwnd"], rect)
                report["window_moves"] += 1
            if len(pairs) >= len(saved) or time.time() >= deadline:
                break
            time.sleep(self.poll_s)
        return report
