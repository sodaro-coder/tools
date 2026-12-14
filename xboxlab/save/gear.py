"""Weapon gear: extra parts, camos and finishes on a gun's standard kit, every weapon variant (kit), and the weapons
compendium. Every change goes through the batched writer and is checked before it is kept.

How the game keeps gear (from game-written saves):
  * a gun is a weapons-list row; its kits are main-list rows under it in the gun's kit slot, exactly one in use. The
    game keeps up to 3 kits on a gun (a few guns, further into the story, up to 8);
  * parts, camos and finishes sit under the gun's standard kit, each in its slot (the slot can differ per gun). Every
    slot that holds rows has exactly one fitted (1 to 5 rows a slot, at most 34 under a kit), and the camo slot holds
    one row, fitted;
  * an owned variant has its unlock state | 15 in the unlock lists, and a standout ("legendary") variant the game
    hands out also has its award id in that inventory's award list;
  * the weapons compendium (section 0xdbf71c51) lists discovered weapon specs and kits under type 5, flag 1, and the
    story000 stats studied.weapons, studied.<0x8dc8c123> (standard issue) and totalprogressmade.weaponsdiscovered
    follow it.

Parts and variants only ever seen in edited saves, any-gun camos, more kits on a gun than the game keeps and compendium
entries no game-written save listed are experimental: STUMF asks for experimental mode before writing them.
"""
from __future__ import annotations

import json
import struct
from functools import lru_cache
from pathlib import Path
from typing import Any

from . import names
from .arsenal import (CHARACTER_KEYS, F, I, K_AWARD_COUNTS, K_AWARD_IDS, K_AWARDS, LISTS, InventoryView, _owned_weapon_rows,
                      _restore, _snapshot, _unlock_entries, _values, _Writer)
from .jsav import CODE_BLOCK, EditError, JsavDocument
from .statsedit import StatTable

M32 = 0xFFFFFFFF
DATA = Path(__file__).resolve().parents[1] / "data" / "gear.json"
SEC_COMPENDIUM = 0xDBF71C51
K_LIST, K_TYPE = f"$0x{names.joaat_exact('DiscoverableMemoryData'):08x}", f"$0x{names.joaat_exact('DiscoverableType'):08x}"
K_NAMES, K_FLAGS = f"$0x{names.joaat_exact('NameHashes'):08x}", f"$0x{names.joaat_exact('Flags'):08x}"
T_WEAPONS = 5
STUDIED, C_WEAPONS, C_STANDARD = "studied", "weapons", 0x8DC8C123
PROGRESS, P_WEAPONS = "totalprogressmade", "weaponsdiscovered"
STORY_OWNER = names.joaat("story000")
STANDARD_FOR_100 = 50
OWNED_STATE = 15


@lru_cache(maxsize=1)
def data() -> dict:
    d = json.loads(DATA.read_text(encoding="utf-8"))
    d["partById"] = {p["id"]: p for p in d["parts"]}
    d["variantById"] = {v["id"]: v for v in d["variants"]}
    return d


def _hex(value: Any) -> str:
    text = str(value).lower().removeprefix("0x")
    try:
        return f"{int(text, 16):08x}"
    except ValueError:
        raise EditError("bad_request", "That isn't a known item.") from None


def _flags(view: InventoryView) -> list:
    return _values(view.inv[LISTS[0]][F])


def _gun_label(gun: str) -> str:
    g = data()["guns"].get(gun)
    return g["label"] if g else names.label(int(gun, 16), "items")


def _gun_state(view: InventoryView, gun: str) -> dict | None:
    """The gun's row, its kits and the parts under its standard kit, by slot."""
    row = _owned_weapon_rows(view).get(int(gun, 16))
    if row is None:
        return None
    flags = _flags(view)
    info = data()["guns"].get(gun, {})
    base = int(info["baseKit"], 16) if info.get("baseKit") else None
    kits = [r for r in view.rows if r["list"] == 1 and r["parent_guid"] == row["guid"]]
    base_row = next((k for k in kits if k["item"] == base), None)
    parts = []
    if base_row is not None:
        parts = [dict(r, fitted=bool(flags[r["pos"]])) for r in view.rows
                 if r["list"] == 1 and r["parent_guid"] == base_row["guid"]]
    return {"row": row, "kits": [dict(k, inUse=bool(flags[k["pos"]])) for k in kits], "base": base_row,
            "parts": parts, "maxKits": info.get("maxKits", 3)}


