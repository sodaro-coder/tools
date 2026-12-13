"""Local, read-only triage for user-provided GTA VI research files.

This module does not decrypt, unpack protected archives, patch executables, or
modify source files. It inventories accessible files and extracts printable
strings for human review.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

MAX_FILE_BYTES = 128 * 1024 * 1024
MAX_FILES = 20000
MAX_TOTAL_BYTES = 512 * 1024 * 1024
MIN_STRING_LENGTH = 5
PATTERNS = {
    "market_economy": re.compile(r"\b(stock|shares?|equity|crypto|cryptocurrency|market|exchange|ticker|portfolio|broker|investment|dividend)\b", re.I),
    "phone_apps": re.compile(r"\b(phone|app|application|browser|internet|social|banking|email|messages?|contacts?|camera|maps?|navigation)\b", re.I),
    "abilities": re.compile(r"\b(ability|skill|perk|stamina|strength|stealth|special|trait|upgrade|unlock|cooldown)\b", re.I),
    "economy": re.compile(r"\b(cash|money|wallet|bank|balance|currency|price|purchase|sell|buy|reward|payout|account)\b", re.I),
    "world_flags": re.compile(r"\b(unlock|flag|mission|event|encounter|collectible|hidden|secret|ambient|activity|property|garage)\b", re.I),
}
ASCII_RUN = re.compile(rb"[\x20-\x7e]{5,}")
UTF16_RUN = re.compile(rb"(?:[\x20-\x7e]\x00){5,}")


def _strings(data: bytes):
    for match in ASCII_RUN.finditer(data):
        yield match.start(), match.group().decode("ascii", errors="ignore"), "ascii"
    for match in UTF16_RUN.finditer(data):
        try:
            value = match.group().decode("utf-16le", errors="ignore")
        except UnicodeDecodeError:
            continue
        if len(value) >= MIN_STRING_LENGTH:
            yield match.start(), value, "utf-16le"


def scan_research_files(root: Path, max_files: int = MAX_FILES,
                        max_file_bytes: int = MAX_FILE_BYTES,
                        max_total_bytes: int = MAX_TOTAL_BYTES) -> dict[str, Any]:
    """Read-only scan of an explicitly selected directory of accessible files."""
    root = root.expanduser()
    if root.is_symlink():
        raise ValueError("Research root cannot be a symbolic link.")
    root = root.resolve(strict=True)
    if not root.is_dir():
        raise ValueError("Research root must be a directory.")
    if not 1 <= max_files <= MAX_FILES:
        raise ValueError(f"max_files must be between 1 and {MAX_FILES}.")
    if not 1 <= max_file_bytes <= MAX_FILE_BYTES:
        raise ValueError(f"max_file_bytes must be between 1 and {MAX_FILE_BYTES}.")
    if not 1 <= max_total_bytes <= MAX_TOTAL_BYTES:
        raise ValueError(f"max_total_bytes must be between 1 and {MAX_TOTAL_BYTES}.")

    files: list[dict[str, Any]] = []
    findings: list[dict[str, Any]] = []
    skipped = 0
    total_bytes = 0
    for path in root.rglob("*"):
        if len(files) >= max_files:
            skipped += 1
            continue
        try:
            if path.is_symlink() or not path.is_file():
                continue
            size = path.stat().st_size
            if size > max_file_bytes or total_bytes + size > max_total_bytes:
                skipped += 1
                continue
            total_bytes += size
            digest = hashlib.sha256()
            chunks: list[bytes] = []
            with path.open("rb") as stream:
                while True:
                    chunk = stream.read(1024 * 1024)
                    if not chunk:
                        break
                    digest.update(chunk)
                    chunks.append(chunk)
            data = b"".join(chunks)
            files.append({
                "path": str(path.relative_to(root)),
                "size_bytes": size,
                "sha256": digest.hexdigest(),
                "extension": path.suffix.lower(),
            })
            for offset, value, encoding in _strings(data):
                for category, pattern in PATTERNS.items():
                    if pattern.search(value):
                        findings.append({
                            "file": str(path.relative_to(root)),
                            "offset": offset,
                            "encoding": encoding,
                            "category": category,
                            "evidence": value[:240],
                        })
        except (OSError, PermissionError):
            skipped += 1

    return {
        "schema_version": 1,
        "root": str(root),
        "files_scanned": len(files),
        "findings_count": len(findings),
        "skipped_count": skipped,
        "bytes_scanned": total_bytes,
        "limits": {"max_files": max_files, "max_file_bytes": max_file_bytes, "max_total_bytes": max_total_bytes},
        "files": files,
        "findings": findings,
        "limitations": [
            "Only files readable in their current, accessible form are scanned.",
            "No proprietary archive extraction, decryption, executable patching or save modification is performed.",
            "The default scan is capped at 20,000 files, 128 MiB per file and 512 MiB total to protect low-memory computers.",
            "Keyword matches are leads, not proof that a feature exists or is usable in-game.",
            "A negative scan does not prove a feature is absent; strings may be encoded, generated or stored elsewhere."
        ]
    }


def write_scan_report(report: dict[str, Any], destination: Path) -> Path:
    """Write a new JSON report without overwriting an existing report."""
    destination = destination.expanduser()
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2, ensure_ascii=False)
        stream.write("\n")
    return destination.resolve()
