import subprocess

import pytest

from prevstate import snapshot
from prevstate.providers import Provider, Runner


class Boom(Provider):
    name = "boom"

    def collect(self, snap, ctx):
        raise RuntimeError("x")


class Fake(Provider):
    name = "fake"

    def collect(self, snap, ctx):
        return {"apps": [{"name": "a.exe", "exe": "a.exe", "title": "t", "rect": [0, 0, 1, 1]}]}

    def restore(self, snap, ctx, run, opts):
        run.spawn(["echo", "hi"], "say hi")
        return {"fake": "ok"}


def test_collect_isolates_provider_errors():
    snap = snapshot.collect_snapshot(providers=[Boom(), Fake()], cfg={})
    assert snap["version"] == snapshot.SCHEMA_VERSION
    assert snap["apps"][0]["name"] == "a.exe"
    assert "boom" in snap["errors"]
    assert "Apps: a.exe(1)" in snap["summary"]["auto"]


def test_runner_dry_run_never_spawns(monkeypatch):
    monkeypatch.setattr(subprocess, "Popen", lambda *a, **k: pytest.fail("spawned in dry-run"))
    rep = snapshot.restore_snapshot({}, dry_run=True, providers=[Fake()], cfg={})
    assert rep["fake"] == "ok"
    assert rep["actions"] == ["[dry-run] say hi: echo hi"]


def test_runner_real_spawn(monkeypatch):
    calls = []
    monkeypatch.setattr(subprocess, "Popen", lambda argv, **k: calls.append(argv) or object())
    r = Runner()
    r.spawn(["x", 1], "d")
    assert calls == [["x", "1"]]


# ---- 1.2 windows geometry ----
from prevstate import windows as W  # noqa: E402

TWO = [{"rect": [0, 0, 1920, 1080], "primary": True}, {"rect": [1920, 0, 3840, 1080], "primary": False}]
ONE = TWO[:1]


def test_clamp_keeps_reachable_rect():
    assert W.clamp_rect([2000, 100, 2800, 700], TWO) == [2000, 100, 2800, 700]


def test_clamp_moves_rect_from_unplugged_monitor():
    assert W.clamp_rect([2000, 100, 2800, 700], ONE) == [40, 40, 840, 640]


def test_clamp_shrinks_oversized_and_handles_unknown():
    r = W.clamp_rect([5000, 0, 8000, 3000], ONE)
    assert r[2] - r[0] <= 1920 and r[3] - r[1] <= 1080 and r[0] >= 0
    assert W.clamp_rect([1, 2, 3, 4], []) == [1, 2, 3, 4]


def test_match_windows_by_exe_and_title():
    saved = [{"name": "chrome.exe", "title": "Docs - Chrome"}, {"name": "chrome.exe", "title": "Mail - Chrome"},
             {"name": "gone.exe", "title": "x"}]
    cur = [{"hwnd": 1, "name": "Chrome.exe", "title": "Mail - Chrome"},
           {"hwnd": 2, "name": "chrome.exe", "title": "Docs - Chrome"}]
    pairs = W.match_windows(saved, cur)
    assert [(s["title"], c["hwnd"]) for s, c in pairs] == [("Docs - Chrome", 2), ("Mail - Chrome", 1)]


def test_windows_provider_restore_moves_only_changed(monkeypatch):
    from prevstate.providers import Context
    from prevstate.providers.windows_provider import WindowsProvider

    p = WindowsProvider()
    monkeypatch.setattr(p, "current_windows", lambda ctx: [
        {"hwnd": 7, "name": "a.exe", "title": "A", "rect": [0, 0, 10, 10], "pid": 1},
        {"hwnd": 8, "name": "b.exe", "title": "B", "rect": [5, 5, 15, 15], "pid": 2}])
    monkeypatch.setattr(W, "monitors", lambda: [])
    snap = {"apps": [{"name": "a.exe", "title": "A", "rect": [100, 100, 200, 200]},
                     {"name": "b.exe", "title": "B", "rect": [5, 5, 15, 15]}]}
    run = Runner(dry_run=True)
    rep = p.restore(snap, Context(), run, {})
    assert rep["window_moves"] == 1 and "A" in run.log[0]


