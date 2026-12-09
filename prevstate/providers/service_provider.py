"""Dev servers / long-running commands: record them, ask before restarting (never auto-start)."""
import shutil
import sys

from .. import services as svc
from .base import Provider


def _tty_ask(prompt):
    if not sys.stdin or not sys.stdin.isatty():
        return False  # non-interactive: never restart services silently
    return input(prompt).strip().lower() in ("y", "yes")


class ServiceProvider(Provider):
    name = "services"
    restore_order = 60

    def __init__(self, ask=_tty_ask):
        self.ask = ask

    def collect(self, snap, ctx):
        return {"services": svc.merge(svc.detect(), svc.declared(ctx.cfg))}

    def restore(self, snap, ctx, run, opts):
        mode = opts.get("services", "ask")
        items = snap.get("services", [])
        if not items:
            return {"services": []}
        chosen = items if run.dry_run else svc.choose(items, mode, self.ask)
        if run.dry_run:
            run.note(f"would ask about {len(items)} service(s): " + ", ".join(s["name"] for s in items))
            return {"services": [s["name"] for s in items]}
        wt = shutil.which("wt.exe") or shutil.which("wt")
        for s in chosen:
            run.spawn(svc.launch_argv(s, wt), f"restart service {s['name']}")
        return {"services": [s["name"] for s in chosen]}
