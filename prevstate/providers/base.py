"""Provider plumbing: Context (shared per-run state), Runner (dry-run-aware actions), Provider."""
import subprocess


class Runner:
    """Every side effect on restore goes through here so --dry-run can preview it all."""

    def __init__(self, dry_run=False, say=None):
        self.dry_run = dry_run
        self.log = []
        self._say = say

    def note(self, msg):
        line = ("[dry-run] " if self.dry_run else "") + msg
        self.log.append(line)
        if self._say:
            self._say(line)

    def spawn(self, argv, desc="", cwd=None):
        self.note(f"{desc or 'run'}: {' '.join(str(a) for a in argv)}" + (f"  (cwd={cwd})" if cwd else ""))
        if self.dry_run:
            return None
        return subprocess.Popen([str(a) for a in argv], cwd=cwd,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def do(self, desc, fn, *args, **kw):
        """Run a callable (window move, file write...) unless dry-run."""
        self.note(desc)
        if self.dry_run:
            return None
        return fn(*args, **kw)


class Context:
    def __init__(self, cfg=None, note="", ai=False):
        self.cfg = cfg or {}
        self.note = note  # user's brain-dump, used by the summarizer
        self.ai = ai      # True = try the local LLM, False = --no-ai
        self._pm = None

    def pid_meta(self):
        """One process_iter pass: pid -> {exe, name, cmdline}. Cached for the run."""
        if self._pm is None:
            self._pm = {}
            try:
                import psutil

                for p in psutil.process_iter(attrs=["pid", "name", "exe", "cmdline"]):
                    try:
                        i = p.info
                        self._pm[i["pid"]] = {
                            "exe": i.get("exe") or "", "name": i.get("name") or "",
                            "cmdline": " ".join((i.get("cmdline") or [])[:6])[:512],
                        }
                    except Exception:
                        continue
            except Exception:
                pass
        return self._pm


class Provider:
    name = ""

    def collect(self, snap, ctx):
        """Return a dict merged into the snapshot. `snap` holds what earlier providers added."""
        return {}

    def restore(self, snap, ctx, run, opts):
        """Relaunch/reposition via `run`. Return a dict merged into the report."""
        return {}
