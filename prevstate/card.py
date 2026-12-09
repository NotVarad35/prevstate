"""Handoff card: boxed terminal dashboard printed the moment a restore starts."""
import shutil
import textwrap


def _wrap(text, width, indent=""):
    out = []
    for line in str(text).splitlines() or [""]:
        out += textwrap.wrap(line, width, initial_indent=indent, subsequent_indent=indent + "  ") or [""]
    return out


def render_card(snap, width=None):
    width = max(40, min(width or shutil.get_terminal_size((100, 20)).columns, 110))
    inner = width - 4
    s = snap.get("summary", {})
    rows = [f"PREVSTATE HANDOFF  -  saved {snap.get('taken_at', '?')[:19].replace('T', ' ')} UTC"]

    def section(title, body):
        if body:
            rows.append("")
            rows.append(title.upper())
            rows.extend(_wrap(body, inner))

    section("Your note", s.get("note"))
    section("What was happening", s.get("doing"))
    section("What happened", s.get("done"))
    section("Next steps", s.get("todo"))
    if not any(s.get(k) for k in ("note", "doing", "done", "todo")):
        section("Overview", s.get("auto") or "(no summary was saved)")
    git = snap.get("git", [])
    if git:
        rows += ["", "GIT"]
        for g in git[:4]:
            rows += _wrap(f"{g['root']} [{g['branch']}] {g['dirty']} uncommitted", inner, "  ")
    counts = (f"{len(snap.get('apps', []))} windows, {len(snap.get('terminals', []))} terminals, "
              f"{len(snap.get('chrome', {}).get('tabs', [])) + len(snap.get('firefox', {}).get('tabs', []))} tabs, "
              f"{len(snap.get('editors', []))} projects")
    rows += ["", f"restoring: {counts}"]
    top = "+" + "-" * (width - 2) + "+"
    body = ["| " + r.ljust(inner) + " |" for r in rows]
    return "\n".join([top, *body, top])
