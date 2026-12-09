"""Terminals: cwd + venv (+ scrollback tail), restored as fresh shells."""
import os
from pathlib import Path

from .. import store, terminal as terminal_mod
from .base import Provider


def find_wt():
    import shutil

    for c in ("wt.exe", "wt"):
        p = shutil.which(c)
        if p:
            return p
    return None


def _write_scrollback(lines, idx):
    d = store.snapshot_dir() / "scrollback"
    d.mkdir(parents=True, exist_ok=True)
    p = d / f"term-{idx}.txt"
    p.write_text(chr(10).join(lines) + chr(10), encoding="utf-8")
    return p


class TerminalProvider(Provider):
    name = "terminal"

    def collect(self, snap, ctx):
        return {"terminals": terminal_mod.get_terminals()}

    def restore(self, snap, ctx, run, opts):
        report = {"terminals": []}
        if not opts.get("open_terminals", True):
            return report
        wt = find_wt() if os.name == "nt" else None
        for idx, t in enumerate(snap.get("terminals", [])[:10]):
            cwd = t.get("cwd") or os.path.expanduser("~")
            if not os.path.isdir(cwd):
                cwd = os.path.expanduser("~")
            act = terminal_mod.activate_command(t.get("shell", ""), t.get("venv", ""), t.get("conda", ""))
            shell = t.get("shell", "powershell.exe")
            sb = t.get("scrollback") or []
            if sb and opts.get("scrollback", True):
                path = Path(store.snapshot_dir(create=False)) / "scrollback" / f"term-{idx}.txt"
                show = terminal_mod.scrollback_command(shell, path)
                if show:
                    run.do(f"write scrollback ({len(sb)} lines) -> {path.name}", _write_scrollback, sb, idx)
                    act = f"{act}; {show}" if act else show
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
                        cmd += [shell, *terminal_mod.shell_args(shell, act)]
                    run.spawn(cmd, f"terminal {shell}")
                else:
                    run.spawn([shell, *(terminal_mod.shell_args(shell, act) if act else [])],
                              f"terminal {shell}", cwd=cwd)
                report["terminals"].append(f"{shell} @ {cwd} {'+venv' if act else ''}")
            except Exception as e:
                report["terminals"].append(f"failed {shell} @ {cwd}: {e}")
        return report
