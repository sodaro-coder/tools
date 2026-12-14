"""Wardrobe and looks: clothing, cosmetics, the barber, tattoos and saved outfits, written the way the game writes them.

Where the game keeps them (facts from public save research; STUMF's own code):
  * the inventory (section 0xd3f59a5e), each character's own: everything they own sits under their `wardrobe` container
    (at slotid_wardrobe under the character's root). Clothing, accessories and the game's own piercings are one row of
    the wardrobe list (list 4: the six usual columns plus WearStatusHashes, 0 for a garment not worn), Quantities 1.
    Make-up, nail polish, toenails, grillz, the other piercings, hair and tattoos are one main-list row under the
    wardrobe. Phone cases, tints, wallpapers and ringtones are one main-list row under phone_mod_container.
  * the barber slots: the character keeps exactly one row at each of hairstyle, hair colour (and Jason's beard, beard
    colour and chest hair). A barber visit swaps that row's item.
  * tattoos: one row each at slotid_tattoo, in the order bought; the last one has EquippedFlags true.
  * PlayerAppearance (section 0x9653b39d): per character (Jason's entry then Lucia's) 31 look records. Each holds the
    kits worn, {KitName, StateName (BASE 0x44e21c90 for most)}. The base look 0x3db5f65a and a few others carry the
    hair, beard and tattoos; 11 records are the saved-outfit slots, of which the game lists 10 and never shows
    0xa1205245. A saved outfit carries its own name (the game's "Outfit" label 0xcbe62f7c for one a player saves).
  * the unlock lists: a garment listed at 0 is hidden in the wardrobe; the game hands an owned one out at 15.

Not byte for byte what the game writes, in the order of things only: new rows go at the end of their list (the game
puts them after the wardrobe's last child) and a barber swap keeps the row's GUID. Everything here is checked after
writing (the inventory is exactly the old one plus or minus the planned rows; every look record holds exactly the
planned kits; every other record is untouched) and undone on any mismatch.
"""
from __future__ import annotations

import base64
import gzip
import json
import re
import zlib
from functools import lru_cache
from pathlib import Path
from typing import Any

from . import arsenal, names
from .arsenal import F, I, LISTS, InventoryView, _array_span, _element_spans, _restore, _snapshot, _Writer, _values
from .jsav import CODE_BLOCK, EditError, JsavDocument

M32 = 0xFFFFFFFF
J = names.joaat
DATA = Path(__file__).resolve().parents[1] / "data" / "wardrobe.json.gz"

CHARACTERS = ("lucia", "jason")
LETTER = ("L", "J")
WARDROBE, WARDROBE_SLOT = J("wardrobe"), J("slotid_wardrobe")
PHONE, PHONE_SLOT = J("phone_mod_container"), J("slotid_phone_mods")
WEAR = "$0x9dac6294"  # WearStatusHashes, the wardrobe list's seventh column
SLOT_TATTOO = J("slotid_tattoo")
BARBER_SLOT = {"style": 0x68146FBF, "colour": 0xC428C925, "beard": 0x1EEEB258, "beardColour": 0x104DDB0A,
               "chest": 0xDA736954}
SLOT_KIND = {v: k for k, v in BARBER_SLOT.items()}
PHONE_KINDS = {"phone_case", "phone_tint", "phone_wallpaper", "phone_ringtone"}
KIND_LABEL = {"clothing": "Clothing", "hair": "Hair", "makeup": "Make-up", "nail_polish": "Nail polish",
              "toenail_polish": "Toenail polish", "grillz": "Grillz", "piercing": "Piercings", "phone_case": "Phone case",
              "phone_tint": "Phone tint", "phone_wallpaper": "Wallpaper", "phone_ringtone": "Ringtone"}
TAG_LABEL = {"g": "game", "e": "edited", "d": "edition", "s": "story", "w": "watch", "a": "gamedata", "i": "itemdb"}

SEC_LOOKS = 0x9653B39D
K_OUTFITS, K_SAVED, K_KITS, K_PEDS, K_LABEL, K_FLAG = (
    "$0x32fe6867", "$0x05d6ce7c", "$0xfb5bb20d", "$0x890aca98", "$0xce95106e", "$0xd690d968")
K_NAME, K_STATE, K_ACTIVE = "$0x65121749", "$0x3eaddcd7", "$0x6a7e136d"
ENTRY_KEY = (J("player_lucia"), J("player_jason"))
BASE_STATE = 0x44E21C90
OUTFIT_LABEL = 0xCBE62F7C  # the game's "Outfit": the name of an outfit a player saves
HIDDEN_SLOT = 0xA1205245   # the outfit slot the game never lists
BASE_LOOK = 0x3DB5F65A
LOOKS = (0x13CBED55, 0x2750D0B2, BASE_LOOK, 0xA714BF1A)  # the game's look records that follow hair and tattoos
OUTFIT_LIMIT = 10
MAX_KITS = 60
ITEM_LIMIT = 4095   # the inventory size every game build is known to load
ITEM_MAX = 5492     # the most items the game itself has written for one character (experimental ceiling)
UNLOCKED = 15
SHARE_PREFIX = "STUMF-OUT1-"


# ------------------------------------------------------------------------------------------------ data
@lru_cache(maxsize=1)
def data() -> dict:
    d = json.loads(gzip.decompress(DATA.read_bytes()))
    items = {}
    for iid, kind, who, li, slot, cat, name, tags in d["items"]:
        items[int(iid, 16)] = {"id": iid, "kind": kind, "who": who, "list": li, "slot": int(slot, 16), "cat": cat,
                               "name": name, "tags": tags}
    d["byId"] = items
    d["tattooById"] = {int(t[0], 16): {"id": t[0], "who": t[1], "name": t[2], "style": t[3], "parlour": bool(t[4])}
                       for t in d["tattoos"]}
    b = d["barber"]
    d["hairStyles"] = ({int(x, 16) for x in d["hair"]["styles"]} | {int(x, 16) for x in b["allStyles"]}
                       | {int(x[0], 16) for k in ("lucia", "jason") for x in d["storyHair"][k]})
    d["hairColours"] = ({int(x, 16) for x in d["hair"]["colours"]} | {int(x, 16) for x in b["allColours"]}
                        | {int(d["storyHair"]["colour"])})
    d["beardKits"] = ({int(x, 16) for x in b["allBeards"]} | {int(x, 16) for x in b["beardWorn"].values()}
                      | {int(x[0], 16) for x in d["storyHair"]["beards"]})
    d["beardColourKits"] = {int(w, 16): [int(s, 16) for s in subs] for w, subs in b["beardColourWorn"].values()}
    d["brows"] = {int(x[0], 16) for x in d["storyHair"]["brows"]}
    d["lashes"] = {int(x[0], 16) for x in d["storyHair"]["lashes"]}
    d["outfitSlotIds"] = [int(x, 16) for x in d["outfitSlots"]]
    return d


