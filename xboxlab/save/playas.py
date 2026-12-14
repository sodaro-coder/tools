"""Play as another character: put a whole look of Mandy, Vicki, Sexyy Red or Valentina on Lucia, and put Lucia back.

The looks are the ones community "play as" story saves hold, which players report working on real consoles. Those
saves change Lucia's entry in PlayerAppearance (0x9653b39d) and nothing that says who she is: the ped model stays
player_lucia. In her entry they change four things, and so does STUMF:

* the look records that hold her face (0x3db5f65a, 0x2750d0b2, 0x13cbed55): her own head, eyes, brows, lashes, hair,
  hair colour, hands, feet, build and complexion kits come out and the look's face, hair and body kits go in. Her own
  skin overlays, eye caps, teeth, make-up decals, tattoos, upper-body skin and two strand colours stay, as does any kit
  that isn't part of her own look (nails, bra);
* the outfit she has on, 0x9d26590d: the look's drawn pieces (head, eyes, hands, feet, lashes, hair, body decals) and,
  unless she keeps her own clothes, the look's clothes;
* both outfit pointers ($0x6a7e136d, $0x8272bc03) point at 0x9d26590d;
* the render cache ($0xcabbe057, 23 entries in every game-written save: 12, then 10, then 1): the game's own entry for
  each worn look kit, the working save's bytes, fills entries 12-21 first, the rest follows entry 22.

Every value written comes from those working saves (kit ids and cache entries only; xboxlab/data/playas.json.gz, recorded
as facts from Save Garage's documentation and data tables, no code). Before writing, STUMF keeps the exact text of
everything it changes, so "Put Lucia back" restores her look byte for byte. Not tested by STUMF on a console: the
looks are experimental.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import re
from functools import lru_cache
from pathlib import Path

from . import wardrobe
from .arsenal import _array_span, _element_spans, _restore, _snapshot, _Writer
from .jsav import CODE_BLOCK, EditError, JsavDocument, locate

DATA = Path(__file__).resolve().parents[1] / "data" / "playas.json.gz"
M32 = 0xFFFFFFFF
SEC_LOOKS = wardrobe.SEC_LOOKS
LUCIA = 0
FACE_RECORDS = (0x3DB5F65A, 0x2750D0B2, 0x13CBED55)
WORN = 0x9D26590D
K_ACTIVE, K_LAST, K_CACHE = "$0x6a7e136d", "$0x8272bc03", "$0xcabbe057"
K_KITS, K_NAME, K_STATE = wardrobe.K_KITS, wardrobe.K_NAME, wardrobe.K_STATE
CACHE_A, CACHE_B, CACHE_N = 12, 10, 23
KEEP_ROLES = frozenset({"overlay", "eyecaps", "teeth", "decal", "tattoo"})
KEEP_KITS = frozenset({0xC4A50FF5, 0x776B20B8, 0x72C83830})
# Looks modelled on real people. They are worn only with their own clothes: no keeping Lucia's clothes on them, and the
# Wardrobe's "Take off all clothes" refuses while one is on. Only looks of fictional adult characters allow either.
REAL_PEOPLE = frozenset({"tal_sr"})
EMPTY_ENTRY = ('{"$0x65121749":{"$data":"0x00000000"},"$0x080eec39":{"$data":"0x00000000"},"$0xebacf18c":[],'
               '"$0xb53667be":{"$data":"0x00000000"},"$0x5ecf9331":{"$data":"0x00000000"},"$0xc4d75d79":255,'
               '"$0xf4fb3dec":255,"$0xab5d2a85":255,"$0xa41d353b":15,"$0xe13ebaf8":{"$data":"0x00000000"},'
               '"$0x12f85293":[],"$0x9a289423":[]}')
_KIT_RE = re.compile(r'\{\s*"\$0x65121749"\s*:\s*\{\s*"\$data"\s*:\s*"0x([0-9a-fA-F]{8})"')


@lru_cache(maxsize=1)
def data() -> dict:
    with gzip.open(DATA, "rt", encoding="utf-8") as f:
        raw = json.load(f)
    looks = {}
    for lid, v in raw["looks"].items():
        kits = lambda xs: [(int(k, 16), int(s, 16)) for k, s in xs]  # noqa: E731
        looks[lid] = {"id": lid, "name": v["name"], "model": v["model"], "face": kits(v["face"]),
                      "hair": kits(v["hair"]), "body": kits(v["body"]), "worn": kits(v["worn"]),
                      "outfit": kits(v["outfit"]), "zone": [int(k, 16) for k in v["zone"]],
                      "after": [int(k, 16) for k in v["after"]], "looked": [int(k, 16) for k in v["looked"]],
                      "cache": {int(k, 16): t for k, t in v["cache"].items()}}
    own = {int(k, 16): r for k, r in raw["luciaOwn"].items()}
    every_look_kit = set()
    for lk in looks.values():
        every_look_kit |= {k for k, _ in lk["face"] + lk["hair"] + lk["body"] + lk["worn"]}
    every_cache = set()
    for lk in looks.values():
        every_cache |= set(lk["cache"])
    return {"looks": looks, "own": own, "lookKits": every_look_kit, "cacheKits": every_cache}


def _kit_of(entry: str) -> int:
    m = _KIT_RE.match(entry)
    return int(m.group(1), 16) if m else 0


class _Entry:
    """Lucia's PlayerAppearance entry: her records by key, the two pointers and the render cache, with their text."""

    def __init__(self, doc: JsavDocument) -> None:
        self.doc = doc
        self.looks = wardrobe.Looks(doc)
        self.index = self.looks.index
        e = self.looks.entries[LUCIA]
        self.ei = e["ei"]
        self.records = {r["key"]: r for r in e["records"]}
        self.text = doc.text(self.index)
        raw = doc.sections[self.index].json()[CODE_BLOCK][f"$0x{SEC_LOOKS:08x}"][wardrobe.K_OUTFITS][self.ei]
        self.raw = raw
        self.base = [CODE_BLOCK, f"$0x{SEC_LOOKS:08x}", wardrobe.K_OUTFITS, self.ei]

    def path(self, *rest) -> list:
        return self.base + list(rest)

    def token(self, path: list) -> str:
        a, b = locate(self.text, path)
        return self.text[a:b]

    def cache(self) -> list[str] | None:
        if K_CACHE not in self.raw:
            return None
        a, _ = _array_span(self.text, self.path(K_CACHE))
        return [self.text[x:y] for x, y in _element_spans(self.text, a)]

    def pointer(self, key: str) -> int | None:
        v = self.raw.get(key)
        if v is None:
            return None
        try:
            return int(v["$data"], 16) & M32 if isinstance(v, dict) else int(v) & M32
        except (TypeError, ValueError, KeyError):
            return None


