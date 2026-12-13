"""STUMF's Mods for Xbox launcher: starts the local backend and opens the app window.

On Windows 11 the window is Microsoft Edge in app mode (WebView-class rendering that ships with Windows), with its own
private profile, so there is no tab strip, no address bar and nothing extra to install. When Edge is missing it falls
back to Chrome's app mode, then to the default browser.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
import webbrowser
from pathlib import Path

from .save.session import data_dir
from .server import STATE, serve


def _browser_candidates() -> list[str]:
    found: list[str] = []
    env = os.environ
    for base in (env.get("PROGRAMFILES(X86)"), env.get("PROGRAMFILES"), env.get("LOCALAPPDATA")):
        if base:
            for rel in (r"Microsoft\Edge\Application\msedge.exe", r"Google\Chrome\Application\chrome.exe"):
                path = Path(base) / rel
                if path.is_file():
                    found.append(str(path))
    for name in ("msedge", "microsoft-edge", "google-chrome", "chromium", "chrome"):
        path = shutil.which(name)
        if path:
            found.append(path)
    return found


def open_window(url: str) -> subprocess.Popen | None:
    profile = data_dir() / "window-profile"
    for browser in _browser_candidates():
        try:
            return subprocess.Popen([browser, f"--app={url}", "--window-size=1360,880", f"--user-data-dir={profile}",
                                     "--no-first-run", "--no-default-browser-check", "--disable-sync",
                                     "--disable-features=Translate,msEdgeSidebarV2"])
        except OSError:
            continue
    webbrowser.open(url)
    return None


def main(argv: list[str] | None = None) -> None:
    argv = sys.argv[1:] if argv is None else argv
    httpd = serve(int(os.environ.get("STUMF_PORT", "0")))
    url = f"http://127.0.0.1:{httpd.server_address[1]}/"
    print(f"STUMF's Mods for Xbox is running at {url}", flush=True)
    if "--no-window" in argv:
        try:
            while True:
                time.sleep(3600)
        except KeyboardInterrupt:
            return
    window = open_window(url)
    try:
        if window is not None:
            window.wait()
            # Edge may hand the window to an already-running process; keep serving while the page still pings.
            time.sleep(4)
        while time.time() - STATE.last_ping < 45:
            time.sleep(2)
    except KeyboardInterrupt:
        pass
    finally:
        if STATE.transport:
            STATE.transport.close()
        httpd.shutdown()


if __name__ == "__main__":
    main()