def _who(key: str) -> int:
    if key not in CHARACTERS:
        raise EditError("bad_request", "Pick Lucia or Jason.")
    return CHARACTERS.index(key)


def _hex(v: str | int) -> int:
    if isinstance(v, int):
        return v & M32
    try:
        return int(str(v).strip().lower().removeprefix("0x"), 16) & M32
    except ValueError:
        raise EditError("bad_request", f"'{v}' isn't an item id.") from None


def item_name(iid: int) -> str:
    d = data()
    if iid in d["byId"] and d["byId"][iid]["name"]:
        return d["byId"][iid]["name"]
    t = d["tattooById"].get(iid)
    if t and t["name"]:
        return t["name"] + (f" ({t['style']})" if t["style"] else "")
    n = d["barber"]["names"].get(f"{iid:08x}")
    if n:
        return n
    for k in ("lucia", "jason", "beards", "brows", "lashes"):
        for x in d["storyHair"][k]:
            if int(x[0], 16) == iid:
                return x[1]
    if iid == int(d["storyHair"]["colour"]):
        return "Story dark"
    return names.name(iid) if hasattr(names, "name") else f"0x{iid:08x}"


# ------------------------------------------------------------------------------------------------ the inventory side
class Closet:
    """One character's wardrobe as the inventory holds it."""

    def __init__(self, doc: JsavDocument, character: int) -> None:
        self.doc, self.character = doc, character
        self.view = InventoryView(doc, character)
        v = self.view
        ward = [r for r in v.rows if r["list"] == 1 and r["item"] == WARDROBE and r["slot"] == WARDROBE_SLOT]
        if len(ward) != 1:
            raise EditError("wardrobe_layout", f"{CHARACTERS[character].title()}'s wardrobe wasn't found in this save.")
        self.wardrobe = ward[0]["guid"]
        phones = [r for r in v.rows if r["list"] == 1 and r["item"] == PHONE and r["slot"] == PHONE_SLOT]
        self.phone = phones[0]["guid"] if len(phones) == 1 else None
        cols = v.columns[4]
        if WEAR not in cols or len(cols) != 7:
            raise EditError("wardrobe_layout", "The wardrobe list's columns aren't laid out as the game writes them.")
        flags = _values(v.inv[LISTS[0]][F])
        self.flag = {r["guid"]: bool(flags[r["pos"]]) for r in v.rows if r["list"] == 1}
        wflags = _values(v.inv[LISTS[3]][F])
        self.flag.update({r["guid"]: bool(wflags[r["pos"]]) for r in v.rows if r["list"] == 4})
        under = {self.wardrobe} | ({self.phone} if self.phone else set())
        self.rows = [r for r in v.rows if r["parent_guid"] in under and r["list"] in (1, 4)]
        self.owned = {r["item"] for r in self.rows}
        self.tattoos = [r for r in self.rows if r["list"] == 1 and r["slot"] == SLOT_TATTOO and r["parent_guid"] == self.wardrobe]
        self.barber = {k: [r for r in self.rows if r["list"] == 1 and r["slot"] == s and r["parent_guid"] == self.wardrobe]
                       for k, s in BARBER_SLOT.items()}
        self.children = {r["parent_guid"] for r in v.rows}
        self.count = len(v.items)


# ------------------------------------------------------------------------------------------------ the looks side
class Looks:
    """PlayerAppearance: both characters' look records, read with their paths so kits can be rewritten in place."""

    def __init__(self, doc: JsavDocument) -> None:
        self.doc = doc
        if not doc.has(SEC_LOOKS):
            raise EditError("looks_missing", "This save has no PlayerAppearance section.")
        self.index = doc.index_of(SEC_LOOKS)
        try:
            entries = doc.sections[self.index].json()[CODE_BLOCK][f"$0x{SEC_LOOKS:08x}"][K_OUTFITS]
        except (KeyError, TypeError):
            raise EditError("looks_layout", "PlayerAppearance isn't laid out as the game writes it.") from None
        if not isinstance(entries, list):
            raise EditError("looks_layout", "PlayerAppearance isn't laid out as the game writes it.")
        self.entries: dict[int, dict] = {}
        for ei, e in enumerate(entries):
            try:
                key = _hex(e["$key"])
                saved = e[K_SAVED]
            except (KeyError, TypeError, EditError):
                raise EditError("looks_layout", "A PlayerAppearance entry isn't laid out as the game writes it.") from None
            if key not in ENTRY_KEY:
                continue
            ch = ENTRY_KEY.index(key)
            recs = []
            for ri, r in enumerate(saved):
                try:
                    kits = [(_hex(k[K_NAME]["$data"]), _hex(k[K_STATE]["$data"])) for k in r[K_KITS]]
                    label = r[K_LABEL]
                    label = _hex(label["$data"]) if isinstance(label, dict) else int(label) & M32
                    recs.append({"ei": ei, "ri": ri, "key": _hex(r["$key"]), "kits": kits, "label": label,
                                 "flag": r.get(K_FLAG, 0)})
                except (KeyError, TypeError, ValueError, EditError):
                    raise EditError("looks_layout", "A look record isn't laid out as the game writes it.") from None
            active = e.get(K_ACTIVE)
            try:
                active = _hex(active["$data"]) if isinstance(active, dict) else (int(active) & M32 if active else 0)
            except (TypeError, ValueError, EditError):
                active = 0
            self.entries[ch] = {"ei": ei, "records": recs, "active": active}
        for ch in (0, 1):
            if ch not in self.entries:
                raise EditError("looks_layout", f"{CHARACTERS[ch].title()}'s looks weren't found in PlayerAppearance.")

    def path(self, rec: dict, *rest) -> list:
        return [CODE_BLOCK, f"$0x{SEC_LOOKS:08x}", K_OUTFITS, rec["ei"], K_SAVED, rec["ri"], *rest]

    def records(self, ch: int) -> list[dict]:
        return self.entries[ch]["records"]

    def record(self, ch: int, key: int) -> dict | None:
        return next((r for r in self.records(ch) if r["key"] == key), None)

    def looks(self, ch: int) -> list[dict]:
        """The records that aren't saved-outfit slots: the character's own looks."""
        slots = set(data()["outfitSlotIds"])
        return [r for r in self.records(ch) if r["key"] not in slots]

    def outfit_slots(self, ch: int) -> list[dict]:
        slots = set(data()["outfitSlotIds"])
        return [r for r in self.records(ch) if r["key"] in slots]


