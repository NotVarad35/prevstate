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
