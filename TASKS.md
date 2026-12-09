# TASKS

Work strictly one item at a time: implement -> test -> check off -> log in PROGRESS.md -> commit.

## Phase 1 - structure, provider architecture, CLI skeleton, --no-ai save/restore MVP
- [x] 1.1 Provider architecture (`prevstate/providers/`), `Runner` (dry-run capable), `Context`; refactor `snapshot.py` onto it (UI contract kept)
- [x] 1.2 Windows provider: capture geometry + monitors, restore by matching windows and moving them (multi-monitor clamp fallback)
- [x] 1.3 Terminal provider: cwd + venv/conda, scrollback (last 30 lines of history), restore with cd + re-activate + scrollback print
- [ ] 1.4 CLI skeleton: save/list/show/restore with `--no-ai`, `--note`, `--profile`; Markdown companion file; human-readable JSON

## Phase 2 - browser bridge, git, editors, duplicate detection, ignore list
- [ ] 2.1 App ignore list (defaults + config) applied on capture
- [ ] 2.2 Duplicate detection: reuse running apps, launch only missing ones
- [ ] 2.3 Browser bridge: Chromium CDP (exists) + Firefox `recovery.jsonlz4` (pinned tabs, windows) + restore
- [ ] 2.4 Git state snapshot (branch, status --short, diff --stat, last 3 commits) for project dirs
- [ ] 2.5 Editor deep state (VS Code/Cursor/VSCodium open folders, nvim session) + restore with paths
- [ ] 2.6 Named profiles list + teardown mode (graceful close, dry-run safe)
- [ ] 2.7 Background service / dev-server hooks (detect + declare, ask before restart)

## Phase 3 - summarizer, handoff card, dry-run, auto-save
- [ ] 3.1 Context collector (<~300 tokens) + `--no-ai` Markdown summary + interactive note
- [ ] 3.2 Local CPU-only llama.cpp summarizer (sub-1.2B Q4_K_M GGUF), load on save then unload, 3-section template
- [ ] 3.3 Handoff Card on restore (terminal dashboard)
- [ ] 3.4 `--dry-run` for restore across every provider
- [ ] 3.5 Crash-recovery auto-save (opt-in, only when layout changes, rotated)
- [ ] 3.6 Docs (README/AGENTS.md), full test run
