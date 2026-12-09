"""Terminals: cwd + venv (+ scrollback tail), restored as fresh shells."""
import os

from .. import terminal as terminal_mod
from .base import Provider


def find_wt():
    import shutil

    for c in ("wt.exe", "wt"):
        p = shutil.which(c)
        if p:
            return p
    return None


class TerminalProvider(Provider):
    name = "terminal"

    def collect(self, snap, ctx):
        return {"terminals": terminal_mod.get_terminals()}

    def restore(self, snap, ctx, run, opts):
        report = {"terminals": []}
        if not opts.get("open_terminals", True):
            return report
        wt = find_wt() if os.name == "nt" else None
        for t in snap.get("terminals", [])[:10]:
            cwd = t.get("cwd") or os.path.expanduser("~")
            if not os.path.isdir(cwd):
                cwd = os.path.expanduser("~")
            act = terminal_mod.activate_command(t.get("shell", ""), t.get("venv", ""), t.get("conda", ""))
            shell = t.get("shell", "powershell.exe")
            try:
                if os.name != "nt":
                    cmd = terminal_mod.linux_launch_cmd(shell, cwd, act)
                    if not cmd:
                        report["terminals"].append("no terminal emulator found")
                        continue
                    run.spawn(cmd, f"terminal {shell}")
                elif wt:
                    cmd = [wt, "new-tab", "-d", cwd]
                    if act:
                        cmd += [shell, "-NoExit", "-Command", act]
                    run.spawn(cmd, f"terminal {shell}")
                else:
                    run.spawn([shell], f"terminal {shell}", cwd=cwd)
                report["terminals"].append(f"{shell} @ {cwd} {'+venv' if act else ''}")
            except Exception as e:
                report["terminals"].append(f"failed {shell} @ {cwd}: {e}")
        return report
