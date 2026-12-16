"""World edits beyond the map: the time of day, health, Lucia's and Jason's criminal profile, taking the body armour
vest out of the save, the phone's news and the story-gated radio tracks.

Where the game keeps them (facts from public save research on game-written saves; STUMF's own code):
  * Time of day: three copies the game keeps equal: SimpleVariables (code section 0x765fb4e3) and Persistence
    (0x5399d3f4), each with hour, minute, second, day, month (counted from 0) and year, and ScriptInitialSpawn (script
    0xec2a7ce9, record 0xdee94c27) LastTimeOfDay, the same moment as seconds since 1970. STUMF changes the time only:
    the date stays, so the game's cooldowns and expiries stay where they were.
  * Health: PlayerPed (0xe528fe31) fHealth for the character the save was made as. The game writes up to 250
    ("overpowered") while fMaxHealth stays 100.
  * Criminal profile: PlayerCharacter (0x22a87829) attributeSet, per character, a float score (-100 to +4; a PS5 showed
    +4 as Professional and about -25 as Hardened) and an int breaking-point level (0 normal, 1 and 2 the warnings, 3
    Irredeemable for good).
  * Body armour: the vest is a permanent wardrobe item, so its colour can't change in the game. A save from before
    the first vest has no vest row, no vest kit in the outfit worn and every armour part at 0 of 0 with the cached-armour
    flag false. Removing the vest writes exactly that, so the player can buy a new vest and pick its colour.
  * News: ScriptNewsApp (script 0x94038a79) lists every article the story has published, {ArticleId, postFlags}; the
    game only ever turns postFlags 0 into 1 when an article is opened.
  * Radio: ScriptRadioFlow (script 0x1ed95b5e) lists story-gated tracks {StationId, TrackId, Unlocked}; VCRR's talk
    episodes (station 0xa7e557a1) lock again after they air. Its station list is one row, empty (0x00000000) until the
    game unlocks The Vault Radio (0x914c61b6).

Every edit replaces values in place, is checked after writing and is undone on any mismatch. Experimental: health and
the time of day follow what another editor's players confirmed on a PS5; the rest is synthetic-tested only in STUMF.
"""
from __future__ import annotations

import calendar
from typing import Any

from . import names
from .arsenal import InventoryView, _restore, _snapshot, _Writer
from .jsav import CODE_BLOCK, EditError, JsavDocument

M32 = 0xFFFFFFFF
SCRIPT_BLOCK, K_BOOK = "$0x24d043f2", "$0x45a134ec"
SEC_SIMPLE, SEC_PERSIST, SEC_SPAWN, SEC_PED = 0x765FB4E3, 0x5399D3F4, 0xEC2A7CE9, 0xE528FE31
CLOCK = {"hour": "$0xc8893d05", "minute": "$0xfb8c5018", "second": "$0xae65d6cb", "day": "$0xdbcb068b",
         "month": "$0xbb64a995", "year": "$0x9ebbbabf"}
K_SPAWN, K_LAST_TIME = "$0xdee94c27", "$0x98775f68"
K_HEALTH, K_MAX_HEALTH = "$0x0834e1d0", "$0x4802abf7"
HEALTH_MAX = 250
SEC_CHARACTER = 0x22A87829
K_ATTR_SET = f"$0x{names.joaat_exact('attributeSet'):08x}"
K_NAME, K_PROFILE, K_PROFILE_LEVEL = "$0xacec22be", "$0x177caa16", "$0x5a5b3473"
PROFILE_MIN, PROFILE_MAX = -100.0, 4.0
PROFILES = [  # (key, name, score, tested on a console by another editor's players)
    ("professional", "Professional", 4.0, True),
    ("hardened", "Hardened", -25.0, True),
    ("violent", "Violent", -55.0, False),
    ("psycho", "Psycho", -100.0, False),
]
SEC_LOOKS, K_OUTFITS, K_SAVED, K_KITS, K_KIT_NAME = 0x9653B39D, "$0x32fe6867", "$0x05d6ce7c", "$0xfb5bb20d", "$0x65121749"
K_ACTIVE, K_PARTS, K_ARMOUR, K_MAX, K_PART_FLAG, K_CACHED = ("$0x6a7e136d", "$0x5e8a4ee1", "$0x45b925e3", "$0x9f8e2fa0",
                                                            "$0x8034969a", "$0x65be54f8")
