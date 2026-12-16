"""Save Vault index helpers for verified local backups."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .core import verify_backup


def discover_backups(root: Path, max_entries: int = 5000) -> list[dict[str, Any]]:
    """Find manifest-backed backups without following symlinks or scanning outside root."""
    root = root.expanduser().resolve(strict=True)
    if not root.is_dir():
        raise ValueError("Backup location must be a directory.")
    results: list[dict[str, Any]] = []
    for manifest_path in root.rglob("manifest.json"):
        if len(results) >= max_entries:
            break
        if manifest_path.is_symlink() or not manifest_path.is_file():
            continue
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            if not isinstance(manifest, dict):
                continue
            filename = manifest.get("backup_file")
            if not isinstance(filename, str) or Path(filename).name != filename:
                continue
            backup = manifest_path.parent / filename
            if backup.is_symlink() or not backup.is_file():
                continue
            evidence = verify_backup(backup)
            results.append({
                "path": str(backup.resolve()),
                "created_utc": evidence.get("created_utc") or "",
                "original_name": evidence.get("original_name") or filename,
                "size_bytes": evidence.get("actual_size", 0),
                "valid": bool(evidence.get("valid")),
                "sha256": evidence.get("actual_sha256", ""),
            })
        except (OSError, ValueError, json.JSONDecodeError):
            continue
    return sorted(results, key=lambda item: item["created_utc"], reverse=True)