def _kit_token(name: int, state: int) -> str:
    return '{"%s":{"$data":"0x%08x"},"%s":{"$data":"0x%08x"}}' % (K_NAME, name & M32, K_STATE, state & M32)


class _KitPlan:
    """Planned kit lists for look records, written as whole arrays: kits that stay keep the text the game wrote, a
    swapped kit changes only its 8 hex digits, a new kit is written in the game's compact form."""

    def __init__(self, looks: Looks) -> None:
        self.looks = looks
        self.plans: dict[tuple[int, int], list[tuple[int, int, int | None]]] = {}  # (ei, ri) -> [(name, state, src)]
        self.recs: dict[tuple[int, int], dict] = {}

    def get(self, rec: dict) -> list[tuple[int, int, int | None]]:
        k = (rec["ei"], rec["ri"])
        if k not in self.plans:
            self.plans[k] = [(n, s, i) for i, (n, s) in enumerate(rec["kits"])]
            self.recs[k] = rec
        return self.plans[k]

    def kits(self, rec: dict) -> list[tuple[int, int]]:
        return [(n, s) for n, s, _ in self.get(rec)]

    def swap(self, rec: dict, old: int, new: int) -> bool:
        plan = self.get(rec)
        hit = False
        for i, (n, s, src) in enumerate(plan):
            if n == old:
                plan[i] = (new, s, src)
                hit = True
        return hit

    def add(self, rec: dict, name: int, state: int = BASE_STATE) -> None:
        self.get(rec).append((name, state, None))

    def drop(self, rec: dict, name: int) -> bool:
        plan = self.get(rec)
        kept = [p for p in plan if p[0] != name]
        self.plans[(rec["ei"], rec["ri"])] = kept
        return len(kept) != len(plan)

    def replace(self, rec: dict, kits: list[tuple[int, int]]) -> None:
        self.get(rec)
        self.plans[(rec["ei"], rec["ri"])] = [(n, s, None) for n, s in kits]

    def write(self, writer: _Writer) -> None:
        text = self.looks.doc.text(self.looks.index)
        for key, plan in self.plans.items():
            rec = self.recs[key]
            if [(n, s) for n, s, _ in plan] == rec["kits"]:
                continue
            a0, a1 = _array_span(text, self.looks.path(rec, K_KITS))
            spans = _element_spans(text, a0)
            tokens = []
            for n, s, src in plan:
                if src is None:
                    tokens.append(_kit_token(n, s))
                    continue
                old = text[spans[src][0]:spans[src][1]]
                on, os_ = rec["kits"][src]
                if (on, os_) == (n, s):
                    tokens.append(old)
                else:
                    tok = re.sub(r'(%s"\s*:\s*\{\s*"\$data"\s*:\s*")0x[0-9a-fA-F]{8}' % re.escape(K_NAME),
                                 lambda m: m.group(1) + "0x%08x" % n, old, count=1)
                    tokens.append(tok if tok != old else _kit_token(n, s))
            writer.set(self.looks.index, self.looks.path(rec, K_KITS), "[" + ",".join(tokens) + "]")

    def expected(self) -> dict[tuple[int, int], list[tuple[int, int]]]:
        return {k: [(n, s) for n, s, _ in p] for k, p in self.plans.items()}


def _check_looks(doc: JsavDocument, before: Looks, expected: dict, records: dict | None = None) -> None:
    """Every look record holds exactly the planned kits (or record), every other record is unchanged."""
    after = Looks(doc)
    records = records or {}
    for ch in (0, 1):
        old_recs, new_recs = before.records(ch), after.records(ch)
        if len(old_recs) != len(new_recs):
            raise EditError("verify_failed", "A look record went missing, so nothing was changed.")
        for o, n in zip(old_recs, new_recs):
            k = (o["ei"], o["ri"])
            if k in records:
                want = records[k]
                if (n["key"], n["kits"], n["label"]) != (want["key"], want["kits"], want["label"]):
                    raise EditError("verify_failed", "A saved outfit didn't come out as planned, so nothing was changed.")
                continue
            want_kits = expected.get(k, o["kits"])
            if n["kits"] != want_kits or n["key"] != o["key"] or n["label"] != o["label"]:
                raise EditError("verify_failed", "A look didn't come out as planned, so nothing was changed.")


# ------------------------------------------------------------------------------------------------ reading
def _offered(ch: int, iid: int) -> dict | None:
    it = data()["byId"].get(iid)
    if it is None or LETTER[ch] not in it["who"]:
        return None
    return it


def _hair_of(looks: Looks, ch: int) -> list[dict]:
    """The character's own looks that hold a hairstyle kit (the records a barber visit changes)."""
    styles = data()["hairStyles"]
    return [r for r in looks.looks(ch) if any(n in styles for n, _ in r["kits"])]


def _outfit_view(looks: Looks, ch: int) -> list[dict]:
    out = []
    labels = data()["outfitLabels"]
    active = looks.entries[ch]["active"]
    for n, r in enumerate(looks.outfit_slots(ch), 1):
        state = "empty"
        if r["kits"] and r["label"]:
            state = "used"
        elif r["kits"]:
            state = "unknown"
        elif r["label"] == OUTFIT_LABEL:
            state = "used"
        elif r["label"]:
            state = "leftover"
        out.append({"slot": f"{r['key']:08x}", "n": n, "state": state, "hidden": r["key"] == HIDDEN_SLOT,
                    "worn": r["key"] == active, "label": f"{r['label']:08x}",
                    "name": "Outfit" if r["label"] == OUTFIT_LABEL else labels.get(f"{r['label']:08x}", ""),
                    "kits": [{"id": f"{k:08x}", "state": f"{s:08x}", "name": item_name(k)} for k, s in r["kits"]]})
    return out