def _role(kit: int) -> str | None:
    return data()["own"].get(kit)


def _keeps(kit: int) -> bool:
    """A kit of Lucia's that stays under another character's look."""
    role = _role(kit)
    return role is None or role in KEEP_ROLES or kit in KEEP_KITS


def _is_clothing(kit: int) -> bool:
    return wardrobe._is_clothing(kit)


def _wearing(e: _Entry) -> str | None:
    """Which look the outfit she has on holds, by its drawn pieces (None: her own)."""
    worn = e.records.get(WORN)
    if worn is None:
        return None
    have = {k for k, _ in worn["kits"]}
    best, score = None, 0
    for lid, lk in data()["looks"].items():
        pieces = {k for k, _ in lk["worn"]} - {k for k, _ in lk["outfit"]}
        hit = len(pieces & have)
        if pieces and hit * 2 > len(pieces) and hit > score:
            best, score = lid, hit
    return best


def view(doc: JsavDocument, kept: bool = False) -> dict:
    out = {"looks": [{"id": lk["id"], "name": lk["name"], "model": lk["model"], "realPerson": lk["id"] in REAL_PEOPLE}
                     for lk in data()["looks"].values()],
           "who": "lucia", "kept": kept}
    try:
        e = _Entry(doc)
    except EditError as err:
        return {**out, "available": False, "reason": str(err)}
    problems = []
    if WORN not in e.records:
        problems.append("Lucia has no worn outfit record (0x9d26590d) in this save yet.")
    cache = e.cache()
    if cache is None or len(cache) < CACHE_N:
        problems.append("Lucia's render cache isn't laid out as the game writes it.")
    wearing = _wearing(e)
    return {**out, "available": not problems, "reason": " ".join(problems),
            "wearing": wearing, "wearingName": data()["looks"][wearing]["name"] if wearing else "Lucia",
            "wearingRealPerson": wearing in REAL_PEOPLE,
            "pointers": {"active": f"{e.pointer(K_ACTIVE) or 0:08x}", "last": f"{e.pointer(K_LAST) or 0:08x}"
                         if K_LAST in e.raw else None}}


