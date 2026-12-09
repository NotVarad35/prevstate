"""Git state for every project directory we saw (terminal cwds + editor projects)."""
from .. import gitstate
from .base import Provider


def project_dirs(snap):
    dirs = [t.get("cwd") for t in snap.get("terminals", [])]
    dirs += [e.get("path") for e in snap.get("editors", [])]
    seen, out = set(), []
    for d in dirs:
        if d and d not in seen:
            seen.add(d)
            out.append(d)
    return out


class GitProvider(Provider):
    name = "git"

    def collect(self, snap, ctx):
        return {"git": gitstate.get_git_state(project_dirs(snap))}
