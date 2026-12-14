"""Find and change stats by their hashes, through the batched writer.

The stats section (0x0635cbd9) keeps each typed group as four parallel arrays (base-name index, qualifier index,
owner index, value) over three hash tables (bases, qualifiers, owners). A stat is named base.qualifier, for example
ownednow.dubsta_base_spec or currentlevel.muscle, and owner 0 is the game total, 1 Lucia and 2 Jason.
"""
from __future__ import annotations

import struct
from typing import Any

from . import names
from .editors import GROUP_TYPES, K_BASE, K_OWNER, K_QUAL, K_VALUE, T_BASES, T_OWNERS, T_QUALS, TYPE_RANGE
from .jsav import CODE_BLOCK, SEC_STATS, EditError, JsavDocument, _array_values

M32 = 0xFFFFFFFF


def _h(v: int | str) -> int:
    if isinstance(v, int):
        return v & M32
    return names.joaat(v) if v else 0


class StatTable:
    def __init__(self, doc: JsavDocument) -> None:
        self.doc = doc
        self.index = doc.index_of(SEC_STATS)
        try:
            self.root = doc.sections[self.index].json()[CODE_BLOCK][f"$0x{SEC_STATS:08x}"]
        except (KeyError, TypeError):
            raise EditError("stats_layout", "The stats section is not laid out as expected.") from None
        self.bases = [int(x) & M32 for x in (_array_values(self.root.get(T_BASES)) or [])]
        self.quals = [int(x) & M32 for x in (_array_values(self.root.get(T_QUALS)) or [])]
        self.owners = [int(x) & M32 for x in (_array_values(self.root.get(T_OWNERS)) or [])]
        self.rows: list[dict] = []
        for group, kind in GROUP_TYPES.items():
            block = self.root.get(group)
            if not isinstance(block, dict):
                continue
            arrays = [_array_values(block.get(k)) or [] for k in (K_BASE, K_QUAL, K_OWNER, K_VALUE)]
            wrapped = isinstance(block.get(K_VALUE), dict)
            for row in range(min(len(a) for a in arrays)):
                b, q, o, v = (a[row] for a in arrays)
                self.rows.append({
                    "group": group, "row": row, "kind": kind, "wrapped": wrapped, "value": v, "owner": int(o),
                    "base": self.bases[b] if 0 <= b < len(self.bases) else 0,
                    "qual": self.quals[q] if 0 <= q < len(self.quals) else 0})

    def find(self, base: int | str, qual: int | str | None = None, owner: int | None = None) -> list[dict]:
        bh = _h(base)
        qh = None if qual is None else _h(qual)
        return [r for r in self.rows if r["base"] == bh and (qh is None or r["qual"] == qh)
                and (owner is None or r["owner"] == owner)]

    def get(self, base: int | str, qual: int | str | None = None, owner: int | None = None, default: Any = None) -> Any:
        found = self.find(base, qual, owner)
        return found[0]["value"] if found else default

    def path(self, r: dict) -> list:
        return [CODE_BLOCK, f"$0x{SEC_STATS:08x}", r["group"], K_VALUE] + (["$data"] if r["wrapped"] else []) + [r["row"]]

    def set(self, writer, r: dict, value: Any) -> Any:
        """Queue a new value for a stat row on the writer; returns the value written."""
        kind = r["kind"]
        if kind == "bool":
            token = "true" if value else "false"
            value = bool(value)
        elif kind == "float":
            value = float(value)
            value = struct.unpack("<f", struct.pack("<f", value))[0]
            token = repr(value) if value != int(value) or abs(value) >= 1e16 else f"{value:.1f}"
        else:
            lo, hi = TYPE_RANGE.get(kind, (0, 2**63 - 1))
            value = max(lo, min(hi, int(value)))
            token = str(value)
        writer.set(self.index, self.path(r), token)
        r["value"] = value
        return value


def label(r: dict) -> str:
    base = names.name(r["base"], "stat_bases")
    qual = "" if not r["qual"] else names.name(r["qual"], "stat_qualifiers", "items")
    return f"{base}.{qual}" if qual else base