SEC_NEWS, K_ARTICLES, K_ARTICLE, K_POST = 0x94038A79, "$0xfd98f03c", "$0x4e58752b", "$0x6fe7bcc4"
SEC_RADIO, K_TRACKS, K_STATION, K_TRACK, K_ON, K_STATIONS = (0x1ED95B5E, "$0xbc15b440", "$0x3a1b32bb", "$0x30712217",
                                                             "$0xfc48fc80", "$0x9628c93b")
VCRR, VAULT = 0xA7E557A1, 0x914C61B6
WHO = ("lucia", "jason")


def _hex(v: Any) -> int:
    if isinstance(v, dict):
        v = v.get("$data")
    if isinstance(v, str):
        return int(v, 16) & M32
    return int(v) & M32


def _f32(value: float) -> str:
    return f"{float(value):.6f}"


def _code_block(doc: JsavDocument, sec: int) -> tuple[int, dict] | None:
    if not doc.has(sec):
        return None
    index = doc.index_of(sec)
    try:
        block = doc.sections[index].json()[CODE_BLOCK][f"$0x{sec:08x}"]
    except (KeyError, TypeError, ValueError):
        return None
    return (index, block) if isinstance(block, dict) else None


def _script_book(doc: JsavDocument, sec: int) -> tuple[int, dict] | None:
    if not doc.has(sec):
        return None
    index = doc.index_of(sec)
    try:
        book = doc.sections[index].json()[SCRIPT_BLOCK][f"$0x{sec:08x}"][K_BOOK]
    except (KeyError, TypeError, ValueError):
        return None
    return (index, book) if isinstance(book, dict) else None


# ------------------------------------------------------------------------------------------------ reading
def _clock(doc: JsavDocument) -> dict:
    copies = []
    for sec in (SEC_SIMPLE, SEC_PERSIST):
        found = _code_block(doc, sec)
        if found is None or any(not isinstance(found[1].get(k), int) or isinstance(found[1].get(k), bool)
                                for k in CLOCK.values()):
            raise EditError("time_layout", "This save's clock isn't laid out as the game writes it.")
        copies.append((found[0], sec, {name: int(found[1][k]) for name, k in CLOCK.items()}))
    spawn = _script_book(doc, SEC_SPAWN)
    last = None
    if spawn is not None and isinstance(spawn[1].get(K_SPAWN), dict) and isinstance(spawn[1][K_SPAWN].get(K_LAST_TIME), int):
        last = (spawn[0], int(spawn[1][K_SPAWN][K_LAST_TIME]))
    return {"copies": copies, "last": last}


def _profile_entries(doc: JsavDocument) -> dict[int, tuple[int, list, dict]]:
    found = _code_block(doc, SEC_CHARACTER)
    if found is None:
        return {}
    index, block = found
    out = {}
    entries = block.get(K_ATTR_SET)
    for i, e in enumerate(entries if isinstance(entries, list) else []):
        if not isinstance(e, dict) or K_PROFILE not in e:
            continue
        try:
            who = _hex(e.get(K_NAME))
        except (TypeError, ValueError):
            continue
        for ch, name in enumerate(WHO):
            if who == names.joaat(name):
                if ch in out:
                    raise EditError("profile_layout", f"{name.title()} has two attribute entries.")
                out[ch] = (index, [CODE_BLOCK, f"$0x{SEC_CHARACTER:08x}", K_ATTR_SET, i], e)
    return out


def _outfit_entry(doc: JsavDocument, ch: int) -> tuple[int, list, dict] | None:
    found = _code_block(doc, SEC_LOOKS)
    if found is None:
        return None
    index, block = found
    key = names.joaat(f"player_{WHO[ch]}")
    for i, e in enumerate(block.get(K_OUTFITS) or []):
        if isinstance(e, dict) and _hex(e.get("$key", 0)) == key:
            return index, [CODE_BLOCK, f"$0x{SEC_LOOKS:08x}", K_OUTFITS, i], e
    return None


def _vests() -> list[set[int]]:
    from . import character
    v = character.data()["armour"]["vests"]
    return [{names.joaat(n) for n in v[w]} for w in WHO]


