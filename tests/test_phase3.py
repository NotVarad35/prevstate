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
