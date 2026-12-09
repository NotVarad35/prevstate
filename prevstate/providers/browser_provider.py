"""Browser tabs. Chromium via DevTools Protocol (needs --remote-debugging-port)."""
from .. import chrome as chrome_mod
from .base import Provider


class BrowserProvider(Provider):
    name = "browser"

    def collect(self, snap, ctx):
        return {"chrome": chrome_mod.get_chrome_tabs()}

    def restore(self, snap, ctx, run, opts):
        if not opts.get("open_chrome", True):
            return {"chrome": "skipped"}
        tabs = snap.get("chrome", {}).get("tabs", [])
        by_profile = {}
        for t in tabs:
            if t.get("url"):
                by_profile.setdefault(t.get("profile") or "", []).append(t["url"])
        if not by_profile:
            return {"chrome": "no urls (CDP off at snapshot?)"
                    if not snap.get("chrome", {}).get("cdp_available") else "no tabs"}
        exe = chrome_mod.chrome_exe_hint()
        opened = []
        try:
            # One Chrome process per profile (low power) instead of N launches.
            for profile, urls in list(by_profile.items())[:5]:
                cmd = [exe, *urls[:30]]
                if profile and profile != "Default":
                    cmd.append(f"--profile-directory={profile}")
                run.spawn(cmd, f"chrome profile {profile or 'Default'}")
                opened.append(f"{profile or 'Default'}:{min(len(urls), 30)}")
            return {"chrome": "opened " + ", ".join(opened)}
        except Exception as e:
            return {"chrome": f"failed: {e}"}
