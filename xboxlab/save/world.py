"""World edits: reveal the whole map.

The FogOfWar section (0x6ac593ca) holds {dataVersion: 9, regions: [{regionId, regionType}]}: 837 small map cells
(type 1) and 52 named regions (type 2), 889 in all on a fully explored map. Revealing appends every missing region
exactly as the game writes an entry, never changing or moving existing ones, and sets each named region's
'Region visited' stat (base 0x0f4a0603, a true/false row qualified by region_<name>) to true, which is what the
"reveal every region" trophy reads.
"""
from __future__ import annotations

from .arsenal import _restore, _snapshot, _values, catalog
from .editors import GROUP_TYPES, K_BASE, K_QUAL, K_VALUE, T_BASES, T_QUALS, Stats
from .jsav import CODE_BLOCK, EditError, JsavDocument, locate
from .names import joaat

K_VERSION, K_LIST, K_ID, K_TYPE = "$0x3521b964", "$0x31bfd061", "$0xbf2c8a79", "$0x9e96c714"
CELL, NAMED = 1, 2


def _layout(doc: JsavDocument) -> tuple[int, list, dict]:
    info = catalog()["map"]
    section = int(info["section"], 16)
    if not doc.has(section):
        raise EditError("map_layout", "This save has no map section yet.")
    index = doc.index_of(section)
    try:
        block = doc.sections[index].json()[CODE_BLOCK][f"$0x{section:08x}"]
        version, entries = block[K_VERSION], block[K_LIST]
    except (KeyError, TypeError):
        raise EditError("map_layout", "The map section isn't laid out as expected.") from None
    if version != info["version"] or not isinstance(entries, list):
        raise EditError("map_layout", "Unsupported map data version.")
    have = {}
    for e in entries:
        if not isinstance(e, dict) or set(e) != {K_ID, K_TYPE} or e[K_TYPE] not in (CELL, NAMED):
            raise EditError("map_layout", "A map entry isn't shaped the way the game writes it.")
        if e[K_ID] in have:
            raise EditError("map_layout", "A map region is listed twice.")
        have[int(e[K_ID]) & 0xFFFFFFFF] = e[K_TYPE]
    return index, [CODE_BLOCK, f"$0x{section:08x}", K_LIST], have


def _wanted() -> dict[int, int]:
    info = catalog()["map"]
    out = {int(c, 16): CELL for c in info["cells"]}
    out.update({joaat(n["name"]): NAMED for n in info["named"]})
    return out


def _visited_rows(doc: JsavDocument) -> list[tuple[str, int, bool]]:
    stats = Stats(doc)
    root = stats.root
    bases = [int(x) & 0xFFFFFFFF for x in _values(root.get(T_BASES) or [])]
    quals = [int(x) & 0xFFFFFFFF for x in _values(root.get(T_QUALS) or [])]
    target = int(catalog()["map"]["visitedStat"], 16)
    named = {joaat(n["name"]) for n in catalog()["map"]["named"]}
    out = []
    for group, kind in GROUP_TYPES.items():
        block = root.get(group)
        if kind != "bool" or not isinstance(block, dict):
            continue
        b, q, v = (_values(block.get(k) or []) for k in (K_BASE, K_QUAL, K_VALUE))
        for row in range(min(len(b), len(q), len(v))):
            if 0 <= b[row] < len(bases) and bases[b[row]] == target and 0 <= q[row] < len(quals) and quals[q[row]] in named:
                out.append((group, row, bool(v[row])))
    return out


def map_status(doc: JsavDocument) -> dict:
    try:
        _, _, have = _layout(doc)
    except EditError as exc:
        return {"available": False, "reason": str(exc)}
    wanted = _wanted()
    visited = _visited_rows(doc)
    return {"available": True, "revealed": sum(1 for k in wanted if k in have), "total": len(wanted),
            "namedRevealed": sum(1 for k, t in wanted.items() if t == NAMED and k in have),
            "visited": sum(1 for *_, v in visited if v), "visitedRows": len(visited)}


def reveal_map(doc: JsavDocument) -> dict:
    snap = _snapshot(doc)
    try:
        index, path, have = _layout(doc)
        wanted = _wanted()
        for rid, kind in wanted.items():
            if rid in have and have[rid] != kind:
                raise EditError("map_layout", "A known region is listed with the other type; nothing was changed.")
        missing = [(rid, kind) for rid, kind in wanted.items() if rid not in have]
        if missing:
            text = doc.text(index)
            start, end = locate(text, path)
            empty = text[start + 1:end - 1].strip() == ""
            tokens = ",".join('{"%s":%d,"%s":%d}' % (K_ID, rid, K_TYPE, kind) for rid, kind in missing)
            new = text[:end - 1] + ("" if empty else ",") + tokens + text[end - 1:]
            doc.sections[index].text = new.encode("utf-8")
            doc.dirty.add(index)
        stats = Stats(doc)
        stats.rows()
        marked = 0
        for group, row, value in _visited_rows(doc):
            if not value:
                stats.set(group, row, True, expect=False)
                marked += 1
        _, _, after = _layout(doc)
        if any(rid not in after for rid in wanted):
            raise EditError("verify_failed", "The map didn't come out complete.")
    except Exception:
        _restore(doc, snap)
        raise
    return {"added": len(missing), "visited": marked}
