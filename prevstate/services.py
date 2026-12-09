"""Background services / dev servers: detect running ones, accept declared ones, ask before restart."""
import re
import sys

PATTERNS = [
    r"\bnpm(\.cmd)? (run )?(dev|start|serve)\b", r"\byarn(\.cmd)? (run )?(dev|start|serve)\b",
    r"\bpnpm(\.cmd)? (run )?(dev|start|serve)\b", r"\bvite\b", r"\bnext (dev|start)\b",
    r"\bflask run\b", r"\buvicorn\b", r"\bgunicorn\b", r"manage\.py runserver", r"\bhttp\.server\b",
    r"\bdocker(-| )compose up\b", r"\brails (s|server)\b", r"\bnodemon\b",
]
_RX = [re.compile(p, re.IGNORECASE) for p in PATTERNS]


def match_service(cmdline):
    return any(r.search(cmdline) for r in _RX)


def detect(extra_patterns=()):
    """Running dev servers: [{name, command, cwd}]. Children whose parent already matches are skipped."""
    try:
        import psutil
    except Exception:
        return []
    rx = _RX + [re.compile(p, re.IGNORECASE) for p in extra_patterns]
    hits, matched_pids = [], set()
    for p in psutil.process_iter(attrs=["pid", "ppid", "cmdline"]):
        try:
            cmd = " ".join(p.info.get("cmdline") or [])
            if not cmd or "prevstate" in cmd or not any(r.search(cmd) for r in rx):
                continue
            hits.append((p, cmd))
            matched_pids.add(p.info["pid"])
        except Exception:
            continue
    out, seen = [], set()
    for p, cmd in hits:
        if p.info.get("ppid") in matched_pids:
            continue
        try:
            cwd = p.cwd()
        except Exception:
            cwd = ""
        key = (cwd, cmd)
        if key not in seen:
            seen.add(key)
            out.append({"name": cmd.split()[0].split("\\")[-1].split("/")[-1][:30], "command": cmd[:300],
                        "cwd": cwd, "source": "detected"})
    return out[:10]


def declared(cfg):
    """[[services]] tables from config: name, cwd, command."""
    out = []
    for s in cfg.get("services", []) if isinstance(cfg.get("services"), list) else []:
        if s.get("command"):
            out.append({"name": s.get("name", s["command"][:20]), "command": s["command"],
                        "cwd": s.get("cwd", ""), "source": "declared"})
    return out


def merge(detected, declared_list):
    """Declared wins over a detected service with the same command."""
    cmds = {d["command"] for d in declared_list}
    return declared_list + [d for d in detected if d["command"] not in cmds]


def launch_argv(svc, wt=None):
    cmd, cwd = svc["command"], svc.get("cwd") or "."
    if sys.platform == "win32":
        if wt:
            return [wt, "new-tab", "-d", cwd, "powershell.exe", "-NoExit", "-Command", cmd]
        return ["cmd.exe", "/k", cmd]
    from .terminal import linux_launch_cmd
    return linux_launch_cmd("bash", cwd, cmd) or ["bash", "-c", cmd]


def choose(services, mode, ask):
    """mode: yes | no | ask. `ask(prompt)->bool`. Returns services to restart."""
    if mode == "no":
        return []
    if mode == "yes":
        return list(services)
    return [s for s in services if ask(f"Restart '{s['name']}' in {s.get('cwd') or '.'}: {s['command'][:80]} ? [y/N] ")]
