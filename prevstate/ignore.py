"""App ignore list: transient/background windows that shouldn't be in a snapshot."""
import re

DEFAULT_NAMES = {
    "taskmgr.exe", "systemsettings.exe", "textinputhost.exe", "searchhost.exe", "searchapp.exe",
    "shellexperiencehost.exe", "startmenuexperiencehost.exe", "lockapp.exe", "widgets.exe",
    "gamebar.exe", "snippingtool.exe", "screenclippinghost.exe", "msedgewebview2.exe",
}
DEFAULT_TITLES = [
    r"^Program Manager$", r"^Settings$", r"^Task Manager$", r"^Windows Input Experience$",
    r"^Microsoft Text Input Application$", r"^Search$", r"^Start$", r"^Notification",
    r"^Task Switching$", r"^NVIDIA GeForce Overlay", r"^Default IME$", r"^MSCTFIME UI$",
]


def build(cfg):
    """Compile the effective rules from config: [ignore] names=[], titles=[], defaults=true."""
    c = (cfg or {}).get("ignore", {})
    use_defaults = c.get("defaults", True)
    names = {n.lower() for n in c.get("names", [])} | (DEFAULT_NAMES if use_defaults else set())
    pats = list(c.get("titles", [])) + (DEFAULT_TITLES if use_defaults else [])
    return names, [re.compile(p, re.IGNORECASE) for p in pats]


def is_ignored(app, rules):
    names, pats = rules
    if (app.get("name") or "").lower() in names:
        return True
    title = app.get("title") or ""
    return any(p.search(title) for p in pats)