def view(doc: JsavDocument) -> dict:
    d = data()
    chars = []
    try:
        looks = Looks(doc)
    except EditError as exc:
        looks, looks_error = None, str(exc)
    else:
        looks_error = ""
    for ch, key in enumerate(CHARACTERS):
        try:
            c = Closet(doc, ch)
        except EditError as exc:
            chars.append({"key": key, "error": str(exc)})
            continue
        kinds: dict[str, int] = {}
        for r in c.rows:
            it = d["byId"].get(r["item"])
            if it:
                kinds[it["kind"]] = kinds.get(it["kind"], 0) + 1
        offered = {}
        for it in d["byId"].values():
            if LETTER[ch] in it["who"]:
                offered[it["kind"]] = offered.get(it["kind"], 0) + 1
        barber = {k: [{"id": f"{r['item']:08x}", "name": item_name(r["item"])} for r in rows]
                  for k, rows in c.barber.items() if rows}
        hair = {}
        if looks is not None:
            for rec in looks.looks(ch):
                if rec["key"] == BASE_LOOK:
                    for n, _ in rec["kits"]:
                        if n in d["hairStyles"]:
                            hair["style"] = {"id": f"{n:08x}", "name": item_name(n)}
                        elif n in d["hairColours"]:
                            hair["colour"] = {"id": f"{n:08x}", "name": item_name(n)}
                        elif n in d["beardKits"]:
                            hair["beard"] = {"id": f"{n:08x}", "name": item_name(n)}
        tattoos = [{"id": f"{r['item']:08x}", "name": item_name(r["item"]), "worn": c.flag.get(r["guid"], False)}
                   for r in c.tattoos]
        chars.append({
            "key": key, "items": c.count, "limit": ITEM_LIMIT, "max": ITEM_MAX, "owned": kinds, "offered": offered,
            "barber": barber, "hair": hair, "tattoos": tattoos,
            "tattoosOffered": sum(1 for t in d["tattooById"].values() if t["who"] == LETTER[ch]),
            "outfits": _outfit_view(looks, ch) if looks is not None else [],
            "barberOptions": barber_options(ch),
        })
    return {"characters": chars, "looksError": looks_error,
            "presets": [{"i": i, "who": p["who"], "name": p["name"], "kits": len(p["kits"])}
                        for i, p in enumerate(d["presets"])],
            "kinds": KIND_LABEL, "tags": TAG_LABEL}


def catalogue(doc: JsavDocument, who: str, kind: str = "", q: str = "", limit: int = 300) -> dict:
    """Search the catalogue for one character, with what they own marked."""
    ch = _who(who)
    d = data()
    try:
        owned = Closet(doc, ch).owned
    except EditError:
        owned = set()
    q = q.strip().lower()
    out, total = [], 0
    if kind == "tattoo":
        pool = [(i, t) for i, t in d["tattooById"].items() if t["who"] == LETTER[ch]]
        for iid, t in sorted(pool, key=lambda x: (x[1]["name"] == "", x[1]["name"], x[1]["style"])):
            label = item_name(iid)
            if q and q not in label.lower() and q not in t["id"]:
                continue
            total += 1
            if len(out) < limit:
                out.append({"id": t["id"], "name": label, "kind": "tattoo", "owned": iid in owned,
                            "tags": [] if t["parlour"] else ["retired"]})
        return {"items": out, "total": total}
    for it in sorted(d["byId"].values(), key=lambda x: (x["name"] == "", x["name"])):
        if LETTER[ch] not in it["who"] or (kind and it["kind"] != kind):
            continue
        if q and q not in it["name"].lower() and q not in it["id"] and q not in it["cat"].lower():
            continue
        total += 1
        if len(out) < limit:
            iid = int(it["id"], 16)
            out.append({"id": it["id"], "name": it["name"] or f"0x{it['id']}", "kind": it["kind"], "cat": it["cat"],
                        "owned": iid in owned, "tags": [TAG_LABEL[t] for t in it["tags"] if t in TAG_LABEL],
                        "barber": it["slot"] in SLOT_KIND})
    return {"items": out, "total": total}


def barber_options(ch: int) -> dict:
    d = data()
    b = d["barber"]
    key = CHARACTERS[ch]
    opts = {"style": [{"id": i, "name": n} for i, n in b["styles"][key]],
            "colour": [{"id": i, "name": n} for i, n in b["colours"][key]],
            "story": [{"id": i, "name": n} for i, n in d["storyHair"][key]]}
    if ch == 1:
        opts["beard"] = [{"id": i, "name": b["names"].get(i, i)} for i in sorted(b["beardWorn"])]
        opts["beardColour"] = [{"id": i, "name": n} for i, n in b["beardColours"]]
        opts["storyBeard"] = [{"id": i, "name": n} for i, n in d["storyHair"]["beards"]]
    else:
        opts["brows"] = [{"id": i, "name": n} for i, n in d["storyHair"]["brows"]]
        opts["lashes"] = [{"id": i, "name": n} for i, n in d["storyHair"]["lashes"]]
    return opts


# ------------------------------------------------------------------------------------------------ adding and removing
def _room(c: Closet, adding: int, experimental: bool) -> int:
    cap = ITEM_MAX if experimental else ITEM_LIMIT
    cap = max(cap, c.count)
    return cap - c.count


def _unlock_owned(writer: _Writer, doc: JsavDocument, items: set[int]) -> int:
    """Garments the character owns that an unlock list holds at 0 (hidden) go to 15, as the game hands one out."""
    n = 0
    entries = arsenal._unlock_entries(doc)
    for iid in items:
        e = entries.get(iid)
        if e and e[2] == 0:
            writer.set(e[0], e[1], str(UNLOCKED))
            n += 1
    return n


