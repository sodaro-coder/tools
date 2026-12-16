"""Local-only HTTP backend for the STUMF app window.

Binds to 127.0.0.1 on a random port. Every API call must carry the per-launch token, and the Host header must be the
loopback address, so other websites in the user's browser cannot talk to it.
"""
from __future__ import annotations

import io
import json
import mimetypes
import secrets
import sys
import threading
import time
import traceback
import urllib.request
import uuid
import zipfile
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable
from urllib.parse import parse_qs, urlsplit

from . import __version__
from .core import backup_bytes, compare_files, inspect_file, parse_json_file, verify_backup, restore_backup, write_experiment
from .forensics import scan_research_files, write_scan_report
from .hashdb import search_tsv_database
from .research_data import DATASETS, download_all_datasets, download_dataset, research_cache_dir
from .save import container, crypto, names
from .save.container import SaveFormatError
from .save.jsav import EditError
from .save.session import KeyStore, SaveSession, data_dir
from .vault import discover_backups
from .xbox import originals
from .xbox.cloud import BrokerTransport, CloudError, XboxCloud

WEB = Path(__file__).resolve().parent / "web"
RESEARCH = Path(__file__).resolve().parents[1] / "research"
MAX_UPLOAD = 64 * 1024 * 1024
# Explicit types: the Windows registry can map .js to text/plain, which nosniff would then block.
STATIC_TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
                ".css": "text/css; charset=utf-8", ".svg": "image/svg+xml", ".png": "image/png",
                ".ico": "image/x-icon", ".woff2": "font/woff2", ".json": "application/json"}


class ApiError(Exception):
    def __init__(self, code: str, message: str, status: int = 400) -> None:
        super().__init__(message)
        self.code, self.status = code, status


def body_json(body: bytes) -> dict:
    """A request body that must be a JSON object; anything else is a bad request, never a crash."""
    try:
        data = json.loads(body or b"{}")
    except ValueError:
        raise ApiError("bad_request", "Expected a JSON object.") from None
    if not isinstance(data, dict):
        raise ApiError("bad_request", "Expected a JSON object.")
    return data


def safe_filename(name: str, fallback: str = "save") -> str:
    """A download name that can sit inside a quoted Content-Disposition header."""
    clean = "".join(ch if ch.isalnum() or ch in "._- ()" else "_" for ch in str(name)).strip(" .")
    return clean[:120] or fallback


EXPORT_PLATFORMS = ("xbox", "ps5", "jsav")
MAX_JOBS = 100


class RawFile:
    """A route's reply that is a file download rather than JSON."""

    def __init__(self, data: bytes, filename: str, content_type: str = "application/zip") -> None:
        self.data, self.filename, self.content_type = data, filename, content_type


class Job:
    def __init__(self, title: str) -> None:
        self.id = uuid.uuid4().hex
        self.title = title
        self.stage = "Starting"
        self.done = False
        self.error: dict | None = None
        self.result: Any = None
        self.started = time.time()

    def to_dict(self) -> dict:
        return {"id": self.id, "title": self.title, "stage": self.stage, "done": self.done, "error": self.error,
                "result": self.result, "seconds": round(time.time() - self.started, 1)}


class AppState:
    def __init__(self) -> None:
        self.token = secrets.token_urlsafe(24)
        self.lock = threading.RLock()
        self.keys = KeyStore()
        self.session: SaveSession | None = None
        self.cloud: XboxCloud | None = None
        self.transport: BrokerTransport | None = None
        self.cloud_download = None
        self.cloud_point: str | None = None
        self.jobs: dict[str, Job] = {}
        self.compare_slots: dict[str, Path] = {}
        self.last_ping = time.time()
        self.vault_root = data_dir() / "vault"
        self.vault_root.mkdir(parents=True, exist_ok=True)
        self.forensics_report: dict | None = None
        self.dialog_lock = threading.Lock()

    def run_job(self, title: str, work: Callable[[Job], Any]) -> dict:
        job = Job(title)
        with self.lock:
            finished = sorted((j for j in self.jobs.values() if j.done), key=lambda j: j.started)
            for old in finished[:max(0, len(self.jobs) + 1 - MAX_JOBS)]:
                self.jobs.pop(old.id, None)
            self.jobs[job.id] = job

        def runner() -> None:
            try:
                job.result = work(job)
            except (ApiError, CloudError, SaveFormatError, EditError) as exc:
                job.error = {"code": getattr(exc, "code", "error"), "message": str(exc)}
            except Exception as exc:  # pragma: no cover - surfaced to the UI
                traceback.print_exc()
                job.error = {"code": "internal", "message": f"{type(exc).__name__}: {exc}"}
            finally:
                job.done = True
                job.stage = "Finished" if not job.error else "Failed"

        threading.Thread(target=runner, daemon=True, name="stumf-job").start()
        return job.to_dict()

    def require_session(self) -> SaveSession:
        if self.session is None:
            raise ApiError("no_save", "Open a save first.")
        return self.session


