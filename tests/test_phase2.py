import os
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


# ---- 2.3 browser bridge ----
import json  # noqa: E402
import struct  # noqa: E402

from prevstate import firefox as FF  # noqa: E402


def test_lz4_block_with_overlapping_match():
    # literal "abc" + match(offset 3, len 6) -> "abcabcabc"
    assert FF.lz4_block_decompress(bytes([0x32]) + b"abc" + bytes([3, 0]), 9) == b"abcabcabc"


def test_mozlz4_roundtrip_literal_only(tmp_path):
    payload = json.dumps({"windows": []}).encode()
    block = bytes([min(len(payload), 15) << 4]) + (bytes([len(payload) - 15]) if len(payload) >= 15 else b"") + payload
    f = tmp_path / "recovery.jsonlz4"
    f.write_bytes(FF.MAGIC + struct.pack("<I", len(payload)) + block)
    assert json.loads(FF.read_mozlz4(f)) == {"windows": []}


def test_bad_files_rejected(tmp_path):
    f = tmp_path / "x"
    f.write_bytes(b"nope")
    with pytest.raises(ValueError):
        FF.read_mozlz4(f)
    with pytest.raises(ValueError):
        FF.lz4_block_decompress(bytes([0x12]) + b"a" + bytes([9, 0]))  # offset beyond output


def test_parse_session_pinned_groups_windows():
    doc = {"windows": [
        {"groups": [{"id": "g1", "name": "Research"}],
         "tabs": [{"index": 2, "pinned": True, "entries": [{"url": "https://old", "title": "o"},
                                                          {"url": "https://mail.example", "title": "Mail"}]},
                  {"index": 1, "groupId": "g1", "entries": [{"url": "https://a.example", "title": "A"}]},
                  {"index": 1, "entries": [{"url": "about:newtab"}]}]},
        {"tabs": [{"index": 1, "entries": [{"url": "https://b.example", "title": "B"}]}]}]}
    t = FF.parse_session(doc, "p1")
    assert [(x["url"], x["pinned"], x["group"], x["window"]) for x in t] == [
        ("https://mail.example", True, "", 0), ("https://a.example", False, "Research", 0),
        ("https://b.example", False, "", 1)]


def test_restore_commands_one_per_window():
    data = {"tabs": [{"url": "u1", "window": 0, "profile": "p"}, {"url": "u2", "window": 0, "profile": "p"},
                     {"url": "u3", "window": 1, "profile": "p"}]}
    assert FF.restore_commands(data, exe="ff") == [["ff", "-new-window", "u1", "u2"], ["ff", "-new-window", "u3"]]


def test_browser_provider_restores_firefox_dry_run(monkeypatch):
    from prevstate.providers.browser_provider import BrowserProvider

    monkeypatch.setattr(FF, "firefox_exe_hint", lambda: "ff")
    snap = {"firefox": {"tabs": [{"url": "u1", "window": 0, "profile": "p"}]}}
    run = Runner(dry_run=True)
    rep = BrowserProvider().restore(snap, Context(), run, {})
    assert rep["firefox"] == "1 window(s)" and "ff -new-window u1" in run.log[-1]


# ---- 2.4 git ----
from prevstate import gitstate  # noqa: E402
from prevstate.providers import git_provider  # noqa: E402


def _repo(tmp_path):
    def g(*a):
        subprocess.run(["git", "-C", str(tmp_path), "-c", "user.name=t", "-c", "user.email=t@t", *a],
                       check=True, capture_output=True)
    g("init", "-q", "-b", "main")
    (tmp_path / "a.txt").write_text("1\n")
    g("add", ".")
    g("commit", "-q", "-m", "first commit")
    (tmp_path / "a.txt").write_text("1\n2\n")
    g("commit", "-q", "-am", "second commit")
    (tmp_path / "a.txt").write_text("1\n2\n3\n")        # unstaged change
    (tmp_path / "new.txt").write_text("x")               # untracked
    return tmp_path


def test_git_state_in_real_repo(tmp_path):
    repo = _repo(tmp_path)
    sub = repo / "sub"
    sub.mkdir()
    st = gitstate.get_git_state([str(sub), str(repo), str(tmp_path / "nope")])
    assert len(st) == 1                                   # subdir + root dedupe to one repo
    s = st[0]
    assert s["branch"] == "main" and s["dirty"] == 2
    assert any("a.txt" in x for x in s["status"]) and "1 file changed" in s["diff_stat"]
    assert s["commits"] == ["second commit", "first commit"]