def _add_rows(writer: _Writer, c: Closet, ch: int, ids: list[int], experimental: bool) -> tuple[list[int], list[str]]:
    added, skipped = [], []
    for iid in ids:
        it = _offered(ch, iid)
        if it is None:
            raise EditError("not_offered", f"0x{iid:08x} isn't a wardrobe item of {CHARACTERS[ch].title()}'s.")
        if iid in c.owned or iid in added:
            continue
        if it["slot"] in SLOT_KIND:
            skipped.append(f"{it['name'] or it['id']}: use the Barber (one row per barber slot)")
            continue
        if "g" not in it["tags"] and not experimental:
            skipped.append(f"{it['name'] or it['id']}: not seen in a game-written save (turn on experimental)")
            continue
        if it["kind"] in PHONE_KINDS:
            if c.phone is None:
                skipped.append(f"{it['name'] or it['id']}: this save has no phone mod container yet")
                continue
            writer.add_row(1, c.phone, iid, it["slot"], 1, False)
        elif it["list"] == 4:
            writer.add_row(4, c.wardrobe, iid, it["slot"], 1, False, extra={WEAR: 0})
        else:
            writer.add_row(1, c.wardrobe, iid, it["slot"], 1, False)
        added.append(iid)
    return added, skipped


def add_items(doc: JsavDocument, who: str, ids: list[str], experimental: bool = False) -> dict:
    ch = _who(who)
    want = [_hex(i) for i in ids]
    snap = _snapshot(doc)
    try:
        c = Closet(doc, ch)
        new = [i for i in dict.fromkeys(want) if i not in c.owned]
        if len(new) > _room(c, len(new), experimental):
            raise EditError("item_limit", f"That would take {CHARACTERS[ch].title()} past "
                            f"{ITEM_MAX if experimental else ITEM_LIMIT} items.")
        writer = _Writer(c.view)
        added, skipped = _add_rows(writer, c, ch, want, experimental)
        clothes = {i for i in c.owned | set(added) if data()["byId"].get(i, {}).get("kind") == "clothing"}
        _unlock_owned(writer, doc, clothes)
        writer.verify(c.view)
        Closet(doc, ch)
    except Exception:
        _restore(doc, snap)
        raise
    return {"added": [item_name(i) for i in added], "skipped": skipped}


def unlock_all(doc: JsavDocument, who: str, kinds: list[str] | None = None, experimental: bool = False) -> dict:
    """Every catalogue item of the chosen kinds the character lacks, within the item limit (game-seen items only unless
    experimental). Garments already owned but hidden in the wardrobe are shown too."""
    ch = _who(who)
    kinds = kinds or ["clothing"]
    d = data()
    snap = _snapshot(doc)
    try:
        c = Closet(doc, ch)
        todo = [i for i, it in d["byId"].items()
                if LETTER[ch] in it["who"] and it["kind"] in kinds and i not in c.owned and it["slot"] not in SLOT_KIND
                and (experimental or "g" in it["tags"])
                and (it["kind"] not in PHONE_KINDS or c.phone is not None)]
        todo.sort()
        room = _room(c, len(todo), experimental)
        left_out = max(0, len(todo) - room)
        todo = todo[:max(0, room)]
        writer = _Writer(c.view)
        added, _ = _add_rows(writer, c, ch, todo, experimental)
        owned_clothes = {i for i in (c.owned | set(added)) if d["byId"].get(i, {}).get("kind") == "clothing"}
        shown = _unlock_owned(writer, doc, owned_clothes)
        writer.verify(c.view)
        Closet(doc, ch)
    except Exception:
        _restore(doc, snap)
        raise
    return {"added": len(added), "leftOut": left_out, "shown": shown}


def remove_items(doc: JsavDocument, who: str, ids: list[str]) -> dict:
    """Take wardrobe items out (clothing, cosmetics, phone mods). Worn items, barber rows and tattoos stay: the Barber
    and Tattoos panels change those, so a look is never left pointing at nothing."""
    ch = _who(who)
    want = {_hex(i) for i in ids}
    snap = _snapshot(doc)
    try:
        c = Closet(doc, ch)
        gone, kept = [], []
        for r in c.rows:
            if r["item"] not in want:
                continue
            if r["slot"] in SLOT_KIND or r["slot"] == SLOT_TATTOO:
                kept.append(f"{item_name(r['item'])}: change it in the Barber or Tattoos panel")
            elif c.flag.get(r["guid"]):
                kept.append(f"{item_name(r['item'])}: worn right now")
            elif r["guid"] in c.children:
                kept.append(f"{item_name(r['item'])}: holds other items")
            else:
                gone.append(r)
        writer = _Writer(c.view)
        writer.remove_rows([r["guid"] for r in gone])
        writer.verify(c.view)
        Closet(doc, ch)
    except Exception:
        _restore(doc, snap)
        raise
    return {"removed": [item_name(r["item"]) for r in gone], "kept": kept}


# ------------------------------------------------------------------------------------------------ the barber
def _barber_kind(ch: int, kind: str, iid: int) -> str:
    d = data()
    b = d["barber"]
    key = CHARACTERS[ch]
    hx = f"{iid:08x}"
    if kind == "style" and any(x[0] == hx for x in b["styles"][key]):
        return "style"
    if kind == "colour" and any(x[0] == hx for x in b["colours"][key]):
        return "colour"
    if kind == "story" and any(x[0] == hx for x in d["storyHair"][key]):
        return "story"
    if ch == 1 and kind == "beard" and hx in b["beardWorn"]:
        return "beard"
    if ch == 1 and kind == "beardColour" and hx in b["beardColourWorn"]:
        return "beardColour"
    if ch == 1 and kind == "storyBeard" and any(x[0] == hx for x in d["storyHair"]["beards"]):
        return "storyBeard"
    if ch == 0 and kind in ("brows", "lashes") and any(x[0] == hx for x in d["storyHair"][kind]):
        return kind
    raise EditError("not_offered", f"That isn't a {kind} {key.title()}'s barber offers.")


