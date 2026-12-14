"""Add guns and ammo types a protagonist doesn't have yet, written the way the game writes them.

Inventory layout (section 0xd3f59a5e, one inventory per protagonist): five lists of parallel columns (main, vehicles,
weapons, wardrobe, character), a parent-GUID table, an Items registry holding (row << 4) | list for every row, an
inventory id (0xC0000002 Lucia, 0xC0000003 Jason) and a sorted owned-weapons history.

A new gun is one weapons-list row under the character's weapon container, its default kit under it and the kit's
default parts under the kit (all holding 1 and equipped), plus a history entry. A grenade or sticky bomb is a weapons
row in the unowned slot and its ammo row under the character. A new ammo type is one main-list row under the character
at slotid_ammo holding a full load. The shapes and loads come from data/arsenal.json, recorded from game-written saves.

Every edit checks the inventory first (unique GUIDs, every row registered exactly once, every parent resolvable), only
appends, and checks afterwards that the result is the old inventory plus exactly the new rows.
"""
from __future__ import annotations

import json
from collections import Counter
from functools import lru_cache
from pathlib import Path
from typing import Any

from . import names
from .jsav import CODE_BLOCK, SEC_INVENTORY, EditError, JsavDocument, _decoder, _skip_ws, locate

M32 = 0xFFFFFFFF
K_INVS, K_INV_ID, K_ITEMS, K_PARENTS, K_HISTORY = "$0x789bdd41", "$0x3e226822", "$0xabb1e011", "$0xd558e4da", "$0x62edb0ef"
LISTS = ("$0xfc8f2620", "$0x6ebbccb1", "$0xc500ddf4", "$0x9098d12e", "$0x1085013f")  # main, vehicles, weapons, wardrobe, character
G, P, I, S, Q, F = "$0xb4bfeab1", "$0xc5730137", "$0xbe8e255c", "$0x12ae4287", "$0xe3fead7a", "$0x63b44f39"
DAMAGE, ATTACH, X73, LOCATIONS, SOURCES, FAVOURITE, X08, X59 = (
    "$0x4b22373a", "$0xc0251e62", "$0x73d707b5", "$0xce559722", "$0x37cd3fc1", "$0xc84eb3e9", "$0x0882cd47", "$0x590ad213")
MAIN_COLUMNS = (G, P, I, S, Q, F)
WEAPON_COLUMNS = (G, P, I, S, Q, F, DAMAGE, ATTACH, X73, LOCATIONS, SOURCES, FAVOURITE, X08, X59)
INVENTORY_ID = (0xC0000002, 0xC0000003)
CHARACTER_KEYS = ("lucia", "jason")
ROOT_ITEM = names.joaat("character")
ROOT_SLOT = (names.joaat("slotid_character_0"), names.joaat("slotid_character_1"))
CONTAINER, CONTAINER_SLOT = names.joaat("weapon_container"), names.joaat("slotid_weapon_container")
OWNED_SLOT, UNOWNED_SLOT = names.joaat("slotid_owned_weapons_0"), names.joaat("slotid_unowned_weapons_0")
AMMO_SLOT = names.joaat("slotid_ammo")
DATA = Path(__file__).resolve().parents[1] / "data" / "arsenal.json"


@lru_cache(maxsize=1)
def catalog() -> dict:
    return json.loads(DATA.read_text(encoding="utf-8"))


def _h(value: Any) -> int:
    """A hash from either an identifier name or a number (recipes store both)."""
    if isinstance(value, int):
        return value & M32
    if isinstance(value, str) and value.startswith("0x"):
        return int(value, 16)
    return names.joaat(value)


def _values(node: Any) -> list:
    if isinstance(node, list):
        return node
    if isinstance(node, dict) and isinstance(node.get("$data"), list):
        return node["$data"]
    raise EditError("inventory_layout", "An inventory column has an unexpected shape.")