def _vest_state(doc: JsavDocument, ch: int) -> dict:
    vests = _vests()[ch]
    try:
        rows = [r for r in InventoryView(doc, ch).rows if r["item"] in vests]
    except EditError:
        rows = []
    entry = _outfit_entry(doc, ch)
    armour, worn = 0.0, False
    if entry is not None:
        e = entry[2]
        parts = e.get(K_PARTS) or []
        armour = sum(float(p.get(K_ARMOUR, 0) or 0) for p in parts if isinstance(p, dict))
        active = e.get(K_ACTIVE)
        try:
            active = _hex(active) if active is not None else 0
        except (TypeError, ValueError):
            active = 0
        for r in e.get(K_SAVED) or []:
            if isinstance(r, dict) and active and _hex(r.get("$key", 0)) == active:
                worn = any(_hex(k.get(K_KIT_NAME)) in vests for k in r.get(K_KITS) or [] if isinstance(k, dict))
    return {"rows": len(rows), "armour": armour, "worn": worn,
            "canRemove": bool(rows or armour or worn)}


def _news(doc: JsavDocument) -> tuple[int, list[dict]]:
    found = _script_book(doc, SEC_NEWS)
    if found is None:
        raise EditError("news_missing", "This save has no news app data yet.")
    rows = found[1].get(K_ARTICLES)
    if not isinstance(rows, list):
        raise EditError("news_layout", "The news list isn't laid out as the game writes it.")
    for r in rows:
        if not isinstance(r, dict) or list(r) != [K_ARTICLE, K_POST] or r[K_POST] not in (0, 1) \
                or isinstance(r[K_POST], bool):
            raise EditError("news_layout", "A news article isn't laid out as the game writes it.")
    return found[0], rows


def _radio(doc: JsavDocument) -> tuple[int, list[dict], list]:
    found = _script_book(doc, SEC_RADIO)
    if found is None:
        raise EditError("radio_missing", "This save has no radio data yet.")
    tracks, stations = found[1].get(K_TRACKS), found[1].get(K_STATIONS)
    if not isinstance(tracks, list) or not isinstance(stations, list):
        raise EditError("radio_layout", "The radio lists aren't laid out as the game writes them.")
    for t in tracks:
        if not isinstance(t, dict) or set(t) != {K_STATION, K_TRACK, K_ON} or not isinstance(t[K_ON], bool):
            raise EditError("radio_layout", "A radio track isn't laid out as the game writes it.")
    return found[0], tracks, stations


def _vault(stations: list) -> dict:
    ids = []
    for s in stations:
        if not isinstance(s, dict) or list(s) != [K_STATION]:
            return {"unlocked": False, "canUnlock": False, "problem": "radio_layout"}
        ids.append(_hex(s[K_STATION]))
    if VAULT in ids:
        return {"unlocked": True, "canUnlock": False, "problem": ""}
    if ids == [0]:
        return {"unlocked": False, "canUnlock": True, "problem": ""}
    return {"unlocked": False, "canUnlock": False, "problem": "radio_layout"}