def _part_slot(part: dict, gun: str) -> int:
    return int((part.get("gunSlot") or {}).get(gun, part["slot"]), 16)


# ------------------------------------------------------------------------------------------------ views
def view(doc: JsavDocument) -> dict:
    d = data()
    out = {"characters": [], "limits": d["limits"]}
    for character, key in enumerate(CHARACTER_KEYS):
        try:
            v = InventoryView(doc, character)
        except EditError as exc:
            out["characters"].append({"index": character, "name": key.title(), "error": str(exc)})
            continue
        owned = _owned_weapon_rows(v)
        guns = []
        for item in sorted(owned, key=lambda h: _gun_label(f"{h:08x}").lower()):
            gun = f"{item:08x}"
            st = _gun_state(v, gun)
            choices = sum(1 for p in d["parts"] if gun in p["guns"])
            guns.append({"gun": gun, "label": _gun_label(gun), "kits": len(st["kits"]), "maxKits": st["maxKits"],
                         "parts": len(st["parts"]), "hasBase": st["base"] is not None, "catalogue": choices})
        variants = []
        for var in d["variants"]:
            held = gun_owned = False
            for gun in var["guns"]:
                row = owned.get(int(gun, 16))
                if row is None:
                    continue
                gun_owned = True
                if any(r["list"] == 1 and r["parent_guid"] == row["guid"] and r["item"] == int(var["id"], 16)
                       for r in v.rows):
                    held = True
            variants.append({"id": var["id"], "label": var["label"], "gun": " / ".join(_gun_label(g) for g in var["guns"]),
                             "held": held, "gunOwned": gun_owned, "standout": bool(var.get("standout")),
                             "edition": "edition" in var["tags"], "story": "story" in var["tags"],
                             "experimental": "game" not in var["tags"]})
        out["characters"].append({"index": character, "name": key.title(), "guns": guns, "variants": variants})
    out["compendium"] = compendium_view(doc)
    return out


def gun_detail(doc: JsavDocument, character: int, gun: str) -> dict:
    """One owned gun: its kits, the parts under its standard kit and the catalogue of parts that fit it, by slot."""
    gun = _hex(gun)
    v = InventoryView(doc, character)
    st = _gun_state(v, gun)
    if st is None:
        raise EditError("not_owned", "That gun isn't in this character's weapon locker.")
    d = data()
    held = {p["item"] for p in st["parts"]}
    slots: dict[str, dict] = {}
    for p in st["parts"]:
        s = f"{p['slot']:08x}"
        entry = slots.setdefault(s, {"slot": s, "label": d["slots"].get(s, "Other"), "held": [], "offer": []})
        part = d["partById"].get(f"{p['item']:08x}")
        entry["held"].append({"id": f"{p['item']:08x}", "label": part["label"] if part else names.label(p["item"], "items"),
                              "fitted": p["fitted"], "kind": part["kind"] if part else "part"})
    for part in d["parts"]:
        if gun not in part["guns"] or int(part["id"], 16) in held:
            continue
        s = f"{_part_slot(part, gun):08x}"
        entry = slots.setdefault(s, {"slot": s, "label": d["slots"].get(s, "Other"), "held": [], "offer": []})
        entry["offer"].append({"id": part["id"], "label": part["label"], "kind": part["kind"],
                               "experimental": not part["game"] or bool(part.get("anyCamo"))})
    order = {"Camo": 1, "Finish": 2, "Other": 3}
    kits = []
    for k in st["kits"]:
        var = d["variantById"].get(f"{k['item']:08x}")
        kits.append({"id": f"{k['item']:08x}", "inUse": k["inUse"], "standard": st["base"] is not None and k is not None
                     and k["guid"] == st["base"]["guid"],
                     "label": var["label"] if var else ("Standard" if st["base"] and k["guid"] == st["base"]["guid"]
                                                        else names.label(k["item"], "items"))})
    return {"gun": gun, "label": _gun_label(gun), "kits": kits, "maxKits": st["maxKits"], "hasBase": st["base"] is not None,
            "parts": len(st["parts"]), "limits": d["limits"],
            "slots": sorted(slots.values(), key=lambda s: (order.get(s["label"], 0), s["label"], s["slot"]))}