class InventoryView:
    """A checked snapshot of one protagonist's inventory."""

    def __init__(self, doc: JsavDocument, character: int) -> None:
        self.doc, self.character = doc, character
        self.index = doc.index_of(SEC_INVENTORY)
        root = doc.sections[self.index].json()
        try:
            self.inv = root[CODE_BLOCK][f"$0x{SEC_INVENTORY:08x}"][K_INVS][character]
        except (KeyError, IndexError, TypeError):
            raise EditError("inventory_layout", "This character's inventory wasn't found.") from None
        inv = self.inv
        missing = [k for k in (K_INV_ID, K_ITEMS, K_PARENTS, K_HISTORY) + LISTS if k not in inv]
        if missing:
            raise EditError("inventory_layout", "This save's inventory is missing parts STUMF needs to add items.")
        if int(inv[K_INV_ID]) & M32 != INVENTORY_ID[character]:
            raise EditError("inventory_layout", "Inventory order is not Lucia then Jason.")
        self.rows: list[dict] = []
        self.columns: dict[int, tuple] = {}
        for li, key in enumerate(LISTS, 1):
            obj = inv[key]
            if not isinstance(obj, dict) or any(k not in obj for k in MAIN_COLUMNS):
                raise EditError("inventory_layout", "An inventory list is missing columns.")
            if li == 1 and tuple(obj) != MAIN_COLUMNS or li == 3 and tuple(obj) != WEAPON_COLUMNS:
                raise EditError("inventory_layout", "An inventory list's columns are in an unexpected order.")
            cols = {k: _values(v) for k, v in obj.items()}
            n = len(cols[G])
            if any(len(v) != n for v in cols.values()):
                raise EditError("inventory_damaged", "Inventory columns have different lengths.")
            self.columns[li] = tuple(obj)
            for pos in range(n):
                self.rows.append({"list": li, "pos": pos, "guid": int(cols[G][pos]), "parent": int(cols[P][pos]),
                                  "item": int(cols[I][pos]) & M32, "slot": int(cols[S][pos]) & M32,
                                  "qty": int(cols[Q][pos])})
        self.items = [int(x) for x in _values(inv[K_ITEMS])]
        self.parents = [int(x) for x in _values(inv[K_PARENTS])]
        guids = [r["guid"] for r in self.rows]
        if len(set(guids)) != len(guids) or len(set(self.parents)) != len(self.parents):
            raise EditError("inventory_damaged", "This inventory reuses an ID. STUMF won't add to it.")
        if Counter(self.items) != Counter((r["pos"] << 4) | r["list"] for r in self.rows):
            raise EditError("inventory_damaged", "This inventory's item registry doesn't match its rows.")
        known = set(guids)
        for r in self.rows:
            if not 0 <= r["parent"] < len(self.parents) or self.parents[r["parent"]] not in known:
                raise EditError("inventory_damaged", "An item points at a parent that doesn't exist.")
            r["parent_guid"] = self.parents[r["parent"]]
        roots = [r for r in self.rows if r["list"] == 5 and r["item"] == ROOT_ITEM and r["slot"] == ROOT_SLOT[character]]
        if len(roots) != 1:
            raise EditError("inventory_layout", "The character's root entry wasn't found.")
        self.root = roots[0]["guid"]
        containers = [r for r in self.rows if r["list"] == 1 and r["item"] == CONTAINER and r["slot"] == CONTAINER_SLOT
                      and r["parent_guid"] == self.root]
        self.container = containers[0]["guid"] if len(containers) == 1 else None
        self.history = [int(x["$data"], 16) if isinstance(x, dict) else int(x) for x in inv[K_HISTORY]]
        self.weapons = {r["item"] for r in self.rows if r["list"] == 3}
        self.ammo = {r["item"] for r in self.rows if r["list"] == 1 and r["slot"] == AMMO_SLOT and r["parent_guid"] == self.root}
        self.next_guid = max(guids + self.parents) + 1

    def signature(self) -> Counter:
        return Counter((r["list"], r["guid"], r["parent_guid"], r["item"], r["slot"], r["qty"]) for r in self.rows)