def test_git_state_non_repo_is_empty(tmp_path):
    assert gitstate.get_git_state([str(tmp_path)]) == []


def test_git_provider_uses_terminal_and_editor_dirs(tmp_path):
    snap = {"terminals": [{"cwd": "/a"}, {"cwd": "/a"}], "editors": [{"path": "/b"}]}
    assert git_provider.project_dirs(snap) == ["/a", "/b"]


# ---- 2.5 editors ----
from prevstate import editors as E  # noqa: E402
from prevstate.providers.editor_provider import EditorProvider  # noqa: E402


def test_uri_to_path():
    import sys
    p = E.uri_to_path("file:///c%3A/Users/A%20B/proj")
    assert p and p.endswith("proj") and ("A B" in p)
    assert E.uri_to_path("vscode-remote://ssh/x") is None
    if sys.platform == "win32":
        assert p.lower().startswith("c:")


def test_parse_vscode_storage_dedupes_and_orders():
    doc = {"windowsState": {"lastActiveWindow": {"folder": "file:///c%3A/p/one"},
                            "openedWindows": [{"folder": "file:///c%3A/p/two"},
                                              {"workspace": {"configPath": "file:///c%3A/p/x.code-workspace"}}]},
           "backupWorkspaces": {"folders": [{"folderUri": "file:///c%3A/p/one"}, {"folderUri": "vscode-remote://h/z"}]}}
    out = E.parse_vscode_storage(doc)
    assert [(os.path.basename(o["path"]), o["kind"]) for o in out] == [
        ("two", "folder"), ("x.code-workspace", "workspace"), ("one", "folder")]


def test_launch_command_and_already_open():
    assert E.launch_command({"editor": "code", "path": "/p"}, "C:/code.cmd") == ["C:/code.cmd", "/p"]
    assert E.launch_command({"editor": "nvim", "session": "s.vim", "path": "/p"}) == ["nvim", "-S", "s.vim"]
    assert E.launch_command({"editor": "nvim", "files": ["a.py"], "path": "/p"}) == ["nvim", "a.py"]
    assert E.already_open({"path": "/x/myproj"}, ["a", "myproj - Visual Studio Code"])
    assert not E.already_open({"path": "/x/other"}, ["myproj - Visual Studio Code"])


def test_editor_provider_restore_reuses_open_and_opens_missing(monkeypatch):
    monkeypatch.setattr(W, "enum_windows", lambda: [{"title": "alpha - Visual Studio Code"}])
    snap = {"editors": [{"editor": "code", "path": "/w/alpha", "kind": "folder"},
                        {"editor": "code", "path": "/w/beta", "kind": "folder"}]}
    run = Runner(dry_run=True)
    rep = EditorProvider().restore(snap, Context(), run, {})
    assert len(rep["editors"]) == 1 and rep["editors"][0].endswith("beta")
    assert any("already open" in l for l in run.log)


def test_vscode_projects_reads_storage(tmp_path, monkeypatch):
    d = tmp_path / "Code" / "User" / "globalStorage"
    d.mkdir(parents=True)
    (d / "storage.json").write_text(json.dumps({"windowsState": {"lastActiveWindow": {"folder": "file:///c%3A/p/one"}}}))
    monkeypatch.setattr(E, "settings_dir", lambda name: str(tmp_path / name))
    assert [x["editor"] for x in E.vscode_projects({"code.exe"})] == ["code"]
    assert E.vscode_projects({"notepad.exe"}) == []   # editor not running -> nothing recorded


# ---- 2.6 profiles + teardown ----
from prevstate import teardown as TD  # noqa: E402


def test_teardown_plan_protects_self_keep_and_ignored():
    wins = [{"hwnd": 1, "pid": 10, "name": "code.exe", "title": "proj"},
            {"hwnd": 2, "pid": 11, "name": "explorer.exe", "title": "Downloads"},
            {"hwnd": 3, "pid": 12, "name": "taskmgr.exe", "title": "Task Manager"},
            {"hwnd": 4, "pid": 99, "name": "windowsterminal.exe", "title": "me"},
            {"hwnd": 5, "pid": 13, "name": "slack.exe", "title": "Slack"}]
    got = [w["hwnd"] for w in TD.plan(wins, {}, protect_pids={99})]
    assert got == [1, 5]
    assert [w["hwnd"] for w in TD.plan(wins, {"teardown": {"keep": ["slack.exe"]}}, {99})] == [1]