def _kits_token(old_text: str, kits: list[tuple[int, int]], old: list[tuple[int, int]]) -> str:
    """A record's kit list, keeping the game's own text for kits that stay."""
    a0 = old_text.index("[")
    spans = _element_spans(old_text, a0)
    by_kit: dict[tuple[int, int], list[str]] = {}
    for (k, s), (x, y) in zip(old, spans):
        by_kit.setdefault((k, s), []).append(old_text[x:y])
    tokens = []
    for k, s in kits:
        pool = by_kit.get((k, s))
        tokens.append(pool.pop(0) if pool else wardrobe._kit_token(k, s))
    return "[" + ",".join(tokens) + "]"


def _pointer_token(old: str) -> str:
    return re.sub(r"0x[0-9a-fA-F]{8}", f"0x{WORN:08x}", old, count=1) if "0x" in old else '{"$data":"0x%08x"}' % WORN


def plan(doc: JsavDocument, look_id: str, keep_clothes: bool = False) -> dict:
    """The new text of every part this look changes, and the old text kept for the way back."""
    lk = data()["looks"].get(look_id)
    if lk is None:
        raise EditError("bad_request", "Unknown look.")
    if keep_clothes and look_id in REAL_PEOPLE:
        raise EditError("real_person", f"{lk['name']}'s look is modelled on a real person, so STUMF only puts it on "
                                       "with its own clothes.")
    e = _Entry(doc)
    if WORN not in e.records:
        raise EditError("looks_layout", "Lucia has no worn outfit record (0x9d26590d) in this save, so the look can't "
                                        "be worn. Save once in the game wearing any outfit and try again.")
    cache = e.cache()
    if cache is None or len(cache) < CACHE_N:
        raise EditError("looks_layout", "Lucia's render cache isn't laid out as the game writes it.")
    if _wearing(e):
        raise EditError("look_on", "Lucia already wears another character's look. Put Lucia back first.")
    look_kits = lk["face"] + lk["hair"] + lk["body"]
    changes: list[tuple[list, str, str]] = []   # (path, old token, new token)
    expect: dict[int, list[tuple[int, int]]] = {}
    for key in FACE_RECORDS:
        rec = e.records.get(key)
        if rec is None:
            continue
        kept = [(k, s) for k, s in rec["kits"] if _keeps(k)]
        have = {k for k, _ in kept}
        new = kept + [(k, s) for k, s in look_kits if k not in have]
        path = e.looks.path(rec, K_KITS)
        old = e.token(path)
        changes.append((path, old, _kits_token(old, new, rec["kits"])))
        expect[key] = new
    outfit = {k for k, _ in lk["outfit"]}
    worn = e.records[WORN]
    mine = [(k, s) for k, s in worn["kits"] if _keeps(k) and (keep_clothes or not _is_clothing(k))]
    pieces = [(k, s) for k, s in lk["worn"] if not (keep_clothes and k in outfit)]
    have = {k for k, _ in mine}
    if keep_clothes:
        new_worn = mine + [x for x in pieces if x[0] not in have]
    else:
        new_worn = [x for x in mine if x[0] not in {k for k, _ in pieces}] + pieces
    path = e.looks.path(worn, K_KITS)
    old = e.token(path)
    changes.append((path, old, _kits_token(old, new_worn, worn["kits"])))
    expect[WORN] = new_worn
    for key in (K_ACTIVE, K_LAST):
        if key in e.raw:
            p = e.path(key)
            old = e.token(p)
            changes.append((p, old, _pointer_token(old)))
    worn_kits = [k for k, _ in new_worn]
    zone = [k for k in lk["zone"] if k in worn_kits]
    after = [k for k in lk["after"] if k in worn_kits] + [k for k in lk["looked"] if k not in worn_kits]
    rest = cache[CACHE_A:CACHE_A + CACHE_B] + cache[CACHE_A + CACHE_B + 1:]
    users = [x for x in rest if _kit_of(x) and _kit_of(x) not in data()["cacheKits"]]
    seq = [lk["cache"][k] for k in zone if k in lk["cache"]] + users + \
          [lk["cache"][k] for k in after if k in lk["cache"]]
    empty = next((x for x in cache if _kit_of(x) == 0), EMPTY_ENTRY)
    second = seq[:CACHE_B] + [empty] * max(0, CACHE_B - len(seq))
    new_cache = cache[:CACHE_A] + second + [cache[CACHE_A + CACHE_B]] + seq[CACHE_B:]
    p = e.path(K_CACHE)
    a, b = _array_span(e.text, p)
    changes.append((p, e.text[a:b], "[" + ",".join(new_cache) + "]"))
    return {"look": lk, "changes": changes, "expect": expect, "cacheKits": [_kit_of(x) for x in new_cache],
            "keepClothes": keep_clothes}