class _Writer:
    """Every STUMF edit goes through one of these: a batch of planned changes, written in one pass and then checked.

    Inventory edits (one protagonist's inventory): add_row appends a row to every column of its list, its Items entry
    and any new parent; set_column changes one value of an existing row; remove_rows takes rows out (their columns,
    their Items entries, renumbering what follows, and any parent entry only they used). Other sections: append adds a
    value to the end of an array, set replaces one value. Nothing reaches the save until flush(), which applies every
    queued change from the end of each section backwards so no change moves another. verify() flushes and checks the
    result: every touched section still parses, and the inventory is exactly the old one plus the added rows, less the
    removed ones, with the planned values changed. Callers snapshot first and restore on any error, so a failed check
    leaves the save as it was.
    """

    def __init__(self, view: InventoryView | None, doc: JsavDocument | None = None) -> None:
        self.view = view
        self.doc = view.doc if view is not None else doc
        if self.doc is None:
            raise ValueError("A writer needs a save.")
        self.index = view.index if view is not None else None
        self.character = view.character if view is not None else None
        self.base = [CODE_BLOCK, f"$0x{SEC_INVENTORY:08x}", K_INVS, view.character] if view is not None else []
        self.added: list[tuple] = []
        self.removed: list[tuple] = []
        self.changed: list[tuple[tuple, tuple]] = []
        self.positions: dict[int, tuple[int, int]] = {}
        self.pending: dict[tuple, list[str]] = {}
        self.sets: dict[tuple, str] = {}
        self.history: list[int] = []
        self.touched: set[int] = set()
        if view is not None:
            self._load(view)

    def _load(self, view: InventoryView) -> None:
        self.view = view
        self.parents = list(view.parents)
        self.next_guid = max(view.next_guid, getattr(self, "next_guid", 0))
        self.lengths = {li: sum(1 for r in view.rows if r["list"] == li) for li in range(1, 6)}
        self.rows = {r["guid"]: r for r in view.rows}
        for r in view.rows:
            self.positions[r["guid"]] = (r["list"], r["pos"])

    # ------------------------------------------------------------------ queueing
    def section(self, section: int) -> int:
        """A section's index from its hash (or an index already)."""
        if 0 <= section < len(self.doc.sections) and section < 0x10000:
            return section
        return self.doc.index_of(section)

    def _append(self, path: list, token: str) -> None:
        """Queue a value for the end of an inventory array; flush() writes every queued value in one pass."""
        self.pending.setdefault((self.index, tuple(path)), []).append(token)

    def append(self, section: int, path: list, token: str) -> None:
        self.pending.setdefault((self.section(section), tuple(path)), []).append(token)

    def set(self, section: int, path: list, token: str) -> None:
        """Queue a replacement for the value at path (a JSON token: a number, true/false, a string or an object)."""
        self.sets[(self.section(section), tuple(path))] = token

    def set_column(self, guid: int, column: str, value: Any) -> None:
        """Change one column value of an existing inventory row."""
        if guid not in self.rows:
            raise EditError("stale_item", "That item isn't in this inventory any more.")
        row = self.rows[guid]
        li, pos = row["list"], row["pos"]
        token = ("true" if value else "false") if isinstance(value, bool) else str(value)
        self.set(self.index, self.base + [LISTS[li - 1], column, pos], token)
        old = (li, guid, row["parent_guid"], row["item"], row["slot"], row["qty"])
        new = list(old)
        if column == I:
            new[3] = int(value) & M32
        elif column == S:
            new[4] = int(value) & M32
        elif column == Q:
            new[5] = int(value)
        if tuple(new) != old:
            self.changed.append((old, tuple(new)))
            row.update(item=new[3], slot=new[4], qty=new[5])

    # ------------------------------------------------------------------ writing
    def flush(self) -> None:
        if not self.pending and not self.sets and not self.history:
            return
        by_section: dict[int, list] = {}
        for (sec, path), tokens in self.pending.items():
            by_section.setdefault(sec, []).append(("append", list(path), tokens))
        for (sec, path), token in self.sets.items():
            by_section.setdefault(sec, []).append(("set", list(path), token))
        for sec, ops in by_section.items():
            text = self.doc.text(sec)
            cache: dict[tuple, list[tuple[int, int]]] = {}
            edits = []
            for kind, path, payload in ops:
                if kind == "append":
                    start, end = _array_span(text, path)
                    edits.append((end - 1, end - 1, payload, text[start + 1:end - 1].strip() == ""))
                else:
                    if path and isinstance(path[-1], int):
                        key = tuple(path[:-1])
                        if key not in cache:
                            a0, _ = _array_span(text, path[:-1])
                            cache[key] = _element_spans(text, a0)
                        spans = cache[key]
                        if not 0 <= path[-1] < len(spans):
                            raise EditError("path_missing", "A value STUMF planned to change isn't there.")
                        s0, e0 = spans[path[-1]]
                    else:
                        s0, e0 = locate(text, path)
                    edits.append((s0, e0, payload, None))
            edits.sort(key=lambda e: (e[0], e[1]), reverse=True)
            last = None
            for s0, e0, payload, empty in edits:
                if last is not None and e0 > last:
                    raise EditError("verify_failed", "Two planned changes overlap.")
                if empty is None:
                    text = text[:s0] + payload + text[e0:]
                else:
                    text = text[:s0] + ("" if empty else ",") + ",".join(payload) + text[s0:]
                last = s0
            self.doc.sections[sec].text = text.encode("utf-8")
            self.doc.dirty.add(sec)
            self.touched.add(sec)
        self.pending, self.sets = {}, {}
        history, self.history = self.history, []
        for item in sorted(set(history)):
            self._write_history(item)

    def _insert_history(self, item: int) -> None:
        self.history.append(item)

    def _write_history(self, item: int) -> None:
        path = self.base + [K_HISTORY]
        text = self.doc.text(self.index)
        start, end = locate(text, path)
        token = '{"$data":"0x%08x"}' % item
        i = _skip_ws(text, start + 1)
        insert_at = None
        while text[i] != "]":
            value, after = _decoder.raw_decode(text, i)
            current = int(value["$data"], 16) if isinstance(value, dict) else int(value)
            if current == item:
                return
            if current > item:
                insert_at = i
                break
            i = _skip_ws(text, after)
            if text[i] == ",":
                i = _skip_ws(text, i + 1)
        if insert_at is None:
            empty = text[start + 1:end - 1].strip() == ""
            new = text[:end - 1] + ("" if empty else ",") + token + text[end - 1:]
        else:
            new = text[:insert_at] + token + "," + text[insert_at:]
        self.doc.sections[self.index].text = new.encode("utf-8")
        self.doc.dirty.add(self.index)
        self.touched.add(self.index)

    # ------------------------------------------------------------------ inventory rows
    def parent_index(self, guid: int) -> int:
        if guid in self.parents:
            return self.parents.index(guid)
        self._append(self.base + [K_PARENTS], str(guid))
        self.parents.append(guid)
        return len(self.parents) - 1

    def add_row(self, li: int, parent_guid: int, item: int, slot: int, qty: int, flag: bool,
                extra: dict | None = None) -> int:
        guid = self.next_guid
        self.next_guid += 1
        parent = self.parent_index(parent_guid)
        values = {G: guid, P: parent, I: item, S: slot, Q: qty, F: flag, **(extra or {})}
        for column in self.view.columns[li]:
            if column not in values:
                raise EditError("inventory_layout", "This save's inventory has a column STUMF doesn't know how to fill.")
            value = values[column]
            token = ("true" if value else "false") if isinstance(value, bool) else str(value)
            self._append(self.base + [LISTS[li - 1], column], token)
        pos = self.lengths[li]
        self.lengths[li] += 1
        self.positions[guid] = (li, pos)
        self._append(self.base + [K_ITEMS], str((pos << 4) | li))
        self.added.append((li, guid, parent_guid, item & M32, slot & M32, qty))
        self.rows[guid] = {"list": li, "pos": pos, "guid": guid, "parent_guid": parent_guid, "item": item & M32,
                           "slot": slot & M32, "qty": qty}
        return guid

    def remove_rows(self, guids: list[int]) -> None:
        """Take rows out of the inventory now (queued changes are written first). Their Items entries go and the
        entries after them are renumbered; a parent entry that only the removed rows used goes too, and the parent
        indexes after it move down. Every other value keeps the text the game wrote."""
        gone = set(guids)
        if not gone:
            return
        if any(g not in self.rows for g in gone):
            raise EditError("stale_item", "That item isn't in this inventory any more.")
        if any(r["parent_guid"] in gone and r["guid"] not in gone for r in self.rows.values()):
            raise EditError("bad_request", "STUMF only removes an item together with everything held under it.")
        self.flush()
        view = InventoryView(self.doc, self.character)
        text = self.doc.text(self.index)
        drop = {li: sorted(r["pos"] for r in view.rows if r["guid"] in gone and r["list"] == li) for li in range(1, 6)}
        still = {r["parent_guid"] for r in view.rows if r["guid"] not in gone}
        dropped_parents = [i for i, g in enumerate(view.parents) if g not in still and any(
            r["parent_guid"] == g for r in view.rows if r["guid"] in gone)]
        new_parent_index = {}
        k = 0
        for i in range(len(view.parents)):
            if i in dropped_parents:
                continue
            new_parent_index[i] = k
            k += 1

        def shift(pos: int, li: int) -> int:
            return pos - sum(1 for d in drop[li] if d < pos)

        replacements = []
        for li in range(1, 6):
            for column in view.columns[li]:
                path = self.base + [LISTS[li - 1], column]
                a0, a1 = _array_span(text, path)
                spans = _element_spans(text, a0)
                keep = [p for p in range(len(spans)) if p not in set(drop[li])]
                if column == P:
                    tokens = [str(new_parent_index[int(text[spans[p][0]:spans[p][1]])]) for p in keep]
                else:
                    tokens = [text[spans[p][0]:spans[p][1]] for p in keep]
                if len(keep) != len(spans) or column == P and dropped_parents:
                    replacements.append((a0, a1, "[" + ",".join(tokens) + "]"))
        a0, a1 = _array_span(text, self.base + [K_ITEMS])
        removed_codes = {(p << 4) | li for li in range(1, 6) for p in drop[li]}
        items = [v for v in view.items if v not in removed_codes]
        items = [(shift(v >> 4, v & 15) << 4) | (v & 15) for v in items]
        replacements.append((a0, a1, "[" + ",".join(str(v) for v in items) + "]"))
        if dropped_parents:
            a0, a1 = _array_span(text, self.base + [K_PARENTS])
            spans = _element_spans(text, a0)
            tokens = [text[s0:e0] for i, (s0, e0) in enumerate(spans) if i not in dropped_parents]
            replacements.append((a0, a1, "[" + ",".join(tokens) + "]"))
        replacements.sort(reverse=True)
        for a0, a1, token in replacements:
            text = text[:a0] + token + text[a1:]
        self.doc.sections[self.index].text = text.encode("utf-8")
        self.doc.dirty.add(self.index)
        self.touched.add(self.index)
        for r in view.rows:
            if r["guid"] in gone:
                self.removed.append((r["list"], r["guid"], r["parent_guid"], r["item"], r["slot"], r["qty"]))
        self.added = [a for a in self.added if a[1] not in gone]
        self._load(InventoryView(self.doc, self.character))
        for g in gone:
            self.positions.pop(g, None)

    def verify(self, before: InventoryView | None = None) -> None:
        self.flush()
        for sec in self.touched:
            try:
                json.loads(self.doc.text(sec))
            except ValueError:
                raise EditError("verify_failed", "An edit left a section STUMF can't read back.") from None
        if before is None:
            return
        after = InventoryView(self.doc, self.character)
        expected = before.signature() + Counter(self.added)
        expected.subtract(Counter(self.removed))
        for old, new in self.changed:
            if expected[old] > 0:
                expected[old] -= 1
                expected[new] += 1
        expected = +expected
        if after.signature() != expected:
            raise EditError("verify_failed", "The inventory didn't come out as planned, so nothing was changed.")


