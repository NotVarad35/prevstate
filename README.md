# prevstate

Save your machine's working state, restore it later. On-demand snapshots of running apps (with window positions), Chrome tabs (per profile), and Windows Terminal sessions (folder + venv) — plus a short doing/done/todo note. No daemon, no background polling.

## Install

```sh
pip install -r requirements.txt
```

Python 3.12, Windows first (Linux backend exists but is untested). Backend deps: `psutil`, `pywin32`. UI deps (your side): `pystray`, `pillow`.

## App (.exe)

Build it yourself (needs `pip install pyinstaller`):

```sh
pyinstaller --noconfirm --clean --onefile --windowed --name prevstate --icon assets\icon.ico --hidden-import win32gui --hidden-import win32process --hidden-import win32api --collect-all pystray --collect-all PIL prevstate\__main__.py
```

Run `dist\prevstate.exe` — it lives in the tray. `dist/`, `build/`, and `*.spec` are gitignored; `assets/icon.ico` is committed and the command above makes the build reproducible.

## Usage

Tray app (matches `design/prevstate-suite-canvas.png`):

```sh
python -m prevstate
```

Right-click the tray icon → **Set a new environment** (tick apps/tabs/terminals, name it, Save) or **Restore prevstate** (pick a snapshot, Restore/Delete). `Win+Shift+R` opens Restore when the optional `keyboard` package is installed.

CLI (same backend, no window):

```sh
python -m prevstate.cli save [--profile work] [--note "what I'm doing"] [--no-ai] [--no-prompt]
                             [--doing X --done Y --todo Z] [--out name.json]
python -m prevstate.cli list                         # snapshots, profiles, autosaves
python -m prevstate.cli show [latest|file] [--profile work] [--json]
python -m prevstate.cli restore [latest|autosave|file] [--profile work]
                             [--dry-run] [--teardown] [--services ask|yes|no]
                             [--no-card --no-chrome --no-terminals --no-move]
python -m prevstate.cli autosave [--interval 300] [--keep 5] [--once]   # opt-in crash recovery
python -m prevstate.cli clap                         # clap trigger (see below)
```

Every save also writes an editable Markdown view (`snapshot-*.md`) next to the JSON.

Snapshots live in `%LOCALAPPDATA%\prevstate\snapshot-*.json`.

### Chrome tabs

Chromium exposes tab URLs only over the DevTools protocol, so each Chrome profile needs its own debug port:

```sh
chrome.exe --remote-debugging-port=9222
chrome.exe --remote-debugging-port=9232 --profile-directory="Profile 1"
```

Without this, snapshots record `cdp_available=false` (CDP OFF badge in the UI) and restore reports "no urls".

### Typical flow

1. End of day: tray → **Set a new environment** → tick the apps, tabs, and terminals to keep → name it, fill doing/done/todo → Save.
2. Later: tray → **Restore prevstate** → pick a snapshot → terminals reopen in their folders with venvs re-activated, Chrome reopens per profile.

## What a snapshot captures and how restore behaves

| Area | Captured | Restore |
| --- | --- | --- |
| Windows | exe, title, exact rect, monitors | matches live windows by exe + title and moves them; a rect on an unplugged monitor is clamped onto the primary one |
| Duplicate detection | – | a running app is repositioned, never launched twice; only missing apps (with a saved exe path) are launched |
| Ignore list | built-in defaults (Task Manager, Settings, input hosts…) + `[ignore]` in config | – |
| Terminals | cwd, venv/conda, last 30 history lines | fresh shell in the folder, env re-activated, last commands printed |
| Browsers | Chromium tabs via DevTools port; Firefox via `recovery.jsonlz4` (pinned, windows, groups) | one Chrome process per profile; one Firefox window per saved window |
| Editors | VS Code/Cursor/VSCodium folders, nvim sessions, Explorer folders | `code <path>` etc.; skipped if a window for that folder is already open |
| Git | branch, `status --short`, `diff --stat`, last 3 commits | shown on the handoff card |
| Services | detected dev servers + `[[services]]` from config | asks before restarting each (`--services`) |
| Summary | what was happening / what happened / next steps | handoff card printed first |