def barber(doc: JsavDocument, who: str, kind: str, item: str) -> dict:
    """Change hairstyle, hair colour, beard, beard colour, brows or lashes: the barber slot's row (one per slot) and the
    worn kit in every look of the character's that holds hair. Story styles are kits only, as the game wears them."""
    ch = _who(who)
    iid = _hex(item)
    kind = _barber_kind(ch, kind, iid)
    d = data()
    snap = _snapshot(doc)
    try:
        c = Closet(doc, ch)
        looks = Looks(doc)
        hair = _hair_of(looks, ch)
        if not hair:
            raise EditError("barber_no_hair", "None of this character's looks holds hair yet, so there's nothing to change.")
        writer = _Writer(c.view)
        plan = _KitPlan(looks)
        notes = []
        # the inventory row of the slot
        row_kind = {"style": "style", "colour": "colour", "beard": "beard", "beardColour": "beardColour"}.get(kind)
        if row_kind:
            rows = c.barber[row_kind]
            if len(rows) > 1:
                raise EditError("several_rows", "There's more than one row at that barber slot. Use Repair looks first.")
            if rows:
                if rows[0]["item"] != iid:
                    writer.set_column(rows[0]["guid"], I, iid)
            else:
                writer.add_row(1, c.wardrobe, iid, BARBER_SLOT[row_kind], 1, False)
        # the worn kits
        for rec in hair:
            kits = plan.kits(rec)
            if kind in ("style", "story"):
                for n, _ in kits:
                    if n in d["hairStyles"] and n != iid:
                        plan.swap(rec, n, iid)
            elif kind == "colour":
                cols = [n for n, _ in kits if n in d["hairColours"]]
                if cols:
                    for n in cols:
                        if n != iid:
                            plan.swap(rec, n, iid)
                else:
                    plan.add(rec, iid)
            elif kind in ("beard", "storyBeard"):
                worn = int(d["barber"]["beardWorn"][f"{iid:08x}"], 16) if kind == "beard" else iid
                beards = [n for n, _ in kits if n in d["beardKits"]]
                if beards:
                    for n in beards:
                        if n != worn:
                            plan.swap(rec, n, worn)
                else:
                    plan.add(rec, worn)
            elif kind == "beardColour":
                main, subs = d["barber"]["beardColourWorn"][f"{iid:08x}"]
                main, subs = int(main, 16), [int(s, 16) for s in subs]
                old_main = [n for n, _ in kits if n in d["beardColourKits"]]
                old_subs = [n for n, _ in kits if any(n in v for v in d["beardColourKits"].values())]
                if not old_main and not old_subs:
                    for n in [main] + subs:
                        plan.add(rec, n)
                else:
                    for n in old_main:
                        plan.swap(rec, n, main)
                    for n in old_subs:
                        for v in d["beardColourKits"].values():
                            if n in v:
                                plan.swap(rec, n, subs[v.index(n)])
            elif kind in ("brows", "lashes"):
                pool = d[kind]
                hits = [n for n, _ in kits if n in pool]
                for n in hits:
                    if n != iid:
                        plan.swap(rec, n, iid)
                if not hits:
                    notes.append(f"A look without {kind} was left as it is.")
        # a story style keeps no barber row beside it: the row left there is what brings the old hair back
        if kind == "story" and ch == 0:
            rows = [r for r in c.barber["style"] if r["guid"] not in c.children]
            if rows:
                writer.remove_rows([r["guid"] for r in rows])
                notes.append("Her barber hairstyle row came out, as the game keeps none beside a story style.")
        plan.write(writer)
        writer.verify(c.view)
        _check_looks(doc, looks, plan.expected())
        Closet(doc, ch)
    except Exception:
        _restore(doc, snap)
        raise
    return {"done": f"{item_name(iid)} for {CHARACTERS[ch].title()}", "looks": len(hair), "notes": notes}


def repair_looks(doc: JsavDocument, who: str) -> dict:
    """Two known broken shapes other tools leave: more than one row at a barber slot (the barber gets stuck), and a
    barber hairstyle row beside a story style (the old hair and piercings come back after a save)."""
    ch = _who(who)
    d = data()
    snap = _snapshot(doc)
    try:
        c = Closet(doc, ch)
        writer = _Writer(c.view)
        drop, notes = [], []
        for kind, rows in c.barber.items():
            if len(rows) > 1:
                extra = [r for r in rows[:-1] if r["guid"] not in c.children]
                drop += extra
                notes.append(f"{len(extra)} extra {kind} row(s) removed; the last one stays.")
        try:
            looks = Looks(doc)
            story = {int(x[0], 16) for x in d["storyHair"][CHARACTERS[ch]]}
            worn = {n for r in _hair_of(looks, ch) for n, _ in r["kits"] if n in d["hairStyles"]}
            if worn and worn <= story and c.barber["style"]:
                left = [r for r in c.barber["style"] if r not in drop and r["guid"] not in c.children]
                drop += left
                if left:
                    notes.append("The barber hairstyle row beside a story style was removed.")
        except EditError:
            pass
        writer.remove_rows([r["guid"] for r in drop])
        writer.verify(c.view)
        Closet(doc, ch)
    except Exception:
        _restore(doc, snap)
        raise
    return {"fixed": notes or ["Nothing to fix."]}


def _is_clothing(iid: int) -> bool:
    e = data()["byId"].get(iid)
    return bool(e) and e.get("kind") == "clothing"


def undress(doc: JsavDocument, who: str, experimental: bool = False) -> dict:
    """Take every piece of clothing off: catalogue clothing kits come out of the character's own look records (every
    record but the saved-outfit slots, which stay as saved), and no wardrobe row stays marked worn. The game's own
    base body shows; nothing is added. Experimental: the game may dress the character again when the save loads."""
    if not experimental:
        raise EditError("experimental_off", "Taking every piece of clothing off is experimental: tick Experimental first.")
    ch = _who(who)
    if ch == 0:
        from . import playas
        real = playas.wearing_real_person(doc)
        if real:
            raise EditError("real_person", f"Lucia is wearing {real}'s look, which is modelled on a real person, so "
                                           "STUMF won't take its clothes off. Put Lucia back first.")
    snap = _snapshot(doc)
    try:
        c = Closet(doc, ch)
        looks = Looks(doc)
        writer = _Writer(c.view)
        plan = _KitPlan(looks)
        removed: set[int] = set()
        for rec in looks.looks(ch):
            for n, _ in rec["kits"]:
                if _is_clothing(n) and plan.drop(rec, n):
                    removed.add(n)
        wear = _values(c.view.inv[LISTS[3]][WEAR])
        flags = _values(c.view.inv[LISTS[3]][F])
        unmarked = 0
        for r in c.rows:
            if r["list"] != 4 or not _is_clothing(r["item"]):
                continue
            if int(wear[r["pos"]] or 0):
                writer.set_column(r["guid"], WEAR, 0)
                unmarked += 1
            if flags[r["pos"]]:
                writer.set_column(r["guid"], F, False)
        plan.write(writer)
        writer.verify(c.view)
        _check_looks(doc, looks, plan.expected())
        after = Closet(doc, ch)
        wear2 = _values(after.view.inv[LISTS[3]][WEAR])
        if any(int(wear2[r["pos"]] or 0) for r in after.rows if r["list"] == 4 and _is_clothing(r["item"])):
            raise EditError("verify_failed", "A garment is still marked worn, so nothing was changed.")
    except Exception:
        _restore(doc, snap)
        raise
    n = len(removed)
    return {"done": [f"{CHARACTERS[ch].title()}: {n} garment(s) taken off" if n or unmarked
                     else f"{CHARACTERS[ch].title()} already wears no clothing"], "removed": n, "unmarked": unmarked}


