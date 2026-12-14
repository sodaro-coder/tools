"""Put the originals back: restore an Xbox cloud save to the copy STUMF pulled before a send.

EXPERIMENTAL and synthetic-tested only, like the rest of the Xbox cloud flow: it has never run against a real Xbox.

Every pull already backs each cloud file up to the Save Vault. A restore point records which vault backups belong to
one pull of one slot (with their SHA-256), and every send made from that pull is noted on it. Restoring re-checks the
backups against their fingerprints, pulls the slot as it is now and backs that up as a new restore point (so a restore
can itself be undone), then sends the original files with the same guarded upload as any send: the account's save
lock, the unchanged-since-download check, and a read-back of every file.

A restore point only restores to the Xbox account it was pulled from. The account is stored as a salted one-way
fingerprint on this PC, never as the account's id.
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from ..core import backup_bytes, verify_backup
from .cloud import CloudError, CloudSave, XboxCloud, _atoms

FOLDER = "cloud-originals"
ID_RE = re.compile(r"^[0-9TZ_]+-SARC\d{4}(-[a-z]+)?$")


def account_tag(xuid: str) -> str:
    """A one-way tag for an account, so restore points can't be sent to another account. Not reversible to the id."""
    return hashlib.sha256(f"stumf-restore-point:{xuid}".encode()).hexdigest()[:20]


def _folder(vault_root: Path) -> Path:
    path = Path(vault_root).expanduser() / FOLDER
    path.mkdir(parents=True, exist_ok=True)
    return path


def _path(vault_root: Path, point_id: str) -> Path:
    if not ID_RE.match(point_id or ""):
        raise CloudError("bad_point", "Unknown restore point.")
    return _folder(vault_root) / f"{point_id}.json"


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def record(vault_root: Path, save: CloudSave, files: dict[str, bytes], account: str, kind: str = "pull",
           backups: dict[str, Path] | None = None) -> dict:
    """Back up a slot's files (unless already backed up) and write a restore point for them."""
    backups = dict(backups or {})
    for filename, data in files.items():
        if filename not in backups:
            note = "Xbox cloud download" if kind == "pull" else "Xbox cloud, before a restore"
            backups[filename] = backup_bytes(data, f"{save.slot} {filename}", vault_root, note=f"{note} {save.slot}")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    point_id = f"{stamp}-{save.slot}" + ("" if kind == "pull" else f"-{kind}")
    entry = {"schema": 1, "id": point_id, "kind": kind, "slot": save.slot, "name": save.name, "display": save.display,
             "pulledUtc": datetime.now(timezone.utc).isoformat(), "account": account_tag(account),
             "files": {n: {"backup": str(Path(backups[n]).resolve()), "sha256": _sha(d), "size": len(d)}
                       for n, d in files.items()},
             "sends": []}
    _path(vault_root, point_id).write_text(json.dumps(entry, indent=2), encoding="utf-8")
    return entry


def mark_sent(vault_root: Path, point_id: str, files: dict[str, bytes]) -> None:
    """Note on a restore point that a send replaced the copy it holds."""
    path = _path(vault_root, point_id)
    entry = json.loads(path.read_text(encoding="utf-8"))
    entry.setdefault("sends", []).append({"at": datetime.now(timezone.utc).isoformat(),
                                          "sha256": {n: _sha(d) for n, d in files.items()}})
    path.write_text(json.dumps(entry, indent=2), encoding="utf-8")