def _apply_tokens(doc: JsavDocument, index: int, changes: list[tuple[list, str]]) -> None:
    writer = _Writer(None, doc)
    for path, token in changes:
        writer.set(index, path, token)
    writer.verify()


def wearing_real_person(doc: JsavDocument) -> str | None:
    """The name of the look Lucia has on when it is modelled on a real person (None otherwise or when unreadable)."""
    try:
        lid = _wearing(_Entry(doc))
    except EditError:
        return None
    return data()["looks"][lid]["name"] if lid in REAL_PEOPLE else None


def fingerprint(doc: JsavDocument) -> str:
    """Which save state a kept copy belongs to: the PlayerAppearance section as the look left it."""
    return hashlib.sha256(doc.sections[doc.index_of(SEC_LOOKS)].text).hexdigest()


def wear(doc: JsavDocument, look_id: str, *, keep_clothes: bool = False, experimental: bool = False) -> dict:
    """Put a look on Lucia. Returns what was done and the kept copy (the old text of every changed part)."""
    if not experimental:
        raise EditError("experimental_off", "Playing as another character is experimental: tick Experimental first.")
    p = plan(doc, look_id, keep_clothes)
    index = doc.index_of(SEC_LOOKS)
    snap = _snapshot(doc)
    try:
        _apply_tokens(doc, index, [(path, new) for path, _, new in p["changes"]])
        e = _Entry(doc)
        for key, want in p["expect"].items():
            if e.records[key]["kits"] != want:
                raise EditError("verify_failed", "The look didn't come out as planned, so nothing was changed.")
        if [_kit_of(x) for x in e.cache()] != p["cacheKits"]:
            raise EditError("verify_failed", "The render cache didn't come out as planned, so nothing was changed.")
        for key in (K_ACTIVE, K_LAST):
            if key in e.raw and e.pointer(key) != WORN:
                raise EditError("verify_failed", "The outfit pointers didn't come out as planned.")
        if _wearing(e) != look_id:
            raise EditError("verify_failed", "The look didn't come out as planned, so nothing was changed.")
    except Exception:
        _restore(doc, snap)
        raise
    kept = {"version": 1, "look": look_id, "after": fingerprint(doc),
            "parts": [{"path": path, "old": old, "new": new} for path, old, new in p["changes"]]}
    return {"done": [f"Lucia now wears {p['look']['name']}'s look" +
                     (" in her own clothes" if keep_clothes else " and clothes")],
            "look": look_id, "name": p["look"]["name"], "kept": kept}


def put_back(doc: JsavDocument, kept: dict) -> dict:
    """Put Lucia's own look back from the copy kept when the look was written, byte for byte."""
    if not isinstance(kept, dict) or kept.get("version") != 1 or not isinstance(kept.get("parts"), list):
        raise EditError("bad_request", "That kept copy can't be read.")
    if kept.get("after") != fingerprint(doc):
        raise EditError("restore_mismatch", "Lucia's looks changed since the look was written (in STUMF or in the "
                                            "game), so the kept copy no longer fits. Open the original from the "
                                            "Save Vault to get her look back.")
    index = doc.index_of(SEC_LOOKS)
    snap = _snapshot(doc)
    try:
        text = doc.text(index)
        for part in kept["parts"]:
            a, b = (_array_span(text, part["path"]) if part["new"].startswith("[") else locate(text, part["path"]))
            if text[a:b] != part["new"]:
                raise EditError("restore_mismatch", "The kept copy doesn't match this save.")
        _apply_tokens(doc, index, [(part["path"], part["old"]) for part in reversed(kept["parts"])])
        text = doc.text(index)
        for part in kept["parts"]:
            a, b = (_array_span(text, part["path"]) if part["old"].startswith("[") else locate(text, part["path"]))
            if text[a:b] != part["old"]:
                raise EditError("verify_failed", "Lucia's look didn't come back as kept, so nothing was changed.")
    except Exception:
        _restore(doc, snap)
        raise
    return {"done": ["Lucia's own look is back"]}