def _array_span(text: str, path: list) -> tuple[int, int]:
    """The span of the array at path, looking inside a {"$content": ..., "$data": [...]} wrapper."""
    start, end = locate(text, path)
    if text[start] == "{":
        start, end = locate(text, list(path) + ["$data"])
    if text[start] != "[":
        raise EditError("path_missing", "Expected a list in the save.")
    return start, end


def _element_spans(text: str, start: int) -> list[tuple[int, int]]:
    """(start, end) of every element of the array that opens at start."""
    out = []
    i = _skip_ws(text, start + 1)
    while text[i] != "]":
        _, after = _decoder.raw_decode(text, i)
        out.append((i, after))
        i = _skip_ws(text, after)
        if text[i] == ",":
            i = _skip_ws(text, i + 1)
    return out


def _verify(before: InventoryView, writer: _Writer) -> None:
    writer.verify(before)


def _snapshot(doc: JsavDocument) -> list[bytes]:
    return [s.text for s in doc.sections]


def _restore(doc: JsavDocument, snap: list[bytes]) -> None:
    for section, text in zip(doc.sections, snap):
        section.text = text


def _write_gun(writer: "_Writer", view: InventoryView, gun: int, recipe: dict, inv_id: int) -> int:
    """One owned gun: weapons-list row, its default kit and parts (equipped), and its history entry."""
    weapon = writer.add_row(3, view.container, gun, OWNED_SLOT, 1, False, {
        DAMAGE: 0, ATTACH: M32, X73: 0, LOCATIONS: 0, SOURCES: inv_id, FAVOURITE: True, X08: True, X59: False})
    if recipe.get("kit"):
        kit = writer.add_row(1, weapon, _h(recipe["kit"]), _h(recipe["kitSlot"]), 1, True)
        for part, slot in recipe["parts"]:
            writer.add_row(1, kit, _h(part), _h(slot), 1, True)
    writer._insert_history(gun)
    return weapon


