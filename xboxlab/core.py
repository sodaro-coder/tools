"""Safe, local-only file inspection and save-vault primitives."""
from __future__ import annotations

import hashlib
import json
import shutil
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class FileReport:
    path: str
    size: int
    modified_utc: str
    sha256: str
    first_bytes_hex: str


def sha256_file(path: Path, chunk_size: int = 1024 * 1024) -> str:
    if chunk_size < 1:
        raise ValueError("chunk_size must be positive.")
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


def inspect_file(path: Path, preview_bytes: int = 256) -> FileReport:
    path = path.expanduser()
    if path.is_symlink():
        raise ValueError("Symbolic links are not accepted as file inputs.")
    path = path.resolve(strict=True)
    if not path.is_file():
        raise ValueError(f"Not a regular file: {path}")
    stat = path.stat()
    with path.open("rb") as stream:
        preview = stream.read(max(0, preview_bytes))
    modified = datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat()
    return FileReport(str(path), stat.st_size, modified, sha256_file(path), preview.hex(" "))


def _new_backup_dir(backup_root: Path) -> Path:
    """A fresh timestamped folder for one backup. Two backups in the same clock tick (Windows' clock can tick only
    every 15 ms, and an Xbox pull backs up two files back to back) get a numbered folder instead of failing."""
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    base = backup_root.expanduser().resolve()
    base.mkdir(parents=True, exist_ok=True)
    for n in range(1000):
        target_dir = base / (stamp if n == 0 else f"{stamp}-{n}")
        try:
            target_dir.mkdir(exist_ok=False)
            return target_dir
        except FileExistsError:
            continue
    raise FileExistsError(f"Too many backups at {stamp}.")


def create_backup(source: Path, backup_root: Path) -> Path:
    """Create a timestamped, hash-verified backup plus a portable JSON manifest."""
    source = source.expanduser()
    if source.is_symlink():
        raise ValueError("Symbolic links are not accepted as backup sources.")
    source = source.resolve(strict=True)
    if not source.is_file():
        raise ValueError(f"Not a regular file: {source}")
    before_hash = sha256_file(source)
    target_dir = _new_backup_dir(backup_root)
    target = target_dir / source.name
    try:
        shutil.copy2(source, target)
        after_hash = sha256_file(source)
        backup_hash = sha256_file(target)
        if before_hash != after_hash or before_hash != backup_hash:
            raise IOError("Backup verification failed: source changed during copy or copied hash differs.")
        manifest = {
            "schema_version": 1,
            "created_utc": datetime.now(timezone.utc).isoformat(),
            "original_name": source.name,
            "original_path": str(source),
            "size_bytes": target.stat().st_size,
            "sha256": backup_hash,
            "backup_file": target.name,
        }
        (target_dir / "manifest.json").write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        return target
    except Exception:
        shutil.rmtree(target_dir, ignore_errors=True)
        raise


def verify_backup(backup_path: Path) -> dict[str, Any]:
    """Verify a backup against its adjacent manifest and return the evidence."""
    backup_path = backup_path.expanduser()
    if backup_path.is_symlink():
        raise ValueError("Backup must not be a symbolic link.")
    backup_path = backup_path.resolve(strict=True)
    if not backup_path.is_file():
        raise ValueError("Backup must be a regular file.")
    manifest_path = backup_path.parent / "manifest.json"
    if manifest_path.is_symlink():
        raise ValueError("Backup manifest must not be a symbolic link.")
    if not manifest_path.is_file():
        raise ValueError("No manifest found beside this backup; it cannot be verified by the Save Vault.")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(manifest, dict):
        raise ValueError("Backup manifest is not readable.")
    if manifest.get("backup_file") != backup_path.name:
        raise ValueError("Manifest does not identify this backup file.")
    actual_hash = sha256_file(backup_path)
    expected_hash = manifest.get("sha256")
    actual_size = backup_path.stat().st_size
    valid = actual_hash == expected_hash and actual_size == manifest.get("size_bytes")
    return {
        "valid": valid,
        "path": str(backup_path),
        "expected_sha256": expected_hash,
        "actual_sha256": actual_hash,
        "expected_size": manifest.get("size_bytes"),
        "actual_size": actual_size,
        "created_utc": manifest.get("created_utc"),
        "original_name": manifest.get("original_name"),
    }


def restore_backup(backup_path: Path, destination: Path) -> Path:
    """Export a verified backup to a new path; never overwrite an existing file."""
    evidence = verify_backup(backup_path)
    if not evidence["valid"]:
        raise IOError("Backup failed integrity verification; refusing to export it.")
    destination = destination.expanduser()
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        raise FileExistsError(f"Destination already exists; refusing to overwrite: {destination}")
    created = False
    try:
        with backup_path.open("rb") as source_stream, destination.open("xb") as destination_stream:
            created = True
            shutil.copyfileobj(source_stream, destination_stream, length=1024 * 1024)
            destination_stream.flush()
        if sha256_file(destination) != evidence["actual_sha256"]:
            raise IOError("Export verification failed; copied file no longer matches the verified manifest hash.")
        return destination.resolve()
    except Exception:
        if created:
            destination.unlink(missing_ok=True)
        raise