- **Profiles:** `save --profile study` / `restore --profile study`. **Teardown:** `restore --teardown` first asks the current windows to close (never kills; protects your terminal; preview with `--dry-run`).
- **`--dry-run`** prints every app, window move, command and window close and changes nothing.
- **Summary:** by default an instant structured summary (`--no-ai` forces it). Optional local model: set `[summary] model` to a sub-1.2B Q4_K_M GGUF (Qwen3-0.6B, Llama-3.2-1B-Instruct, Gemma-3-1B-it) and `pip install llama-cpp-python`. It runs CPU-only, loaded only during `save` and freed right after; any failure falls back to the structured summary.
- **Scrollback:** Windows Terminal exposes no screen buffer, so "scrollback" is the last 30 shell-history commands, not program output.
- **Auto-save:** `autosave` is opt-in (run it yourself or from Task Scheduler with `--once`); it writes only when the layout changes and keeps the newest 5.
- **Config:** copy `config.example.toml` to `%APPDATA%\prevstate\config.toml`.
- **Tests:** `pip install pytest && python -m pytest tests`.

## Documentation

### Architecture

- `prevstate/windows.py` — one `EnumWindows` pass (`pywin32`, `ctypes` fallback). One row per window: `{title, rect, pid, exe, name, label}`. The `label` (`title — WxH @ X,Y`) lets the UI tell same-exe instances apart.
- `prevstate/chrome.py` — discovers `--remote-debugging-port` / `--profile-directory` from running chrome processes (stdlib `urllib`, one request per port). Returns flat `tabs` (each tagged `profile` + `port`) plus grouped `instances[{port, profile, cdp_available, tabs}]`.
- `prevstate/terminal.py` — Windows Terminal children with `{shell, cwd, venv, conda, history_tail}`. `environ()` is read only for terminal PIDs (it's expensive).
- `prevstate/store.py` — atomic JSON writes to `%LOCALAPPDATA%\prevstate\`, keeps the newest 20. Old `%LOCALAPPDATA%\previousstate\` snapshots are still readable.
- `prevstate/snapshot.py` — runs the providers: `collect_snapshot()`, `restore_snapshot()`. `prevstate/providers/` — one module per concern (windows, terminal, browser, editor, git, services, summarizer), each with `collect(snap, ctx)` and `restore(snap, ctx, run, opts)`; every restore side effect goes through `Runner` so `--dry-run` is exact. Helpers: `ignore.py`, `firefox.py`, `editors.py`, `gitstate.py`, `services.py`, `teardown.py`, `summarizer.py`, `llm.py`, `card.py`, `autosave.py`, `render.py`, `config.py`.
- `prevstate/__init__.py` — stable UI contract (see below). `prevstate/cli.py` — matching CLI.

### UI contract

```python
import prevstate

snap = prevstate.collect()          # full snapshot
prevstate.save_filtered(            # save what the user ticked
    snap, keep_apps=[0, 2],         # indices into snap["apps"] (None = all)
    keep_tabs=[0, 1],               # indices into flat snap["chrome"]["tabs"]
    keep_terminals=None,
    name="feature-x.json",
    doing="...", done="...", todo="...",
)
prevstate.list_names()              # ["snapshot-....json", ...]
snap = prevstate.load_snapshot(name)
prevstate.restore_snapshot(snap)    # {"chrome": ..., "terminals": [...]}
```

Group apps by exe/name and show `label`; group tabs under `instances[]` headers (`Profile — port`), with the CDP OFF badge when `cdp_available` is false.

### Restore behavior

Restore is relaunch, not hibernate: fresh shells in the same folder with the venv activation command, one Chrome process per profile. Unsaved files, live process output, and SSH sessions don't come back. Window `rect`s are recorded for the UI to apply; PIDs in snapshots are stale by definition.

### Power notes

No daemon or watchers — collect runs once and exits. Imports of `psutil`/`pywin32` are lazy, process enumeration is a single pass, and Chrome is queried at most once per debug port.

## Linux support (new, untested on real hardware)

Linux uses `wmctrl` (X11) for window positions and `psutil` for terminal cwd and venv. Install with `sudo apt install wmctrl`. Wayland sessions can't list windows, so the apps list stays empty, but terminals and Chrome tabs still work. Restore opens whichever terminal emulator is found (`x-terminal-emulator`, gnome-terminal, konsole, kitty, and others), runs `cd`, re-activates the venv or conda env, and stays interactive. Snapshots live in `~/.local/share/prevstate`.

## Clap trigger

`python -m prevstate.cli clap` listens for claps and runs the actions set in `config.toml` (see `config.example.toml`).