# ------------------------------------------------------------------------------------------------ tattoos
def _follow(looks: Looks, ch: int, owned: list[int]) -> list[dict]:
    recs = [r for r in looks.looks(ch) if r["key"] in LOOKS]
    base = next((r for r in recs if r["key"] == BASE_LOOK), None)
    if base is None or not base["kits"]:
        raise EditError("tattoo_layout", "The base look holds no kits yet (early in the Prologue). Play on a little first.")
    if owned:
        follow = [r for r in recs if r["kits"] and all(any(n == t for n, _ in r["kits"]) for t in owned)]
    else:
        follow = [r for r in recs if r["kits"] and r["key"] != 0xA714BF1A]
    if base not in follow:
        follow.append(base)
    return follow


def tattoos(doc: JsavDocument, who: str, add: list[str] | None = None, remove: list[str] | None = None) -> dict:
    """Give or take tattoos: the row and the kit together, never one alone (the state that breaks the parlours)."""
    ch = _who(who)
    d = data()
    add_ids = [_hex(i) for i in (add or [])]
    rm_ids = {_hex(i) for i in (remove or [])}
    snap = _snapshot(doc)
    try:
        c = Closet(doc, ch)
        looks = Looks(doc)
        writer = _Writer(c.view)
        plan = _KitPlan(looks)
        owned = [r["item"] for r in c.tattoos]
        done, removed = [], []
        if add_ids:
            follow = _follow(looks, ch, [t for t in owned if t not in rm_ids])
            if c.count + len(add_ids) > max(ITEM_LIMIT, c.count):
                raise EditError("item_limit", f"That would take {CHARACTERS[ch].title()} past {ITEM_LIMIT} items.")
            for iid in add_ids:
                t = d["tattooById"].get(iid)
                if t is None or t["who"] != LETTER[ch]:
                    raise EditError("not_offered", f"0x{iid:08x} isn't one of {CHARACTERS[ch].title()}'s tattoos.")
                has_row = iid in owned
                if not has_row:
                    for r in c.tattoos:
                        if c.flag.get(r["guid"]):
                            writer.set_column(r["guid"], F, False)
                            c.flag[r["guid"]] = False
                    g = writer.add_row(1, c.wardrobe, iid, SLOT_TATTOO, 1, True)
                    c.tattoos.append({"guid": g, "item": iid})
                    c.flag[g] = True
                    owned.append(iid)
                for rec in follow:
                    if not any(n == iid for n, _ in plan.kits(rec)):
                        plan.add(rec, iid)
                done.append(item_name(iid))
        if rm_ids:
            gone = [r for r in c.tattoos if r["item"] in rm_ids and "list" in r]
            had_flag = any(c.flag.get(r["guid"]) for r in gone)
            for rec in looks.looks(ch):
                for iid in rm_ids:
                    if iid in d["tattooById"] or iid in owned:
                        plan.drop(rec, iid)
            plan.write(writer)
            writer.flush()
            writer.remove_rows([r["guid"] for r in gone])
            left = [r for r in Closet(doc, ch).tattoos]
            if had_flag and left:
                writer.set_column(left[-1]["guid"], F, True)
            removed = [item_name(i) for i in rm_ids]
        else:
            plan.write(writer)
        writer.verify(c.view)
        _check_looks(doc, looks, plan.expected())
        after = Closet(doc, ch)
        flagged = [r for r in after.tattoos if after.flag.get(r["guid"])]
        if after.tattoos and (len(flagged) != 1 or flagged[0]["guid"] != after.tattoos[-1]["guid"]):
            raise EditError("verify_failed", "The worn tattoo didn't come out as the game keeps it, so nothing was changed.")
    except Exception:
        _restore(doc, snap)
        raise
    return {"added": done, "removed": removed}


# ------------------------------------------------------------------------------------------------ saved outfits
def _record_token(slot: int, kits: list[tuple[int, int]], label: int, flag: int = 0) -> str:
    return ('{"$key":"0x%08x","%s":[%s],"%s":[],"%s":{"$data":"0x%08x"},"%s":%d}'
            % (slot, K_KITS, ",".join(_kit_token(n, s) for n, s in kits), K_PEDS, K_LABEL, label, K_FLAG, flag))


def _slot_state(rec: dict) -> str:
    if rec["kits"] and rec["label"]:
        return "used"
    if rec["kits"]:
        return "unknown"
    if rec["label"] == OUTFIT_LABEL:
        return "used"
    return "leftover" if rec["label"] else "empty"


def _write_records(doc: JsavDocument, looks: Looks, writes: dict[int, tuple[dict, str, dict]]) -> None:
    writer = _Writer(None, doc)
    for _, (rec, token, _) in writes.items():
        writer.set(looks.index, looks.path(rec), token)
    writer.verify()
    _check_looks(doc, looks, {}, {(rec["ei"], rec["ri"]): want for rec, _, want in writes.values()})