def _gun_recipe(character: int, gun_name: str) -> tuple[dict | None, bool]:
    """(recipe, experimental) for adding a gun to this character, or (None, False) when none is known."""
    data = catalog()
    if gun_name in data["offered"][CHARACTER_KEYS[character]] and gun_name in data["guns"]:
        return data["guns"][gun_name], False
    if gun_name in data["guns"]:
        return data["guns"][gun_name], True
    if gun_name in data.get("experimentalGuns", {}):
        return data["experimentalGuns"][gun_name], True
    return None, False


def _owned_weapon_rows(view: InventoryView) -> dict[int, dict]:
    out: dict[int, dict] = {}
    for r in view.rows:
        if r["list"] == 3 and r["parent_guid"] == view.container and r["slot"] == OWNED_SLOT:
            out.setdefault(r["item"], r)
    return out


def _kits_under(view: InventoryView, weapon_guid: int) -> list[dict]:
    return [r for r in view.rows if r["list"] == 1 and r["parent_guid"] == weapon_guid]


# ------------------------------------------------------------------------------------------------ views
def offers(doc: JsavDocument) -> dict:
    """What can be added for each protagonist, and what each already has."""
    data = catalog()
    out: dict[str, Any] = {"characters": []}
    for character, key in enumerate(CHARACTER_KEYS):
        try:
            view = InventoryView(doc, character)
        except EditError as exc:
            out["characters"].append({"index": character, "name": key.title(), "error": str(exc)})
            continue
        guns = []
        for spec in data["offered"][key]:
            h = names.joaat(spec)
            thrown = spec in data["thrown"]
            guns.append({"spec": spec, "label": names.label(h, "items"), "thrown": thrown,
                         "owned": h in view.weapons, "experimental": False,
                         "parts": 0 if thrown else len(data["guns"][spec]["parts"])})
        extra = [s for s in data["guns"] if s not in data["offered"][key]] + list(data.get("experimentalGuns", {}))
        for spec in extra:
            recipe, _ = _gun_recipe(character, spec)
            h = names.joaat(spec)
            label = names.label(h, "items")
            if label.startswith("0x"):
                label = data.get("experimentalGuns", {}).get(spec, {}).get("label") or spec.replace("weaponspec_", "").replace("_", " ")
            guns.append({"spec": spec, "label": label, "thrown": False, "owned": h in view.weapons,
                         "experimental": True, "parts": len(recipe["parts"]) if recipe else 0})
        owned_rows_f = _owned_weapon_rows(view)
        finishes = []
        for f in data.get("finishes", []):
            gun_row = owned_rows_f.get(int(f["gun"], 16))
            if gun_row is None:
                continue
            held = any(k["item"] == int(f["kit"], 16) for k in _kits_under(view, gun_row["guid"]))
            finishes.append({"kit": f["kit"], "label": f["label"], "gun": names.label(int(f["gun"], 16), "items"),
                             "held": held, "gameWritten": f["gameWritten"]})
        ammo = [{"type": a["type"], "item": a["item"], "label": a["label"], "full": a["full"], "tier": a["tier"],
                 "owned": names.joaat(a["item"]) in view.ammo} for a in data["ammo"]]
        owned_rows = _owned_weapon_rows(view)
        legendary = []
        for entry in data.get("legendary", []):
            kit, gun = int(entry["kit"], 16), int(entry["gunHash"], 16)
            row = owned_rows.get(gun)
            held = bool(row) and any(k["item"] == kit for k in _kits_under(view, row["guid"]))
            recipe, experimental = _gun_recipe(character, entry["gun"])
            legendary.append({"kit": entry["kit"], "label": entry["label"], "gun": names.label(gun, "items"),
                              "held": held, "gunOwned": bool(row), "addable": bool(row) or recipe is not None,
                              "experimental": experimental or not entry["gameWritten"], "edition": entry["edition"]})
        out["characters"].append({"index": character, "name": key.title(), "guns": guns, "ammo": ammo,
                                  "legendary": legendary, "finishes": finishes, "hasContainer": view.container is not None,
                                  "items": len(view.items)})
    return out


# ------------------------------------------------------------------------------------------------ edits
def add_ammo(doc: JsavDocument, character: int, ammo_types: list[str]) -> list[str]:
    data = {a["type"]: a for a in catalog()["ammo"]}
    view = InventoryView(doc, character)
    writer = _Writer(view)
    snap = _snapshot(doc)
    added = []
    try:
        for ammo_type in ammo_types:
            entry = data.get(ammo_type)
            if entry is None:
                raise EditError("bad_request", f"Unknown ammo type {ammo_type}.")
            item = names.joaat(entry["item"])
            if item in view.ammo or any(a[3] == item for a in writer.added):
                continue
            writer.add_row(1, view.root, item, AMMO_SLOT, int(entry["full"]), False)
            added.append(entry["label"])
        _verify(view, writer)
    except Exception:
        _restore(doc, snap)
        raise
    return added