def view(doc: JsavDocument) -> dict:
    out: dict[str, Any] = {"clock": None, "health": None, "characters": [], "news": None, "radio": None, "errors": {},
                           "profiles": [{"key": k, "name": n, "value": v, "tested": t} for k, n, v, t in PROFILES],
                           "profileMin": PROFILE_MIN, "profileMax": PROFILE_MAX}
    try:
        c = _clock(doc)
        now = c["copies"][0][2]
        out["clock"] = {"hour": now["hour"], "minute": now["minute"], "second": now["second"], "day": now["day"],
                        "month": now["month"] + 1, "year": now["year"],
                        "inStep": all(cp[2] == now for cp in c["copies"])}
    except EditError as exc:
        out["errors"]["clock"] = str(exc)
    ped = _code_block(doc, SEC_PED)
    if ped is not None and isinstance(ped[1].get(K_HEALTH), (int, float)):
        out["health"] = {"value": float(ped[1][K_HEALTH]), "max": HEALTH_MAX,
                         "maxHealth": float(ped[1].get(K_MAX_HEALTH, 0) or 0)}
    else:
        out["errors"]["health"] = "This save's player health wasn't found."
    try:
        profiles = _profile_entries(doc)
    except EditError as exc:
        profiles = {}
        out["errors"]["profile"] = str(exc)
    for ch, who in enumerate(WHO):
        p: dict[str, Any] = {"key": who, "name": who.title(), "profile": None, "profileLevel": None}
        if ch in profiles:
            e = profiles[ch][2]
            p["profile"] = float(e[K_PROFILE])
            level = e.get(K_PROFILE_LEVEL)
            p["profileLevel"] = level if isinstance(level, int) and not isinstance(level, bool) else None
        p["vest"] = _vest_state(doc, ch)
        out["characters"].append(p)
    try:
        _, rows = _news(doc)
        out["news"] = {"articles": len(rows), "unread": sum(1 for r in rows if r[K_POST] == 0)}
    except EditError as exc:
        out["errors"]["news"] = str(exc)
    try:
        _, tracks, stations = _radio(doc)
        out["radio"] = {"tracks": len(tracks),
                        "lockedMusic": sum(1 for t in tracks if not t[K_ON] and _hex(t[K_STATION]) != VCRR),
                        "lockedTalk": sum(1 for t in tracks if not t[K_ON] and _hex(t[K_STATION]) == VCRR),
                        "vault": _vault(stations)}
    except EditError as exc:
        out["errors"]["radio"] = str(exc)
    out["experimental"] = True
    return out


# ------------------------------------------------------------------------------------------------ edits
def _whole(value: Any, lo: int, hi: int, what: str) -> int:
    if isinstance(value, bool):
        raise EditError("bad_request", f"{what} needs a number.")
    try:
        number = int(value)
    except (TypeError, ValueError):
        raise EditError("bad_request", f"{what} needs a number.") from None
    if float(value) != number:
        raise EditError("bad_request", f"{what} needs a whole number.")
    if not lo <= number <= hi:
        raise EditError("out_of_range", f"{what} goes from {lo} to {hi}.")
    return number


def _set_time(doc: JsavDocument, w: _Writer, t: Any) -> str:
    if not isinstance(t, dict):
        raise EditError("bad_request", "The time needs an hour and a minute.")
    hour = _whole(t.get("hour"), 0, 23, "The hour")
    minute = _whole(t.get("minute", 0), 0, 59, "The minute")
    second = _whole(t.get("second", 0), 0, 59, "The second")
    c = _clock(doc)
    for index, sec, now in c["copies"]:
        for name, value in (("hour", hour), ("minute", minute), ("second", second)):
            if now[name] != value:
                w.set(index, [CODE_BLOCK, f"$0x{sec:08x}", CLOCK[name]], str(value))
    if c["last"] is not None:
        now = c["copies"][0][2]
        try:
            epoch = calendar.timegm((now["year"], now["month"] + 1, now["day"], hour, minute, second))
        except (ValueError, OverflowError):
            raise EditError("time_layout", "This save's date can't be read.") from None
        index, old = c["last"]
        if old != epoch:
            w.set(index, [SCRIPT_BLOCK, f"$0x{SEC_SPAWN:08x}", K_BOOK, K_SPAWN, K_LAST_TIME], str(epoch))
    return f"Time of day {hour:02d}:{minute:02d}"


def _set_health(doc: JsavDocument, w: _Writer, value: Any) -> str:
    health = _whole(value, 1, HEALTH_MAX, "Health")
    ped = _code_block(doc, SEC_PED)
    if ped is None or not isinstance(ped[1].get(K_HEALTH), (int, float)) or isinstance(ped[1].get(K_HEALTH), bool):
        raise EditError("health_layout", "This save's player health wasn't found.")
    if float(ped[1][K_HEALTH]) != health:
        w.set(ped[0], [CODE_BLOCK, f"$0x{SEC_PED:08x}", K_HEALTH], _f32(health))
    return f"Health {health}"


