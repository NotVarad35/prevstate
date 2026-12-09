from prevstate import terminal, windows


def test_parse_wmctrl_skips_panels():
    txt = ("0x04200007  0 1234 100 50 1280 720 host Term\n"
           "0x0100000a -1 900 0 0 1920 30 host panel\n")
    w = windows.parse_wmctrl(txt)
    assert len(w) == 1 and w[0]["rect"] == [100, 50, 1380, 770] and w[0]["pid"] == 1234


def test_activate_commands():
    assert terminal.activate_command("bash", "/v", "") == 'source "/v/bin/activate"'
    assert terminal.activate_command("fish", "/v", "") == 'source "/v/bin/activate.fish"'
    assert terminal.activate_command("zsh", "", "/c/x") == 'conda activate "/c/x"'


def test_linux_launch_cmd(monkeypatch):
    import shutil
    monkeypatch.setattr(shutil, "which", lambda b: "/usr/bin/" + b if b == "konsole" else None)
    cmd = terminal.linux_launch_cmd("bash", "/home/u/my proj", "")
    assert cmd[:4] == ["/usr/bin/konsole", "-e", "bash", "-c"] and "my proj" in cmd[4]
