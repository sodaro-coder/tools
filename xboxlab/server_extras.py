"""1.9.0 API routes: presets, save diff, Put the originals back, VIctory / Whiplash saves and updates.

Registered into server.ROUTES when server.py loads; every route sits behind the same token and loopback checks.
"""
from __future__ import annotations

import json
import threading
from pathlib import Path

from .save import container, diff, emulator, presets
from .save.container import SaveFormatError
from .save.jsav import EditError
from .save.session import SaveSession, data_dir
from .core import verify_backup
from .server import STATE, ApiError, Job, RawFile, open_save, require_cloud, route
from .update import UpdateError, UpdateSettings, apply as update_apply, can_self_replace, check as update_check
from .update import download as update_download
from .xbox import originals

_lock = threading.Lock()
PORT: dict = {"scan": None, "save": None}


def _json(body: bytes) -> dict:
    data = json.loads(body or b"{}")
    if not isinstance(data, dict):
        raise ApiError("bad_request", "Expected a JSON object.")
    return data


# ------------------------------------------------------------------------------------------------ presets
def _store() -> presets.PresetStore:
    return presets.PresetStore(data_dir())


@route("GET", "/api/presets")
def _presets(q, body):
    return {"presets": _store().all()}


@route("POST", "/api/presets/apply")
def _presets_apply(q, body):
    d = _json(body)
    spec = d.get("preset") if isinstance(d.get("preset"), dict) else _store().get(str(d.get("id", "")))
    with STATE.lock:
        result = STATE.require_session().apply_preset(spec)
    return {**result, "summary": STATE.session.summary()}


@route("POST", "/api/presets/save")
def _presets_save(q, body):
    d = _json(body)
    saved = _store().save(d.get("preset") or {})
    return {"saved": presets.describe(saved), "presets": _store().all()}


@route("POST", "/api/presets/capture")
def _presets_capture(q, body):
    d = _json(body)
    spec = presets.capture(STATE.require_session().doc, str(d.get("name") or "My loadout"))
    saved = _store().save(spec)
    return {"saved": presets.describe(saved), "presets": _store().all()}


@route("POST", "/api/presets/delete")
def _presets_delete(q, body):
    d = _json(body)
    if not _store().delete(str(d.get("id", ""))):
        raise ApiError("not_found", "That preset no longer exists.")
    return {"presets": _store().all()}


# ------------------------------------------------------------------------------------------------ diff
def _other_session(raw: bytes, name: str) -> SaveSession:
    if not raw:
        raise ApiError("empty", "That file is empty.")
    return SaveSession(raw, name, STATE.keys.load(), "compare")


@route("POST", "/api/save/diff")
def _diff(q, body):
    """Compare the open save with its original, a vault backup, or a file sent as the body (?name=...)."""
    session = STATE.require_session()
    limit = min(int(q.get("limit", ["2000"])[0] or 2000), 20000)
    query = q.get("q", [""])[0]
    if q.get("name"):
        other = _other_session(body, q["name"][0])
        label = q["name"][0]
        left, right = other.doc, session.doc
    else:
        d = _json(body)
        against = d.get("against", "original")
        if against == "original":
            from .save.jsav import JsavDocument
            left, right, label = JsavDocument.parse(session.original_jsav), session.doc, "the save as opened"
        elif against == "vault":
            path = Path(str(d.get("path", "")))
            if not verify_backup(path)["valid"]:
                raise ApiError("tampered", "That backup failed its integrity check; it won't be compared.")
            other = _other_session(path.read_bytes(), path.name)
            left, right, label = other.doc, session.doc, path.name
        else:
            raise ApiError("bad_request", "Compare with the original, a vault backup or a file.")
    if q.get("swap", ["0"])[0] == "1":
        left, right = right, left
    result = diff.compare(left, right, limit=limit, query=query)
    result["money"] = diff.money_summary(left, right)
    result["against"] = label
    return result


# ------------------------------------------------------------------------------------------------ Xbox: originals
def _account() -> str:
    cloud_client = require_cloud()
    return str(cloud_client.t.xuid)


@route("GET", "/api/xbox/originals")
def _originals(q, body):
    slot = q.get("slot", [""])[0] or None
    account = STATE.transport.xuid if STATE.transport is not None else None
    return {"points": originals.points(STATE.vault_root, slot, account)}


@route("POST", "/api/xbox/restore")
def _restore(q, body):
    point_id = str(_json(body).get("id", ""))

    def work(job: Job) -> dict:
        cloud_client = require_cloud()
        cloud_client.progress = lambda stage: setattr(job, "stage", stage)
        result = originals.restore(cloud_client, STATE.vault_root, point_id, _account(),
                                   progress=lambda stage: setattr(job, "stage", stage))
        session = STATE.session
        if (not result.get("already") and session is not None and session.source == "xbox"
                and STATE.cloud_download is not None and STATE.cloud_download.save.slot == result.get("slot")):
            STATE.cloud_download = None  # the open copy no longer matches the cloud; pull again to send from it
        return result

    return STATE.run_job("Put the originals back", work)