def test_teardown_dry_run_closes_nothing(monkeypatch):
    monkeypatch.setattr(TD, "close_window", lambda h: pytest.fail("closed in dry-run"))
    run = Runner(dry_run=True)
    titles = TD.teardown([{"hwnd": 1, "pid": 10, "name": "code.exe", "title": "proj"}], run, {}, protect_pids=set())
    assert titles == ["proj"] and "close 'proj'" in run.log[0]


def test_own_ancestors_include_self():
    assert os.getpid() in TD.own_ancestor_pids()


def test_restore_with_teardown_dry_run(monkeypatch):
    monkeypatch.setattr(W, "enum_windows", lambda: [{"hwnd": 1, "pid": 4242, "title": "Doc", "rect": [0, 0, 1, 1]}])
    monkeypatch.setattr(TD, "close_window", lambda h: pytest.fail("closed"))
    rep = snapshot.restore_snapshot({}, dry_run=True, teardown=True, providers=[], cfg={})
    assert rep["closed"] == ["Doc"] and "close 'Doc'" in rep["actions"][0]


# ---- 2.7 services ----
from prevstate import config as C  # noqa: E402
from prevstate import services as S  # noqa: E402
from prevstate.providers.service_provider import ServiceProvider  # noqa: E402


def test_match_service():
    for c in ("node npm run dev", "python -m uvicorn app:app", "docker compose up -d", "python manage.py runserver",
              "node C:\\x\\vite\\bin\\vite.js"):
        assert S.match_service(c), c
    assert not S.match_service("python script.py") and not S.match_service("code .")


def test_declared_and_merge():
    cfg = {"services": [{"name": "web", "cwd": "/w", "command": "npm run dev"}, {"name": "bad"}]}
    d = S.declared(cfg)
    assert len(d) == 1 and d[0]["source"] == "declared"
    merged = S.merge([{"command": "npm run dev", "name": "x"}, {"command": "flask run", "name": "f"}], d)
    assert [m["command"] for m in merged] == ["npm run dev", "flask run"] and merged[0]["source"] == "declared"


def test_choose_modes():
    items = [{"name": "a", "command": "ca"}, {"name": "b", "command": "cb"}]
    assert S.choose(items, "no", lambda p: True) == []
    assert S.choose(items, "yes", lambda p: False) == items
    assert S.choose(items, "ask", lambda p: "'b'" in p) == [items[1]]


def test_provider_asks_then_spawns_only_approved(monkeypatch):
    calls = []
    monkeypatch.setattr(subprocess, "Popen", lambda argv, **k: calls.append(argv) or object())
    snap = {"services": [{"name": "a", "command": "npm run dev", "cwd": "."},
                         {"name": "b", "command": "flask run", "cwd": "."}]}
    prov = ServiceProvider(ask=lambda p: "'a'" in p)
    rep = prov.restore(snap, Context(), Runner(), {"services": "ask"})
    assert rep["services"] == ["a"] and len(calls) == 1 and "npm run dev" in " ".join(calls[0])


def test_provider_dry_run_and_noninteractive(monkeypatch):
    monkeypatch.setattr(subprocess, "Popen", lambda *a, **k: pytest.fail("spawned"))
    snap = {"services": [{"name": "a", "command": "npm run dev"}]}
    run = Runner(dry_run=True)
    assert ServiceProvider().restore(snap, Context(), run, {})["services"] == ["a"]
    # real run with no tty (pytest captures stdin) must not restart anything on its own
    assert ServiceProvider().restore(snap, Context(), Runner(), {"services": "ask"})["services"] == []


def test_config_accepts_array_of_tables(tmp_path, monkeypatch):
    f = tmp_path / "prevstate" / "config.toml"
    f.parent.mkdir()
    f.write_text('[[services]]\nname="w"\ncommand="npm run dev"\n[clap]\ndevice=3\n')
    monkeypatch.setattr(C, "config_path", lambda: f)
    cfg = C.load()
    assert cfg["services"][0]["command"] == "npm run dev" and cfg["clap"]["device"] == 3 and cfg["clap"]["double"] == "restore"
