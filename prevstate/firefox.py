"""Firefox session capture from sessionstore-backups/recovery.jsonlz4 (no extension, no debug port).

File format: b"mozLz40\\0" + uint32 LE decompressed size + one LZ4 *block*. Decoder is pure Python
(the file is small), so there is no lz4 dependency.
"""
import glob
import json
import os
import shutil
import struct
import sys

MAGIC = b"mozLz40\0"


def lz4_block_decompress(src, usize=None):
    dst = bytearray()
    i, n = 0, len(src)
    while i < n:
        token = src[i]
        i += 1
        lit = token >> 4
        if lit == 15:
            while True:
                b = src[i]
                i += 1
                lit += b
                if b != 255:
                    break
        dst += src[i:i + lit]
        i += lit
        if i >= n:
            break
        off = src[i] | (src[i + 1] << 8)
        i += 2
        ml = token & 15
        if ml == 15:
            while True:
                b = src[i]
                i += 1
                ml += b
                if b != 255:
                    break
        ml += 4
        if off == 0 or off > len(dst):
            raise ValueError("corrupt lz4 block")
        start = len(dst) - off
        for k in range(ml):  # byte-wise: matches may overlap their own output
            dst.append(dst[start + k])
    if usize is not None and len(dst) != usize:
        raise ValueError(f"size mismatch {len(dst)} != {usize}")
    return bytes(dst)


def read_mozlz4(path):
    with open(path, "rb") as f:
        data = f.read()
    if not data.startswith(MAGIC):
        raise ValueError("not a mozlz4 file")
    (usize,) = struct.unpack("<I", data[8:12])
    return lz4_block_decompress(data[12:], usize)


def profile_dirs():
    if sys.platform == "win32":
        roots = [os.path.expandvars(r"%APPDATA%\Mozilla\Firefox\Profiles")]
    else:
        h = os.path.expanduser("~")
        roots = [f"{h}/.mozilla/firefox", f"{h}/snap/firefox/common/.mozilla/firefox",
                 f"{h}/.var/app/org.mozilla.firefox/.mozilla/firefox"]
    out = []
    for r in roots:
        out += [d for d in glob.glob(os.path.join(r, "*")) if os.path.isdir(d)]
    return out


def parse_session(doc, profile=""):
    """session JSON -> [{url,title,pinned,window,group,profile}] (current entry of each tab)."""
    tabs = []
    for wi, win in enumerate(doc.get("windows", [])):
        groups = {g.get("id"): g.get("name", "") for g in win.get("groups", []) if isinstance(g, dict)}
        for t in win.get("tabs", []):
            entries = t.get("entries") or []
            if not entries:
                continue
            e = entries[min(max(t.get("index", len(entries)), 1), len(entries)) - 1]
            url = e.get("url", "")
            if not url or url.startswith(("about:", "moz-extension:", "chrome:")):
                continue
            tabs.append({"url": url[:2048], "title": str(e.get("title", ""))[:256],
                         "pinned": bool(t.get("pinned")), "window": wi,
                         "group": groups.get(t.get("groupId"), ""), "profile": profile})
    return tabs


def get_firefox_tabs():
    tabs, found = [], False
    for d in profile_dirs():
        for name in ("recovery.jsonlz4", "previous.jsonlz4"):
            f = os.path.join(d, "sessionstore-backups", name)
            if os.path.isfile(f):
                try:
                    tabs += parse_session(json.loads(read_mozlz4(f)), os.path.basename(d))
                    found = True
                except Exception:
                    continue
                break
    return {"available": found, "tabs": tabs}


def firefox_exe_hint():
    p = shutil.which("firefox")
    if p:
        return p
    for c in (r"C:\Program Files\Mozilla Firefox\firefox.exe", r"C:\Program Files (x86)\Mozilla Firefox\firefox.exe"):
        if os.path.isfile(c):
            return c
    return "firefox"


def restore_commands(firefox_data, exe=None):
    """One command per Firefox window: [exe, '-new-window', url1, url2...] (pinned/groups can't be set via CLI)."""
    exe = exe or firefox_exe_hint()
    by_win = {}
    for t in firefox_data.get("tabs", []):
        by_win.setdefault((t.get("profile", ""), t.get("window", 0)), []).append(t["url"])
    return [[exe, "-new-window", *urls[:40]] for urls in by_win.values()][:6]
