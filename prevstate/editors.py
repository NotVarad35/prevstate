"""App-specific deep state: which folder/workspace each editor had open (+ Explorer folders, nvim sessions)."""
import json
import os
import sys
from urllib.parse import unquote, urlparse

# (process name, command, settings dir name)
VSCODE_FAMILY = [("code.exe", "code", "Code"), ("code", "code", "Code"),
                 ("cursor.exe", "cursor", "Cursor"), ("cursor", "cursor", "Cursor"),
                 ("vscodium.exe", "codium", "VSCodium"), ("codium", "codium", "VSCodium")]


def uri_to_path(uri):
    """file:///c%3A/Users/x -> c:\\Users\\x on Windows; None for non-file (remote) URIs."""
    u = urlparse(uri or "")
    if u.scheme != "file":
        return None
    p = unquote(u.path)
    if sys.platform == "win32" and len(p) > 2 and p[0] == "/" and p[2] == ":":
        p = p[1:]
    return os.path.normpath(p)


def settings_dir(name):
    if sys.platform == "win32":
        return os.path.join(os.environ.get("APPDATA", ""), name)
    if sys.platform == "darwin":
        return os.path.expanduser(f"~/Library/Application Support/{name}")
    return os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), name)


def parse_vscode_storage(doc):
    """storage.json -> ordered unique [{'path', 'kind'}] of open folders/workspaces."""
    out, seen = [], set()

    def add(uri, kind):
        p = uri_to_path(uri)
        if p and p not in seen:
            seen.add(p)
            out.append({"path": p, "kind": kind})

    ws = doc.get("windowsState", {})
    for w in ws.get("openedWindows", []) + ([ws["lastActiveWindow"]] if ws.get("lastActiveWindow") else []):
        if w.get("folder"):
            add(w["folder"], "folder")
        wk = w.get("workspace") or {}
        if wk.get("configPath"):
            add(wk["configPath"], "workspace")
    bw = doc.get("backupWorkspaces", {})
    for f in bw.get("folders", []):
        add(f.get("folderUri"), "folder")
    for w in bw.get("workspaces", []):
        add(w.get("configURIPath"), "workspace")
    return out


def vscode_projects(running_names):
    out = []
    done = set()
    for proc, cmd, dirname in VSCODE_FAMILY:
        if proc not in running_names or dirname in done:
            continue
        done.add(dirname)
        f = os.path.join(settings_dir(dirname), "User", "globalStorage", "storage.json")
        try:
            with open(f, encoding="utf-8") as fh:
                for e in parse_vscode_storage(json.load(fh)):
                    out.append({"editor": cmd, **e})
        except Exception:
            continue
    return out


def nvim_sessions():
    """Running nvim: cwd, `-S session` file if given, file args."""
    out = []
    try:
        import psutil

        for p in psutil.process_iter(attrs=["name", "cmdline"]):
            if (p.info.get("name") or "").lower() not in ("nvim", "nvim.exe"):
                continue
            args = (p.info.get("cmdline") or [])[1:]
            session = ""
            files = []
            skip = False
            for i, a in enumerate(args):
                if skip:
                    skip = False
                elif a == "-S" and i + 1 < len(args):
                    session, skip = args[i + 1], True
                elif a.startswith("-"):
                    continue
                else:
                    files.append(a)
            try:
                cwd = p.cwd()
            except Exception:
                cwd = ""
            out.append({"editor": "nvim", "path": cwd, "kind": "session" if session else "files",
                        "session": session, "files": files[:10]})
    except Exception:
        pass
    return out


def explorer_folders():
    """Open File Explorer windows' folders (Windows, via Shell.Application COM)."""
    if sys.platform != "win32":
        return []
    try:
        import win32com.client

        out = []
        for w in win32com.client.Dispatch("Shell.Application").Windows():
            try:
                p = uri_to_path(w.LocationURL)
                if p and os.path.isdir(p):
                    out.append({"editor": "explorer", "path": p, "kind": "folder"})
            except Exception:
                continue
        return out
    except Exception:
        return []


def launch_command(entry, editor_exe=None):
    ed, path = entry.get("editor"), entry.get("path")
    if ed in ("code", "cursor", "codium"):
        return [editor_exe or ed, path]
    if ed == "explorer":
        return ["explorer.exe" if sys.platform == "win32" else "xdg-open", path]
    if ed == "nvim":
        return ["nvim", "-S", entry["session"]] if entry.get("session") else ["nvim", *entry.get("files", [])]
    return None


def already_open(entry, titles):
    """Cheap dedupe: an editor/Explorer window whose title mentions the folder name."""
    base = os.path.basename(os.path.normpath(entry.get("path") or "")).lower()
    return bool(base) and any(base in t.lower() for t in titles)
