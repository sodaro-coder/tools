"""The Character screen: named stats with the game's own labels and caps, the four capacity bars, physique levels
(strength, cardio, focus, weight), skills, the special meter and body armour. Every change goes through the batched
writer and is checked before it is kept.

Where the game keeps these (from game-written saves):
  * named stats: the stats section (0x0635cbd9), owner story000 for the game total, charlucia and charjason per
    protagonist;
  * the capacity bars (health, stamina, melee stamina, special ability): PlayerCharacter (0x22a87829) attributeSet, one
    entry per protagonist with 37 attributes; slots 0-3 hold the bars and 30-33 repeat them, and the stats
    points.<bar> and rank.<bar> hold them again. STUMF sets all four copies alike, 0 to 100;
  * physique levels: the script section 0x46f14889 (one record per protagonist) and the stats currentlevel.<level>
    with numlevelups/numleveldowns. The record's body value is 4 x strength + weight, and attribute slots 29 (muscle)
    and 14 (body weight) follow it. A level that moves has its points (and session meter) set back to 0, as after a
    level-up in the game;
  * skills: attribute slots 9, 10, 13, 15, 19, 20 and 35 (raised only, up to 99); the special meter: slot 24 (to 100);
  * armour: PlayerAppearance (0x9653b39d) ArmourParts per protagonist. The vest's part holds 150 of 150 and the
    cached-values flag is true when it has armour; the vest garment must be owned.

Experimental: levels, skills and the special meter are synthetic-tested only in STUMF (another editor's community
tested the bars and the vest on a PS5). Trophy counters can disagree with the game's own checklists.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from . import names
from .arsenal import InventoryView, _restore, _snapshot, _Writer
from .jsav import CODE_BLOCK, EditError, JsavDocument
from .statsedit import StatTable

M32 = 0xFFFFFFFF
DATA = Path(__file__).resolve().parents[1] / "data" / "character.json"
WHO = ("lucia", "jason")
SCRIPT_BLOCK, K_BOOK = "$0x24d043f2", "$0x45a134ec"
K_ATTR_SET = f"$0x{names.joaat_exact('attributeSet'):08x}"
K_NAME, K_ATTRS = "$0xacec22be", "$0x749dbb9e"
SEC_LOOKS, K_OUTFITS = 0x9653B39D, "$0x32fe6867"
K_PARTS, K_ARMOUR, K_MAX, K_PART_FLAG, K_CACHED = "$0x5e8a4ee1", "$0x45b925e3", "$0x9f8e2fa0", "$0x8034969a", "$0x65be54f8"
OWNER_HASH = {"total": names.joaat("story000"), "lucia": names.joaat("charlucia"), "jason": names.joaat("charjason")}
OWNER_FALLBACK = {"total": 0, "lucia": 1, "jason": 2}


@lru_cache(maxsize=1)
def data() -> dict:
    d = json.loads(DATA.read_text(encoding="utf-8"))
    d["statByKey"] = {s["key"]: s for s in d["stats"]}
    return d


def _who(value: Any) -> int:
    text = str(value).lower()
    if text in WHO:
        return WHO.index(text)
    if text in ("0", "1"):
        return int(text)
    raise EditError("bad_request", "Pick Lucia or Jason.")


def _base(value: str) -> int:
    return int(value, 16) if value.startswith("0x") else names.joaat(value)


class _Ctx:
    """The pieces of the save the character screen reads, found once per edit."""

    def __init__(self, doc: JsavDocument, writer: _Writer | None = None) -> None:
        self.doc, self.writer = doc, writer
        try:
            self.stats = StatTable(doc)
        except EditError:
            self.stats = None
        self.owner = {}
        if self.stats is not None:
            for key, h in OWNER_HASH.items():
                self.owner[key] = self.stats.owners.index(h) if h in self.stats.owners else OWNER_FALLBACK[key]

    # -- stats
    def stat_rows(self, base: str, qual: str | None, who: str) -> list[dict]:
        if self.stats is None:
            return []
        return self.stats.find(_base(base), _base(qual) if qual else 0, self.owner[who])

    # -- attributes
    def attributes(self, character: int) -> tuple[int, list, list[int]] | None:
        """(section index, path to the attributes array, values) for one protagonist."""
        sec = int(data()["attributes"]["section"], 16)
        if not self.doc.has(sec):
            return None
        index = self.doc.index_of(sec)
        try:
            entries = self.doc.sections[index].json()[CODE_BLOCK][f"$0x{sec:08x}"][K_ATTR_SET]
        except (KeyError, TypeError, ValueError):
            return None
        want = names.joaat(WHO[character])
        found = []
        for i, e in enumerate(entries if isinstance(entries, list) else []):
            name = e.get(K_NAME) if isinstance(e, dict) else None
            h = int(name["$data"], 16) if isinstance(name, dict) else (int(name) & M32 if name is not None else None)
            if h == want and K_ATTRS in e:
                found.append((i, e))
        if len(found) != 1:
            return None
        i, e = found[0]
        node = e[K_ATTRS]
        values = node.get("$data") if isinstance(node, dict) else node
        if not isinstance(values, list) or len(values) != data()["attributes"]["count"]:
            return None
        path = [CODE_BLOCK, f"$0x{sec:08x}", K_ATTR_SET, i, K_ATTRS] + (["$data"] if isinstance(node, dict) else [])
        return index, path, [int(v) for v in values]

    # -- physique
    def physique(self, character: int) -> tuple[int, list, dict] | None:
        ph = data()["physique"]
        sec = int(ph["section"], 16)
        if not self.doc.has(sec):
            return None
        index = self.doc.index_of(sec)
        key = ph["records"][WHO[character]]
        try:
            record = self.doc.sections[index].json()[SCRIPT_BLOCK][f"$0x{sec:08x}"][K_BOOK][key]
        except (KeyError, TypeError, ValueError):
            return None
        if not isinstance(record, dict):
            return None
        return index, [SCRIPT_BLOCK, f"$0x{sec:08x}", K_BOOK, key], record

    # -- armour
    def armour(self, character: int) -> tuple[int, list, dict] | None:
        if not self.doc.has(SEC_LOOKS):
            return None
        index = self.doc.index_of(SEC_LOOKS)
        try:
            entries = self.doc.sections[index].json()[CODE_BLOCK][f"$0x{SEC_LOOKS:08x}"][K_OUTFITS]
        except (KeyError, TypeError, ValueError):
            return None
        key = "0x%08x" % names.joaat(f"player_{WHO[character]}")
        for i, e in enumerate(entries if isinstance(entries, list) else []):
            if isinstance(e, dict) and str(e.get("$key", "")).lower() == key and isinstance(e.get(K_PARTS), list):
                return index, [CODE_BLOCK, f"$0x{SEC_LOOKS:08x}", K_OUTFITS, i], e
        return None


def _f32_token(value: float) -> str:
    return f"{float(value):.6f}"


# ------------------------------------------------------------------------------------------------ view
def view(doc: JsavDocument) -> dict:
    d = data()
    ctx = _Ctx(doc)
    stats = []
    for s in d["stats"]:
        owners = ("total",) if s["owners"] == "total" else ("total", "lucia", "jason")
        values = {}
        for who in owners:
            rows = ctx.stat_rows(s["base"], s["qual"], who)
            if rows:
                values[who] = {"value": rows[0]["value"], "type": rows[0]["kind"]}
        if values:
            stats.append({k: s[k] for k in ("key", "cat", "label", "help", "unit", "cap", "risk")} | {"values": values})
    people = []
    for character, who in enumerate(WHO):
        p: dict[str, Any] = {"index": character, "name": who.title()}
        attrs = ctx.attributes(character)
        if attrs:
            values = attrs[2]
            bars = []
            for b in d["bars"]:
                copies = [values[b["slot"]], values[b["slot"] + d["barMirror"]]]
                copies += [r["value"] for base in ("points", "rank") for r in ctx.stat_rows(base, b["qual"], who)[:1]]
                bars.append({"key": b["key"], "label": b["label"], "value": copies[0], "max": d["barMax"],
                             "outOfStep": len(set(copies)) > 1, "copies": copies})
            p["bars"] = bars
            sk = d["skills"]
            p["skills"] = {"values": [values[i] for i in sk["slots"]], "max": sk["max"]}
            p["meter"] = {"value": values[sk["meterSlot"]], "max": sk["meterMax"]}
        phys = ctx.physique(character)
        if phys:
            rec = phys[2]
            levels = []
            for lv in d["levels"]:
                if lv["level"] not in rec:
                    continue
                stat = ctx.stat_rows("currentlevel", lv["stat"], who)
                levels.append({"key": lv["key"], "label": lv["label"], "value": int(rec[lv["level"]]),
                               "max": lv["max"][who], "stat": stat[0]["value"] if stat else None})
            p["levels"] = levels
            if d["physique"]["body"] in rec:
                p["body"] = int(rec[d["physique"]["body"]])
            check = body_check(ctx, character)
            if check is not None:
                p["bodyCheck"] = check
        arm = ctx.armour(character)
        if arm:
            parts = arm[2][K_PARTS]
            vp = d["armour"]["vestPart"]
            part = parts[vp] if len(parts) > vp and isinstance(parts[vp], dict) else {}
            p["armour"] = {"value": float(part.get(K_ARMOUR, 0) or 0), "max": float(part.get(K_MAX, 0) or 0),
                           "full": d["armour"]["armour"], "vest": _owns_vest(doc, character)}
        people.append(p)
    return {"categories": d["categories"], "stats": stats, "people": people,
            "statsMissing": len(d["stats"]) - len(stats)}


def _owns_vest(doc: JsavDocument, character: int) -> bool:
    try:
        v = InventoryView(doc, character)
    except EditError:
        return False
    vests = {names.joaat(n) for n in data()["armour"]["vests"][WHO[character]]}
    return any(r["item"] in vests for r in v.rows)


# ------------------------------------------------------------------------------------------------ edits
def _number(value: Any, lo: float, hi: float, what: str, whole: bool = True) -> Any:
    try:
        number = int(value) if whole else float(value)
    except (TypeError, ValueError):
        raise EditError("bad_request", f"{what} needs a number.") from None
    if whole and float(value) != number:
        raise EditError("bad_request", f"{what} needs a whole number.")
    if not lo <= number <= hi:
        raise EditError("out_of_range", f"{what} goes from {lo:,} to {hi:,}.")
    return number


def edit(doc: JsavDocument, action: str, d: dict) -> dict:
    snap = _snapshot(doc)
    try:
        writer = _Writer(None, doc)
        ctx = _Ctx(doc, writer)
        fn = {"stat": _edit_stat, "bar": _edit_bar, "level": _edit_level, "skills": _edit_skills,
              "meter": _edit_meter, "armour": _edit_armour, "repairBody": _edit_repair_body,
              "maxStats": _edit_max_stats}.get(action)
        if fn is None:
            raise EditError("bad_request", "Unknown character change.")
        out = fn(ctx, d)
        writer.verify()
    except Exception:
        _restore(doc, snap)
        raise
    return out


def _edit_stat(ctx: _Ctx, d: dict) -> dict:
    spec = data()["statByKey"].get(str(d.get("key", "")))
    if spec is None:
        raise EditError("bad_request", "Unknown stat.")
    who = str(d.get("who", "total")).lower()
    if who not in ("total", "lucia", "jason") or (spec["owners"] == "total" and who != "total"):
        raise EditError("bad_request", "That stat isn't kept for that character.")
    rows = ctx.stat_rows(spec["base"], spec["qual"], who)
    if not rows:
        raise EditError("no_row", "This save doesn't hold that stat yet.")
    r = rows[0]
    if spec["unit"] == "flag" or r["kind"] == "bool":
        value: Any = bool(d.get("value")) if not isinstance(d.get("value"), str) else d["value"].lower() in ("1", "true", "yes")
        old = r["value"]
        ctx.stats.set(ctx.writer, r, value)
        return {"label": f"{spec['label']} ({who.title()}): {'yes' if value else 'no'}", "old": old, "new": value}
    whole = r["kind"] != "float"
    value = _number(d.get("value"), 0, spec["cap"], spec["label"], whole)
    old = r["value"]
    new = ctx.stats.set(ctx.writer, r, value)
    total_note = ""
    if who != "total" and d.get("keepTotal", True):
        for t in ctx.stat_rows(spec["base"], spec["qual"], "total")[:1]:
            moved = max(0, (t["value"] or 0) + (new - (old or 0)))
            ctx.stats.set(ctx.writer, t, moved if t["kind"] == "float" else int(moved))
            total_note = " (game total moved with it)"
    return {"label": f"{spec['label']} ({who.title()}): {old} → {new}{total_note}", "old": old, "new": new}


def _edit_bar(ctx: _Ctx, d: dict) -> dict:
    character = _who(d.get("who"))
    dd = data()
    bar = next((b for b in dd["bars"] if b["key"] == d.get("bar")), None)
    if bar is None:
        raise EditError("bad_request", "Unknown bar.")
    value = _number(d.get("value"), 0, dd["barMax"], bar["label"])
    attrs = ctx.attributes(character)
    if attrs is None:
        raise EditError("attributes_layout", "This save's character attributes aren't laid out as STUMF expects.")
    index, path, values = attrs
    for slot in (bar["slot"], bar["slot"] + dd["barMirror"]):
        if values[slot] != value:
            ctx.writer.set(index, path + [slot], str(value))
    for base in ("points", "rank"):
        for r in ctx.stat_rows(base, bar["qual"], WHO[character])[:1]:
            ctx.stats.set(ctx.writer, r, value)
    return {"label": f"{WHO[character].title()} {bar['label'].lower()} bar: {values[bar['slot']]} → {value}"}


def _edit_level(ctx: _Ctx, d: dict) -> dict:
    character = _who(d.get("who"))
    who = WHO[character]
    dd = data()
    levels = {lv["key"]: lv for lv in dd["levels"]}
    lv = levels.get(str(d.get("level", "")))
    if lv is None:
        raise EditError("bad_request", "Unknown level.")
    value = _number(d.get("value"), 0, lv["max"][who], lv["label"])
    phys = ctx.physique(character)
    if phys is None:
        raise EditError("levels_layout", "This save's physique record wasn't found.")
    index, path, rec = phys
    if lv["level"] not in rec:
        raise EditError("levels_layout", f"This save doesn't hold {lv['label'].lower()} yet.")
    want = {lv["key"]: value}
    strength, weight = levels["strength"], levels["weight"]
    has_weight = weight["level"] in rec
    if lv["key"] in ("strength", "weight") and has_weight:
        s = want.get("strength", int(rec[strength["level"]]))
        w = want.get("weight", int(rec[weight["level"]]))
        s = min(s, strength["max"][who])
        w = 0 if s >= strength["max"][who] else min(w, weight["max"][who])
        if lv["key"] == "weight" and value and s >= strength["max"][who]:
            raise EditError("out_of_range", "At the top strength level the game keeps weight at its lowest.")
        want = {"strength": s, "weight": w}
    changed = _write_levels(ctx, character, want, body=lv["key"] == "strength" or "strength" in want)
    return {"label": f"{who.title()}: " + ("; ".join(changed) or f"{lv['label']} unchanged"), "experimental": True}


def _write_levels(ctx: _Ctx, character: int, want: dict, body: bool) -> list[str]:
    """Write levels the way a game-written save holds them: the record (points and session meter of a level that moves
    set back to 0), currentlevel in the stats with the up/down counters, and, with body, the body value 4 x strength +
    weight and the muscle and body-fat attribute slots that follow it."""
    who = WHO[character]
    dd = data()
    levels = {lv["key"]: lv for lv in dd["levels"]}
    index, path, rec = ctx.physique(character)
    strength, weight = levels["strength"], levels["weight"]
    has_weight = weight["level"] in rec
    changed = []
    for key, new in want.items():
        spec = levels[key]
        old = int(rec[spec["level"]])
        if old != new:
            ctx.writer.set(index, path + [spec["level"]], str(new))
            if spec["points"] in rec and int(rec[spec["points"]]):
                ctx.writer.set(index, path + [spec["points"]], "0")
            if spec.get("meter") and spec["meter"] in rec and int(rec[spec["meter"]]):
                ctx.writer.set(index, path + [spec["meter"]], "0")
            changed.append(f"{spec['label']} {old} → {new}")
        for r in ctx.stat_rows("currentlevel", spec["stat"], who)[:1]:
            stat_old = int(r["value"])
            if stat_old != new:
                ctx.stats.set(ctx.writer, r, new)
                if spec.get("counters"):
                    kind = "numlevelups" if new > stat_old else "numleveldowns"
                    for c in ctx.stat_rows(kind, spec["stat"], who)[:1]:
                        ctx.stats.set(ctx.writer, c, int(c["value"]) + abs(new - stat_old))
                if old == new:
                    changed.append(f"{spec['label']} stat {stat_old} → {new}")
    if body:
        s = want.get("strength", int(rec[strength["level"]]))
        w = want.get("weight", int(rec.get(weight["level"], 0) or 0))
        body_key = dd["physique"]["body"]
        if body_key in rec and int(rec[body_key]) != 4 * s + w:
            ctx.writer.set(index, path + [body_key], str(4 * s + w))
            changed.append(f"body value {int(rec[body_key])} → {4 * s + w}")
        attrs = ctx.attributes(character)
        if attrs is not None:
            look = dd["look"]
            a_index, a_path, values = attrs
            muscle = look["muscle"][who][min(s, len(look["muscle"][who]) - 1)]
            if values[look["muscleSlot"]] != muscle:
                ctx.writer.set(a_index, a_path + [look["muscleSlot"]], str(muscle))
            if has_weight:
                body_weight = look["weight"][min(w, len(look["weight"]) - 1)]
                if values[look["weightSlot"]] != body_weight:
                    ctx.writer.set(a_index, a_path + [look["weightSlot"]], str(body_weight))
    return changed


# ------------------------------------------------------------------------------------------------ repair body
# Facts from public research on game-written saves: the physique record's body value is 4 x strength + weight (weight
# 0 to 3), the game moves it only when a level moves, the stats repeat both levels, attribute slots 29 and 14 follow
# the body value, and at a character's top strength the game keeps the weight at 0. A save whose copies disagree (left
# by an older editor) is stuck: the game draws low muscle and low fat and training can't move it. The repair writes
# every copy again from one strength the player picks, keeping the weight where the strength allows it.
def body_check(ctx: _Ctx, character: int) -> dict | None:
    """How this character's body copies stand, or None when the save doesn't hold the weight."""
    phys = ctx.physique(character)
    if phys is None:
        return None
    _index, _path, rec = phys
    dd = data()
    who = WHO[character]
    levels = {lv["key"]: lv for lv in dd["levels"]}
    strength, weight = levels["strength"], levels["weight"]
    body_key = dd["physique"]["body"]
    if weight["level"] not in rec or strength["level"] not in rec or body_key not in rec:
        return None
    try:
        s, w, body = int(rec[strength["level"]]), int(rec[weight["level"]]), int(rec[body_key])
    except (TypeError, ValueError):
        return None
    top, wmax = strength["max"][who], weight["max"][who]
    problems = []
    if s > top or body > 4 * top + wmax:
        problems.append("above_top")
    if w > wmax or w < 0:
        problems.append("weight_range")
    if s >= top and w > 0 or body > 4 * top:
        problems.append("top_weight")
    if body != 4 * s + w:
        problems.append("body_value")
    stat_s = [r["value"] for r in ctx.stat_rows("currentlevel", strength["stat"], who)[:1]]
    stat_w = [r["value"] for r in ctx.stat_rows("currentlevel", weight["stat"], who)[:1]]
    if (stat_s and int(stat_s[0]) != s) or (stat_w and int(stat_w[0]) != w):
        problems.append("copies")
    attrs = ctx.attributes(character)
    if attrs is not None:
        look = dd["look"]
        values = attrs[2]
        muscles = look["muscle"][who]
        if values[look["muscleSlot"]] != muscles[max(0, min(body // 4, len(muscles) - 1))] or \
                values[look["weightSlot"]] != look["weight"][max(0, min(body % 4, len(look["weight"]) - 1))]:
            problems.append("slots")
    kept = max(0, min(w, wmax))
    pick = max(0, min(s, top))
    if pick >= top and kept > 0:
        pick = top - 1          # one level below the top keeps the weight and leaves the gym room to grow
    return {"value": body, "strength": s, "weight": w, "top": top, "weightMax": wmax, "pick": pick,
            "expected": 4 * pick + (0 if pick >= top else kept), "problems": problems,
            "needsRepair": bool(problems), "experimental": True}


def _edit_repair_body(ctx: _Ctx, d: dict) -> dict:
    character = _who(d.get("who"))
    who = WHO[character]
    check = body_check(ctx, character)
    if check is None:
        raise EditError("levels_layout", "This save doesn't hold the body value and weight, so there's nothing to repair.")
    s = check["pick"] if d.get("strength") in (None, "") else _number(d.get("strength"), 0, check["top"], "Strength")
    w = 0 if s >= check["top"] else max(0, min(check["weight"], check["weightMax"]))
    changed = _write_levels(ctx, character, {"strength": s, "weight": w}, body=True)
    return {"label": f"{who.title()}: body repaired at strength {s}, weight {w}" + (f" ({'; '.join(changed)})" if changed else ""),
            "strength": s, "weight": w, "body": 4 * s + w, "experimental": True}


# ------------------------------------------------------------------------------------------------ max all stats
MAX_UNITS = ("count", "ms", "money", "distance")


def _edit_max_stats(ctx: _Ctx, d: dict) -> dict:
    """Raise every named stat that has a cap to it, never lowering one. Percentages and switches are left alone, and
    the trophy counters only with includeTrophies (they can disagree with the game's own checklists)."""
    if not d.get("experimental"):
        raise EditError("experimental_only", "Max all stats is experimental. Turn on experimental to use it.")
    if ctx.stats is None:
        raise EditError("stats_layout", "This save's stats table wasn't found.")
    trophies = bool(d.get("includeTrophies"))
    raised = 0
    for spec in data()["stats"]:
        if spec["unit"] not in MAX_UNITS or (spec["cat"] == "trophies" and not trophies):
            continue
        cap = spec["cap"]
        if spec["owners"] == "total":
            for r in ctx.stat_rows(spec["base"], spec["qual"], "total")[:1]:
                if r["kind"] != "bool" and (r["value"] or 0) < cap:
                    ctx.stats.set(ctx.writer, r, cap)
                    raised += 1
            continue
        news = []
        for who in ("lucia", "jason"):
            for r in ctx.stat_rows(spec["base"], spec["qual"], who)[:1]:
                if r["kind"] == "bool":
                    continue
                value = r["value"] or 0
                if value < cap:
                    ctx.stats.set(ctx.writer, r, cap)
                    raised += 1
                    value = cap
                news.append(value)
        for t in ctx.stat_rows(spec["base"], spec["qual"], "total")[:1]:
            if t["kind"] != "bool" and news and (t["value"] or 0) < sum(news):
                ctx.stats.set(ctx.writer, t, sum(news))
                raised += 1
    return {"label": f"Max all stats: {raised} raised", "raised": raised, "experimental": True}


def _edit_skills(ctx: _Ctx, d: dict) -> dict:
    if not d.get("experimental"):
        raise EditError("experimental_only", "Skills are experimental. Turn on experimental to raise them.")
    character = _who(d.get("who"))
    sk = data()["skills"]
    value = _number(d.get("value"), 0, sk["max"], "Skills")
    attrs = ctx.attributes(character)
    if attrs is None:
        raise EditError("attributes_layout", "This save's character attributes aren't laid out as STUMF expects.")
    index, path, values = attrs
    raised = 0
    for slot in sk["slots"]:
        if values[slot] < value:
            ctx.writer.set(index, path + [slot], str(value))
            raised += 1
    return {"label": f"{WHO[character].title()} skills raised to {value} ({raised} of {len(sk['slots'])})",
            "raised": raised}


def _edit_meter(ctx: _Ctx, d: dict) -> dict:
    character = _who(d.get("who"))
    sk = data()["skills"]
    attrs = ctx.attributes(character)
    if attrs is None:
        raise EditError("attributes_layout", "This save's character attributes aren't laid out as STUMF expects.")
    index, path, values = attrs
    if values[sk["meterSlot"]] < sk["meterMax"]:
        ctx.writer.set(index, path + [sk["meterSlot"]], str(sk["meterMax"]))
    return {"label": f"{WHO[character].title()} special meter filled"}


def _edit_armour(ctx: _Ctx, d: dict) -> dict:
    character = _who(d.get("who"))
    arm = data()["armour"]
    found = ctx.armour(character)
    if found is None:
        raise EditError("armour_layout", "This save's armour record wasn't found.")
    index, path, entry = found
    parts = entry[K_PARTS]
    vp = arm["vestPart"]
    if len(parts) <= vp or any(not isinstance(p, dict) or p.get(K_PART_FLAG) for p in parts):
        raise EditError("armour_layout", "This character's armour isn't laid out as the game writes it.")
    if any(float(p.get(K_ARMOUR, 0) or 0) or float(p.get(K_MAX, 0) or 0) for i, p in enumerate(parts) if i != vp):
        raise EditError("armour_layout", "This character has armour on parts other than the vest. Nothing was changed.")
    if not _owns_vest(ctx.doc, character):
        raise EditError("no_vest", "Armour needs the body armour vest. Buy it in game (any colour) first.")
    full = arm["armour"]
    part = parts[vp]
    if float(part.get(K_ARMOUR, 0) or 0) == full and float(part.get(K_MAX, 0) or 0) == full and entry.get(K_CACHED) is True:
        return {"label": "Armour already full"}
    ctx.writer.set(index, path + [K_PARTS, vp, K_ARMOUR], _f32_token(full))
    ctx.writer.set(index, path + [K_PARTS, vp, K_MAX], _f32_token(full))
    if K_CACHED in entry and entry[K_CACHED] is not True:
        ctx.writer.set(index, path + [K_CACHED], "true")
    return {"label": f"{WHO[character].title()} armour filled ({int(full)} of {int(full)})"}
