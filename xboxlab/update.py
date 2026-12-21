"""Opt-in update check and one-click update against GitHub's public releases.

Off by default. When the player turns it on (or presses Check now), STUMF asks api.github.com for the newest published
release of sodaro-coder/Sodaros-Save-Editor-GTA6-Xbox and compares its version with this one: one anonymous GET, no account, token or save data.

Nothing is downloaded unless the player presses Update now. Then ``download`` fetches the release's Windows exe and its
``<exe>.sha256`` file, only from GitHub's own hosts over https (redirects included), into a staging folder in the app's
data folder, and refuses the file if its SHA-256 doesn't match. ``apply`` works only in the packaged Windows build: it
writes a small restart helper that waits for STUMF to close, swaps the staged exe in (keeping the old one as ``.old``)
and starts STUMF again. Run from source, it refuses and the player updates with ``git pull`` instead.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import urllib.error
import urllib.request
from pathlib import Path
from typing import Callable, Iterable
from urllib.parse import urlsplit

from . import __version__

REPO = "sodaro-coder/Sodaros-Save-Editor-GTA6-Xbox"
API_URL = f"https://api.github.com/repos/{REPO}/releases/latest"
RELEASES_PAGE = f"https://github.com/{REPO}/releases"
MAX_REPLY = 1024 * 1024
TIMEOUT = 10
EXE_NAME = "STUMFs-Mods-for-Xbox.exe"
ALLOWED_HOSTS = frozenset({"github.com", "api.github.com", "objects.githubusercontent.com",
                           "release-assets.githubusercontent.com"})
MAX_ASSET = 400 * 1024 * 1024
MAX_SHA_FILE = 4096
CHUNK = 256 * 1024
STAGED_NAME = "STUMF-update.exe"
MANIFEST = "staged.json"
HELPER = "restart.cmd"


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


def _release(fetch: Callable[[str], bytes] | None) -> dict:
    raw = (fetch or _fetch)(API_URL)
    if len(raw) > MAX_REPLY:
        raise UpdateError("bad_reply", "GitHub's answer was larger than expected.")
    try:
        data = json.loads(raw)
    except ValueError:
        raise UpdateError("bad_reply", "GitHub's answer couldn't be read.") from None
    if not isinstance(data, dict):
        raise UpdateError("bad_reply", "GitHub's answer couldn't be read.")
    return data


def _is_newer(data: dict, current: str) -> bool:
    latest = parse_version(str(data.get("tag_name") or ""))
    mine = parse_version(current)
    return bool(latest and mine and latest > mine and not data.get("draft") and not data.get("prerelease"))


def check(fetch: Callable[[str], bytes] | None = None, current: str = __version__) -> dict:
    """Ask GitHub for the newest release. Returns {current, latest, newer, url, name, published, notes}."""
    data = _release(fetch)
    if data.get("_none"):
        return {"current": current, "latest": None, "newer": False, "url": RELEASES_PAGE, "name": "",
                "published": "", "notes": "", "message": "No releases are published yet."}
    tag = str(data.get("tag_name") or "")
    latest = parse_version(tag)
    url = str(data.get("html_url") or "")
    if not url.startswith(RELEASES_PAGE + "/"):
        url = RELEASES_PAGE
    notes = str(data.get("body") or "")[:2000]
    newer = _is_newer(data, current)
    return {"current": current, "latest": tag or None, "newer": newer, "url": url,
            "name": str(data.get("name") or "")[:120], "published": str(data.get("published_at") or ""),
            "notes": notes,
            "message": (f"Version {tag.lstrip('v')} is out." if newer else "You have the newest version.")
            if latest else "The newest release has no version number STUMF understands."}


# ------------------------------------------------------------------------------------------------ one-click update
def allowed_url(url: str) -> bool:
    """True only for https URLs on GitHub's own release hosts, with no user info and the default port."""
    try:
        parts = urlsplit(str(url or ""))
        port = parts.port
    except ValueError:
        return False
    return (parts.scheme == "https" and (parts.hostname or "") in ALLOWED_HOSTS and port in (None, 443)
            and parts.username is None and parts.password is None)


def _require_allowed(url: str) -> None:
    if not allowed_url(url):
        raise UpdateError("bad_host", "The update file isn't hosted on GitHub, so STUMF won't download it.")