# ---- 1.3 terminal ----
from prevstate import terminal as T  # noqa: E402


def test_shell_args_and_scrollback_command():
    assert T.shell_args("cmd.exe", "x") == ["/k", "x"]
    assert T.shell_args("pwsh.exe", "x") == ["-NoExit", "-Command", "x"]
    assert T.shell_args("bash", "x") == ["-c", "x; exec bash"]
    assert "Get-Content" in T.scrollback_command("powershell.exe", "C:/a.txt")
    assert T.scrollback_command("cmd.exe", "a") == ""


def test_terminal_restore_dry_run_has_cd_venv_scrollback(tmp_path, monkeypatch):
    from prevstate.providers import Context
    from prevstate.providers import terminal_provider as tp

    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setattr(tp, "find_wt", lambda: "wt.exe")
    monkeypatch.setattr(tp.os, "name", "nt")
    venv = tmp_path / "venv"
    snap = {"terminals": [{"shell": "powershell.exe", "cwd": str(tmp_path), "venv": str(venv),
                           "conda": "", "scrollback": ["git status", "pytest -q"]}]}
    run = Runner(dry_run=True)
    tp.TerminalProvider().restore(snap, Context(), run, {})
    line = " ".join(run.log)
    assert "new-tab" in line and str(tmp_path) in line and "Activate.ps1" in line and "Get-Content" in line
    assert not (tmp_path / "prevstate" / "scrollback").exists()  # dry-run writes nothing


def test_terminal_restore_writes_scrollback_when_real(tmp_path, monkeypatch):
    from prevstate.providers import Context
    from prevstate.providers import terminal_provider as tp

    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setattr(tp, "find_wt", lambda: None)
    monkeypatch.setattr(tp.os, "name", "nt")
    monkeypatch.setattr(subprocess, "Popen", lambda *a, **k: object())
    snap = {"terminals": [{"shell": "pwsh.exe", "cwd": str(tmp_path), "scrollback": ["a", "b"]}]}
    tp.TerminalProvider().restore(snap, Context(), Runner(), {})
    assert (tmp_path / "prevstate" / "scrollback" / "term-0.txt").read_text().split() == ["a", "b"]


# ---- 1.4 CLI ----
from prevstate import cli, store  # noqa: E402


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setattr(cli, "collect_snapshot", lambda **k: snapshot.collect_snapshot(providers=[Fake()], cfg={}, **k))
    return tmp_path


def test_cli_save_profile_note_markdown(home, capsys):
    cli.main(["save", "--profile", "work", "--note", "fixing the parser", "--todo", "ship it", "--no-ai"])
    p = home / "prevstate" / "profile-work.json"
    assert p.exists() and p.with_suffix(".md").exists()
    md = p.with_suffix(".md").read_text(encoding="utf-8")
    assert "fixing the parser" in md and "ship it" in md
    assert store.list_profiles() == ["work"]
    snap, _ = store.load(str(store.resolve(None, "work")))
    assert snap["summary"]["note"] == "fixing the parser"


def test_cli_list_show_restore_latest_and_dry_run(home, capsys, monkeypatch):
    cli.main(["save", "--out", "snapshot-20260101-000000.json"])
    capsys.readouterr()
    cli.main(["list"])
    assert "snapshot-20260101-000000.json" in capsys.readouterr().out
    cli.main(["show"])
    assert "apps: 1" in capsys.readouterr().out
    monkeypatch.setattr(subprocess, "Popen", lambda *a, **k: pytest.fail("spawned"))
    monkeypatch.setattr(snapshot, "default_providers", lambda: [Fake()])
    cli.main(["restore", "--dry-run"])
    out = capsys.readouterr().out
    assert "[dry-run] say hi" in out


def test_profile_name_validation_and_no_snapshots(home):
    with pytest.raises(ValueError):
        store.profile_filename("../evil")
    with pytest.raises(FileNotFoundError):
        store.resolve(None, None)
