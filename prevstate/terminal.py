"""Windows Terminal state: cwd + venv. Only inspects terminal PIDs (cheap)."""
import os

TERMINAL_EXES = {"windowsterminal.exe", "wtexe", "wt.exe", "openconsole.exe"}
SHELL_EXES = {
    "powershell.exe", "pwsh.exe", "cmd.exe", "wsl.exe", "bash.exe",
    "ubuntu.exe", "python.exe", "pythonw.exe",
    # Linux
    "bash", "zsh", "fish", "sh", "dash",
}
LINUX_TERMINALS = {
    "gnome-terminal-server", "gnome-terminal-", "konsole", "kitty", "alacritty", "xterm",
    "xfce4-terminal", "tilix", "terminator", "wezterm-gui", "foot", "ptyxis", "tmux: server",
}
HISTORY_FILES = {"bash": "~/.bash_history", "zsh": "~/.zsh_history", "fish": "~/.local/share/fish/fish_history"}

PS_HISTORY = os.path.expandvars(
    r"%APPDATA%\Microsoft\Windows\PowerShell\PSReadLine\ConsoleHost_history.txt"
)
PS_HISTORY5 = os.path.expandvars(
    r"%APPDATA%\Microsoft\Windows\PowerShell\PSReadLine\PowerShell_history.txt"
)


SCROLLBACK_LINES = 30


def _history_tail(path, n=SCROLLBACK_LINES):
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            lines = f.read().splitlines()
        return lines[-n:]
    except Exception:
        return []


def _safe_cwd(proc):
    try:
        return proc.cwd()
    except Exception:
        return ""


def _safe_environ(proc):
    # environ() is expensive — call only for terminal candidates.
    try:
        return proc.environ()
    except Exception:
        return {}


def get_terminals():
    """Return [{shell, exe, pid, cwd, venv, conda, cmdline, history_tail}]."""
    import psutil  # lazy: keeps `list`/`show` imports light

    procs = list(psutil.process_iter(attrs=["pid", "name", "exe", "cmdline"]))
    by_pid = {p.info["pid"]: p for p in procs}
    terminals = []

    wt_pids = {p.info["pid"] for p in procs
               if (p.info.get("name") or "").lower() in TERMINAL_EXES | LINUX_TERMINALS}
    wt_children = set()
    for pid in wt_pids:
        try:
            parent = by_pid.get(pid)
            if parent is not None:
                for child in parent.children(recursive=True):
                    wt_children.add(child.pid)
        except Exception:
            continue

    for p in procs:
        name = (p.info.get("name") or "").lower()
        if name not in SHELL_EXES:
            continue
        if wt_pids and p.info["pid"] not in wt_children:
            # Shell running outside Windows Terminal — still record, flag it.
            outside = True
        else:
            outside = False
        proc = by_pid.get(p.info["pid"])
        cwd = _safe_cwd(proc) if proc else ""
        env = _safe_environ(proc) if proc else {}
        venv = env.get("VIRTUAL_ENV", "") or ""
        conda = env.get("CONDA_PREFIX", "") or ""
        try:
            cmdline = " ".join((p.info.get("cmdline") or [])[:8])[:512]
        except Exception:
            cmdline = ""
        terminals.append({
            "shell": name,
            "exe": p.info.get("exe") or "",
            "pid": p.info["pid"],
            "cwd": cwd,
            "venv": venv,
            "conda": conda,
            "cmdline": cmdline,
            "in_windows_terminal": not outside,
        })

    hist = _history_tail(PS_HISTORY) or _history_tail(PS_HISTORY5)
    if hist:
        for t in terminals:
            if t["shell"] in ("powershell.exe", "pwsh.exe"):
                t["history_tail"] = hist
                t["scrollback"] = hist
    for t in terminals:  # POSIX shells: history file is written on exit, so it may lag
        f = HISTORY_FILES.get(t["shell"])
        if f:
            h = _history_tail(os.path.expanduser(f))
            if h:
                t["history_tail"] = h
                t["scrollback"] = h
    return terminals


def activate_command(shell, venv, conda):
    """Shell-specific venv re-activation string for restore. Empty if none."""
    target = venv or conda
    if not target:
        return ""
    s = shell.lower()
    if s in ("bash", "zsh", "sh", "dash"):
        if conda and not venv:
            return f'conda activate "{conda}"'
        return f'source "{target}/bin/activate"'
    if s == "fish":
        return f'source "{target}/bin/activate.fish"'
    if s in ("powershell.exe", "pwsh.exe"):
        return f'& "{target}\\Scripts\\Activate.ps1"'
    if s == "cmd.exe":
        return f'"{target}\\Scripts\\activate.bat"'
    # wsl/bash/python: best effort for Win venvs
    return f'source "{target}/Scripts/activate"'


_LINUX_EMULATORS = [
    # (binary, args before the command to run)
    ("x-terminal-emulator", ["-e"]), ("gnome-terminal", ["--"]), ("konsole", ["-e"]),
    ("kitty", []), ("alacritty", ["-e"]), ("xfce4-terminal", ["-x"]),
    ("tilix", ["-e"]), ("wezterm", ["start", "--"]), ("foot", []), ("xterm", ["-e"]),
]


def linux_launch_cmd(shell, cwd, activate=""):
    """Command list opening a terminal at cwd, running `activate`, then staying interactive."""
    import shlex
    import shutil

    sh = shell if shell in ("bash", "zsh", "fish", "sh", "dash") else "bash"
    inner = f"cd {shlex.quote(cwd)}"
    if activate:
        inner += f"; {activate}"
    inner += f"; exec {sh}"
    for binary, pre in _LINUX_EMULATORS:
        exe = shutil.which(binary)
        if exe:
            return [exe, *pre, sh, "-c", inner]
    return None


def scrollback_command(shell, path):
    """Shell snippet that prints the saved scrollback file. Empty if unsupported."""
    s = shell.lower()
    q = str(path)
    if s in ("powershell.exe", "pwsh.exe"):
        return "Write-Host '--- prevstate: last commands ---' -ForegroundColor DarkGray; "                f"Get-Content -LiteralPath '{q}'"
    if s in ("bash", "zsh", "sh", "dash", "fish"):
        return f"echo '--- prevstate: last commands ---'; cat '{q}'"
    return ""


def shell_args(shell, command):
    """Args that run `command` then keep the shell interactive."""
    s = shell.lower()
    if s == "cmd.exe":
        return ["/k", command]
    if s in ("powershell.exe", "pwsh.exe"):
        return ["-NoExit", "-Command", command]
    return ["-c", f"{command}; exec {shell}"]
