import pytest

from prevstate import summarizer as SM

SNAP = {
    "chrome": {"tabs": [
        {"url": "https://www.youtube.com/watch?v=1", "title": "lofi - YouTube"},
        {"url": "https://docs.python.org/3/library/re.html", "title": "re — Regex - Google Chrome"},
        {"url": "https://docs.python.org/3/library/re.html#x", "title": "re — Regex - Google Chrome"},
        {"url": "chrome://newtab", "title": "New Tab"}]},
    "firefox": {"tabs": [{"url": "https://github.com/a/b/pull/3", "title": "Fix parser by a - Pull Request #3"}]},
    "terminals": [{"cwd": "C:\\work\\parser", "scrollback": ["git status", "pytest -q", "pytest -q", ""]}],
    "editors": [{"editor": "code", "path": "C:\\work\\parser"}, {"editor": "explorer", "path": "C:\\Users"}],
    "git": [{"root": "C:\\work\\parser", "branch": "fix-bug", "dirty": 2,
             "status": [" M src/p.py", "?? notes.txt"], "diff_stat": "1 file changed, 4 insertions(+)",
             "commits": ["add tests", "init"]}],
    "services": [{"name": "npm", "command": "npm run dev"}],
}


def test_clean_tabs_denoises_and_dedupes():
    t = SM.clean_tabs(SNAP)
    assert t == ["re — Regex", "Fix parser by a - Pull Request #3"]


def test_context_is_small_and_contains_key_clues():
    c = SM.build_context(SNAP, note="fixing regex bug")
    assert len(c) <= SM.MAX_CHARS
    for needle in ("fixing regex bug", "parser", "fix-bug", "src/p.py", "add tests", "pytest -q", "re — Regex"):
        assert needle in c, needle
    assert "YouTube" not in c and "C:\\Users" not in c  # noise + explorer excluded
    assert len(SM.build_context(SNAP, "x" * 5000)) == SM.MAX_CHARS


def test_no_ai_summary_sections():
    s = SM.no_ai_summary(SNAP, "fixing regex bug")
    assert s["mode"] == "no-ai"
    assert "fixing regex bug" in s["doing"] and "parser" in s["doing"]
    assert "add tests" in s["done"] and "src/p.py" in s["done"]
    assert "2 uncommitted" in s["todo"] and "npm" in s["todo"]


def test_empty_snapshot_summary_is_blank_not_crash():
    s = SM.no_ai_summary({}, "")
    assert s["doing"] == s["done"] == s["todo"] == ""


def test_collect_snapshot_fills_summary_with_note():
    from prevstate import snapshot
    from prevstate.providers import Provider
    from prevstate.providers.summarizer_provider import SummarizerProvider

    class P(Provider):
        name = "p"
        def collect(self, snap, ctx):
            return {"terminals": SNAP["terminals"], "git": SNAP["git"]}

    snap = snapshot.collect_snapshot(providers=[P(), SummarizerProvider()], cfg={}, note="hello")
    s = snap["summary"]
    assert s["note"] == "hello" and "parser" in s["doing"] and s["auto"] and s["mode"] == "no-ai"


def test_status_paths_not_truncated_with_or_without_leading_space():
    snap = {"git": [{"root": "/r", "branch": "b", "dirty": 2, "status": ["M src/a.py", " M src/b.py"],
                     "diff_stat": "", "commits": []}]}
    assert SM.facts(snap)["git"][0]["files"] == ["src/a.py", "src/b.py"]


def test_git_status_keeps_leading_space(tmp_path):
    import subprocess
    from prevstate import gitstate
    subprocess.run(["git", "-C", str(tmp_path), "init", "-q"], check=True)
    (tmp_path / "f.txt").write_text("1")
    subprocess.run(["git", "-C", str(tmp_path), "add", "."], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "m"], check=True)
    (tmp_path / "f.txt").write_text("2")
    assert gitstate.repo_state(str(tmp_path))["status"] == [" M f.txt"]


# ---- 3.2 llm ----
from prevstate import llm  # noqa: E402
from prevstate import snapshot  # noqa: E402
from prevstate.providers import Provider  # noqa: E402
from prevstate.providers.summarizer_provider import SummarizerProvider  # noqa: E402

GOOD = ("<think>hmm</think>\nWhat was happening:\n- Fixing regex bug in parser\n\n**What happened:**\n"
        "- Added tests\nNext steps:\n- Commit 2 files\n- Open PR")


class FakeLlama:

    def __init__(self, **kw):
        FakeLlama.kw = kw
        FakeLlama.alive = True

    def create_chat_completion(self, messages, max_tokens, temperature):
        FakeLlama.msgs, FakeLlama.max_tokens = messages, max_tokens
        return {"choices": [{"message": {"content": FakeLlama.reply}}]}

    def __del__(self):
        FakeLlama.alive = False