def _set_profile(doc: JsavDocument, w: _Writer, ch: int, d: dict) -> list[str]:
    profiles = _profile_entries(doc)
    if ch not in profiles:
        raise EditError("profile_layout", f"{WHO[ch].title()}'s criminal profile wasn't found in this save.")
    index, path, e = profiles[ch]
    done = []
    if "profile" in d:
        raw = d["profile"]
        preset = next((p for p in PROFILES if p[0] == raw), None)
        if preset is not None:
            score, name = preset[2], preset[1]
        else:
            if isinstance(raw, bool):
                raise EditError("bad_request", "Pick a profile or a score.")
            try:
                score = float(raw)
            except (TypeError, ValueError):
                raise EditError("bad_request", "Pick a profile or a score.") from None
            if not PROFILE_MIN <= score <= PROFILE_MAX:
                raise EditError("out_of_range", "The criminal profile goes from -100 to 4.")
            name = f"{score:g}"
        if float(e[K_PROFILE]) != score:
            w.set(index, path + [K_PROFILE], _f32(score))
        done.append(f"criminal profile {name}")
    if "profileLevel" in d:
        level = _whole(d["profileLevel"], 0, 3, "The breaking-point level")
        old = e.get(K_PROFILE_LEVEL)
        if not isinstance(old, int) or isinstance(old, bool):
            raise EditError("profile_layout", "This save doesn't hold the profile's breaking-point level.")
        if old != level:
            w.set(index, path + [K_PROFILE_LEVEL], str(level))
        done.append(f"breaking-point level {level}")
    return done


def _remove_vest(doc: JsavDocument, ch: int) -> str:
    """Take the vest rows out (with their own checked writer), the vest out of the outfit worn, and the armour to 0."""
    if not _vest_state(doc, ch)["canRemove"]:
        return f"{WHO[ch].title()}: no vest to remove"
    vests = _vests()[ch]
    before = InventoryView(doc, ch)
    rows = [r for r in before.rows if r["item"] in vests]
    if any(r2["parent_guid"] == r["guid"] for r in rows for r2 in before.rows):
        raise EditError("vest_layout", "Something is held under the vest, so STUMF leaves it alone.")
    if rows:
        inv = _Writer(before)
        inv.remove_rows([r["guid"] for r in rows])
        inv.verify(before)
    entry = _outfit_entry(doc, ch)
    if entry is None:
        raise EditError("armour_layout", "This character's armour record wasn't found.")
    index, path, e = entry
    w = _Writer(None, doc)
    parts = e.get(K_PARTS)
    if not isinstance(parts, list) or any(not isinstance(p, dict) or p.get(K_PART_FLAG) for p in parts):
        raise EditError("armour_layout", "This character's armour isn't laid out as the game writes it.")
    for i, p in enumerate(parts):
        for key in (K_ARMOUR, K_MAX):
            if float(p.get(key, 0) or 0) != 0.0:
                w.set(index, path + [K_PARTS, i, key], _f32(0))
    if e.get(K_CACHED) is True:
        w.set(index, path + [K_CACHED], "false")
    active = e.get(K_ACTIVE)
    active = _hex(active) if active is not None else 0
    text = doc.text(index)
    for ri, r in enumerate(e.get(K_SAVED) or []):
        if not (isinstance(r, dict) and active and _hex(r.get("$key", 0)) == active):
            continue
        kits = r.get(K_KITS) or []
        if any(_hex(k.get(K_KIT_NAME)) in vests for k in kits):
            from .arsenal import _array_span, _element_spans
            a0, _ = _array_span(text, path + [K_SAVED, ri, K_KITS])
            spans = _element_spans(text, a0)
            keep = [text[s0:e0] for (s0, e0), k in zip(spans, kits) if _hex(k.get(K_KIT_NAME)) not in vests]
            w.set(index, path + [K_SAVED, ri, K_KITS], "[" + ",".join(keep) + "]")
    w.verify()
    after = _vest_state(doc, ch)
    if after["canRemove"]:
        raise EditError("verify_failed", "The vest didn't come out as planned, so nothing was changed.")
    return f"{WHO[ch].title()}: body armour vest removed ({len(rows)} row(s))"


def _read_news(doc: JsavDocument, w: _Writer) -> str:
    index, rows = _news(doc)
    unread = [i for i, r in enumerate(rows) if r[K_POST] == 0]
    for i in unread:
        w.set(index, [SCRIPT_BLOCK, f"$0x{SEC_NEWS:08x}", K_BOOK, K_ARTICLES, i, K_POST], "1")
    return f"News: {len(unread)} article(s) marked read"


