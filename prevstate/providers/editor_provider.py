"""Editors/file managers: reopen the same projects instead of blank windows."""
import shutil

from .. import editors as ed
from .. import windows as windows_mod
from .base import Provider


class EditorProvider(Provider):
    name = "editor"

    def collect(self, snap, ctx):
        names = {(m.get("name") or "").lower() for m in ctx.pid_meta().values()}
        entries = ed.vscode_projects(names) + ed.nvim_sessions() + ed.explorer_folders()
        return {"editors": entries}

    def restore(self, snap, ctx, run, opts):
        entries = snap.get("editors", [])
        if not entries or not opts.get("open_editors", True):
            return {"editors": []}
        titles = [w["title"] for w in windows_mod.enum_windows()]
        done = []
        for e in entries[:12]:
            if e["editor"] != "nvim" and ed.already_open(e, titles):
                run.note(f"{e['editor']} already open: {e['path']} (reusing)")
                continue
            cmd = ed.launch_command(e, shutil.which(e["editor"]) if e["editor"] != "explorer" else None)
            if cmd:
                if e["editor"] == "nvim":
                    cmd = self._in_terminal(cmd, e)
                run.spawn(cmd, f"open {e['editor']} {e['path']}", cwd=e["path"] if e["editor"] == "nvim" else None)
                done.append(f"{e['editor']}:{e['path']}")
        return {"editors": done}

    @staticmethod
    def _in_terminal(cmd, e):
        import os
        if os.name == "nt":
            wt = shutil.which("wt.exe") or shutil.which("wt")
            return [wt, "new-tab", "-d", e["path"] or ".", *cmd] if wt else cmd
        from ..terminal import linux_launch_cmd
        import shlex
        return linux_launch_cmd("bash", e["path"] or ".", shlex.join(cmd)) or cmd
