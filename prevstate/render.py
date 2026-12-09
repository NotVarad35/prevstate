"""Human-readable Markdown view of a snapshot (saved next to the JSON; editable)."""
from urllib.parse import urlparse


def to_markdown(snap):
    s = snap.get("summary", {})
    out = [f"# prevstate snapshot", f"_taken {snap.get('taken_at', '?')} on {snap.get('host', '?')}_", ""]
    if s.get("note"):
        out += ["## Note", s["note"], ""]
    for key, title in (("doing", "What was happening"), ("done", "What happened"), ("todo", "Next steps")):
        if s.get(key):
            out += [f"## {title}", s[key], ""]
    if s.get("auto"):
        out += ["## Overview", s["auto"], ""]
    terms = snap.get("terminals", [])
    if terms:
        out.append("## Terminals")
        for t in terms:
            env = t.get("venv") or t.get("conda")
            out.append(f"- `{t.get('shell')}` in `{t.get('cwd')}`" + (f" (env `{env}`)" if env else ""))
        out.append("")
    for g in snap.get("git", []):
        out.append(f"## Git: `{g['root']}` on `{g['branch']}`")
        if g.get("dirty"):
            out.append(f"{g['dirty']} uncommitted: " + ", ".join(f"`{x}`" for x in g["status"][:8]))
        if g.get("diff_stat"):
            out.append(g["diff_stat"])
        out += [f"- {c}" for c in g.get("commits", [])]
        out.append("")
    tabs = snap.get("chrome", {}).get("tabs", [])
    if tabs:
        out.append("## Browser tabs")
        for t in tabs[:40]:
            out.append(f"- [{(t.get('title') or urlparse(t['url']).netloc)[:80]}]({t['url']})")
        out.append("")
    apps = snap.get("apps", [])
    if apps:
        out.append("## Windows")
        for a in apps:
            out.append(f"- {a.get('label') or a.get('title')}")
        out.append("")
    return "\n".join(out)