# ------------------------------------------------------------------------------------------------ edits
def _run(doc: JsavDocument, character: int, body) -> Any:
    snap = _snapshot(doc)
    try:
        v = InventoryView(doc, character)
        writer = _Writer(v)
        result = body(v, writer)
        writer.verify(v)
        InventoryView(doc, character)
    except Exception:
        _restore(doc, snap)
        raise
    return result


def add_parts(doc: JsavDocument, character: int, gun: str, part_ids: list[str], *, fit: bool = False,
              experimental: bool = False) -> list[str]:
    """Parts, camos and finishes for an owned gun, under its standard kit in each part's slot. A part goes in fitted
    when its slot has nothing fitted (or fit is on: then it replaces the fitted part, which stays owned). A camo takes
    the place of the camo the gun has, since the game keeps one camo row, fitted."""
    gun = _hex(gun)
    d = data()
    lim = d["limits"]
    camo_slot = int(lim["camoSlot"], 16)

    def body(v, writer):
        st = _gun_state(v, gun)
        if st is None:
            raise EditError("not_owned", "That gun isn't in this character's weapon locker.")
        if st["base"] is None:
            raise EditError("no_standard_kit", "This gun has no standard kit in this save, so parts have nowhere to go.")
        base = st["base"]["guid"]
        rows = list(st["parts"])
        done = []
        for pid in part_ids:
            part = d["partById"].get(_hex(pid))
            if part is None or gun not in part["guns"]:
                raise EditError("bad_request", "That part doesn't fit this gun.")
            if (not part["game"] or part.get("anyCamo")) and not experimental:
                raise EditError("experimental_only", f"{part['label']} was only seen in edited saves. Turn on "
                                                     "experimental to add it.")
            item, slot = int(part["id"], 16), _part_slot(part, gun)
            if any(r["item"] == item for r in rows):
                continue
            in_slot = [r for r in rows if r["slot"] == slot]
            if slot == camo_slot and in_slot:
                current = in_slot[0]
                writer.set_column(current["guid"], I, item)
                if not current.get("fitted"):
                    writer.set_column(current["guid"], F, True)
                current["item"] = item
                done.append(part["label"])
                continue
            if len(in_slot) >= lim["perSlot"]:
                raise EditError("slot_full", f"That slot already holds {lim['perSlot']} parts, the most the game keeps.")
            if len(rows) >= lim["partsPerKit"]:
                raise EditError("kit_full", f"This gun's kit already holds {lim['partsPerKit']} parts, the most the "
                                            "game keeps.")
            fitted_now = [r for r in in_slot if r.get("fitted")]
            put_in = not fitted_now or fit
            if put_in:
                for r in fitted_now:
                    writer.set_column(r["guid"], F, False)
                    r["fitted"] = False
            guid = writer.add_row(1, base, item, slot, 1, put_in)
            rows.append({"guid": guid, "item": item, "slot": slot, "fitted": put_in})
            done.append(part["label"])
        return done

    return _run(doc, character, body)


def fit_part(doc: JsavDocument, character: int, gun: str, part_id: str) -> list[str]:
    """Make a part the gun already holds the fitted one in its slot (the others in that slot stay owned)."""
    gun, item = _hex(gun), int(_hex(part_id), 16)

    def body(v, writer):
        st = _gun_state(v, gun)
        if st is None:
            raise EditError("not_owned", "That gun isn't in this character's weapon locker.")
        row = next((r for r in st["parts"] if r["item"] == item), None)
        if row is None:
            raise EditError("stale_item", "That part isn't on this gun.")
        if row["fitted"]:
            return []
        for r in st["parts"]:
            if r["slot"] == row["slot"] and r["fitted"]:
                writer.set_column(r["guid"], F, False)
        writer.set_column(row["guid"], F, True)
        part = data()["partById"].get(f"{item:08x}")
        return [part["label"] if part else names.label(item, "items")]

    return _run(doc, character, body)