class _AllowListRedirect(urllib.request.HTTPRedirectHandler):
    """Follows GitHub's redirect to its download host, and refuses a redirect anywhere else."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: D401 - urllib hook
        _require_allowed(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _stream(url: str, limit: int) -> Iterable[bytes]:
    """Yield the body of an allowed URL in chunks, never more than ``limit`` bytes."""
    _require_allowed(url)
    request = urllib.request.Request(url, method="GET", headers={
        "Accept": "application/octet-stream", "User-Agent": f"STUMF-Mods/{__version__}"})
    opener = urllib.request.build_opener(_AllowListRedirect)
    try:
        with opener.open(request, timeout=60) as response:
            _require_allowed(response.geturl())
            total = 0
            while True:
                chunk = response.read(CHUNK)
                if not chunk:
                    return
                total += len(chunk)
                if total > limit:
                    raise UpdateError("too_large", "The update file is larger than expected, so STUMF stopped.")
                yield chunk
    except urllib.error.HTTPError as exc:
        raise UpdateError("http_" + str(exc.code), f"GitHub answered HTTP {exc.code}.") from None
    except (urllib.error.URLError, TimeoutError, OSError):
        raise UpdateError("offline", "Couldn't reach GitHub. Check your connection and try again.") from None


def staging_dir(root: Path | None = None) -> Path:
    if root is None:
        from .save.session import data_dir
        root = data_dir()
    return Path(root) / "update"


def parse_sha256(text: bytes, filename: str) -> str:
    """Read a ``.sha256`` file: the hex digest, optionally followed by the file's name."""
    try:
        lines = [ln for ln in text.decode("utf-8-sig").splitlines() if ln.strip()]
    except UnicodeDecodeError:
        lines = []
    parts = lines[0].split() if lines else []
    digest = parts[0].lower() if parts else ""
    if not re.fullmatch(r"[0-9a-f]{64}", digest):
        raise UpdateError("bad_checksum_file", "The release's checksum file couldn't be read, so STUMF won't install it.")
    if len(parts) > 1 and Path(parts[1].lstrip("*").replace("\\", "/")).name != filename:
        raise UpdateError("bad_checksum_file", "The release's checksum file is for a different file.")
    return digest


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(CHUNK), b""):
            h.update(chunk)
    return h.hexdigest()


def _pick_assets(data: dict) -> tuple[dict, dict]:
    assets = [a for a in (data.get("assets") or []) if isinstance(a, dict) and a.get("name")]
    by_name = {str(a["name"]): a for a in assets}
    exe = by_name.get(EXE_NAME) or next((a for n, a in by_name.items() if n.lower().endswith(".exe")), None)
    if exe is None:
        raise UpdateError("no_asset", "The newest release has no Windows app file to download.")
    sha = by_name.get(str(exe["name"]) + ".sha256")
    if sha is None:
        raise UpdateError("no_checksum", "The newest release has no checksum file, so STUMF won't install it.")
    return exe, sha


def download(fetch: Callable[[str], bytes] | None = None, stream: Callable[[str, int], Iterable[bytes]] | None = None,
             root: Path | None = None, current: str = __version__,
             progress: Callable[[int, int], None] | None = None) -> dict:
    """Download the newest release's exe into the staging folder and check it against its .sha256 file."""
    data = _release(fetch)
    if data.get("_none"):
        raise UpdateError("no_release", "No releases are published yet.")
    tag = str(data.get("tag_name") or "")
    if not _is_newer(data, current):
        raise UpdateError("not_newer", "You already have the newest version.")
    exe, sha = _pick_assets(data)
    exe_url, sha_url = str(exe.get("browser_download_url") or ""), str(sha.get("browser_download_url") or "")
    _require_allowed(exe_url)
    _require_allowed(sha_url)
    size = exe.get("size") if isinstance(exe.get("size"), int) else 0
    if size > MAX_ASSET:
        raise UpdateError("too_large", "The update file is larger than expected, so STUMF stopped.")
    get = stream or _stream
    expected = parse_sha256(b"".join(get(sha_url, MAX_SHA_FILE)), str(exe["name"]))

    folder = staging_dir(root)
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True, exist_ok=True)
    part = folder / (STAGED_NAME + ".part")
    staged = folder / STAGED_NAME
    h, done = hashlib.sha256(), 0
    try:
        with open(part, "wb") as out:
            for chunk in get(exe_url, MAX_ASSET):
                out.write(chunk)
                h.update(chunk)
                done += len(chunk)
                if progress:
                    progress(done, size)
        if h.hexdigest() != expected:
            raise UpdateError("bad_checksum", "The downloaded file doesn't match the release's checksum, so STUMF "
                                              "deleted it. Try again later.")
        os.replace(part, staged)
    except BaseException:
        part.unlink(missing_ok=True)
        raise
    manifest = {"version": tag, "sha256": expected, "size": done, "file": STAGED_NAME, "asset": str(exe["name"])}
    (folder / MANIFEST).write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return {"staged": True, "version": tag, "sha256": expected, "size": done, "canApply": can_self_replace()}


