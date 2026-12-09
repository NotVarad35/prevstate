"""Window inventory + geometry."""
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

    def collect(self, snap, ctx):
        meta = ctx.pid_meta()
        apps = []
        for w in windows_mod.enum_windows():
            m = meta.get(w["pid"], {})
            apps.append({"title": w["title"], "rect": w["rect"], "pid": w["pid"],
                         "exe": m.get("exe", ""), "name": m.get("name", ""),
                         "label": app_label(w["title"], w["rect"])})
        return {"apps": apps}

    def restore(self, snap, ctx, run, opts):
        return {"window_moves": 0}
