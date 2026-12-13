"""Streaming lookup for user-downloaded GTA VI hash/name TSV databases."""
from __future__ import annotations

from pathlib import Path
from typing import Any


def search_tsv_database(path: Path, query: str, limit: int = 100) -> dict[str, Any]:
    """Search a TSV line-by-line so million-row datasets do not need RAM indexing."""
    path = path.expanduser()
    if path.is_symlink():
        raise ValueError("Database file cannot be a symbolic link.")
    path = path.resolve(strict=True)
    if not path.is_file() or path.suffix.lower() not in {".tsv", ".txt"}:
        raise ValueError("Choose a TSV or TXT hash database.")
    query = query.strip().casefold()
    if not query:
        raise ValueError("Enter a hash, identifier or search term.")
    if not 1 <= limit <= 500:
        raise ValueError("Result limit must be between 1 and 500.")

    matches: list[dict[str, Any]] = []
    scanned = 0
    with path.open("r", encoding="utf-8-sig", errors="replace") as stream:
        for line_number, line in enumerate(stream, 1):
            scanned += 1
            if query in line.casefold():
                fields = line.rstrip("\r\n").split("\t")
                matches.append({"line": line_number, "fields": fields, "raw": line.rstrip("\r\n")[:1200]})
                if len(matches) >= limit:
                    break
    return {
        "database": str(path),
        "query": query,
        "lines_scanned": scanned,
        "matches": matches,
        "truncated": len(matches) >= limit,
    }