def _windows() -> bool:
    return os.name == "nt"


def can_self_replace() -> bool:
    """Only the packaged Windows exe can swap itself; a source checkout updates with git pull."""
    return bool(getattr(sys, "frozen", False)) and _windows()


def _batch_value(path: Path) -> str:
    text = str(path)
    if any(c in text for c in '"\r\n'):
        raise UpdateError("bad_path", "STUMF's folder has a name the restart helper can't handle.")
    return text.replace("%", "%%")


def helper_script(pid: int, staged: Path, target: Path) -> str:
    """The restart helper: wait for STUMF to close, swap the exe (old one kept as .old), start STUMF again."""
    lines = [
        "@echo off",
        "chcp 65001 >NUL",
        "setlocal EnableExtensions DisableDelayedExpansion",
        "rem STUMF's Mods update helper, written by the app. Safe to delete.",
        f'set "PID={int(pid)}"',
        f'set "TARGET={_batch_value(target)}"',
        f'set "STAGED={_batch_value(staged)}"',
        "set /a TRIES=0",
        ":wait",
        'tasklist /FI "PID eq %PID%" /NH 2>NUL | find " %PID% " >NUL',
        "if errorlevel 1 goto swap",
        "set /a TRIES+=1",
        "if %TRIES% GEQ 120 goto giveup",
        "ping -n 2 127.0.0.1 >NUL",
        "goto wait",
        ":swap",
        "set /a TRIES=0",
        'if exist "%TARGET%.old" del /f /q "%TARGET%.old" >NUL 2>&1',
        ":move",
        'move /y "%TARGET%" "%TARGET%.old" >NUL 2>&1',
        "if not errorlevel 1 goto place",
        "set /a TRIES+=1",
        "if %TRIES% GEQ 30 goto giveup",
        "ping -n 2 127.0.0.1 >NUL",
        "goto move",
        ":place",
        'move /y "%STAGED%" "%TARGET%" >NUL 2>&1',
        "if errorlevel 1 goto rollback",
        'start "" "%TARGET%"',
        "exit /b 0",
        ":rollback",
        'move /y "%TARGET%.old" "%TARGET%" >NUL 2>&1',
        ":giveup",
        'if exist "%TARGET%" start "" "%TARGET%"',
        "exit /b 1",
    ]
    return "\r\n".join(lines) + "\r\n"


def _launch(script: Path, cwd: Path) -> None:  # pragma: no cover - Windows only
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    subprocess.Popen([os.environ.get("COMSPEC") or "cmd.exe", "/d", "/c", str(script)], cwd=str(cwd),
                     creationflags=flags, close_fds=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL)


def _exit_soon() -> None:  # pragma: no cover - ends the process
    threading.Timer(1.5, lambda: os._exit(0)).start()


def apply(root: Path | None = None, launch: Callable[[Path, Path], None] | None = None,
          exit_after: Callable[[], None] | None = None, executable: str | None = None,
          pid: int | None = None, current: str = __version__) -> dict:
    """Swap in the staged exe: write the restart helper, start it, then let STUMF close."""
    if not can_self_replace():
        raise UpdateError("not_frozen", "This copy of STUMF runs from source, so it can't replace itself. "
                                        "Run git pull in the repository folder, then start STUMF again.")
    folder = staging_dir(root)
    try:
        manifest = json.loads((folder / MANIFEST).read_text(encoding="utf-8"))
        staged = folder / Path(str(manifest["file"])).name
        expected = str(manifest["sha256"])
    except (OSError, ValueError, KeyError, TypeError):
        raise UpdateError("not_staged", "Download the update first.") from None
    if not staged.is_file():
        raise UpdateError("not_staged", "Download the update first.")
    staged_version, mine = parse_version(str(manifest.get("version") or "")), parse_version(current)
    if not staged_version or not mine or staged_version <= mine:
        staged.unlink(missing_ok=True)  # left from an older download: installing it would go backwards
        raise UpdateError("not_newer", "The downloaded update isn't newer than this version. Check for updates again.")
    if _sha256_file(staged) != expected:
        staged.unlink(missing_ok=True)
        raise UpdateError("bad_checksum", "The downloaded file changed since it was checked, so STUMF deleted it. "
                                          "Download it again.")
    target = Path(executable or sys.executable).resolve()
    script = folder / HELPER
    script.write_bytes(helper_script(os.getpid() if pid is None else pid, staged.resolve(), target).encode("utf-8"))
    (launch or _launch)(script, target.parent)
    (exit_after or _exit_soon)()
    return {"restarting": True, "version": str(manifest.get("version") or "")}