def backup_bytes(data: bytes, name: str, backup_root: Path, note: str = "") -> Path:
    """Store in-memory data (for example a cloud download) as a verified Save Vault backup."""
    safe = "".join(ch if ch.isalnum() or ch in "._- " else "_" for ch in name).strip(" .") or "save.bin"
    target_dir = _new_backup_dir(backup_root)
    target = target_dir / safe
    try:
        with target.open("xb") as stream:
            stream.write(data)
        digest = sha256_file(target)
        if digest != hashlib.sha256(data).hexdigest():
            raise IOError("Backup verification failed.")
        manifest = {
            "schema_version": 1,
            "created_utc": datetime.now(timezone.utc).isoformat(),
            "original_name": safe,
            "original_path": note or "in-memory",
            "size_bytes": len(data),
            "sha256": digest,
            "backup_file": target.name,
        }
        (target_dir / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
        return target
    except Exception:
        shutil.rmtree(target_dir, ignore_errors=True)
        raise


def compare_files(left: Path, right: Path, chunk_size: int = 1024 * 1024) -> dict[str, Any]:
    """Compare files in bounded memory; safe for large console save containers."""
    left = left.expanduser()
    right = right.expanduser()
    if left.is_symlink() or right.is_symlink():
        raise ValueError("Symbolic links are not accepted as comparison inputs.")
    left = left.resolve(strict=True)
    right = right.resolve(strict=True)
    if not left.is_file() or not right.is_file():
        raise ValueError("Both comparison inputs must be regular files.")
    if chunk_size < 1:
        raise ValueError("chunk_size must be positive.")

    left_size, right_size = left.stat().st_size, right.stat().st_size
    first_offsets: list[int] = []
    different_count = 0
    offset = 0
    with left.open("rb") as a, right.open("rb") as b:
        while True:
            a_chunk, b_chunk = a.read(chunk_size), b.read(chunk_size)
            if not a_chunk and not b_chunk:
                break
            overlap = min(len(a_chunk), len(b_chunk))
            if a_chunk[:overlap] != b_chunk[:overlap]:
                # XOR the chunks as big integers: C-speed, then visit only the differing bytes.
                diff = (int.from_bytes(a_chunk[:overlap], "little") ^ int.from_bytes(b_chunk[:overlap], "little"))
                diff_bytes = diff.to_bytes(overlap, "little")
                different_count += overlap - diff_bytes.count(0)
                index = 0
                while len(first_offsets) < 100:
                    index = next((i for i in range(index, overlap) if diff_bytes[i]), -1)
                    if index < 0:
                        break
                    first_offsets.append(offset + index)
                    index += 1
            offset += overlap
    return {
        "left": str(left),
        "right": str(right),
        "left_size": left_size,
        "right_size": right_size,
        "same": left_size == right_size and different_count == 0,
        "different_byte_count_in_overlap": different_count,
        "first_different_offsets": first_offsets,
        "length_difference": left_size - right_size,
    }


def parse_json_file(path: Path, max_bytes: int = 64 * 1024 * 1024) -> Any:
    path = path.expanduser()
    if path.is_symlink():
        raise ValueError("Symbolic links are not accepted as JSON inputs.")
    path = path.resolve(strict=True)
    if not path.is_file():
        raise ValueError("JSON input must be a regular file.")
    if path.stat().st_size > max_bytes:
        raise ValueError(f"JSON file exceeds the {max_bytes // (1024 * 1024)} MiB safety limit.")
    with path.open("r", encoding="utf-8-sig") as stream:
        return json.load(stream)


def write_experiment(path: Path, record: dict[str, Any]) -> None:
    required = ("title", "hypothesis", "environment", "steps", "expected", "observed", "status")
    missing = [key for key in required if key not in record]
    if missing:
        raise ValueError("Missing experiment fields: " + ", ".join(missing))
    allowed = {"VERIFIED", "DOCUMENTED", "EXPERIMENTAL", "DISPROVED", "UNKNOWN"}
    if record["status"] not in allowed:
        raise ValueError(f"Invalid status: {record['status']}")
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = dict(record)
    payload.setdefault("created_utc", datetime.now(timezone.utc).isoformat())
    with path.open("x", encoding="utf-8") as stream:
        json.dump(payload, stream, indent=2, ensure_ascii=False)


def list_files(root: Path) -> list[Path]:
    root = root.expanduser().resolve(strict=True)
    if not root.is_dir():
        raise ValueError(f"Not a directory: {root}")
    return sorted(p for p in root.rglob("*") if p.is_file() and not p.is_symlink())
