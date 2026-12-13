"""Offline name resolution for GTA VI save hashes.

The bundled table is generated from the MIT-licensed gta6-hash-database (see data/NAMES-LICENSE.txt) by
scripts/build_names.py. Lookups never touch the network.
"""
from __future__ import annotations

import gzip
import json
from functools import lru_cache
from pathlib import Path

M32 = 0xFFFFFFFF
_DATA = Path(__file__).resolve().parents[1] / "data" / "names.json.gz"


def joaat(name: str) -> int:
    """Jenkins one-at-a-time over the lower-cased UTF-8 name, as the game hashes identifiers."""
    h = 0
    for byte in name.lower().encode("utf-8"):
        h = (h + byte) & M32
        h = (h + (h << 10)) & M32
        h ^= h >> 6
    h = (h + (h << 3)) & M32
    h ^= h >> 11
    return (h + (h << 15)) & M32


def joaat_exact(name: str) -> int:
    """Case-sensitive variant (JSON keys are hashed with their exact case)."""
    h = 0
    for byte in name.encode("utf-8"):
        h = (h + byte) & M32
        h = (h + (h << 10)) & M32
        h ^= h >> 6
    h = (h + (h << 3)) & M32
    h ^= h >> 11
    return (h + (h << 15)) & M32


@lru_cache(maxsize=1)
def _tables() -> dict[str, dict[str, list[str]]]:
    try:
        return json.loads(gzip.decompress(_DATA.read_bytes()))["tables"]
    except (OSError, ValueError, KeyError):
        return {}


def _norm(value: int | str) -> str:
    if isinstance(value, int):
        return f"{value & M32:08x}"
    text = value.strip().lower()
    if text.startswith("$0x"):
        text = text[3:]
    elif text.startswith("0x"):
        text = text[2:]
    return text.zfill(8)


# Names STUMF relies on that the public table may not list yet.
_EXTRA = {name: label for name, label in (
    ("wallet", "Wallet"), ("character", "Character"), ("bank_checking", "BuckMe checking"),
    ("bank_savings", "Family Savings"), ("property_storage", "Safehouse stash"))}


def lookup(value: int | str, *tables: str) -> tuple[str, str] | None:
    """(name, in-game label) for a hash, searching the given tables (all when none are given)."""
    key = _norm(value)
    data = _tables()
    extra = _extra_hashes().get(key)
    if extra and (not tables or "items" in tables):
        return extra
    for table in tables or tuple(data):
        found = data.get(table, {}).get(key)
        if found:
            return found[0], (found[1] if len(found) > 1 else "")
    return None


def name(value: int | str, *tables: str) -> str:
    found = lookup(value, *tables)
    return found[0] if found else f"0x{_norm(value)}"


def label(value: int | str, *tables: str) -> str:
    """The friendliest text: in-game label, else the internal name, else the hash."""
    found = lookup(value, *tables)
    if not found:
        return f"0x{_norm(value)}"
    return found[1] or found[0].replace("_", " ")


def key_name(key: str) -> str:
    """A JSON key such as "$0x80cbcb44" as a readable name when known."""
    if key.startswith("$0x") and len(key) == 11:
        return name(key, "keys", "sections")
    return key


@lru_cache(maxsize=1)
def _extra_hashes() -> dict[str, tuple[str, str]]:
    return {f"{joaat(n):08x}": (n, label) for n, label in _EXTRA.items()}


@lru_cache(maxsize=64)
def hashes_matching(text: str, limit: int = 5000) -> frozenset[int]:
    """Hashes whose known name or label contains `text` (for searching values by name)."""
    needle = text.lower()
    found: set[int] = set()
    if len(needle) < 3:
        return frozenset()
    for table in _tables().values():
        for key, entry in table.items():
            if needle in entry[0].lower() or (len(entry) > 1 and needle in entry[1].lower()):
                found.add(int(key, 16))
                if len(found) >= limit:
                    return frozenset(found)
    return frozenset(found)


def stats() -> int:
    return sum(len(t) for t in _tables().values())