def outfits(doc: JsavDocument, who: str, action: str, d: dict, experimental: bool = False) -> dict:
    """Saved outfits: add a ready outfit, save an outfit of owned garments (the outfit editor), clear a slot, or import
    a share code. At most 10 listed slots in use; nothing ever goes into the slot the game hides; the slot a character
    is wearing is never rewritten."""
    ch = _who(who)
    data_ = data()
    snap = _snapshot(doc)
    try:
        looks = Looks(doc)
        slots = looks.outfit_slots(ch)
        active = looks.entries[ch]["active"]
        by_key = {r["key"]: r for r in slots}
        target_key = _hex(d["slot"]) if d.get("slot") else None
        if target_key is not None and target_key not in by_key:
            raise EditError("bad_request", "That isn't an outfit slot.")
        if target_key == active and action != "share":
            raise EditError("slot_worn", "The character is wearing that outfit right now, so it stays as it is.")

        def free_slot() -> dict:
            if target_key is not None:
                rec = by_key[target_key]
                if rec["key"] == HIDDEN_SLOT:
                    raise EditError("slot_hidden", "The game never lists that slot, so nothing goes into it.")
                if _slot_state(rec) == "unknown":
                    raise EditError("slot_in_use", "That slot holds garments without a name; clear it first.")
                return rec
            used = sum(1 for r in slots if _slot_state(r) in ("used", "unknown"))
            if used >= OUTFIT_LIMIT:
                raise EditError("slot_in_use", "The game lists 10 saved outfits at most; clear one first.")
            for r in slots:
                if r["key"] != HIDDEN_SLOT and r["key"] != active and _slot_state(r) in ("empty", "leftover"):
                    return r
            raise EditError("slot_in_use", "No outfit slot is free; clear one first.")

        if action == "clear":
            if target_key is None:
                raise EditError("bad_request", "Pick the slot to clear.")
            rec = by_key[target_key]
            want = {"key": rec["key"], "kits": [], "label": 0}
            _write_records(doc, looks, {0: (rec, _record_token(rec["key"], [], 0), want)})
            return {"done": "Outfit slot cleared."}
        if action == "share":
            rec = by_key.get(target_key) if target_key is not None else None
            if rec is None or not rec["kits"]:
                raise EditError("bad_request", "That slot holds no outfit to share.")
            return {"code": encode_share(ch, rec["kits"], rec["label"])}
        if action == "preset":
            try:
                p = data_["presets"][int(d["preset"])]
            except (KeyError, ValueError, IndexError, TypeError):
                raise EditError("bad_request", "Unknown ready outfit.") from None
            if p["who"] != LETTER[ch]:
                raise EditError("not_offered", f"That outfit is {'Lucia' if p['who'] == 'L' else 'Jason'}'s.")
            kits = [(int(n, 16), int(s, 16)) for n, s in p["kits"]]
            label, name = int(p["label"], 16), p["name"]
        elif action in ("save", "import"):
            if action == "import":
                who_code, kits, label = decode_share(str(d.get("code", "")))
                if who_code != ch:
                    raise EditError("not_offered", f"That code is for {CHARACTERS[who_code].title()}.")
            else:
                kits = [(_hex(k["id"]), _hex(k.get("state") or BASE_STATE)) for k in d.get("kits", [])]
                label = OUTFIT_LABEL
            if not kits:
                raise EditError("bad_request", "An outfit needs at least one piece.")
            if len(kits) > MAX_KITS:
                raise EditError("too_many", f"An outfit holds {MAX_KITS} pieces at most.")
            if len({n for n, _ in kits}) != len(kits):
                raise EditError("bad_request", "The same piece is in the outfit twice.")
            name = "Outfit"
        else:
            raise EditError("bad_request", "Unknown outfit action.")
        # Every piece must be wearable by this character: a catalogue garment of theirs (added to the wardrobe if they
        # lack it), a ready-outfit piece of theirs, or something they already own.
        closet = Closet(doc, ch)
        preset_pieces = {int(n, 16) for p in data_["presets"] if p["who"] == LETTER[ch] for n, _ in p["kits"]}
        to_add = []
        for n, _ in kits:
            it = _offered(ch, n)
            if n in closet.owned:
                continue
            if it is not None and it["kind"] == "clothing":
                to_add.append(n)
            elif n not in preset_pieces:
                raise EditError("not_offered", f"{item_name(n)} isn't a piece {CHARACTERS[ch].title()} can wear.")
        rec = free_slot()
        if to_add:
            add_items(doc, CHARACTERS[ch], [f"{n:08x}" for n in to_add], experimental=experimental)
            looks = Looks(doc)
            rec = next(r for r in looks.outfit_slots(ch) if r["key"] == rec["key"])
        want = {"key": rec["key"], "kits": kits, "label": label}
        _write_records(doc, looks, {0: (rec, _record_token(rec["key"], kits, label), want)})
    except Exception:
        _restore(doc, snap)
        raise
    n_slot = [r["key"] for r in slots].index(rec["key"]) + 1
    return {"done": f"{name} saved in outfit slot {n_slot}.", "slot": f"{rec['key']:08x}",
            "addedPieces": len(to_add)}


def encode_share(ch: int, kits: list[tuple[int, int]], label: int) -> str:
    raw = bytes([ch, len(kits)]) + label.to_bytes(4, "big") + b"".join(
        n.to_bytes(4, "big") + s.to_bytes(4, "big") for n, s in kits)
    body = base64.urlsafe_b64encode(zlib.compress(raw, 9)).decode().rstrip("=")
    check = zlib.crc32(raw) & 0xFFFF
    return f"{SHARE_PREFIX}{body}-{check:04X}"


def decode_share(code: str) -> tuple[int, list[tuple[int, int]], int]:
    code = code.strip()
    if not code.startswith(SHARE_PREFIX) or "-" not in code[len(SHARE_PREFIX):]:
        raise EditError("bad_code", "That isn't a STUMF outfit code.")
    body, check = code[len(SHARE_PREFIX):].rsplit("-", 1)
    try:
        raw = zlib.decompress(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
    except (ValueError, zlib.error):
        raise EditError("bad_code", "That outfit code is damaged.") from None
    if f"{zlib.crc32(raw) & 0xFFFF:04X}" != check.upper() or len(raw) < 6 or raw[0] > 1:
        raise EditError("bad_code", "That outfit code is damaged.")
    n = raw[1]
    if len(raw) != 6 + 8 * n:
        raise EditError("bad_code", "That outfit code is damaged.")
    label = int.from_bytes(raw[2:6], "big")
    kits = [(int.from_bytes(raw[6 + 8 * i:10 + 8 * i], "big"), int.from_bytes(raw[10 + 8 * i:14 + 8 * i], "big"))
            for i in range(n)]
    return raw[0], kits, label


def wearable(doc: JsavDocument, who: str) -> list[dict]:
    """The garments the outfit editor offers: what the character owns in the wardrobe list."""
    ch = _who(who)
    c = Closet(doc, ch)
    out = []
    for r in c.rows:
        if r["list"] == 4:
            it = data()["byId"].get(r["item"])
            out.append({"id": f"{r['item']:08x}", "name": item_name(r["item"]), "cat": it["cat"] if it else ""})
    out.sort(key=lambda x: (x["cat"], x["name"]))
    return out
