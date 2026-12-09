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
