"""Safe, local-only file inspection primitives."""
from __future__ import annotations

import hashlib
import json
import os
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
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


def inspect_file(path: Path, preview_bytes: int = 256) -> FileReport:
    path = path.expanduser().resolve(strict=True)
    if not path.is_file():
        raise ValueError(f"Not a regular file: {path}")
    stat = path.stat()
    with path.open("rb") as stream:
        preview = stream.read(preview_bytes)
    modified = datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat()
    return FileReport(str(path), stat.st_size, modified, sha256_file(path), preview.hex(" "))


def create_backup(source: Path, backup_root: Path) -> Path:
    """Copy a file into a timestamped backup folder; never alters the source."""
    source = source.expanduser().resolve(strict=True)
    if not source.is_file():
        raise ValueError(f"Not a regular file: {source}")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    target_dir = backup_root.expanduser().resolve() / stamp
    target_dir.mkdir(parents=True, exist_ok=False)
    target = target_dir / source.name
    shutil.copy2(source, target)
    if sha256_file(source) != sha256_file(target):
        target.unlink(missing_ok=True)
        raise IOError("Backup verification failed; copied file hash differs")
    return target


def compare_files(left: Path, right: Path, chunk_size: int = 1024 * 1024) -> dict[str, Any]:
    """Compare files in bounded memory; safe for large console save containers."""
    left = left.expanduser().resolve(strict=True)
    right = right.expanduser().resolve(strict=True)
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
            for index in range(overlap):
                if a_chunk[index] != b_chunk[index]:
                    different_count += 1
                    if len(first_offsets) < 100:
                        first_offsets.append(offset + index)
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


def parse_json_file(path: Path) -> Any:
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
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def list_files(root: Path) -> list[Path]:
    root = root.expanduser().resolve(strict=True)
    if not root.is_dir():
        raise ValueError(f"Not a directory: {root}")
    return sorted(p for p in root.rglob("*") if p.is_file() and not p.is_symlink())