def add_variants(doc: JsavDocument, character: int, kit_ids: list[str], *, experimental: bool = False) -> list[str]:
    """Weapon variants (kits) for guns the character owns: a kit row under the gun in its kit slot, not in use (pick it
    in the weapon locker), its unlock state set to owned and, for a standout weapon, its award id recorded."""
    d = data()

    def body(v, writer):
        owned = _owned_weapon_rows(v)
        unlocks = _unlock_entries(doc)
        awards_node = v.inv.get(K_AWARDS)
        have_awards = {int(x) & M32 for x in _values(awards_node[K_AWARD_IDS])} if isinstance(awards_node, dict) else set()
        added_on: dict[int, int] = {}
        done = []
        for kid in kit_ids:
            var = d["variantById"].get(_hex(kid))
            if var is None:
                raise EditError("bad_request", "Unknown weapon variant.")
            if "game" not in var["tags"] and not experimental:
                raise EditError("experimental_only", f"{var['label']} was only seen in edited saves. Turn on "
                                                     "experimental to add it.")
            gun = next((g for g in var["guns"] if int(g, 16) in owned), None)
            if gun is None:
                raise EditError("not_owned", f"Get the {_gun_label(var['guns'][0])} first, then add {var['label']}.")
            row = owned[int(gun, 16)]
            item = int(var["id"], 16)
            kits = [r for r in v.rows if r["list"] == 1 and r["parent_guid"] == row["guid"]]
            if any(k["item"] == item for k in kits) or any(a[2] == row["guid"] and a[3] == item for a in writer.added):
                continue
            count = len(kits) + added_on.get(row["guid"], 0)
            limit = d["guns"].get(gun, {}).get("maxKits", 3)
            if count >= limit and not experimental:
                raise EditError("experimental_only", f"The {_gun_label(gun)} already has {count} variants, the most "
                                                     "the game keeps on it. Turn on experimental to add more.")
            info = d["guns"].get(gun, {})
            slot = int(info.get("kitSlot") or var["slot"], 16)
            writer.add_row(1, row["guid"], item, slot, 1, False)
            added_on[row["guid"]] = added_on.get(row["guid"], 0) + 1
            entry = unlocks.get(item)
            if entry is not None and entry[2] | OWNED_STATE != entry[2]:
                writer.set(entry[0], entry[1], str(entry[2] | OWNED_STATE))
            if var.get("award") and isinstance(awards_node, dict) and var["award"] & M32 not in have_awards:
                writer._append(writer.base + [K_AWARDS, K_AWARD_COUNTS], "1")
                writer._append(writer.base + [K_AWARDS, K_AWARD_IDS], str(var["award"]))
                have_awards.add(var["award"] & M32)
            done.append(var["label"])
        return done

    return _run(doc, character, body)


# ------------------------------------------------------------------------------------------------ compendium
def _compendium(doc: JsavDocument) -> tuple[int, int, dict] | None:
    """(section index, position of the weapons entry, the entry)."""
    if not doc.has(SEC_COMPENDIUM):
        return None
    index = doc.index_of(SEC_COMPENDIUM)
    try:
        entries = doc.sections[index].json()[CODE_BLOCK][f"$0x{SEC_COMPENDIUM:08x}"][K_LIST]
    except (KeyError, TypeError, ValueError):
        return None
    for i, e in enumerate(entries):
        if isinstance(e, dict) and e.get(K_TYPE) == T_WEAPONS and K_NAMES in e and K_FLAGS in e:
            return index, i, e
    return None


def _array(node: Any) -> list[int]:
    if isinstance(node, dict):
        return [int(x) & M32 for x in node.get("$data") or []]
    return [int(x) & M32 for x in node or []]