STATE = AppState()


# ------------------------------------------------------------------------------------------------ native dialogs
def pick(kind: str, title: str = "") -> str:
    """Native file/folder dialog (Tk, created on demand in a worker thread)."""
    with STATE.dialog_lock:
        try:
            import tkinter as tk
            from tkinter import filedialog
        except ImportError:
            raise ApiError("no_dialog", "Native dialogs are unavailable here; use the upload buttons instead.")
        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        try:
            if kind == "folder":
                return filedialog.askdirectory(parent=root, title=title or "Choose a folder") or ""
            if kind == "save":
                return filedialog.asksaveasfilename(parent=root, title=title or "Save as") or ""
            return filedialog.askopenfilename(parent=root, title=title or "Choose a file") or ""
        finally:
            root.destroy()


# ------------------------------------------------------------------------------------------------ API
def status() -> dict:
    keys = STATE.keys.load()
    session = STATE.session
    return {"version": __version__, "platform": sys.platform, "crypto": crypto.backend_name(),
            "keys": keys is not None, "keysSource": container.KEYS_SOURCE_URL, "names": names.stats(),
            "save": session.summary() if session else None,
            "xbox": {"connected": STATE.transport is not None,
                     "gamertag": STATE.transport.gamertag if STATE.transport else "",
                     "available": sys.platform == "win32"},
            "dataDir": str(data_dir()), "vault": str(STATE.vault_root)}


def open_save(raw: bytes, name: str, source: str = "file") -> dict:
    if not raw:
        raise ApiError("empty", "That file is empty.")
    session = SaveSession(raw, name, STATE.keys.load(), source)
    backup = backup_bytes(raw, name, STATE.vault_root, note=f"auto-backup on open ({source})")
    with STATE.lock:
        STATE.session = session
        if source != "xbox":
            STATE.cloud_download = None
    summary = session.summary()
    summary["backup"] = str(backup)
    return summary


def export_zip(platform: str) -> tuple[bytes, str]:
    if platform not in EXPORT_PLATFORMS:
        raise ApiError("bad_platform", "Export as xbox, ps5 or jsav.")
    session = STATE.require_session()
    stem = safe_filename((session.header.slot if session.header else Path(session.name).stem) or "save")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        if platform == "jsav":
            archive.writestr(f"{stem}.jsav", session.edited_jsav())
        else:
            version = {"xbox": container.XBOX, "ps5": container.PS5}.get(platform)
            for filename, data in session.export_files(version).items():
                archive.writestr(f"{stem}/{filename}", data)
        archive.writestr(f"{stem}/STUMF-changes.json", session.manifest())
        archive.writestr(f"{stem}/README.txt",
                         "Edited with STUMF's Mods. Keep the original backup (Save Vault) until the edited "
                         "save has loaded and re-saved in Story Mode.\n")
    return buffer.getvalue(), f"{stem}-{platform}-edited.zip"


def xbox_connect(job: Job) -> dict:
    job.stage = "Starting the Xbox app sign-in"
    transport = BrokerTransport()
    job.stage = f"Signed in as {transport.gamertag or transport.xuid}"
    cloud_client = XboxCloud(transport, progress=lambda stage: setattr(job, "stage", stage))
    with STATE.lock:
        if STATE.transport:
            STATE.transport.close()
        STATE.transport, STATE.cloud = transport, cloud_client
    job.stage = "Listing GTA VI saves"
    return {"gamertag": transport.gamertag, "saves": [s.to_dict() for s in cloud_client.list_saves()]}


