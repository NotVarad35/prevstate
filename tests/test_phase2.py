import subprocess

import pytest

from prevstate import ignore, snapshot
from prevstate.providers import Context, Provider, Runner


def test_ignore_defaults_and_config():
    rules = ignore.build({})
    assert ignore.is_ignored({"name": "Taskmgr.exe", "title": "x"}, rules)
    assert ignore.is_ignored({"name": "ApplicationFrameHost.exe", "title": "Settings"}, rules)
    assert not ignore.is_ignored({"name": "code.exe", "title": "Settings.py - Visual Studio Code"}, rules)
    cfg = {"ignore": {"names": ["foo.exe"], "titles": ["^PiP$"], "defaults": False}}
    r2 = ignore.build(cfg)
    assert ignore.is_ignored({"name": "FOO.exe", "title": ""}, r2)
    assert ignore.is_ignored({"name": "a", "title": "pip"}, r2)
    assert not ignore.is_ignored({"name": "taskmgr.exe", "title": "Task Manager"}, r2)  # defaults off


def test_windows_provider_filters_ignored(monkeypatch):
    from prevstate.providers.windows_provider import WindowsProvider

    p = WindowsProvider()
    wins = [{"hwnd": 1, "name": "taskmgr.exe", "title": "Task Manager", "rect": [0, 0, 5, 5], "pid": 1, "exe": ""},
            {"hwnd": 2, "name": "code.exe", "title": "proj", "rect": [0, 0, 5, 5], "pid": 2, "exe": ""}]
    monkeypatch.setattr(p, "current_windows", lambda ctx: wins)
    out = p.collect({}, Context({}))
    assert [a["name"] for a in out["apps"]] == ["code.exe"]


# ---- 2.2 duplicate detection ----
from prevstate import windows as W  # noqa: E402
from prevstate.providers import windows_provider as wp  # noqa: E402


def test_plan_launches_skips_running_never_and_missing(tmp_path):
    exe = tmp_path / "spotify.exe"
    exe.write_text("x")
    saved = [{"name": "Spotify.exe", "exe": str(exe)}, {"name": "spotify.exe", "exe": str(exe)},
             {"name": "discord.exe", "exe": str(tmp_path / "discord.exe")},        # missing file
             {"name": "chrome.exe", "exe": str(exe)},                                # handled elsewhere
             {"name": "slack.exe", "exe": str(exe)}]
    assert [a["name"] for a in wp.plan_launches(saved, set())] == ["Spotify.exe", "slack.exe"]
    assert [a["name"] for a in wp.plan_launches(saved, {"spotify.exe"})] == ["slack.exe"]


def _prov(monkeypatch, running, windows):
    p = wp.WindowsProvider(settle_s=0, poll_s=0)
    monkeypatch.setattr(p, "current_windows", lambda ctx: windows)
    monkeypatch.setattr(p, "_running_names", lambda ctx: running)
    monkeypatch.setattr(W, "monitors", lambda: [])
    return p


def test_running_app_is_reused_not_launched(tmp_path, monkeypatch):
    exe = tmp_path / "spotify.exe"
    exe.write_text("x")
    p = _prov(monkeypatch, {"spotify.exe"},
              [{"hwnd": 1, "name": "spotify.exe", "title": "Spotify", "rect": [0, 0, 9, 9], "pid": 1}])
    monkeypatch.setattr(subprocess, "Popen", lambda *a, **k: pytest.fail("launched a duplicate"))
    snap = {"apps": [{"name": "spotify.exe", "exe": str(exe), "title": "Spotify", "rect": [50, 50, 150, 150]}]}
    run = Runner(dry_run=True)
    rep = p.restore(snap, Context(), run, {})
    assert rep["launched"] == [] and rep["window_moves"] == 1


def test_missing_app_is_launched(tmp_path, monkeypatch):
    exe = tmp_path / "slack.exe"
    exe.write_text("x")
    p = _prov(monkeypatch, set(), [])
    snap = {"apps": [{"name": "slack.exe", "exe": str(exe), "title": "Slack", "rect": [0, 0, 9, 9]}]}
    run = Runner(dry_run=True)
    rep = p.restore(snap, Context(), run, {})
    assert rep["launched"] == ["slack.exe"] and "launch slack.exe" in run.log[0]


def test_windows_restore_runs_last():
    class A(Provider):
        name = "a"
        def restore(self, snap, ctx, run, opts):
            run.note("a")
    class Z(Provider):
        name = "z"
        restore_order = 100
        def restore(self, snap, ctx, run, opts):
            run.note("z")
    rep = snapshot.restore_snapshot({}, dry_run=True, providers=[Z(), A()], cfg={})
    assert [x.split("] ")[1] for x in rep["actions"]] == ["a", "z"]