def add_guns(doc: JsavDocument, character: int, specs: list[str]) -> list[str]:
    data = catalog()
    offered = set(data["offered"][CHARACTER_KEYS[character]])
    view = InventoryView(doc, character)
    if view.container is None:
        raise EditError("inventory_layout", "This character has no weapon locker in this save yet.")
    writer = _Writer(view)
    snap = _snapshot(doc)
    added = []
    inv_id = INVENTORY_ID[character]
    try:
        for spec in specs:
            h = names.joaat(spec)
            if spec not in offered:
                recipe, _ = _gun_recipe(character, spec)
                if recipe is None or spec in data["thrown"]:
                    raise EditError("not_offered", f"{spec} can't be added to {CHARACTER_KEYS[character].title()}.")
                if h in view.weapons or any(a[0] == 3 and a[3] == h for a in writer.added):
                    continue
                _write_gun(writer, view, h, recipe, inv_id)
                added.append(names.label(h, "items"))
                continue
            if h in view.weapons or any(a[0] == 3 and a[3] == h for a in writer.added):
                continue
            if spec in data["thrown"]:
                ammo = data["thrown"][spec]
                ammo_item = names.joaat(ammo["ammo"])
                if ammo_item in view.ammo:
                    continue
                damage, x73 = data["thrownColumns"].get(spec, [0, 0])
                writer.add_row(3, view.container, h, UNOWNED_SLOT, 1, False, {
                    DAMAGE: damage, ATTACH: M32, X73: x73, LOCATIONS: inv_id, SOURCES: 0,
                    FAVOURITE: True, X08: True, X59: False})
                writer.add_row(1, view.root, ammo_item, AMMO_SLOT, int(ammo["amount"]), False)
            else:
                _write_gun(writer, view, h, data["guns"][spec], inv_id)
            added.append(names.label(h, "items"))
        _verify(view, writer)
    except Exception:
        _restore(doc, snap)
        raise
    return added


K_AWARDS, K_AWARD_IDS, K_AWARD_COUNTS = "$0x767f4a33", "$0x1234eb01", "$0x1085b437"
K_UNLOCK_IDS, K_UNLOCK_STATES = "$0xc17a88eb", "$0xd681b464"


def _mark_unlocked(doc: JsavDocument, item: int) -> bool:
    """Set the owned-variant state (| 15) for an item in the save's unlock lists, as the game does for owned kits."""
    for section_hex in catalog().get("unlockSections", []):
        section_hash = int(section_hex, 16)
        if not doc.has(section_hash):
            continue
        index = doc.index_of(section_hash)
        base = [CODE_BLOCK, f"$0x{section_hash:08x}"]
        try:
            block = doc.sections[index].json()[CODE_BLOCK][f"$0x{section_hash:08x}"]
            ids = [int(x) & M32 for x in _values(block[K_UNLOCK_IDS])]
            states_node = block[K_UNLOCK_STATES]
            states = _values(states_node)
        except (KeyError, TypeError, ValueError, EditError):
            continue
        if item not in ids or len(ids) != len(states):
            continue
        i = ids.index(item)
        old = int(states[i])
        if old | 15 != old:
            path = base + [K_UNLOCK_STATES] + (["$data"] if isinstance(states_node, dict) else []) + [i]
            doc.set_value(index, path, old | 15, expect=states[i])
        return True
    return False


def add_legendary(doc: JsavDocument, character: int, kits: list[str]) -> list[str]:
    """Give legendary (standout) weapons: the gun first when missing, then the finish's kit row under it, equipped,
    with the gun's other kits unequipped, its award recorded and its unlock state set the way the game sets it."""
    data = catalog()
    table = {e["kit"].lower(): e for e in data.get("legendary", [])}
    view = InventoryView(doc, character)
    if view.container is None:
        raise EditError("inventory_layout", "This character has no weapon locker in this save yet.")
    writer = _Writer(view)
    snap = _snapshot(doc)
    inv_id = INVENTORY_ID[character]
    owned_rows = _owned_weapon_rows(view)
    added, award_ids, unequip = [], [], []
    new_weapons: dict[int, int] = {}
    last_new: dict[int, int] = {}
    try:
        for kit_hex in kits:
            entry = table.get(kit_hex.lower())
            if entry is None:
                raise EditError("bad_request", f"Unknown legendary weapon {kit_hex}.")
            kit, gun, slot = int(entry["kit"], 16), int(entry["gunHash"], 16), int(entry["slot"], 16)
            row = owned_rows.get(gun)
            if row is not None and any(k["item"] == kit for k in _kits_under(view, row["guid"])):
                continue
            if row is not None:
                weapon_guid = row["guid"]
                unequip += [k for k in _kits_under(view, weapon_guid) if k not in unequip]
            elif gun in new_weapons:
                weapon_guid = new_weapons[gun]
            else:
                recipe, _ = _gun_recipe(character, entry["gun"])
                if recipe is None:
                    raise EditError("not_offered", f"{entry['label']} needs its base gun, which can't be added yet. "
                                                   "Get the gun in game first.")
                weapon_guid = _write_gun(writer, view, gun, recipe, inv_id)
                new_weapons[gun] = weapon_guid
            previous = last_new.get(weapon_guid)
            if previous is not None:
                writer.flush()  # several finishes for one gun: the last one is the one in use
                _, pos = writer.positions[previous]
                doc.set_value(view.index, writer.base + [LISTS[0], F, pos], False, expect=True)
            last_new[weapon_guid] = writer.add_row(1, weapon_guid, kit, slot, 1, True)
            if entry.get("award"):
                award_ids.append(int(entry["award"]))
            added.append(entry["label"])
        writer.flush()
        # the finish is the one in use: every other kit on that gun goes back in the case
        main_flags = _values(view.inv[LISTS[0]][F])
        for k in unequip:
            if main_flags[k["pos"]]:
                doc.set_value(view.index, writer.base + [LISTS[0], F, k["pos"]], False, expect=True)
        for gun, weapon_guid in new_weapons.items():
            after = InventoryView(doc, character)
            for k in after.rows:
                if k["list"] == 1 and k["parent_guid"] == weapon_guid and not any(
                        k["item"] == int(e["kit"], 16) for e in table.values()):
                    flags = _values(after.inv[LISTS[0]][F])
                    if flags[k["pos"]]:
                        doc.set_value(view.index, writer.base + [LISTS[0], F, k["pos"]], False, expect=True)
        if award_ids and K_AWARDS in view.inv:
            have = {int(x) & M32 for x in _values(view.inv[K_AWARDS][K_AWARD_IDS])}
            for award in award_ids:
                if award & M32 not in have:
                    writer._append(writer.base + [K_AWARDS, K_AWARD_COUNTS], "1")
                    writer._append(writer.base + [K_AWARDS, K_AWARD_IDS], str(award))
                    have.add(award & M32)
        _verify(view, writer)
        for kit_hex in kits:
            entry = table.get(kit_hex.lower())
            if entry and entry["label"] in added:
                _mark_unlocked(doc, int(entry["kit"], 16))
    except Exception:
        _restore(doc, snap)
        raise
    return added


