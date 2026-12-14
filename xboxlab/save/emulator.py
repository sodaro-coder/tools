"""GTA VI story saves from VIctory and Whiplash, the PC ports of the Xbox Series build. EXPERIMENTAL: not tested on
either port yet.

Both ports keep the Xbox build's own saves, so a story save is the same ASAV container (version 2) STUMF already
reads. They store each Connected Storage container in an XGameSave-style folder tree (public notes, facts only):

    <data>/7952987A/saves/<user>/<scid>/<container>~<fnv>/v<N>/<blobs>

<container> is SARC0000 to SARC0015 for story saves (SARC0015 the Autosave); <fnv> is the 64-bit FNV-1a of the
container's exact name as 16 lower-case hex digits; v<N> is a version, and the highest one whose manifest reads is the
live one. Blob "0" is the Save Game Data, "1" the 296-byte Save Game Header, and "manifest" holds u32-length-prefixed
strings: the container's name, its display name, then the blob names. VIctory's F1 menu exports a save as a zip of
saves/ and storage/ and imports such a zip at the next start, replacing saves/ whole, so an import zip has to hold every
save the player keeps.

STUMF finds story saves in a file, a folder or a zip, opens one, and writes the edited save out as new files for the
player to put in place: never into the game's own folders. The output is the slot's folder with a new version, or, for
a VIctory export zip, the same zip with only that slot changed.
"""
from __future__ import annotations

import io
import os
import re
import struct
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

from . import container
from .container import SaveFormatError

SLOT_RE = re.compile(r"^SARC\d{4}$")
PATH_RE = re.compile(r"^(?P<prefix>(?:.*/)?)(?P<container>[^/~]+)~(?P<hash>[0-9a-fA-F]{16})/v(?P<version>\d+)/(?P<blob>[^/]+)$")
MAX_MEMBER = 64 * 1024 * 1024
MAX_MEMBERS = 50_000
MAX_DIRS = 20_000


def fnv1a64(name: str) -> str:
    """64-bit FNV-1a over the name's bytes, as 16 lower-case hex digits."""
    h = 0xCBF29CE484222325
    for byte in name.encode("utf-8"):
        h ^= byte
        h = (h * 0x100000001B3) & 0xFFFFFFFFFFFFFFFF
    return f"{h:016x}"


def parse_manifest(raw: bytes) -> list[str] | None:
    """The manifest's strings, or None when it doesn't read as u32-length-prefixed strings."""
    out: list[str] = []
    i = 0
    if not raw or len(raw) > 1 << 20:
        return None
    while i < len(raw):
        if i + 4 > len(raw):
            return None
        (n,) = struct.unpack_from("<I", raw, i)
        i += 4
        if n > len(raw) - i:
            return None
        try:
            out.append(raw[i:i + n].decode("utf-8"))
        except UnicodeDecodeError:
            return None
        i += n
    return out


def guess_platform(where: str) -> str:
    low = where.lower()
    if "whiplash" in low:
        return "Whiplash"
    if "victory" in low:
        return "VIctory"
    return "VIctory or Whiplash"


@dataclass
class PortSave:
    slot: str
    container_dir: str        # "<prefix><container>~<hash>" inside the zip or folder
    prefix: str
    version: int
    data: bytes
    header: bytes | None
    manifest: bytes | None
    display: str = ""
    manifest_ok: bool = False
    hash_ok: bool = False
    info: dict = field(default_factory=dict)

    def to_dict(self, index: int) -> dict:
        return {"index": index, "slot": self.slot, "display": self.display, "version": self.version,
                "autosave": self.slot == "SARC0015", "manifestOk": self.manifest_ok, "hashOk": self.hash_ok,
                "hasHeader": self.header is not None, "where": self.container_dir, "info": self.info}


@dataclass
class PortScan:
    source: str               # "zip", "folder" or "file"
    name: str
    platform: str
    victory_export: bool
    saves: list[PortSave]
    zip_bytes: bytes | None = None
    root: str = ""

    def to_dict(self) -> dict:
        return {"source": self.source, "name": self.name, "platform": self.platform,
                "victoryExport": self.victory_export, "saves": [s.to_dict(i) for i, s in enumerate(self.saves)]}


def _describe(data: bytes) -> dict:
    try:
        info = container.describe(data)
    except SaveFormatError as exc:
        return {"kind": "other", "problem": str(exc)}
    return {k: info.get(k) for k in ("kind", "platform", "version", "title", "slot", "completion", "savedAt",
                                     "headerOk", "problem") if k in info}


def _collect(entries: dict[tuple[str, str], dict[int, dict[str, object]]], read) -> list[PortSave]:
    """Pick each container's live version and read its blobs. `entries` maps (prefix, container~hash) to versions to
    blob names to a handle that `read` turns into bytes."""
    saves: list[PortSave] = []
    for (prefix, folder), versions in sorted(entries.items()):
        name, _, hash_hex = folder.partition("~")
        if not SLOT_RE.match(name):
            continue
        chosen = None
        for version in sorted(versions, reverse=True):
            blobs = versions[version]
            if "0" not in blobs:
                continue
            manifest = read(blobs["manifest"]) if "manifest" in blobs else None
            strings = parse_manifest(manifest) if manifest else None
            ok = bool(strings) and strings[0] == name
            if ok or chosen is None:
                chosen = (version, blobs, manifest, strings, ok)
            if ok:
                break
        if chosen is None:
            continue
        version, blobs, manifest, strings, ok = chosen
        data = read(blobs["0"])
        if data[:4] != b"ASAV":
            continue
        header = read(blobs["1"]) if "1" in blobs else None
        save = PortSave(name, prefix + folder, prefix, version, data, header, manifest,
                        display=(strings[1] if ok and len(strings) > 1 else name), manifest_ok=ok,
                        hash_ok=hash_hex.lower() == fnv1a64(name))
        save.info = _describe(data)
        saves.append(save)
    return saves


