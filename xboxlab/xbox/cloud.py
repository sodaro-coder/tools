"""GTA VI Story Mode saves in Xbox cloud storage (Connected Storage), through the Xbox app's own sign-in.

EXPERIMENTAL and Windows-only. Requests to Xbox Live are signed by broker.ps1 running inside the Xbox app's package,
so STUMF never sees a password or token. Uploads go straight to the one-time Azure upload address the service hands
out for each new file. Every send is guarded: the cloud save must be unchanged since it was downloaded, the account's
save lock is held for the whole send, and every file is read back and compared before the send counts as done.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import secrets
import struct
import subprocess
import sys
import tempfile
import time
import urllib.request
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Protocol
from urllib.parse import quote, urlencode, urlsplit, urlunsplit

GTA6_TITLE_ID = "2035456122"
GTA6_SCID = "00000000-0000-0000-0000-00007952987a"
GTA6_PFN = "RockstarGamesInc.28872443D20A7_k2ss7vbb13xte"
STORAGE = "https://titlestorage.xboxlive.com/connectedstorage/users/xuid({xuid})/scids/{scid}"
TITLEHUB = "https://titlehub.xboxlive.com/users/xuid({xuid})/titles/titleid({title})/decoration/scid,detail"
SAVE_SUFFIX = ",savedgame"
SLOT_RE = re.compile(r"^SARC\d{4}$", re.I)
BLOCK_SIZE = 4 * 1024 * 1024
MAX_DOWNLOAD = 64 * 1024 * 1024
HERE = Path(__file__).resolve().parent


class CloudError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


@dataclass
class Reply:
    status: int
    headers: dict[str, str]
    body: bytes

    def json(self):
        return json.loads(self.body or b"{}")


class Transport(Protocol):
    xuid: str
    gamertag: str

    def signed(self, method: str, url: str, headers: dict[str, str], body: bytes | None = None) -> Reply: ...

    def blob_put(self, url: str, data: bytes, headers: dict[str, str]) -> int: ...

    def close(self) -> None: ...


# ------------------------------------------------------------------------------------------------ Windows broker
class BrokerTransport:
    """Starts broker.ps1 inside the Xbox app package and talks to it over a private named pipe."""

    def __init__(self, timeout: float = 45.0) -> None:
        if sys.platform != "win32":
            raise CloudError("windows_only", "Xbox cloud sync needs Windows with the Xbox app installed and signed in.")
        self.pipe_name = "STUMF-Xbox-" + secrets.token_hex(16)
        state_dir = Path(tempfile.mkdtemp(prefix="stumf-xbox-"))
        self.state_file = state_dir / "state.json"
        launcher = HERE / "launch.ps1"
        powershell = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
        subprocess.Popen([str(powershell), "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                          "-WindowStyle", "Hidden", "-File", str(launcher), "-PipeName", self.pipe_name,
                          "-StateFile", str(self.state_file)], creationflags=0x08000000)
        deadline = time.monotonic() + timeout
        state: dict = {}
        while time.monotonic() < deadline:
            try:
                state = json.loads(self.state_file.read_text(encoding="utf-8-sig"))
            except (OSError, ValueError):
                state = {}
            if state.get("ready") or state.get("done"):
                break
            time.sleep(0.25)
        if not state.get("ready"):
            message = state.get("error") or "The Xbox app did not respond. Open the Xbox app, sign in, then try again."
            raise CloudError("signin_failed", message)
        self.xuid = str(state["xuid"])
        self.gamertag = str(state.get("gamertag") or "")
        self._pipe = open(r"\\.\pipe" + "\\" + self.pipe_name, "r+b", buffering=0)

    def _call(self, payload: dict) -> dict:
        self._pipe.write(json.dumps(payload).encode() + b"\n")
        line = bytearray()
        while not line.endswith(b"\n"):
            chunk = self._pipe.read(65536)
            if not chunk:
                raise CloudError("link_lost", "The connection to the Xbox app closed unexpectedly.")
            line += chunk
        return json.loads(line)

    def signed(self, method: str, url: str, headers: dict[str, str], body: bytes | None = None) -> Reply:
        reply = self._call({"op": "request", "method": method, "url": url, "headers": headers,
                            "body": base64.b64encode(body).decode() if body else ""})
        if "error" in reply:
            raise CloudError("request_refused", reply["error"])
        return Reply(int(reply["status"]), {k.lower(): v for k, v in (reply.get("headers") or {}).items()},
                     base64.b64decode(reply.get("body") or ""))

    def blob_put(self, url: str, data: bytes, headers: dict[str, str]) -> int:
        return _blob_put(url, data, headers)

    def close(self) -> None:
        try:
            self._call({"op": "close"})
        except Exception:
            pass
        try:
            self._pipe.close()
        except Exception:
            pass


def _blob_put(url: str, data: bytes, headers: dict[str, str]) -> int:
    parts = urlsplit(url)
    if parts.scheme != "https" or not (parts.hostname or "").endswith(".blob.core.windows.net"):
        raise CloudError("untrusted_upload", "The upload address is not a Microsoft storage address; nothing was sent.")
    request = urllib.request.Request(url, data=data, method="PUT", headers=headers)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(request, timeout=60) as response:
        return response.status


# ------------------------------------------------------------------------------------------------ storage client
def _atoms(manifest: dict) -> dict[str, str]:
    raw = manifest.get("atoms", manifest.get("Atoms"))
    if isinstance(raw, dict):
        return {str(k): str(v) for k, v in raw.items()}
    if isinstance(raw, list):
        return {str(a.get("name") or a.get("Name")): str(a.get("atom") or a.get("Atom")) for a in raw}
    raise CloudError("bad_manifest", "The cloud save's file list has an unknown shape.")


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


@dataclass
class CloudSave:
    name: str            # container file name, e.g. "SARC0003,savedGame"
    slot: str
    display: str
    modified: str
    size: int
    etag: str = ""

    def to_dict(self) -> dict:
        return {"name": self.name, "slot": self.slot, "display": self.display, "modified": self.modified,
                "size": self.size, "autosave": self.slot.upper() == "SARC0015"}


@dataclass
class Download:
    save: CloudSave
    etag: str
    manifest: dict
    files: dict[str, bytes] = field(default_factory=dict)


class XboxCloud:
    def __init__(self, transport: Transport, progress: Callable[[str], None] | None = None) -> None:
        self.t = transport
        self.progress = progress or (lambda _stage: None)
        self.scid, self.pfn = self._discover()
        self.root = STORAGE.format(xuid=transport.xuid, scid=self.scid)
        self.lock_id: str | None = None

    # -- plumbing
    def _discover(self) -> tuple[str, str]:
        try:
            reply = self.t.signed("GET", TITLEHUB.format(xuid=self.t.xuid, title=GTA6_TITLE_ID),
                                  {"x-xbl-contract-version": "2", "Accept-Language": "en-US"})
            if reply.status == 200:
                title = (reply.json().get("titles") or [{}])[0]
                scid = str(title.get("serviceConfigId") or GTA6_SCID).lower()
                pfn = str(title.get("pfn") or GTA6_PFN)
                if scid.endswith("7952987a"):
                    return scid, pfn
        except (CloudError, ValueError, IndexError, AttributeError):
            pass
        return GTA6_SCID, GTA6_PFN

    def _headers(self, extra: dict[str, str] | None = None, json_body: bool = False) -> dict[str, str]:
        headers = {"x-xbl-contract-version": "107", "x-xbl-pfn": self.pfn, "Accept": "application/json, */*",
                   "Accept-Language": "en-US",
                   "MS-CV": base64.b64encode(uuid.uuid4().bytes).decode().rstrip("=") + ".0"}
        if json_body:
            headers["Content-Type"] = "application/json"
        if self.lock_id:
            headers["x-xbl-lock-ext"] = self.lock_id
        headers.update(extra or {})
        return headers

    def _call(self, method: str, suffix: str = "", body: dict | None = None, expected=(200,),
              extra: dict[str, str] | None = None) -> Reply:
        payload = json.dumps(body, separators=(",", ":")).encode() if body is not None else None
        reply = self.t.signed(method, self.root + suffix, self._headers(extra, payload is not None), payload)
        if reply.status not in expected:
            raise CloudError("http_" + str(reply.status),
                             f"Xbox cloud storage answered HTTP {reply.status} to {method} {suffix.split('?')[0] or '/'}.")
        return reply

    # -- reading
    def list_saves(self) -> list[CloudSave]:
        saves: list[CloudSave] = []
        token = None
        for _ in range(100):
            query = {"maxItems": "100"}
            if token:
                query["continuationToken"] = token
            page = self._call("GET", "?" + urlencode(query)).json()
            for blob in page.get("blobs") or []:
                name = str(blob.get("fileName") or "")
                base = name[:-len(SAVE_SUFFIX)] if name.lower().endswith(SAVE_SUFFIX) else name
                if not SLOT_RE.match(base):
                    continue
                saves.append(CloudSave(name, base.upper(), str(blob.get("displayName") or base),
                                       str(blob.get("clientFileTime") or ""), int(blob.get("size") or 0),
                                       str(blob.get("etag") or "")))
            token = (page.get("pagingInfo") or {}).get("continuationToken")
            if not token:
                break
        return sorted(saves, key=lambda s: s.slot)

    def manifest(self, name: str) -> tuple[dict, str]:
        reply = self._call("GET", "/" + quote(name, safe=",._-"))
        return reply.json(), reply.headers.get("etag", "")

    def download(self, save: CloudSave) -> Download:
        self.progress("Reading the save's file list")
        manifest, etag = self.manifest(save.name)
        result = Download(save, etag, manifest)
        for atom_name, atom_id in _atoms(manifest).items():
            self.progress(f"Downloading {atom_name}")
            ident = atom_id if "," in atom_id else atom_id + ",binary"
            body = self._call("GET", "/" + quote(ident, safe=",-")).body
            if len(body) > MAX_DOWNLOAD:
                raise CloudError("too_big", "A cloud file is larger than any GTA VI save.")
            result.files[atom_name] = body
        if "Save Game Data" not in result.files:
            raise CloudError("not_a_save", "This cloud entry has no 'Save Game Data' file.")
        return result

    # -- writing
    def _lock(self) -> None:
        self.lock_id = base64.b64encode(uuid.uuid4().bytes).decode()
        try:
            self._call("PUT", "/lock?" + urlencode({"friendlyName": "STUMF Mods for Xbox"}), expected=(200, 201),
                       extra={"x-xbl-lock-ver": "1"})
        except CloudError:
            self.lock_id = None
            raise

    def _unlock(self, uploaded: bool) -> None:
        if not self.lock_id:
            return
        try:
            self._call("DELETE", "/lock?newSavesUploaded=" + ("true" if uploaded else "false"), expected=(200, 204))
        finally:
            self.lock_id = None

    def _upload_file(self, atom: str, data: bytes) -> None:
        reply = self._call("POST", "/atoms/" + atom, body={"size": len(data)}, expected=(200, 201))
        payload = reply.json()
        uri = payload.get("blobUri") or payload.get("BlobUri")
        if not isinstance(uri, str):
            raise CloudError("no_upload_address", "Xbox cloud storage gave no upload address.")
        ids = []
        for index, offset in enumerate(range(0, len(data), BLOCK_SIZE)):
            block_id = base64.b64encode(struct.pack("<I", index)).decode()
            ids.append(block_id)
            parts = urlsplit(uri)
            query = parts.query + ("&" if parts.query else "") + urlencode({"comp": "block", "blockid": block_id})
            status = self.t.blob_put(urlunsplit((parts.scheme, parts.netloc, parts.path, query, "")),
                                     data[offset:offset + BLOCK_SIZE],
                                     {"Content-Type": "application/octet-stream", "x-ms-blob-type": "BlockBlob"})
            if status not in (200, 201):
                raise CloudError("upload_failed", f"Upload block {index} was refused (HTTP {status}).")
        self._call("POST", f"/atoms/{atom}?commit=true", body={"blockIds": ids, "size": len(data)},
                   expected=(200, 201, 204))

    def upload(self, original: Download, files: dict[str, bytes]) -> dict:
        """Replace the files of a downloaded save. Refuses if the cloud copy changed since `original` was read."""
        unknown = set(files) - set(_atoms(original.manifest))
        if unknown:
            raise CloudError("unknown_file", "Only files the cloud save already has can be replaced.")
        self.progress("Locking your GTA VI cloud saves")
        self._lock()
        uploaded = False
        try:
            current, etag = self.manifest(original.save.name)
            if etag != original.etag or _atoms(current) != _atoms(original.manifest):
                raise CloudError("cloud_changed", "The cloud save changed after you downloaded it. Download it again "
                                                  "and redo your edits; nothing was sent.")
            new_ids = {}
            for atom_name, data in files.items():
                atom = str(uuid.uuid4()).upper()
                self.progress(f"Uploading {atom_name}")
                self._upload_file(atom, data)
                new_ids[atom_name] = atom
            uploaded = True
            atoms = {n: new_ids.get(n, a.split(",")[0]) for n, a in _atoms(current).items()}
            name = original.save.name
            base = name[:-len(SAVE_SUFFIX)] if name.lower().endswith(SAVE_SUFFIX) else name
            query = urlencode({"clientFileTime": datetime.now(timezone.utc).isoformat(),
                               "displayName": original.save.display})
            self.progress("Pointing the save at the new files")
            self._call("PUT", "/savedgames/" + quote(base, safe="") + "?" + query,
                       body={"atoms": [{"name": n, "atom": a} for n, a in atoms.items()]},
                       expected=(200, 201, 204), extra={"If-Match": etag})
            self.progress("Reading the save back to verify it")
            after, _ = self.manifest(name)
            expected = {n: files.get(n, original.files.get(n, b"")) for n in atoms}
            for atom_name, atom_id in _atoms(after).items():
                ident = atom_id if "," in atom_id else atom_id + ",binary"
                body = self._call("GET", "/" + quote(ident, safe=",-")).body
                if _sha(body) != _sha(expected[atom_name]):
                    raise CloudError("verify_failed", f"Read-back of {atom_name} did not match what was sent.")
            return {"verified": True, "files": sorted(files), "slot": original.save.slot}
        finally:
            try:
                self._unlock(uploaded)
            except CloudError:
                pass