def require_cloud() -> XboxCloud:
    if STATE.cloud is None:
        raise ApiError("xbox_offline", "Connect to the Xbox app first.")
    return STATE.cloud


def xbox_download(job: Job, name: str) -> dict:
    cloud_client = require_cloud()
    cloud_client.progress = lambda stage: setattr(job, "stage", stage)
    save = next((s for s in cloud_client.list_saves() if s.name == name), None)
    if save is None:
        raise ApiError("not_found", "That save is no longer in your Xbox cloud storage.")
    download = cloud_client.download(save)
    backups = {}
    for filename, data in download.files.items():
        backups[filename] = backup_bytes(data, f"{save.slot} {filename}", STATE.vault_root,
                                         note=f"Xbox cloud download {save.slot}")
    point = originals.record(STATE.vault_root, save, download.files, str(cloud_client.t.xuid), backups=backups)
    job.stage = "Opening in the editor"
    with STATE.lock:
        summary = open_save(download.files["Save Game Data"], f"{save.slot} (Xbox cloud)", "xbox")
        STATE.cloud_download = download
        STATE.cloud_point = point["id"]
    return summary


def xbox_upload(job: Job) -> dict:
    cloud_client = require_cloud()
    with STATE.lock:  # build the files from one consistent state of the save, not mid-edit
        session = STATE.require_session()
        download, point = STATE.cloud_download, STATE.cloud_point
        if download is None or session.source != "xbox":
            raise ApiError("not_from_xbox", "Download the save from Xbox cloud first, then edit and send it back.")
        if not session.history:
            raise ApiError("no_changes", "There are no edits to send.")
        job.stage = "Building the edited save"
        files = session.export_files(container.XBOX)
    cloud_client.progress = lambda stage: setattr(job, "stage", stage)
    if "Save Game Header" not in download.files:
        files.pop("Save Game Header", None)
    result = cloud_client.upload(download, files)
    if point:
        try:
            originals.mark_sent(STATE.vault_root, point, files)
        except (OSError, ValueError, CloudError):
            pass  # the send itself succeeded; only the restore point's note is missing
    job.stage = "Refreshing"
    fresh = cloud_client.download(download.save)
    with STATE.lock:
        if STATE.session is session:
            STATE.cloud_download = fresh
    return result


def fetch_keys() -> dict:
    request = urllib.request.Request(container.KEYS_SOURCE_URL, headers={"User-Agent": f"STUMF/{__version__}"})
    with urllib.request.urlopen(request, timeout=30) as response:
        raw = response.read(container.MAX_KEY_FILE + 1)
    STATE.keys.save(raw)
    return status()


