"""Git snapshot for project dirs: branch, status --short, diff --stat, last commits. Read-only."""
import os
import shutil
import subprocess


def _git(root, *args, timeout=4, strip=True):
    r = subprocess.run(["git", "-C", root, *args], capture_output=True, text=True, timeout=timeout,
                       encoding="utf-8", errors="replace")
    if r.returncode != 0:
        return ""
    return r.stdout.strip() if strip else r.stdout.rstrip()


def repo_root(path):
    if not path or not os.path.isdir(path):
        return ""
    try:
        top = _git(path, "rev-parse", "--show-toplevel")
        return os.path.normpath(top) if top else ""
    except Exception:
        return ""


def repo_state(root, commits=3, max_status=20):
    status = _git(root, "status", "--short", strip=False).splitlines()
    diff = _git(root, "diff", "--stat").splitlines()
    return {
        "root": root,
        "branch": _git(root, "branch", "--show-current") or _git(root, "rev-parse", "--short", "HEAD"),
        "status": status[:max_status],
        "dirty": len(status),
        "diff_stat": diff[-1].strip() if diff else "",
        "commits": _git(root, "log", f"-{commits}", "--pretty=%s").splitlines(),
    }


def get_git_state(dirs, limit=6):
    if not shutil.which("git"):
        return []
    roots, out = set(), []
    for d in dirs:
        root = repo_root(d)
        if root and root not in roots and len(roots) < limit:
            roots.add(root)
            try:
                out.append(repo_state(root))
            except Exception:
                continue
    return out