# ------------------------------------------------------------------------------------------------ VIctory / Whiplash
def _scan_reply(scan: emulator.PortScan) -> dict:
    with _lock:
        PORT["scan"], PORT["save"] = scan, None
    if not scan.saves:
        raise ApiError("no_saves", "No GTA VI story saves were found there. Choose VIctory's export zip, the game's "
                                   "7952987A folder (or a backup of it), or a slot folder.")
    return scan.to_dict()


@route("POST", "/api/ports/scan")
def _ports_scan(q, body):
    if not body:
        raise ApiError("empty", "That file is empty.")
    return _scan_reply(emulator.scan_bytes(body, q.get("name", ["save"])[0]))


@route("POST", "/api/ports/scan-path")
def _ports_scan_path(q, body):
    path = Path(str(_json(body).get("path", "")))
    if path.is_file():
        if path.stat().st_size > 512 * 1024 * 1024:
            raise ApiError("too_big", "That file is too large.")
        return _scan_reply(emulator.scan_bytes(path.read_bytes(), path.name))
    return _scan_reply(emulator.scan_folder(path))


@route("POST", "/api/ports/open")
def _ports_open(q, body):
    index = int(_json(body).get("index", -1))
    scan = PORT["scan"]
    if scan is None or not 0 <= index < len(scan.saves):
        raise ApiError("no_scan", "Choose the save again.")
    save = scan.saves[index]
    summary = open_save(save.data, f"{save.slot} ({scan.platform})", "port")
    with _lock:
        PORT["save"] = (scan, save, STATE.session)
    return summary


def _port_files() -> tuple[emulator.PortScan, emulator.PortSave, dict[str, bytes]]:
    held = PORT["save"]
    session = STATE.require_session()
    if held is None or held[2] is not session:
        raise ApiError("not_from_port", "Open a VIctory or Whiplash save from the PC ports page first.")
    scan, save, _ = held
    files = session.export_files(container.XBOX)
    return scan, save, files


@route("GET", "/api/ports/export")
def _ports_export(q, body):
    form = q.get("form", ["slot"])[0]
    scan, save, files = _port_files()
    stem = Path(scan.name).stem or "save"
    if form == "import":
        return RawFile(emulator.import_zip(scan, save, files), f"{stem}-{save.slot}-STUMF-import.zip")
    return RawFile(emulator.slot_zip(save, files), f"{save.slot}-v{save.version + 1}-STUMF.zip")


@route("GET", "/api/ports/current")
def _ports_current(q, body):
    held = PORT["save"]
    if held is None or held[2] is not STATE.session:
        return {"open": False, "scan": PORT["scan"].to_dict() if PORT["scan"] else None}
    scan, save, _ = held
    return {"open": True, "scan": scan.to_dict(), "slot": save.slot, "version": save.version,
            "victoryExport": scan.victory_export and scan.zip_bytes is not None, "platform": scan.platform}


# ------------------------------------------------------------------------------------------------ update check
def _updates() -> UpdateSettings:
    return UpdateSettings(data_dir())


@route("GET", "/api/update/settings")
def _update_settings(q, body):
    return {"enabled": _updates().enabled()}


@route("POST", "/api/update/settings")
def _update_settings_set(q, body):
    _updates().set_enabled(bool(_json(body).get("enabled")))
    return {"enabled": _updates().enabled()}


@route("POST", "/api/update/check")
def _update_check(q, body):
    manual = bool(_json(body).get("manual"))
    if not manual and not _updates().enabled():
        return {"skipped": True}
    try:
        return {**update_check(), "selfUpdate": can_self_replace()}
    except UpdateError as exc:
        raise ApiError(exc.code, str(exc)) from None


_update_lock = threading.Lock()


def _download_work(job) -> dict:
    if not _update_lock.acquire(blocking=False):
        raise ApiError("busy", "An update is already downloading.")
    try:
        job.stage = "Asking GitHub for the newest release"

        def progress(done: int, total: int) -> None:
            mb = lambda n: f"{n / 1048576:.1f}"  # noqa: E731
            job.stage = f"Downloading {mb(done)} of {mb(total)} MB" if total else f"Downloading {mb(done)} MB"

        result = update_download(progress=progress)
        job.stage = "Checksum matches"
        return result
    except UpdateError as exc:
        raise ApiError(exc.code, str(exc)) from None
    finally:
        _update_lock.release()


@route("POST", "/api/update/download")
def _update_download_route(q, body):
    """Only on the player's press of Update now: fetch the newest exe into the staging folder and verify it."""
    return STATE.run_job("Download update", _download_work)


def _close_and_exit() -> None:  # pragma: no cover - ends the process
    def finish() -> None:
        import os
        try:
            if STATE.transport:
                STATE.transport.close()
        finally:
            os._exit(0)
    threading.Timer(1.5, finish).start()


@route("POST", "/api/update/apply")
def _update_apply_route(q, body):
    try:
        return update_apply(exit_after=_close_and_exit)
    except UpdateError as exc:
        raise ApiError(exc.code, str(exc)) from None


__all__ = ["PORT", "SaveFormatError", "EditError"]