# ------------------------------------------------------------------------------------------------ consumables
POCKET_SLOT = names.joaat("slotid_pocket")


def consumables_view(doc: JsavDocument) -> list[dict]:
    data = catalog().get("consumables", [])
    out = []
    for character, key in enumerate(CHARACTER_KEYS):
        try:
            view = InventoryView(doc, character)
        except EditError as exc:
            out.append({"index": character, "name": key.title(), "error": str(exc)})
            continue
        rows = {}
        for r in view.rows:
            if r["list"] == 1 and r["slot"] == POCKET_SLOT and r["parent_guid"] == view.root:
                rows.setdefault(r["item"], r)
        items = []
        for c in data:
            row = rows.get(int(c["item"], 16))
            items.append({"key": c["key"], "label": c["label"], "max": c["max"], "experimental": c["experimental"],
                          "count": row["qty"] if row else 0})
        out.append({"index": character, "name": key.title(), "items": items})
    return out


def set_consumables(doc: JsavDocument, character: int, wanted: dict[str, int]) -> list[str]:
    """Set carried consumables: an existing row is changed in place, a missing one is added the way the game adds it
    (a main-list row under the character at slotid_pocket). Counts never go past what the game itself writes."""
    table = {c["key"]: c for c in catalog().get("consumables", [])}
    view = InventoryView(doc, character)
    writer = _Writer(view)
    snap = _snapshot(doc)
    changed = []
    try:
        rows = {}
        for r in view.rows:
            if r["list"] == 1 and r["slot"] == POCKET_SLOT and r["parent_guid"] == view.root:
                rows.setdefault(r["item"], r)
        for key, count in wanted.items():
            entry = table.get(key)
            if entry is None:
                raise EditError("bad_request", f"Unknown consumable {key}.")
            count = entry["max"] if count == "max" else int(count)
            if not 0 <= count <= entry["max"]:
                raise EditError("out_of_range", f"{entry['label']} holds 0 to {entry['max']}.")
            item = int(entry["item"], 16)
            row = rows.get(item)
            if row is None:
                if count == 0:
                    continue
                writer.add_row(1, view.root, item, POCKET_SLOT, count, False)
            elif row["qty"] != count:
                if count == 0:
                    raise EditError("bad_request", f"Use up your last {entry['label']} in game to remove it.")
                qty_node = view.inv[LISTS[0]][Q]
                path = writer.base + [LISTS[0], Q] + (["$data"] if isinstance(qty_node, dict) else []) + [row["pos"]]
                doc.set_value(view.index, path, count, expect=row["qty"])
                row = dict(row, qty=count)
                view.rows[view.rows.index(rows[item])]["qty"] = count
            else:
                continue
            changed.append(f"{entry['label']} {count}")
        _verify(view, writer)
    except Exception:
        _restore(doc, snap)
        raise
    return changed


# ------------------------------------------------------------------------------------------------ story cheats
CHEAT_BIT = 2


def _unlock_entries(doc: JsavDocument) -> dict[int, tuple[int, list, int, int]]:
    """{item id: (section index, path to its state, state, raw state)} across the save's unlock lists."""
    out = {}
    for section_hex in catalog().get("unlockSections", []):
        section_hash = int(section_hex, 16)
        if not doc.has(section_hash):
            continue
        index = doc.index_of(section_hash)
        try:
            block = doc.sections[index].json()[CODE_BLOCK][f"$0x{section_hash:08x}"]
            ids = [int(x) & M32 for x in _values(block[K_UNLOCK_IDS])]
            node = block[K_UNLOCK_STATES]
            states = _values(node)
        except (KeyError, TypeError, ValueError, EditError):
            continue
        if len(ids) != len(states):
            continue
        base = [CODE_BLOCK, f"$0x{section_hash:08x}", K_UNLOCK_STATES] + (["$data"] if isinstance(node, dict) else [])
        for i, item in enumerate(ids):
            out.setdefault(item, (index, base + [i], int(states[i]), states[i]))
    return out


