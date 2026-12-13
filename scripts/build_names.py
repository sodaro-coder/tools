"""Rebuild xboxlab/data/names.json.gz from a checkout of the MIT-licensed gta6-hash-database.

Usage: python scripts/build_names.py PATH/TO/gta6-hash-database
"""
from __future__ import annotations

import csv
import gzip
import json
import sys
from pathlib import Path

TABLES = {
    "keys": "data/save/json_keys.tsv",
    "sections": "data/save/sections.tsv",
    "items": "data/save/items.tsv",
    "slots": "data/save/slots.tsv",
    "stat_bases": "data/save/stat_bases.tsv",
    "stat_qualifiers": "data/save/stat_qualifiers.tsv",
    "stat_owners": "data/save/stat_owners.tsv",
    "missions": "data/save/missions_and_tasks.tsv",
    "collectibles": "data/save/collectibles.tsv",
}


def main(root: Path) -> None:
    out: dict[str, dict[str, list[str]]] = {}
    for table, rel in TABLES.items():
        rows: dict[str, list[str]] = {}
        with (root / rel).open(encoding="utf-8", newline="") as stream:
            for row in csv.DictReader(stream, delimiter="\t"):
                h = (row.get("hash") or "").strip().lower()
                name = (row.get("name") or "").strip()
                if len(h) == 8 and name:
                    label = (row.get("game_label") or "").strip()
                    rows[h] = [name, label] if label else [name]
        out[table] = rows
    target = Path(__file__).resolve().parents[1] / "xboxlab" / "data" / "names.json.gz"
    payload = json.dumps({"source": "https://github.com/NotHGM/gta6-hash-database (MIT)", "tables": out},
                         separators=(",", ":"), ensure_ascii=False).encode()
    target.write_bytes(gzip.compress(payload, 9, mtime=0))
    print(target, len(payload), "bytes raw", sum(len(v) for v in out.values()), "names")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
