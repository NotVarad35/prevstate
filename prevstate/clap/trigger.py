"""Clap trigger: detect claps, then run a configured action (restore / intro)."""
import os
import subprocess
import sys
import threading
import time
import webbrowser

from .. import config, store
from ..snapshot import restore_snapshot


def set_volume(percent):
    from pycaw.pycaw import AudioUtilities  # Windows only
    dev = AudioUtilities.GetSpeakers()
    dev.EndpointVolume.SetMasterVolumeLevelScalar(max(0, min(100, float(percent))) / 100.0, None)


def run_restore(cfg):
    r = cfg["restore"]
    name = r.get("snapshot", "latest")
    if name == "latest":
        snaps = store.list_snapshots()
        if not snaps:
            print("No snapshots yet. Run `python -m prevstate.cli save` first.")
            return
        name = str(snaps[0])
    snap, path = store.load(name)
    report = restore_snapshot(snap, move_windows=r["move_windows"],
                              open_terminals=r["terminals"], open_chrome=r["chrome"])
    print(f"restored from {path.name}: {report}")


def run_intro(cfg):
    i = cfg["intro"]
    if os.name == "nt" and i.get("volume") is not None:
        set_volume(i["volume"])
    if i.get("audio"):
        os.startfile(i["audio"]) if os.name == "nt" else subprocess.Popen(["xdg-open", i["audio"]])
        time.sleep(3)
    if i.get("playlist"):
        from ..hooks import ytmusic as ytm
        def music():
            bot = ytm.ytmusic()
            bot.getplaylist(i["playlist"])
            bot.shuffle()
        threading.Thread(target=music, daemon=True).start()
    for url in i.get("urls", []):
        webbrowser.open(url)
    if i.get("wsl_command"):
        subprocess.Popen(["wt.exe", "wsl", "bash", "-lc", i["wsl_command"] + "; exec bash"])


def run_action(name, cfg):
    {"restore": run_restore, "intro": run_intro}.get(name, lambda c: None)(cfg)


def main():
    cfg = config.load()
    from . import multiclap
    multiclap.detectdoubleclap(device=cfg["clap"]["device"])
    if multiclap.dcDectected == "Success":
        run_action(cfg["clap"]["double"], cfg)
    elif multiclap.tcdetected == "Success":
        run_action(cfg["clap"]["triple"], cfg)


if __name__ == "__main__":
    sys.exit(main())
