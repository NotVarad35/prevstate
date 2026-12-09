"""Window inventory + geometry."""
from .. import ignore as ignore_mod
from .. import windows as windows_mod
from .base import Provider


def app_label(title, rect):
    try:
        x0, y0, x1, y1 = rect
        return f"{title} — {x1 - x0}x{y1 - y0} @ {x0},{y0}"[:300]
    except Exception:
        return title[:300]


class WindowsProvider(Provider):
    name = "windows"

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

    def restore(self, snap, ctx, run, opts):
        if not opts.get("move_windows", True):
            return {"window_moves": 0}
        mons = windows_mod.monitors()
        moved = 0
        for saved, cur in windows_mod.match_windows(snap.get("apps", []), self.current_windows(ctx)):
            rect = windows_mod.clamp_rect(saved["rect"], mons)
            if rect == list(cur["rect"]):
                continue
            run.do(f"move '{cur['title'][:40]}' ({cur['name']}) -> {rect}",
                   windows_mod.move_hwnd, cur["hwnd"], rect)
            moved += 1
        return {"window_moves": moved}