def test_parse_sections_handles_think_markdown_and_missing():
    p = llm.parse_sections(GOOD)
    assert p == {"doing": "- Fixing regex bug in parser", "done": "- Added tests", "todo": "- Commit 2 files\n- Open PR"}
    assert llm.parse_sections("just chatter") is None


def test_summarize_cpu_only_small_budget_and_unloads():
    FakeLlama.reply = GOOD
    cfg = {"summary": {"model": "m.gguf", "max_tokens": 150}}
    out = llm.summarize("ctx text", cfg, FakeLlama)
    assert out["mode"] == "llm" and "Fixing regex" in out["doing"]
    assert FakeLlama.kw["n_gpu_layers"] == 0 and FakeLlama.kw["n_ctx"] <= 1024
    assert FakeLlama.max_tokens == 150 and "/no_think" in FakeLlama.msgs[-1]["content"]
    assert FakeLlama.alive is False                      # model released right after the call


def test_summarize_unparseable_raises():
    FakeLlama.reply = "no sections here"
    with pytest.raises(ValueError):
        llm.summarize("c", {"summary": {"model": "m"}}, FakeLlama)


def test_available_reasons(tmp_path):
    assert llm.available({})[1] == "no [summary] model configured"
    assert "not found" in llm.available({"summary": {"model": str(tmp_path / "x.gguf")}})[1]


class Ctx2(Provider):
    name = "c"

    def collect(self, snap, ctx):
        return {"terminals": SNAP["terminals"], "git": SNAP["git"]}


def test_provider_uses_llm_when_ai_on_else_no_ai():
    FakeLlama.reply = GOOD
    s = snapshot.collect_snapshot(providers=[Ctx2(), SummarizerProvider(FakeLlama)], cfg={}, ai=True)["summary"]
    assert s["mode"] == "llm" and "Open PR" in s["todo"]
    s = snapshot.collect_snapshot(providers=[Ctx2(), SummarizerProvider(FakeLlama)], cfg={}, ai=False)["summary"]
    assert s["mode"] == "no-ai"


def test_provider_falls_back_when_model_missing_or_broken():
    s = snapshot.collect_snapshot(providers=[Ctx2(), SummarizerProvider()], cfg={}, ai=True)["summary"]
    assert s["mode"] == "no-ai" and "no [summary] model" in s["ai_skipped"]
    FakeLlama.reply = "garbage"
    s = snapshot.collect_snapshot(providers=[Ctx2(), SummarizerProvider(FakeLlama)], cfg={}, ai=True)["summary"]
    assert s["mode"] == "no-ai" and "ValueError" in s["ai_skipped"] and s["doing"]


# ---- 3.3 handoff card ----
from prevstate.card import render_card  # noqa: E402


def test_card_is_a_clean_box_with_all_sections():
    snap = {"taken_at": "2026-12-09T19:00:00+00:00",
            "summary": {"note": "fixing regex bug", "doing": "- Working in parser", "done": "- Added tests " + "x" * 200,
                        "todo": "- Commit 2 files"},
            "git": [{"root": "/w/parser", "branch": "fix", "dirty": 2}], "terminals": [{}], "chrome": {"tabs": [{}, {}]}}
    c = render_card(snap, width=60)
    lines = c.splitlines()
    assert len({len(l) for l in lines}) == 1 and len(lines[0]) == 60       # perfectly rectangular
    for needle in ("2026-12-09 19:00:00", "YOUR NOTE", "WHAT WAS HAPPENING", "WHAT HAPPENED", "NEXT STEPS",
                   "/w/parser [fix] 2 uncommitted", "1 terminals, 2 tabs"):
        assert needle in c, needle


def test_card_falls_back_to_overview_and_handles_empty():
    assert "OVERVIEW" in render_card({"summary": {"auto": "Apps: a(1)"}}, width=50)
    assert "(no summary was saved)" in render_card({}, width=50)


def test_restore_prints_card_before_actions(tmp_path, monkeypatch, capsys):
    from prevstate import cli, store
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    store.save({"taken_at": "2026-01-01T00:00:00", "summary": {"doing": "- hi"}}, "snapshot-1.json")
    monkeypatch.setattr(snapshot, "default_providers", lambda: [])
    cli.main(["restore", "--dry-run"])
    out = capsys.readouterr().out
    assert out.index("PREVSTATE HANDOFF") < out.index("restored from")
    cli.main(["restore", "--dry-run", "--no-card"])
    assert "PREVSTATE HANDOFF" not in capsys.readouterr().out


