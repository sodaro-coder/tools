"""Opt-in update check against GitHub's public releases API.

Read-only and off by default. When the player turns it on (or presses Check now), STUMF asks
api.github.com for the newest published release of sodaro-coder/tools and compares its version with this one. It never
downloads a release, never runs anything, and sends no account, token or save data: just one anonymous GET. The
answer only says whether a newer version exists and links to its release page for the player to open themselves.
"""
from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path
from typing import Callable

from . import __version__

REPO = "sodaro-coder/tools"
API_URL = f"https://api.github.com/repos/{REPO}/releases/latest"
RELEASES_PAGE = f"https://github.com/{REPO}/releases"
MAX_REPLY = 1024 * 1024
TIMEOUT = 10


class UpdateError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def parse_version(text: str) -> tuple[int, ...] | None:
    m = re.fullmatch(r"v?(\d+)\.(\d+)(?:\.(\d+))?", (text or "").strip())
    if not m:
        return None
    return tuple(int(x or 0) for x in m.groups())


class UpdateSettings:
    """The player's choice, kept on this PC (settings.json in the app's data folder). Off unless turned on."""

    def __init__(self, root: Path) -> None:
        self.path = Path(root) / "settings.json"

    def _read(self) -> dict:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            return {}

    def enabled(self) -> bool:
        return self._read().get("updateCheck") is True

    def set_enabled(self, value: bool) -> None:
        data = self._read()
        data["updateCheck"] = bool(value)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_name(self.path.name + ".tmp")
        tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
        os.replace(tmp, self.path)


def _fetch(url: str) -> bytes:
    request = urllib.request.Request(url, method="GET", headers={
        "Accept": "application/vnd.github+json", "User-Agent": f"STUMF-Mods/{__version__}",
        "X-GitHub-Api-Version": "2022-11-28"})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            return response.read(MAX_REPLY + 1)
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return b'{"_none": true}'
        raise UpdateError("http_" + str(exc.code), f"GitHub answered HTTP {exc.code}.") from None
    except (urllib.error.URLError, TimeoutError, OSError):
        raise UpdateError("offline", "Couldn't reach GitHub. Check your connection and try again.") from None


def check(fetch: Callable[[str], bytes] | None = None, current: str = __version__) -> dict:
    """Ask GitHub for the newest release. Returns {current, latest, newer, url, name, published, notes}."""
    raw = (fetch or _fetch)(API_URL)
    if len(raw) > MAX_REPLY:
        raise UpdateError("bad_reply", "GitHub's answer was larger than expected.")
    try:
        data = json.loads(raw)
    except ValueError:
        raise UpdateError("bad_reply", "GitHub's answer couldn't be read.") from None
    if not isinstance(data, dict):
        raise UpdateError("bad_reply", "GitHub's answer couldn't be read.")
    if data.get("_none"):
        return {"current": current, "latest": None, "newer": False, "url": RELEASES_PAGE, "name": "",
                "published": "", "notes": "", "message": "No releases are published yet."}
    tag = str(data.get("tag_name") or "")
    latest = parse_version(tag)
    mine = parse_version(current)
    url = str(data.get("html_url") or "")
    if not url.startswith(RELEASES_PAGE + "/"):
        url = RELEASES_PAGE
    notes = str(data.get("body") or "")[:2000]
    newer = bool(latest and mine and latest > mine and not data.get("draft") and not data.get("prerelease"))
    return {"current": current, "latest": tag or None, "newer": newer, "url": url,
            "name": str(data.get("name") or "")[:120], "published": str(data.get("published_at") or ""),
            "notes": notes,
            "message": (f"Version {tag.lstrip('v')} is out." if newer else "You have the newest version.")
            if latest else "The newest release has no version number STUMF understands."}
