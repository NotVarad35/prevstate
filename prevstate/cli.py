"""CLI backend for the GUI and scripts: save/list/show/restore/clap. No daemon, no polling."""
import argparse
import json
import sys

from . import store
from .card import render_card
from .render import to_markdown
from .snapshot import collect_snapshot, restore_snapshot


def _ask_note(args):
    if args.note is not None or args.no_prompt or not sys.stdin or not sys.stdin.isatty():
        return args.note or ""
    try:
        return input("Quick note on what you're doing (Enter to skip): ").strip()
    except EOFError:
        return ""


def cmd_save(args):
    snap = collect_snapshot(note=_ask_note(args), ai=not args.no_ai)
    s = snap["summary"]
    for k in ("doing", "done", "todo"):
        v = getattr(args, k)
        if v is not None:
            s[k] = v
    if args.profile:
        out = store.profile_filename(args.profile)
    else:
        out = args.out
    path = store.save(snap, out)
    md = store.save_markdown(path, to_markdown(snap))
    print(path)
    print(md)
    print(s["auto"])
    if s.get("ai_skipped") and not args.no_ai:
        print(f"(AI summary skipped: {s['ai_skipped']}; used the structured summary)")
    for k, t in (("doing", "What was happening"), ("done", "What happened"), ("todo", "Next steps")):
        if s.get(k):
            print(f"\n{t}:\n{s[k]}")


def cmd_list(_args):
    for p in store.list_snapshots():
        print(p.name)
    from .autosave import list_autosaves
    autos = list_autosaves()
    if autos:
        print(f"autosaves: {len(autos)} (restore newest with `restore autosave`)")
    profiles = store.list_profiles()
    if profiles:
        print("profiles: " + ", ".join(profiles))


def cmd_show(args):
    snap, path = store.load(str(store.resolve(args.name, args.profile)))
    print(f"# {path}")
    print(f"taken: {snap.get('taken_at')}")
    print(f"apps: {len(snap.get('apps', []))}  terminals: {len(snap.get('terminals', []))}  "
          f"tabs: {len(snap.get('chrome', {}).get('tabs', []))}")
    print("summary:", snap.get("summary", {}).get("auto", ""))
    if args.json:
        print(json.dumps(snap, indent=2)[:8000])


def cmd_autosave(args):
    from . import autosave
    print(f"autosave every {max(30, args.interval)}s, keeping {args.keep}; Ctrl+C to stop", flush=True)
    try:
        autosave.run(interval=args.interval, keep=args.keep, once=args.once)
    except KeyboardInterrupt:
        print("stopped")


def cmd_clap(_args):
    from .clap.trigger import main as clap_main
    clap_main()


def cmd_restore(args):
    snap, path = store.load(str(store.resolve(args.name, args.profile)))
    if not args.no_card:
        print(render_card(snap), flush=True)  # shown first, while apps launch and windows settle
    report = restore_snapshot(
        snap,
        move_windows=not args.no_move,
        open_terminals=not args.no_terminals,
        open_chrome=not args.no_chrome,
        dry_run=args.dry_run,
        teardown=args.teardown,
        services=args.services,
        say=print if args.dry_run else None,
    )
    print(f"restored from {path.name}: " + json.dumps({k: v for k, v in report.items() if k != "actions"}))


def build_parser():
    ap = argparse.ArgumentParser(prog="prevstate", description="Snapshot/restore machine state")
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("save", help="take a snapshot and exit")
    s.add_argument("--out", default=None, help="output filename")
    s.add_argument("--profile", default=None, help="save as a named profile (work, study, ...)")
    s.add_argument("--note", default=None, help="your own brain-dump note")
    s.add_argument("--no-ai", action="store_true", help="skip the local LLM; instant structured summary")
    s.add_argument("--no-prompt", action="store_true", help="don't ask for a note interactively")
    s.add_argument("--doing", default=None)
    s.add_argument("--done", default=None)
    s.add_argument("--todo", default=None)
    s.set_defaults(fn=cmd_save)

    l = sub.add_parser("list", help="list snapshots and profiles")
    l.set_defaults(fn=cmd_list)

    sh = sub.add_parser("show", help="show a snapshot")
    sh.add_argument("name", nargs="?", default="latest", help="filename, or 'latest'")
    sh.add_argument("--profile", default=None)
    sh.add_argument("--json", action="store_true")
    sh.set_defaults(fn=cmd_show)

    r = sub.add_parser("restore", help="bring a snapshot back")
    r.add_argument("name", nargs="?", default="latest", help="filename, 'latest', or 'autosave'")
    r.add_argument("--profile", default=None)
    r.add_argument("--dry-run", action="store_true", help="print every action, change nothing")
    r.add_argument("--teardown", action="store_true",
                   help="first ask the current workspace's windows to close (graceful; use --dry-run to preview)")
    r.add_argument("--services", choices=["ask", "yes", "no"], default="ask",
                   help="restart dev servers: ask each (default), yes to all, no")
    r.add_argument("--no-card", action="store_true", help="don't print the handoff card")
    r.add_argument("--no-chrome", action="store_true")
    r.add_argument("--no-terminals", action="store_true")
    r.add_argument("--no-move", action="store_true")
    r.set_defaults(fn=cmd_restore)

    a = sub.add_parser("autosave", help="opt-in crash recovery: snapshot only when the layout changes")
    a.add_argument("--interval", type=int, default=300, help="seconds between checks (min 30)")
    a.add_argument("--keep", type=int, default=5, help="autosaves to keep")
    a.add_argument("--once", action="store_true", help="check once and exit (for Task Scheduler)")
    a.set_defaults(fn=cmd_autosave)

    c = sub.add_parser("clap", help="listen for claps, then run the configured action")
    c.set_defaults(fn=cmd_clap)
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    args.fn(args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