def _load(vault_root: Path, point_id: str) -> dict:
    try:
        return json.loads(_path(vault_root, point_id).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise CloudError("bad_point", "That restore point is missing or unreadable.") from None


def _verified(entry: dict) -> bool:
    for info in entry.get("files", {}).values():
        try:
            evidence = verify_backup(Path(info["backup"]))
        except (OSError, ValueError, KeyError):
            return False
        if not evidence["valid"] or evidence["actual_sha256"] != info.get("sha256"):
            return False
    return bool(entry.get("files"))


def points(vault_root: Path, slot: str | None = None, account: str | None = None) -> list[dict]:
    """Restore points, newest first. `sentOver` marks a copy a STUMF send replaced (the one to put back after a send);
    `stumfEdit` marks a pull whose files are exactly what STUMF sent (an edited copy, not an original)."""
    folder = _folder(vault_root)
    entries = []
    for path in sorted(folder.glob("*.json"), reverse=True)[:500]:
        try:
            entry = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(entry, dict) or not ID_RE.match(str(entry.get("id", ""))):
            continue
        if slot and entry.get("slot") != slot:
            continue
        entries.append(entry)
    sent = set()
    for entry in entries:
        for send in entry.get("sends", []):
            sent.add(tuple(sorted(send.get("sha256", {}).items())))
    tag = account_tag(account) if account else None
    out = []
    for entry in entries:
        hashes = tuple(sorted((n, f["sha256"]) for n, f in entry["files"].items()))
        out.append({"id": entry["id"], "kind": entry.get("kind", "pull"), "slot": entry["slot"],
                    "display": entry.get("display", ""), "pulledUtc": entry.get("pulledUtc", ""),
                    "files": sorted(entry["files"]), "size": sum(f["size"] for f in entry["files"].values()),
                    "sentOver": bool(entry.get("sends")),
                    "lastSend": (entry.get("sends") or [{}])[-1].get("at", ""),
                    "stumfEdit": hashes in sent, "verified": _verified(entry),
                    "thisAccount": None if tag is None else entry.get("account") == tag})
    return out


def original_files(vault_root: Path, point_id: str) -> tuple[dict, dict[str, bytes]]:
    """A restore point and its files, each re-checked against its vault fingerprint."""
    entry = _load(vault_root, point_id)
    files = {}
    for name, info in entry.get("files", {}).items():
        path = Path(info["backup"])
        try:
            evidence = verify_backup(path)
        except (OSError, ValueError):
            raise CloudError("backup_damaged", f"The vault backup of {name} is missing; nothing was sent.") from None
        if not evidence["valid"] or evidence["actual_sha256"] != info["sha256"]:
            raise CloudError("backup_damaged", f"The vault backup of {name} failed its integrity check; nothing was sent.")
        data = path.read_bytes()
        if _sha(data) != info["sha256"]:
            raise CloudError("backup_damaged", f"The vault backup of {name} changed while reading; nothing was sent.")
        files[name] = data
    if "Save Game Data" not in files:
        raise CloudError("backup_damaged", "That restore point has no Save Game Data; nothing was sent.")
    return entry, files


def restore(cloud: XboxCloud, vault_root: Path, point_id: str, account: str,
            progress: Callable[[str], None] | None = None) -> dict:
    """Send a restore point's files back to its slot, through the guarded upload."""
    say = progress or (lambda _s: None)
    say("Checking the originals in your vault")
    entry, files = original_files(vault_root, point_id)
    if entry.get("account") != account_tag(account):
        raise CloudError("other_account", "That backup was pulled from a different Xbox account; nothing was sent.")
    say("Finding the save in your cloud storage")
    save = next((s for s in cloud.list_saves() if s.name == entry["name"]), None)
    if save is None:
        raise CloudError("not_found", f"{entry['slot']} is no longer in your Xbox cloud storage, so there's nothing to "
                                      "put the originals back into. Save to that slot in game first.")
    current = cloud.download(save)
    unknown = set(files) - set(_atoms(current.manifest))
    if unknown:
        raise CloudError("unknown_file", "The cloud save's files changed shape since the backup; nothing was sent.")
    if all(current.files.get(n) == d for n, d in files.items()):
        return {"verified": True, "already": True, "slot": save.slot, "restoredFrom": point_id}
    say("Backing up what's in the cloud now")
    before = record(vault_root, save, current.files, account, kind="before")
    result = cloud.upload(current, files)
    mark_sent(vault_root, before["id"], files)
    return {**result, "already": False, "restoredFrom": point_id, "backupPoint": before["id"]}