def cheats_view(doc: JsavDocument) -> dict:
    entries = _unlock_entries(doc)
    data = catalog()
    marker = entries.get(int(data["storyMarker"], 16))
    cheats = []
    for c in data.get("cheats", []):
        e = entries.get(int(c["unlock"], 16))
        cheats.append({"name": c["name"], "unlock": c["unlock"], "buttons": c["buttons"], "present": e is not None,
                       "unlocked": bool(e and e[2] & CHEAT_BIT)})
    return {"cheats": cheats, "storyMarker": None if marker is None else bool(marker[2] & CHEAT_BIT)}


def unlock_cheats(doc: JsavDocument, unlock_ids: list[str], story_flag: bool = False) -> list[str]:
    """Set the unlock bit of each chosen cheat (state | 2), the bit the game sets when it hands a cheat out."""
    data = catalog()
    names_by_id = {int(c["unlock"], 16): c["name"] for c in data.get("cheats", [])}
    entries = _unlock_entries(doc)
    snap = _snapshot(doc)
    done = []
    try:
        targets = [int(x, 16) for x in unlock_ids]
        if story_flag:
            targets.append(int(data["storyMarker"], 16))
        for item in targets:
            if item not in names_by_id and item != int(data["storyMarker"], 16):
                raise EditError("bad_request", "Unknown cheat.")
            entry = entries.get(item)
            if entry is None:
                continue
            index, path, state, raw = entry
            if state & CHEAT_BIT:
                continue
            doc.set_value(index, path, state | CHEAT_BIT, expect=raw)
            done.append(names_by_id.get(item, "Use cheats before the ending"))
    except Exception:
        _restore(doc, snap)
        raise
    return done


# ------------------------------------------------------------------------------------------------ gym memberships
DOCUMENT_SLOT = names.joaat("slotid_document")
SP_PLAYER = names.joaat("sp_player")


def gyms_view(doc: JsavDocument) -> dict:
    try:
        view = InventoryView(doc, 0)
    except EditError as exc:
        return {"available": False, "reason": str(exc)}
    owner = [r for r in view.rows if r["item"] == SP_PLAYER]
    owned = {r["item"] for r in view.rows if r["slot"] == DOCUMENT_SLOT}
    gyms = [{"id": g["id"], "label": g["label"], "confirmed": g["confirmed"],
             "owned": names.joaat(f"document_membership_gym_{g['id']}") in owned} for g in catalog().get("gyms", [])]
    return {"available": len(owner) == 1, "reason": "" if len(owner) == 1 else "The player's documents entry wasn't found.",
            "gyms": gyms}


def add_gyms(doc: JsavDocument, ids: list[str]) -> list[str]:
    """Gym memberships: a document row per gym under the player's sp_player entry, as the game adds a bought
    membership, and the memberships-owned counter raised by as many."""
    from .editors import Stats
    table = {g["id"]: g for g in catalog().get("gyms", [])}
    view = InventoryView(doc, 0)
    owners = [r for r in view.rows if r["item"] == SP_PLAYER]
    if len(owners) != 1:
        raise EditError("inventory_layout", "The player's documents entry wasn't found in this save.")
    owned = {r["item"] for r in view.rows if r["slot"] == DOCUMENT_SLOT}
    writer = _Writer(view)
    snap = _snapshot(doc)
    added = []
    try:
        for gym in ids:
            if gym not in table:
                raise EditError("bad_request", f"Unknown gym {gym}.")
            item = names.joaat(f"document_membership_gym_{gym}")
            if item in owned or any(a[3] == item for a in writer.added):
                continue
            writer.add_row(1, owners[0]["guid"], item, DOCUMENT_SLOT, 1, False)
            added.append(table[gym]["label"])
        _verify(view, writer)
        if added:
            stats = Stats(doc)
            rows = [r for r in stats.rows() if r.base == "gymmembershipowned"]
            if len(rows) == 1:
                lo_hi = 127 if rows[0].kind == "u8" else 2**31 - 1
                stats.set(rows[0].group, rows[0].row, min(lo_hi, int(rows[0].value) + len(added)), expect=rows[0].value)
    except Exception:
        _restore(doc, snap)
        raise
    return added



def add_finishes(doc: JsavDocument, character: int, kits: list[str]) -> list[str]:
    """Weapon finishes (kits) for guns the character owns: a kit row under the gun, not in use, and its unlock state
    set to the owned-variant state so the weapon locker can equip it."""
    table = {f["kit"].lower(): f for f in catalog().get("finishes", [])}
    view = InventoryView(doc, character)
    owned_rows = _owned_weapon_rows(view)
    writer = _Writer(view)
    snap = _snapshot(doc)
    added, items = [], []
    try:
        for kit_hex in kits:
            f = table.get(kit_hex.lower())
            if f is None:
                raise EditError("bad_request", "Unknown finish.")
            row = owned_rows.get(int(f["gun"], 16))
            if row is None:
                raise EditError("not_offered", f"Get the gun for {f['label']} first.")
            kit = int(f["kit"], 16)
            if any(k["item"] == kit for k in _kits_under(view, row["guid"])) or any(a[3] == kit and a[2] == row["guid"] for a in writer.added):
                continue
            writer.add_row(1, row["guid"], kit, int(f["slot"], 16), 1, False)
            added.append(f["label"])
            items.append(kit)
        _verify(view, writer)
        for kit in items:
            _mark_unlocked(doc, kit)
    except Exception:
        _restore(doc, snap)
        raise
    return added
