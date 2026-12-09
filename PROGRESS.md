# PROGRESS

Decisions and assumptions, newest last. No Claude/co-author attribution in commits (user preference).

- Worktree `magical-kapitsa-bbd024`, branch `merge/prevstate` (local commits only, nothing pushed).
- Windows is the primary tested platform. Linux code paths exist (wmctrl, POSIX shells) but are untested on real Linux; the user will test later.
- Existing low-level modules (`windows.py`, `terminal.py`, `chrome.py`) stay; providers wrap them. UI contract in `prevstate/__init__.py` is preserved.
- Real terminal scrollback is not readable from Windows Terminal; "scrollback" = last 30 lines of shell history (commands). True output capture would need shell integration (logged as a limit, not a blocker).
- [1.1] Providers (windows/terminal/browser) with collect(snap,ctx)/restore(snap,ctx,run,opts); a failing provider is recorded in snap['errors'] instead of aborting. Fixed old bug where tab-domain Counter used .update() with no args (counts were always 0). Snapshot schema v2.
- [1.2] Windows restore matches saved apps to live windows by exe name + title similarity (PIDs are stale), moves via hwnd, clamps rects from unplugged monitors onto primary. Virtual-desktop id capture deferred: needs undocumented/optional COM (pyvda); will add as optional if time permits.
- [1.3] Scrollback = last 30 history lines (PS PSReadLine / bash / zsh / fish history files); restore writes them to <snapshotdir>/scrollback/term-N.txt and prints them after venv activation. Launch args are now per shell (cmd uses /k; previously PowerShell flags were passed to every shell). POSIX history files are only flushed on shell exit, so bash scrollback can lag.
- [1.4] CLI save/list/show/restore with positional 'latest' default, --profile (stored as profile-NAME.json, validated name), --note, markdown companion (.md next to .json). --no-ai is accepted now and becomes meaningful in 3.2. Verified live: opened Notepad, saved, moved it, restore put it back at the exact saved rect.
- [2.1] Ignore rules: process names + title regexes, built-in defaults (Task Manager, Settings, input hosts, overlays) toggled by [ignore] defaults, extended via config names/titles. Applied at capture time only, so saved snapshots stay clean.