# ---- 3.4 dry-run covers every provider ----
def test_full_dry_run_touches_nothing_and_lists_every_kind(tmp_path, monkeypatch):
    import os
    import subprocess

    from prevstate import teardown, windows as W
    from prevstate.providers import terminal_provider as tp

    boom = lambda *a, **k: pytest.fail("side effect during dry-run")
    monkeypatch.setattr(subprocess, "Popen", boom)
    monkeypatch.setattr(subprocess, "run", boom)
    monkeypatch.setattr(W, "move_hwnd", boom)
    monkeypatch.setattr(teardown, "close_window", boom)
    monkeypatch.setattr(os, "startfile", boom, raising=False)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setattr(W, "enum_windows", lambda: [
        {"hwnd": 5, "pid": 4242, "title": "Slack", "rect": [0, 0, 5, 5]}])
    monkeypatch.setattr(tp, "find_wt", lambda: "wt.exe")

    app = tmp_path / "newapp.exe"
    app.write_text("x")
    snap = {
        "apps": [{"name": "newapp.exe", "exe": str(app), "title": "New", "rect": [1, 1, 50, 50]}],
        "terminals": [{"shell": "powershell.exe", "cwd": str(tmp_path), "venv": str(tmp_path / "v"),
                       "scrollback": ["pytest"]}],
        "chrome": {"cdp_available": True, "tabs": [{"url": "https://a.example", "profile": ""}]},
        "firefox": {"tabs": [{"url": "https://b.example", "window": 0, "profile": "p"}]},
        "editors": [{"editor": "code", "path": str(tmp_path / "proj"), "kind": "folder"}],
        "services": [{"name": "web", "command": "npm run dev", "cwd": str(tmp_path)}],
    }
    rep = snapshot.restore_snapshot(snap, dry_run=True, teardown=True, cfg={})
    text = "\n".join(rep["actions"])
    for needle in ("close 'Slack'", "launch newapp.exe", "terminal powershell.exe", "write scrollback",
                   "chrome profile", "firefox window", "open code", "would ask about 1 service"):
        assert needle in text, needle
    assert all(a.startswith("[dry-run]") for a in rep["actions"])
    assert not (tmp_path / "prevstate").exists()          # nothing written to disk either
    assert "errors" not in rep, rep.get("errors")


# ---- 3.5 autosave ----
from prevstate import autosave as AS  # noqa: E402


def _s(rect=(0, 0, 10, 10), title="a", url="https://x"):
    return {"apps": [{"name": "a.exe", "rect": list(rect), "title": title}],
            "terminals": [{"cwd": "/p", "venv": ""}], "chrome": {"tabs": [{"url": url}]}}


def test_fingerprint_ignores_titles_but_sees_layout_changes():
    base = AS.fingerprint(_s())
    assert AS.fingerprint(_s(title="totally different title")) == base
    assert AS.fingerprint(_s(rect=(1, 0, 10, 10))) != base
    assert AS.fingerprint(_s(url="https://y")) != base


def test_tick_saves_only_on_change_and_rotates(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    state = {"s": _s()}
    col = lambda **k: dict(state["s"])
    fp, p1 = AS.tick(None, keep=2, collect=col)
    assert p1 and p1.exists()
    fp2, p2 = AS.tick(fp, keep=2, collect=col)
    assert p2 is None                                   # unchanged -> nothing written
    import time
    for i in range(3):                                  # three real changes, keep=2
        time.sleep(1.1)
        state["s"] = _s(rect=(i + 1, 0, 10, 10))
        fp, p = AS.tick(fp, keep=2, collect=col)
        assert p
    assert len(AS.list_autosaves()) == 2


def test_run_once_resumes_from_last_autosave_fingerprint(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    col = lambda **k: _s()
    msgs = []
    AS.run(once=True, say=msgs.append, collect=col)
    AS.run(once=True, say=msgs.append, collect=col)     # fresh process, same layout: no second save
    assert len(msgs) == 1 and len(AS.list_autosaves()) == 1


def test_resolve_autosave_and_cli(tmp_path, monkeypatch, capsys):
    from prevstate import cli, store
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    with pytest.raises(FileNotFoundError):
        store.resolve("autosave")
    monkeypatch.setattr(AS, "collect_snapshot", lambda **k: _s())
    cli.main(["autosave", "--once"])
    assert store.resolve("autosave").name.startswith("autosave-")
    assert "autosaved" in capsys.readouterr().out
    cli.main(["list"])
    assert "autosaves: 1" in capsys.readouterr().out


def test_interval_has_a_floor():
    slept = []
    AS.run(interval=1, once=False, say=lambda m: None, collect=lambda **k: _s(),
           sleep=slept.append, stop=lambda: len(slept) >= 1)
    assert slept == [30]