def compendium_view(doc: JsavDocument) -> dict:
    found = _compendium(doc)
    if found is None:
        return {"present": False}
    listed = set(_array(found[2][K_NAMES]))
    comp = data()["compendium"]
    seen = [h for h, (_, s) in comp.items() if s]
    return {"present": True, "listed": len(listed), "seenKnown": len(seen),
            "missingSeen": sum(1 for h in seen if int(h, 16) not in listed)}


def owned_weapon_items(doc: JsavDocument) -> set[int]:
    """Every gun and kit (variant) either protagonist holds: what the compendium can list."""
    out: set[int] = set()
    for character in (0, 1):
        try:
            v = InventoryView(doc, character)
        except EditError:
            continue
        owned = _owned_weapon_rows(v)
        out |= set(owned)
        guids = {r["guid"] for r in owned.values()}
        out |= {r["item"] for r in v.rows if r["list"] == 1 and r["parent_guid"] in guids}
    return out


def discover(doc: JsavDocument, items: set[int] | list[int], *, experimental: bool = False) -> dict:
    """List weapons and variants in the compendium (flag 1) and move its counters by what was added. Entries no
    game-written compendium listed are skipped unless experimental is on; items the compendium never lists (base kits
    the game doesn't show) are skipped."""
    found = _compendium(doc)
    if found is None:
        return {"added": 0, "skipped": 0, "present": False}
    index, pos, entry = found
    comp = data()["compendium"]
    listed = set(_array(entry[K_NAMES]))
    add, skipped = [], 0
    for item in sorted({int(x) & M32 for x in items}):
        rec = comp.get(f"{item:08x}")
        if item in listed or rec is None:
            continue
        if not rec[1] and not experimental:
            skipped += 1
            continue
        add.append((item, rec[0]))
    if not add:
        return {"added": 0, "skipped": skipped, "present": True}
    snap = _snapshot(doc)
    try:
        writer = _Writer(None, doc)
        base = [CODE_BLOCK, f"$0x{SEC_COMPENDIUM:08x}", K_LIST, pos]
        for key, values in ((K_NAMES, [str(h) for h, _ in add]), (K_FLAGS, ["1"] * len(add))):
            node = entry[key]
            if isinstance(node, dict) and "$data" not in node:
                writer.set(index, base + [key], '{"$content":"%s","$data":[%s]}' % (node.get("$content", "int_array"),
                                                                                   ",".join(values)))
            else:
                for token in values:
                    writer.append(index, base + [key], token)
        weapons = sum(1 for _, c in add if c >= 1)
        standard = sum(1 for _, c in add if c == 2)
        try:
            stats = StatTable(doc)
        except EditError:
            stats = None
        if stats is not None:
            owner = stats.owners.index(STORY_OWNER) if STORY_OWNER in stats.owners else 0
            for r in stats.find(STUDIED, C_WEAPONS, owner):
                stats.set(writer, r, int(r["value"]) + weapons)
            std_value = None
            for r in stats.find(STUDIED, C_STANDARD, owner):
                std_value = stats.set(writer, r, int(r["value"]) + standard)
            if std_value is not None and standard:
                f32 = lambda x: struct.unpack("<f", struct.pack("<f", x))[0]  # noqa: E731
                pct = f32(f32(min(std_value, STANDARD_FOR_100) / STANDARD_FOR_100) * 100)
                for r in stats.find(PROGRESS, P_WEAPONS, owner):
                    stats.set(writer, r, pct)
        writer.verify()
        if len(set(_array(_compendium(doc)[2][K_NAMES]))) != len(listed) + len(add):
            raise EditError("verify_failed", "The compendium didn't come out as planned, so nothing was changed.")
    except Exception:
        _restore(doc, snap)
        raise
    return {"added": len(add), "skipped": skipped, "present": True, "weapons": weapons, "standard": standard}


def discover_owned(doc: JsavDocument, *, experimental: bool = False) -> dict:
    return discover(doc, owned_weapon_items(doc), experimental=experimental)
