"""Compare two GTA VI saves value by value, with readable names.

Both saves are decrypted JSAV documents. Sections are matched by their hash; inside a section the JSON trees are walked
side by side and every value that differs is reported with its path, the path's readable names (from the bundled
name library, the same lookup the Advanced editor uses), and the old and new values. A number that is a known hash is
shown with its name too. Nothing here changes either save.
"""
from __future__ import annotations

from typing import Any

from . import names
from .jsav import JsavDocument

M32 = 0xFFFFFFFF
DEFAULT_LIMIT = 2000
LIST_LIMIT = 200_000
SEARCH_LIMIT = 50_000


def _label_key(key: Any) -> str:
    if isinstance(key, int):
        return f"[{key}]"
    return names.key_name(key)


def _value_name(value: Any) -> str:
    """The name of a value that is a known hash (numbers below 0x10000 are never treated as hashes)."""
    if isinstance(value, bool) or not isinstance(value, int):
        return ""
    if (value & M32) < 0x10000:
        return ""
    found = names.lookup(value & M32)
    return found[0] if found else ""


def _preview(value: Any) -> Any:
    if isinstance(value, dict):
        return f"object · {len(value)} keys"
    if isinstance(value, list):
        return f"list · {len(value)} items"
    if isinstance(value, str) and len(value) > 120:
        return value[:117] + "…"
    return value


class _Collector:
    def __init__(self, limit: int) -> None:
        self.limit = limit
        self.rows: list[dict] = []
        self.counts = {"changed": 0, "added": 0, "removed": 0}
        self.by_section: dict[int, dict] = {}

    def add(self, kind: str, section: int, name: str, path: list, old: Any, new: Any) -> None:
        self.counts[kind] += 1
        sec = self.by_section.setdefault(section, {"section": section, "name": name, "changed": 0, "added": 0,
                                                   "removed": 0})
        sec[kind] += 1
        if len(self.rows) >= self.limit:
            return
        row = {"kind": kind, "section": section, "sectionName": name, "path": list(path),
               "names": [_label_key(p) for p in path], "old": _preview(old), "new": _preview(new)}
        for side, value in (("oldName", old), ("newName", new)):
            label = _value_name(value)
            if label:
                row[side] = label
        self.rows.append(row)


def _walk(a: Any, b: Any, path: list, out: _Collector, section: int, name: str) -> None:
    if isinstance(a, dict) and isinstance(b, dict):
        for key, value in a.items():
            if key in b:
                _walk(value, b[key], path + [key], out, section, name)
            else:
                out.add("removed", section, name, path + [key], value, None)
        for key, value in b.items():
            if key not in a:
                out.add("added", section, name, path + [key], None, value)
        return
    if isinstance(a, list) and isinstance(b, list):
        common = min(len(a), len(b), LIST_LIMIT)
        for i in range(common):
            if a[i] != b[i]:
                _walk(a[i], b[i], path + [i], out, section, name)
        for i in range(common, min(len(a), LIST_LIMIT)):
            out.add("removed", section, name, path + [i], a[i], None)
        for i in range(common, min(len(b), LIST_LIMIT)):
            out.add("added", section, name, path + [i], None, b[i])
        return
    if type(a) is not type(b) or a != b:
        out.add("changed", section, name, path, a, b)