def research_capabilities() -> dict:
    try:
        return json.loads((RESEARCH / "capabilities.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"games": []}


def research_findings() -> dict:
    try:
        return json.loads((RESEARCH / "gta6_public_findings.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"findings": []}


ROUTES: dict[tuple[str, str], Callable[..., Any]] = {}


def route(method: str, path: str):
    def register(fn):
        ROUTES[(method, path)] = fn
        return fn
    return register


@route("GET", "/api/status")
def _status(q, body):
    return status()


@route("POST", "/api/ping")
def _ping(q, body):
    STATE.last_ping = time.time()
    return {"ok": True}


@route("POST", "/api/pick")
def _pick(q, body):
    data = body_json(body)
    return {"path": pick(data.get("kind", "file"), data.get("title", ""))}


@route("POST", "/api/keys")
def _keys(q, body):
    STATE.keys.save(body)
    return status()


@route("POST", "/api/keys/fetch")
def _keys_fetch(q, body):
    return fetch_keys()


@route("DELETE", "/api/keys")
def _keys_forget(q, body):
    STATE.keys.forget()
    return status()


@route("POST", "/api/save/open")
def _open(q, body):
    return open_save(body, q.get("name", ["save"])[0])


@route("POST", "/api/save/open-path")
def _open_path(q, body):
    path = Path(body_json(body)["path"])
    if not path.is_file() or path.stat().st_size > MAX_UPLOAD:
        raise ApiError("bad_file", "Choose a GTA VI save file.")
    return open_save(path.read_bytes(), path.name)


@route("POST", "/api/save/close")
def _close(q, body):
    with STATE.lock:
        STATE.session = None
        STATE.cloud_download = None
        STATE.cloud_point = None
    return status()


@route("GET", "/api/save/summary")
def _summary(q, body):
    return STATE.require_session().summary()


@route("GET", "/api/save/stats")
def _stats(q, body):
    return {"rows": STATE.require_session().stats()}


@route("GET", "/api/save/inventory")
def _inventory(q, body):
    return {"rows": STATE.require_session().inventory()}


@route("POST", "/api/save/stat")
def _set_stat(q, body):
    d = body_json(body)
    with STATE.lock:
        session = STATE.require_session()
        result = session.edit_stat(d["group"], int(d["row"]), d["value"], d.get("expect"))
        return {**result, "summary": session.summary()}


@route("POST", "/api/save/quantity")
def _set_quantity(q, body):
    d = body_json(body)
    with STATE.lock:
        session = STATE.require_session()
        result = session.edit_quantity(int(d["character"]), int(d["row"]), int(d["quantity"]), d.get("expect"))
        return {**result, "summary": session.summary()}


@route("POST", "/api/save/cash")
def _set_cash(q, body):
    d = body_json(body)
    with STATE.lock:
        session = STATE.require_session()
        result = session.edit_cash(int(d["character"]), int(d["amount"]))
        return {**result, "summary": session.summary()}


@route("POST", "/api/save/account")
def _set_account(q, body):
    d = body_json(body)
    with STATE.lock:
        session = STATE.require_session()
        result = session.edit_account(int(d["character"]), str(d["kind"]), int(d["amount"]))
        return {**result, "summary": session.summary()}


@route("GET", "/api/save/arsenal")
def _arsenal(q, body):
    return STATE.require_session().arsenal()


@route("POST", "/api/save/arsenal")
def _arsenal_add(q, body):
    d = body_json(body)
    with STATE.lock:
        session = STATE.require_session()
        if d.get("kind") == "ammo":
            result = session.add_ammo(int(d["character"]), d["items"])
        elif d.get("kind") == "finishes":
            result = session.add_finishes(int(d["character"]), d["items"])
        elif d.get("kind") == "consumables":
            result = session.set_consumables(int(d["character"]), dict(d["items"]))
        elif d.get("kind") == "legendary":
            result = session.add_legendary(int(d["character"]), d["items"])
        else:
            result = session.add_guns(int(d["character"]), d["items"])
        return {**result, "summary": session.summary(), "arsenal": session.arsenal()}


@route("GET", "/api/save/garage")
def _garage(q, body):
    return STATE.require_session().garage()


@route("POST", "/api/save/garage")
def _garage_edit(q, body):
    d = body_json(body)
    with STATE.lock:
        session = STATE.require_session()
        result = session.garage_edit(str(d.get("action", "")), d)
        return {**result, "summary": session.summary(), "garage": session.garage()}


@route("GET", "/api/save/completion")
def _completion(q, body):
    return STATE.require_session().completion()


@route("POST", "/api/save/completion")
def _completion_edit(q, body):
    d = body_json(body)
    with STATE.lock:
        session = STATE.require_session()
        result = session.completion_edit(d)
        return {**result, "summary": session.summary(), "completion": session.completion()}


@route("GET", "/api/save/wardrobe")
def _wardrobe(q, body):
    return STATE.require_session().wardrobe()


@route("POST", "/api/save/wardrobe")
def _wardrobe_edit(q, body):
    d = body_json(body)
    with STATE.lock:
        session = STATE.require_session()
        result = session.wardrobe_edit(str(d.get("action", "")), d)
        return {**result, "summary": session.summary(), "wardrobe": session.wardrobe()}


# 1.10.0: play as another character
@route("GET", "/api/save/playas")
def _playas(q, body):
    return STATE.require_session().playas()


@route("POST", "/api/save/playas")
def _playas_edit(q, body):
    d = body_json(body)
    with STATE.lock:
        session = STATE.require_session()
        result = session.playas_edit(str(d.get("action", "")), d)
        return {**result, "summary": session.summary(), "playas": session.playas(),
                "wardrobe": session.wardrobe()}


# parity: body sliders
@route("GET", "/api/save/body")
def _body(q, body):
    return STATE.require_session().body()


@route("POST", "/api/save/body")
def _body_edit(q, body):
    d = body_json(body)
    with STATE.lock:
        session = STATE.require_session()
        result = session.body_edit(str(d.get("action", "")), d)
        return {**result, "summary": session.summary(), "body": session.body()}


# parity: time of day, health, criminal profile, vest removal, news and radio
@route("GET", "/api/save/world")
def _world(q, body):
    return STATE.require_session().world_state()


@route("POST", "/api/save/world")
def _world_edit(q, body):
    d = body_json(body)
    with STATE.lock:
        session = STATE.require_session()
        result = session.world_edit(d)
        return {**result, "summary": session.summary(), "world": session.world_state()}


# 1.8.0: bank extras, weapon gear and the character screen
@route("GET", "/api/save/bank")
def _bank(q, body):
    return STATE.require_session().bank()


@route("POST", "/api/save/bank")
def _bank_edit(q, body):
    d = body_json(body)
    with STATE.lock:
        session = STATE.require_session()
        result = session.bank_edit(str(d.get("action", "")), d)
        return {**result, "summary": session.summary(), "bank": session.bank()}


@route("GET", "/api/save/gear")
def _gear(q, body):
    return STATE.require_session().gear()


@route("POST", "/api/save/gear")
def _gear_edit(q, body):
    d = body_json(body)
    with STATE.lock:
        session = STATE.require_session()
        result = session.gear_edit(str(d.get("action", "")), d)
        return {**result, "summary": session.summary()}


@route("POST", "/api/save/gear/gun")
def _gear_gun(q, body):
    d = body_json(body)
    return STATE.require_session().gear_gun(int(d.get("character", 0)), str(d.get("gun", "")))


@route("GET", "/api/save/character")
def _character(q, body):
    return STATE.require_session().character()


@route("POST", "/api/save/character")
def _character_edit(q, body):
    d = body_json(body)
    with STATE.lock:
        session = STATE.require_session()
        result = session.character_edit(str(d.get("action", "")), d)
        return {**result, "summary": session.summary(), "character": session.character()}


@route("POST", "/api/save/wardrobe/catalogue")
def _wardrobe_catalogue(q, body):
    d = body_json(body)
    return STATE.require_session().wardrobe_catalogue(str(d.get("who", "")), str(d.get("kind", "")),
                                                      str(d.get("q", "")))


@route("POST", "/api/save/wardrobe/wearable")
def _wardrobe_wearable(q, body):
    d = body_json(body)
    return STATE.require_session().wardrobe_wearable(str(d.get("who", "")))


@route("POST", "/api/save/garage/parts")
def _garage_parts(q, body):
    d = body_json(body)
    return STATE.require_session().garage_parts(str(d.get("guid", "")))


@route("POST", "/api/save/garage/share")
def _garage_share(q, body):
    d = body_json(body)
    return STATE.require_session().garage_share(str(d.get("guid", "")))


@route("GET", "/api/save/cheats")
def _cheats(q, body):
    return STATE.require_session().cheats()


@route("POST", "/api/save/cheats")
def _cheats_unlock(q, body):
    d = body_json(body)
    with STATE.lock:
        session = STATE.require_session()
        result = session.unlock_cheats(d.get("ids"), bool(d.get("storyFlag")))
        return {**result, "summary": session.summary(), "cheats": session.cheats()}


@route("POST", "/api/save/map")
def _map(q, body):
    with STATE.lock:
        session = STATE.require_session()
        result = session.reveal_map()
        return {**result, "summary": session.summary(), "cheats": session.cheats()}


@route("POST", "/api/save/gyms")
def _gyms(q, body):
    d = body_json(body)
    with STATE.lock:
        session = STATE.require_session()
        result = session.add_gyms(d.get("ids"))
        return {**result, "summary": session.summary(), "cheats": session.cheats()}


@route("POST", "/api/save/raw")
def _set_raw(q, body):
    d = body_json(body)
    with STATE.lock:
        session = STATE.require_session()
        result = session.edit_raw(int(d["section"]), list(d["path"]), d["value"], d.get("expect"))
        return {**result, "summary": session.summary()}


@route("POST", "/api/save/undo")
def _undo(q, body):
    with STATE.lock:
        session = STATE.require_session()
        session.undo()
        return session.summary()


@route("POST", "/api/save/redo")
def _redo(q, body):
    with STATE.lock:
        session = STATE.require_session()
        session.redo()
        return session.summary()


@route("POST", "/api/save/revert")
def _revert(q, body):
    with STATE.lock:
        session = STATE.require_session()
        session.revert_all()
        return session.summary()


@route("GET", "/api/save/sections")
def _sections(q, body):
    return {"sections": STATE.require_session().doc.overview()}


@route("POST", "/api/save/tree")
def _tree(q, body):
    d = body_json(body)
    return STATE.require_session().browse(int(d["section"]), list(d.get("path") or []))


@route("GET", "/api/save/search")
def _search(q, body):
    return {"hits": STATE.require_session().search(q.get("q", [""])[0])}


@route("POST", "/api/xbox/connect")
def _xbox_connect(q, body):
    return STATE.run_job("Connect to Xbox", xbox_connect)


@route("GET", "/api/xbox/saves")
def _xbox_saves(q, body):
    return {"saves": [s.to_dict() for s in require_cloud().list_saves()]}


@route("POST", "/api/xbox/download")
def _xbox_download(q, body):
    name = body_json(body)["name"]
    return STATE.run_job("Download from Xbox", lambda job: xbox_download(job, name))


@route("POST", "/api/xbox/upload")
def _xbox_upload(q, body):
    return STATE.run_job("Send to Xbox", xbox_upload)


@route("POST", "/api/xbox/disconnect")
def _xbox_disconnect(q, body):
    if STATE.transport:
        STATE.transport.close()
    STATE.transport = STATE.cloud = None
    return status()


@route("GET", "/api/job")
def _job(q, body):
    job = STATE.jobs.get(q.get("id", [""])[0])
    if job is None:
        raise ApiError("no_job", "Unknown task.", 404)
    return job.to_dict()


@route("GET", "/api/vault")
def _vault(q, body):
    root = Path(q.get("root", [str(STATE.vault_root)])[0])
    return {"root": str(root), "backups": discover_backups(root)}


@route("POST", "/api/vault/root")
def _vault_root(q, body):
    root = Path(body_json(body)["root"])
    root.mkdir(parents=True, exist_ok=True)
    STATE.vault_root = root
    return {"root": str(root), "backups": discover_backups(root)}


@route("POST", "/api/vault/verify")
def _vault_verify(q, body):
    return verify_backup(Path(body_json(body)["path"]))


@route("POST", "/api/vault/export")
def _vault_export(q, body):
    d = body_json(body)
    return {"path": str(restore_backup(Path(d["path"]), Path(d["destination"])))}


@route("POST", "/api/vault/open")
def _vault_open(q, body):
    path = Path(body_json(body)["path"])
    if not verify_backup(path)["valid"]:
        raise ApiError("tampered", "This backup failed its integrity check; it will not be opened.")
    return open_save(path.read_bytes(), path.name, "vault")


@route("POST", "/api/tools/inspect")
def _inspect(q, body):
    import hashlib
    info: dict[str, Any] = {"name": q.get("name", ["file"])[0], "size": len(body),
                            "sha256": hashlib.sha256(body).hexdigest(), "head": body[:256].hex(" ")}
    try:
        info["save"] = container.describe(body)
    except SaveFormatError as exc:
        info["save"] = {"kind": "other", "problem": str(exc)}
    return info


@route("POST", "/api/tools/compare")
def _compare(q, body):
    d = body_json(body)
    return compare_files(Path(d["a"]), Path(d["b"]))


@route("POST", "/api/tools/json")
def _json(q, body):
    data = parse_json_file(Path(body_json(body)["path"]))
    text = json.dumps(data, indent=2, ensure_ascii=False)
    return {"ok": True, "preview": text[:200000], "truncated": len(text) > 200000}


@route("POST", "/api/tools/inspect-path")
def _inspect_path(q, body):
    report = inspect_file(Path(body_json(body)["path"]))
    return report.__dict__


@route("POST", "/api/research/scan")
def _scan(q, body):
    root = Path(body_json(body)["root"])

    def work(job: Job) -> dict:
        job.stage = f"Scanning {root.name}"
        report = scan_research_files(root)
        STATE.forensics_report = report
        return {**{k: v for k, v in report.items() if k != "findings"}, "findings": report["findings"][:3000]}

    return STATE.run_job("Forensics scan", work)


@route("POST", "/api/research/export")
def _scan_export(q, body):
    if not STATE.forensics_report:
        raise ApiError("no_report", "Run a scan first.")
    return {"path": str(write_scan_report(STATE.forensics_report, Path(body_json(body)["path"])))}


@route("GET", "/api/research/datasets")
def _datasets(q, body):
    cache = research_cache_dir()
    out = []
    for label, rel in DATASETS.items():
        local = cache / Path(rel).name
        out.append({"label": label, "file": Path(rel).name, "downloaded": local.is_file(),
                    "size": local.stat().st_size if local.is_file() else 0})
    return {"cache": str(cache), "datasets": out}


@route("POST", "/api/research/download")
def _download(q, body):
    label = body_json(body).get("label")
    if label == "*":
        return STATE.run_job("Download all datasets", lambda job: download_all_datasets())
    return STATE.run_job(f"Download {label}", lambda job: download_dataset(label))


@route("GET", "/api/research/lookup")
def _lookup(q, body):
    query = q.get("q", [""])[0]
    dataset = q.get("file", [""])[0]
    hits: list[dict] = []
    text = query.strip()
    if text:
        normalized = text.lower().removeprefix("$0x").removeprefix("0x")
        if len(normalized) == 8 and all(c in "0123456789abcdef" for c in normalized):
            found = names.lookup(normalized)
            if found:
                hits.append({"source": "built-in", "fields": [normalized, found[0], found[1]]})
        else:
            h = f"{names.joaat(text):08x}"
            found = names.lookup(h)
            hits.append({"source": "joaat", "fields": [h, text, found[1] if found else ""]})
    if dataset:
        path = research_cache_dir() / Path(dataset).name
        if path.is_file():
            for match in search_tsv_database(path, query, limit=200)["matches"]:
                hits.append({"source": path.name, "fields": match["fields"][:6]})
    return {"hits": hits}


@route("GET", "/api/research/capabilities")
def _capabilities(q, body):
    return research_capabilities()


@route("GET", "/api/research/findings")
def _findings(q, body):
    return research_findings()


@route("POST", "/api/research/experiment")
def _experiment(q, body):
    record = body_json(body)
    record["steps"] = [s.strip() for s in str(record.get("steps", "")).split("\n") if s.strip()]
    folder = data_dir() / "experiments"
    safe = "".join(c.lower() if c.isalnum() else "-" for c in record.get("title", "")).strip("-")[:60] or "experiment"
    target = folder / f"{time.strftime('%Y%m%d-%H%M%S')}-{safe}.json"
    write_experiment(target, record)
    return {"path": str(target)}


@route("GET", "/api/research/experiments")
def _experiments(q, body):
    folder = data_dir() / "experiments"
    items = []
    if folder.is_dir():
        for path in sorted(folder.glob("*.json"), reverse=True)[:200]:
            try:
                record = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if isinstance(record, dict):
                items.append({**record, "path": str(path)})
    return {"experiments": items}


# ------------------------------------------------------------------------------------------------ HTTP plumbing
SESSION_ROUTES = ("/api/save/", "/api/presets/apply", "/api/presets/capture", "/api/ports/open", "/api/ports/export",
                  "/api/ports/current")


def _uses_session(path: str) -> bool:
    """Routes that read or change the open save run one at a time under STATE.lock."""
    return path.startswith(SESSION_ROUTES)


class Handler(BaseHTTPRequestHandler):
    server_version = "STUMF"
    sys_version = ""

    def log_message(self, fmt: str, *args) -> None:  # quiet
        pass

    def _send(self, status: int, payload: bytes, content_type: str, extra: dict[str, str] | None = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(payload)

    def _json(self, status: int, data: Any) -> None:
        self._send(status, json.dumps(data, default=str).encode(), "application/json; charset=utf-8")

    def _host_ok(self) -> bool:
        host = (self.headers.get("Host") or "").split(":")[0]
        return host in ("127.0.0.1", "localhost")

    def do_GET(self) -> None:
        self._dispatch("GET")

    def do_POST(self) -> None:
        self._dispatch("POST")

    def do_DELETE(self) -> None:
        self._dispatch("DELETE")

    def _dispatch(self, method: str) -> None:
        if not self._host_ok():
            self._send(403, b"Forbidden", "text/plain")
            return
        parts = urlsplit(self.path)
        if not parts.path.startswith("/api/"):
            if method != "GET":
                self._send(405, b"", "text/plain")
                return
            self._static(parts.path)
            return
        if not secrets.compare_digest(self.headers.get("X-STUMF-Token", ""), STATE.token):
            self._json(403, {"error": "forbidden", "message": "Missing app token."})
            return
        query = parse_qs(parts.query)
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = -1
        if length < 0:
            self.close_connection = True
            self._json(400, {"error": "bad_request", "message": "Bad Content-Length."})
            return
        if length > MAX_UPLOAD:
            self.close_connection = True
            self._json(413, {"error": "too_big", "message": "That file is too large."})
            return
        body = self.rfile.read(length) if length else b""
        if parts.path == "/api/save/export" and method == "GET":
            try:
                with STATE.lock:
                    data, filename = export_zip(query.get("platform", ["xbox"])[0])
                self._send(200, data, "application/zip",
                           {"Content-Disposition": f'attachment; filename="{safe_filename(filename)}"'})
            except (ApiError, SaveFormatError, EditError) as exc:
                self._json(400, {"error": getattr(exc, "code", "error"), "message": str(exc)})
            return
        handler = ROUTES.get((method, parts.path))
        if handler is None:
            self._json(404, {"error": "not_found", "message": "Unknown endpoint."})
            return
        try:
            if _uses_session(parts.path):
                with STATE.lock:  # views and edits of the open save never interleave
                    result = handler(query, body)
            else:
                result = handler(query, body)
            if isinstance(result, RawFile):
                self._send(200, result.data, result.content_type,
                           {"Content-Disposition": f'attachment; filename="{safe_filename(result.filename)}"'})
            else:
                self._json(200, result)
        except ApiError as exc:
            self._json(exc.status, {"error": exc.code, "message": str(exc)})
        except (SaveFormatError, EditError, CloudError) as exc:
            self._json(400, {"error": exc.code, "message": str(exc)})
        except FileExistsError:
            self._json(409, {"error": "exists", "message": "A file with that name already exists; choose a new name."})
        except (OSError, ValueError, LookupError, TypeError) as exc:
            self._json(400, {"error": "bad_request", "message": str(exc) or type(exc).__name__})
        except Exception as exc:  # pragma: no cover
            traceback.print_exc()
            self._json(500, {"error": "internal", "message": f"{type(exc).__name__}: {exc}"})

    def _static(self, path: str) -> None:
        rel = path.lstrip("/") or "index.html"
        target = (WEB / rel).resolve()
        if WEB.resolve() not in target.parents and target != WEB.resolve() or not target.is_file():
            target = WEB / "index.html"
        data = target.read_bytes()
        if target.name == "index.html":
            data = data.replace(b"__STUMF_TOKEN__", STATE.token.encode())
        ctype = STATIC_TYPES.get(target.suffix.lower()) or mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        csp = ("default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self'; "
               "connect-src 'self'; frame-ancestors 'none'")
        self._send(200, data, ctype, {"Content-Security-Policy": csp})


def serve(port: int = 0) -> ThreadingHTTPServer:
    httpd = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    httpd.daemon_threads = True
    threading.Thread(target=httpd.serve_forever, daemon=True, name="stumf-http").start()
    return httpd


from . import server_extras  # noqa: E402,F401  (registers the 1.9.0 routes)