def scan_zip(raw: bytes, name: str = "save.zip") -> PortScan:
    try:
        archive = zipfile.ZipFile(io.BytesIO(raw))
    except zipfile.BadZipFile:
        raise SaveFormatError("bad_zip", "That zip file can't be read.") from None
    infos = archive.infolist()
    if len(infos) > MAX_MEMBERS:
        raise SaveFormatError("too_big", "That zip holds too many files to be a save export.")
    entries: dict[tuple[str, str], dict[int, dict[str, object]]] = {}
    tops = set()
    for info in infos:
        path = info.filename.replace("\\", "/")
        tops.add(path.split("/", 1)[0].lower())
        m = PATH_RE.match(path)
        if not m or info.is_dir():
            continue
        key = (m.group("prefix"), f"{m.group('container')}~{m.group('hash')}")
        entries.setdefault(key, {}).setdefault(int(m.group("version")), {})[m.group("blob")] = info

    def read(info: zipfile.ZipInfo) -> bytes:
        if info.file_size > MAX_MEMBER:
            raise SaveFormatError("too_big", "A file in that zip is larger than any GTA VI save.")
        with archive.open(info) as stream:
            data = stream.read(MAX_MEMBER + 1)
        if len(data) > MAX_MEMBER:
            raise SaveFormatError("too_big", "A file in that zip is larger than any GTA VI save.")
        return data

    saves = _collect(entries, read)
    victory_export = "saves" in tops
    platform = "VIctory" if victory_export and "whiplash" not in name.lower() else guess_platform(name)
    return PortScan("zip", name, platform, victory_export, saves, zip_bytes=raw)


def scan_folder(root: Path) -> PortScan:
    root = Path(root).expanduser()
    if root.is_symlink() or not root.is_dir():
        raise SaveFormatError("bad_folder", "Choose a folder.")
    root = root.resolve()
    entries: dict[tuple[str, str], dict[int, dict[str, object]]] = {}
    seen = 0
    for current, dirs, files in os.walk(root, followlinks=False):
        seen += 1
        if seen > MAX_DIRS:
            break
        dirs[:] = [d for d in dirs if not (Path(current) / d).is_symlink()]
        rel = Path(current).relative_to(root).as_posix()
        for f in files:
            path = (rel + "/" if rel != "." else "") + f
            m = PATH_RE.match(path)
            full = Path(current) / f
            if not m or full.is_symlink() or not full.is_file():
                continue
            key = (m.group("prefix"), f"{m.group('container')}~{m.group('hash')}")
            entries.setdefault(key, {}).setdefault(int(m.group("version")), {})[m.group("blob")] = full

    def read(path: Path) -> bytes:
        if path.stat().st_size > MAX_MEMBER:
            raise SaveFormatError("too_big", "A file there is larger than any GTA VI save.")
        return path.read_bytes()

    saves = _collect(entries, read)
    return PortScan("folder", root.name, guess_platform(str(root)), False, saves, root=str(root))


def scan_bytes(raw: bytes, name: str) -> PortScan:
    """A zip (VIctory export or a backup), or a single blob "0" / Save Game Data file."""
    if raw[:2] == b"PK":
        return scan_zip(raw, name)
    if raw[:4] == b"ASAV":
        info = _describe(raw)
        slot = str(info.get("slot") or "SARC0000")
        save = PortSave(slot if SLOT_RE.match(slot) else "SARC0000", "", "", 0, raw, None, None, display=slot,
                        info=info)
        return PortScan("file", name, guess_platform(name), False, [save])
    raise SaveFormatError("unknown_file", "That isn't a VIctory or Whiplash save, a VIctory export zip or a save folder.")


# ------------------------------------------------------------------------------------------------ writing back
def _new_version_files(save: PortSave, files: dict[str, bytes]) -> dict[str, bytes]:
    """The blobs of a new version of the slot: 0 (and 1 when the original had it) plus the same manifest."""
    folder = save.container_dir or f"{save.slot}~{fnv1a64(save.slot)}"
    base = f"{folder}/v{save.version + 1}/"
    out = {base + "0": files["Save Game Data"]}
    if save.header is not None and "Save Game Header" in files:
        out[base + "1"] = files["Save Game Header"]
    if save.manifest is not None:
        out[base + "manifest"] = save.manifest
    return out


def slot_zip(save: PortSave, files: dict[str, bytes]) -> bytes:
    """A zip of the slot's folder holding only the new version, to put in place of the slot's folder."""
    buffer = io.BytesIO()
    folder = save.container_dir or f"{save.slot}~{fnv1a64(save.slot)}"
    prefix_len = len(folder) - len(folder.rsplit("/", 1)[-1])
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for path, data in _new_version_files(save, files).items():
            archive.writestr(path[prefix_len:], data)
    return buffer.getvalue()


def import_zip(scan: PortScan, save: PortSave, files: dict[str, bytes]) -> bytes:
    """The original zip with only this slot changed: its old versions out, a new version in, everything else kept."""
    if scan.zip_bytes is None:
        raise SaveFormatError("no_zip", "This save didn't come from a zip, so there's no import zip to rebuild.")
    source = zipfile.ZipFile(io.BytesIO(scan.zip_bytes))
    folder = save.container_dir + "/"
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for info in source.infolist():
            path = info.filename.replace("\\", "/")
            if path.startswith(folder):
                continue
            if info.file_size > MAX_MEMBER:
                raise SaveFormatError("too_big", "A file in that zip is larger than expected.")
            archive.writestr(info, source.read(info))
        for path, data in _new_version_files(save, files).items():
            archive.writestr(path, data)
    return buffer.getvalue()