def _unlock_radio(doc: JsavDocument, w: _Writer, what: str) -> str:
    index, tracks, stations = _radio(doc)
    base = [SCRIPT_BLOCK, f"$0x{SEC_RADIO:08x}", K_BOOK]
    if what == "vault":
        v = _vault(stations)
        if v["unlocked"]:
            return "The Vault Radio already unlocked"
        if not v["canUnlock"]:
            raise EditError("radio_layout", "The radio's station list isn't in a shape STUMF can change.")
        w.set(index, base + [K_STATIONS, 0, K_STATION], '{"$data":"0x%08x"}' % VAULT)
        return "The Vault Radio unlocked"
    if what not in ("music", "all"):
        raise EditError("bad_request", "Radio takes music, all or vault.")
    flipped = 0
    for i, t in enumerate(tracks):
        if not t[K_ON] and (what == "all" or _hex(t[K_STATION]) != VCRR):
            w.set(index, base + [K_TRACKS, i, K_ON], "true")
            flipped += 1
    return f"Radio: {flipped} track(s) unlocked"


EXPERIMENTAL_PARTS = ("profile", "profileLevel", "removeVest", "news", "radio")


def edit(doc: JsavDocument, d: dict) -> dict:
    """One World edit: any of time, health, lucia / jason {profile, profileLevel, removeVest}, news, radio."""
    if not isinstance(d, dict):
        raise EditError("bad_request", "Expected an object.")
    chars = {ch: d[who] for ch, who in enumerate(WHO) if who in d}
    for ch, c in chars.items():
        if not isinstance(c, dict) or not c or set(c) - {"profile", "profileLevel", "removeVest"}:
            raise EditError("bad_request", f"{WHO[ch].title()} takes profile, profileLevel and removeVest.")
    wants_exp = any(k in d for k in ("news", "radio")) or any(k in c for c in chars.values() for k in EXPERIMENTAL_PARTS)
    if wants_exp and not d.get("experimental"):
        raise EditError("experimental_only", "That change is experimental. Turn on experimental to make it.")
    if not any(k in d for k in ("time", "health", "news", "radio")) and not chars:
        raise EditError("bad_request", "Nothing to change.")
    snap = _snapshot(doc)
    done: list[str] = []
    try:
        w = _Writer(None, doc)
        if "time" in d:
            done.append(_set_time(doc, w, d["time"]))
        if "health" in d:
            done.append(_set_health(doc, w, d["health"]))
        for ch, c in chars.items():
            sub = _set_profile(doc, w, ch, c) if ("profile" in c or "profileLevel" in c) else []
            done += [f"{WHO[ch].title()}: {x}" for x in sub]
        if "news" in d:
            if d["news"] != "read":
                raise EditError("bad_request", "News takes read.")
            done.append(_read_news(doc, w))
        if "radio" in d:
            done.append(_unlock_radio(doc, w, str(d["radio"])))
        w.verify()
        for ch, c in chars.items():   # each with its own inventory writer, after the other edits are written
            if c.get("removeVest"):
                done.append(_remove_vest(doc, ch))
        _check(doc, d)
    except Exception:
        _restore(doc, snap)
        raise
    return {"done": done}


def _check(doc: JsavDocument, d: dict) -> None:
    """Read the edit back."""
    v = view(doc)
    if "time" in d:
        clock = v["clock"]
        if not clock or not clock["inStep"] or (clock["hour"], clock["minute"]) != (int(d["time"]["hour"]),
                                                                                    int(d["time"].get("minute", 0))):
            raise EditError("verify_failed", "The time didn't come out as planned, so nothing was changed.")
    if "health" in d and (v["health"] is None or v["health"]["value"] != float(d["health"])):
        raise EditError("verify_failed", "Health didn't come out as planned, so nothing was changed.")
    if d.get("news") == "read" and v["news"]["unread"]:
        raise EditError("verify_failed", "The news didn't come out as planned, so nothing was changed.")
    if d.get("radio") in ("music", "all") and (v["radio"]["lockedMusic"] or d["radio"] == "all" and v["radio"]["lockedTalk"]):
        raise EditError("verify_failed", "The radio didn't come out as planned, so nothing was changed.")
    if d.get("radio") == "vault" and not v["radio"]["vault"]["unlocked"]:
        raise EditError("verify_failed", "The Vault Radio didn't come out as planned, so nothing was changed.")