class _Annotator:
    """What a parallel-array value stands for: a stat's name and owner, or an inventory row's item."""

    def __init__(self, doc: JsavDocument) -> None:
        self.doc = doc
        self._stats: dict | None = None
        self._inv: dict | None = None

    def stats(self) -> dict:
        if self._stats is None:
            self._stats = {}
            try:
                from .editors import Stats
                for r in Stats(self.doc).rows():
                    label = r.base.replace("_", " ") + (f" · {r.qualifier}" if r.qualifier else "")
                    self._stats[(r.group, r.row)] = f"Stat: {label} ({r.owner})"
            except Exception:  # an unreadable stats table just means no labels
                pass
        return self._stats

    def inventory(self) -> dict:
        if self._inv is None:
            self._inv = {}
            try:
                from .arsenal import InventoryView
                for character in (0, 1):
                    view = InventoryView(self.doc, character)
                    who = ("Lucia", "Jason")[character]
                    for r in view.rows:
                        self._inv[(character, r["list"], r["pos"])] = f"{who}: {names.label(r['item'], 'items')}"
            except Exception:
                pass
        return self._inv

    def label(self, path: list) -> str:
        from .arsenal import LISTS
        from .jsav import CODE_BLOCK, SEC_INVENTORY, SEC_STATS
        if len(path) < 5 or path[0] != CODE_BLOCK or not isinstance(path[-1], int):
            return ""
        if path[1] == f"$0x{SEC_STATS:08x}":
            return self.stats().get((path[2], path[-1]), "")
        if path[1] == f"$0x{SEC_INVENTORY:08x}" and len(path) >= 7 and isinstance(path[3], int) and path[4] in LISTS:
            return self.inventory().get((path[3], LISTS.index(path[4]) + 1, path[-1]), "")
        return ""


def compare(left: JsavDocument, right: JsavDocument, limit: int = DEFAULT_LIMIT, query: str = "") -> dict:
    """Every difference from `left` to `right`. Rows carry the section index in `left` (or in `right` for a section
    only `right` has) so the Advanced editor can open them. `query` keeps only rows whose path names, values or
    value names contain it."""
    needle = query.strip().lower()
    limit = max(1, int(limit))
    out = _Collector(SEARCH_LIMIT if needle else limit)
    right_by_hash = {s.hash: (i, s) for i, s in enumerate(right.sections)}
    left_hashes = set()
    identical = 0
    for i, section in enumerate(left.sections):
        left_hashes.add(section.hash)
        match = right_by_hash.get(section.hash)
        if match is None:
            out.add("removed", i, section.name, [], f"section · {len(section.text):,} bytes", None)
            continue
        j, other = match
        if section.text == other.text:
            identical += 1
            continue
        try:
            a, b = section.json(), other.json()
        except ValueError:
            out.add("changed", i, section.name, [], "unreadable section", "unreadable section")
            continue
        _walk(a, b, [], out, i, section.name)
    for j, other in enumerate(right.sections):
        if other.hash not in left_hashes:
            out.add("added", j, other.name, [], None, f"section · {len(other.text):,} bytes")
    rows = out.rows
    notes = (_Annotator(left), _Annotator(right))
    for row in rows:
        label = notes[0 if row["kind"] == "removed" else 1].label(row["path"]) or (
            notes[0].label(row["path"]) if row["kind"] == "changed" else "")
        if label:
            row["what"] = label
    if needle:
        def hit(row: dict) -> bool:
            text = " ".join(str(x) for x in row["names"] + row["path"] + [
                row["sectionName"], row["old"], row["new"], row.get("oldName", ""), row.get("newName", ""),
                row.get("what", "")])
            return needle in text.lower()
        rows = [r for r in rows if hit(r)]
    total = sum(out.counts.values())
    truncated = total > len(out.rows) or len(rows) > limit
    rows = rows[:limit]
    return {"total": total, "counts": out.counts, "shown": len(rows), "truncated": truncated,
            "identicalSections": identical, "sections": sorted(out.by_section.values(), key=lambda s: s["section"]),
            "rows": rows}


def money_summary(left: JsavDocument, right: JsavDocument) -> list[dict]:
    """Side-by-side money for both protagonists, when both inventories are readable."""
    from .editors import Inventory
    from .jsav import EditError
    try:
        a, b = Inventory(left).balances(), Inventory(right).balances()
    except EditError:
        return []
    out = []
    for who in a:
        if who not in b:
            continue
        for key, label in (("cash", "Cash"), ("checking", "BuckMe checking"), ("savings", "Family Savings"),
                           ("stash", "Safehouse stash")):
            va, vb = a[who].get(key), b[who].get(key)
            va = va.get("value") if isinstance(va, dict) else va
            vb = vb.get("value") if isinstance(vb, dict) else vb
            if va is None and vb is None:
                continue
            out.append({"who": who, "what": label, "left": va, "right": vb, "same": va == vb})
    return out
