"""Synthetic GTA VI saves for tests. Nothing here comes from a real save or from the game's real keys."""
from __future__ import annotations

import json
import os
import struct

from xboxlab.save import container
from xboxlab.save.container import SaveKeys
from xboxlab.save.names import joaat, joaat_exact

CODE = "$0x7a47cb05"


def test_keys() -> SaveKeys:
    rnd = bytes(range(1, 33))
    return SaveKeys(rnd, bytes(range(100, 116)), tuple(0x11111111 * (i + 1) for i in range(8)),
                    tuple(0x01020304 + i for i in range(8)))


def stats_section() -> bytes:
    bases = [joaat("moneyownednowpocket"), joaat("moneyownednow"), joaat("accuracy"), joaat("moneyownednowbank"),
             joaat("moneyownednowsavings"), 0x0F4A0603, joaat("gymmembershipowned"), joaat("ownednow"),
             joaat("propertiesowned")]
    owners = [0x1, 0x2, 0x3]
    # 1.8.0: character-screen and compendium stats, appended after the rows above (row numbers above stay)
    quals = [0, joaat("region_vicecity"), joaat("region_capri"), joaat("akane_base_spec"), joaat("aleutian_base_spec")]
    extra_int, extra_float, extra_bool = [], [], []

    def ix(table, h):
        if h not in table:
            table.append(h)
        return table.index(h)

    for base, qual, owner, value in (
            ("studied", "weapons", 0, 3), ("studied", 0x8DC8C123, 0, 2), ("points", "healthmax", 1, 60),
            ("rank", "healthmax", 1, 60), ("points", "staminamax", 1, 50), ("rank", "staminamax", 1, 50),
            ("currentlevel", "muscle", 1, 1), ("currentlevel", "cardio", 1, 0), ("numlevelups", "cardio", 1, 0),
            ("numleveldowns", "cardio", 1, 0), ("currentlevel", "weight", 1, 2), ("numlevelups", "weight", 1, 2),
            ("numleveldowns", "weight", 1, 0), ("totalplayingtimems", 0, 0, 7_200_000),
            ("totalplayingtimems", 0, 1, 4_000_000), ("totalplayingtimems", 0, 2, 3_200_000), ("kills", "armed", 1, 12),
            ("kills", "armed", 2, 30), ("kills", "armed", 0, 42), ("stuntscompleted", "stuntjumps", 0, 4)):
        extra_int.append((ix(bases, joaat(base)), ix(quals, qual if isinstance(qual, int) else joaat(qual)), owner, value))
    for base, qual, owner, value in (("totalprogressmade", "weaponsdiscovered", 0, "@F2@"),
                                     ("dist", "travelled", 1, "@F3@")):
        extra_float.append((ix(bases, joaat(base)), ix(quals, joaat(qual)), owner, value))
    extra_bool.append((ix(bases, joaat("acquired")), ix(quals, joaat("binoculars")), 1, False))
    body = {
        "$0x97232209": {"$0x92f37a48": [0, 0, 1, 1, 3, 4, 8] + [r[0] for r in extra_int],
                        "$0x4d20ff5b": [0, 0, 0, 0, 0, 0, 0] + [r[1] for r in extra_int],
                        "$0x46be9d78": [1, 2, 1, 2, 1, 1, 0] + [r[2] for r in extra_int],
                        "$0x450ce2f0": [1500, 300, 6500, 900, 5000, 2000, 1] + [r[3] for r in extra_int]},
        "$0x0d49085d": {"$0x92f37a48": [2] + [r[0] for r in extra_float], "$0x4d20ff5b": [0] + [r[1] for r in extra_float],
                        "$0x46be9d78": [1] + [r[2] for r in extra_float],
                        "$0x450ce2f0": ["@F1@"] + [r[3] for r in extra_float]},
        "$0x456ae73c": {"$0x92f37a48": [6], "$0x4d20ff5b": [0], "$0x46be9d78": [0], "$0x450ce2f0": [1]},
        "$0x77096582": {"$0x92f37a48": [5, 5, 7, 7] + [r[0] for r in extra_bool],
                        "$0x4d20ff5b": [1, 2, 3, 4] + [r[1] for r in extra_bool],
                        "$0x46be9d78": [0, 0, 0, 0] + [r[2] for r in extra_bool],
                        "$0x450ce2f0": [False, True, True, False] + [r[3] for r in extra_bool]},
        "$0x50983a95": bases, "$0x592f1d24": quals, "$0xe93457ea": owners,
    }
    text = json.dumps({CODE: {"$0x0635cbd9": body}}, separators=(",", ":"))
    return (text.replace('"@F1@"', "32.670002").replace('"@F2@"', "6.0").replace('"@F3@"', "12345.5")).encode()


def inventory_section(foreign: bool = False, vest: bool = False) -> bytes:
    """Two inventories laid out like game-written ones: five lists of typed columns, a parent table, an Items registry,
    an inventory id and an owned-weapons history. The character's root lives in list 5."""
    W = ("$0xb4bfeab1", "$0xc5730137", "$0xbe8e255c", "$0x12ae4287", "$0xe3fead7a", "$0x63b44f39", "$0x4b22373a",
         "$0xc0251e62", "$0x73d707b5", "$0xce559722", "$0x37cd3fc1", "$0xc84eb3e9", "$0x0882cd47", "$0x590ad213")
    M = W[:6]
    V = M + ("$0x3ac987de", "$0xc63eb2eb", "$0x851442d9", "$0xb3d46c50", "$0xa5a2cfed", "$0xd65b1f97", "$0x28ce0fff",
             "$0xfb1eff6a", "$0xb4ca9f4d", "$0xa0481ea1", "$0xcba9e511", "$0x953769aa", "$0x6a775761")
    WEAR = "$0x9dac6294"
    BOOLS = {"$0x63b44f39", "$0xc84eb3e9", "$0x0882cd47", "$0x590ad213", "$0x953769aa"}

    def columns(cols, rows):
        out = {}
        for i, c in enumerate(cols):
            vals = [r[i] for r in rows]
            out[c] = vals if c in BOOLS else {"$content": "u64", "$data": vals}
        return out

    def inv(n: int, cash: int, ammo: int, bank: bool) -> dict:
        base = 1000 * (n + 1)
        root = base + 1
        # main list rows: (guid, parent guid, item, slot, qty, equipped)
        main = [
            (base + 2, root, joaat("weapon_container"), joaat("slotid_weapon_container"), 1, False),
            (base + 3, root, joaat("wallet"), joaat("slotid_wallet"), 1, False),
            (base + 4, base + 3, joaat("currency_container_wallet"), joaat("slotid_currency_cash_container"), 1, False),
            (base + 5, base + 4, joaat("currency_cash"), joaat("slotid_currency_cash_20000"), cash, False),
            (base + 6, root, joaat("ammo_pistol"), joaat("slotid_ammo"), ammo, False),
            (base + 8, base + 7, joaat("weaponkit_melee_knife_001"), joaat("slotid_weaponkit_melee_knife"), 1, True),
            (base + 9, root, joaat("sp_player"), joaat("slotid_sp_player"), 1, False),
            (base + 10, base + 9, joaat("document_membership_gym_ajax"), joaat("slotid_document"), 1, False),
        ]
        if bank:
            main += [
                (base + 20, root, joaat("bank_checking"), joaat("slotid_banks"), 1, False),
                (base + 21, base + 20, 0x26457C8E, joaat("slotid_currency_cash_container"), 1, False),
                (base + 22, base + 21, joaat("currency_cash"), 0x006854CF, 5000, False),
                (base + 23, base + 20, 0x33894998, joaat("slotid_currency_cash_container"), 1, False),
                (base + 24, base + 23, joaat("currency_cash"), 0x81CC2559, 0, False),
                (base + 30, root, joaat("bank_savings"), joaat("slotid_banks"), 1, False),
                (base + 31, base + 30, 0xCFEFDCF1, joaat("slotid_currency_cash_container"), 1, False),
                (base + 32, base + 31, joaat("currency_cash"), joaat("slotid_currency_cash_5000"), 2000, False),
                (base + 40, root, joaat("property_storage"), joaat("slotid_storage"), 1, False),
                (base + 41, base + 40, 0xF03AF3B9, joaat("slotid_currency_cash_container"), 1, False),
                (base + 42, base + 41, joaat("currency_cash"), joaat("slotid_currency_cash_20000"), 700, False),
                # one owned garage property (garage_02 in its container) and the edition car storage
                (base + 50, base + 40, GARAGE_PROPERTY, joaat("slotid_property"), 1, False),
                (base + 51, base + 50, 0x6DBB8EDF, joaat("slotid_garage_container"), 1, False),
                (base + 52, base + 51, joaat("garage_02"), joaat("slotid_garage"), 1, False),
                (base + 45, root, joaat("vehicle_storage_exclusive"), joaat("slotid_storage"), 1, False),
                # the parked car's trunk and its tracker
                (base + 61, base + 60, joaat("vehicle_trunk_storage_2"), joaat("slotid_trunk"), 1, False),
                (base + 62, base + 60, 0x2650B00F, joaat("slotid_vmod_akane_base_tracker"), 1, False),
                # BuckMe pending account with money waiting
                (base + 25, root, 0x72151AC3, joaat("slotid_banks"), 1, False),
                (base + 26, base + 25, joaat("currency_cash"), joaat("slotid_currency"), 1000, False),
            ]
            if foreign:  # a Family Savings box another editor left under checking
                main += [(base + 27, base + 20, 0xB84A2DA6, joaat("slotid_currency_cash_container"), 1, False),
                         (base + 28, base + 27, joaat("currency_cash"), joaat("slotid_currency_cash_95000"), 30000, False)]
        wd = wardrobe_ids()[n]
        main += [
            (base + 70, root, joaat("wardrobe"), joaat("slotid_wardrobe"), 1, False),
            (base + 71, root, joaat("phone_mod_container"), joaat("slotid_phone_mods"), 1, False),
            (base + 72, base + 70, wd["style"], 0x68146FBF, 1, False),
            (base + 73, base + 70, wd["colour"], 0xC428C925, 1, False),
            (base + 76, base + 70, wd["tattoo"], joaat("slotid_tattoo"), 1, True),
        ]
        if n == 1:
            main += [(base + 74, base + 70, wd["beard"], 0x1EEEB258, 1, False),
                     (base + 75, base + 70, wd["beardColour"], 0x104DDB0A, 1, False)]
        garments = [(base + 80, base + 70, wd["garments"][0], wd["garmentSlots"][0], 1, False, 0),
                    (base + 81, base + 70, wd["garments"][1], wd["garmentSlots"][1], 1, True, 0)]
        if n == 0 and vest:  # the body armour vest, owned and not worn
            garments.append((base + 82, base + 70, joaat("garment_s01_armortorsomilitary_fr1_000_001"),
                             joaat("slotid_wardrobe_armor_torso"), 1, False, 0))
        knife = joaat("weaponspec_melee_knife_default")
        weapons = [(base + 7, base + 2, knife, joaat("slotid_owned_weapons_0"), 1, False, 0, 0xFFFFFFFF, 0, 0,
                    0xC0000002 + n, True, True, False)]
        character = [(root, root, joaat("character"), joaat(f"slotid_character_{n}"), 1, False)]
        vehicles = []
        if bank:
            vehicles = [(base + 60, base + 52, CAR_ITEM, joaat("slotid_vehicle_0"), 1, False, 0,
                         _s32(joaat("slotid_vehicle_0")), 0x1234, 0, 0, CAR_RECORD, 32, 0, _s32(GARAGE_PROPERTY), 0, 0,
                         True, 0)]
        lists = [main, vehicles, weapons, garments, character]
        parents = sorted({r[1] for rows in lists for r in rows})
        out = {"$0x3e226822": 0xC0000002 + n}
        keys = ("$0xfc8f2620", "$0x6ebbccb1", "$0xc500ddf4", "$0x9098d12e", "$0x1085013f")
        items = []
        for li, (key, rows) in enumerate(zip(keys, lists), 1):
            rows = [(r[0], parents.index(r[1])) + tuple(r[2:]) for r in rows]
            out[key] = columns(W if li == 3 else V if li == 2 else M + (WEAR,) if li == 4 else M, rows)
            items += [(pos << 4) | li for pos in range(len(rows))]
        out["$0xd558e4da"] = {"$content": "u64", "$data": parents}
        out["$0xabb1e011"] = {"$content": "u32", "$data": items}
        out["$0x62edb0ef"] = [{"$data": "0x%08x" % knife}]
        return out

    return json.dumps({CODE: {"$0xd3f59a5e": {"$0x789bdd41": [inv(0, 1500, 48, True), inv(1, 300, 120, False)]}}},
                      separators=(",", ":")).encode()


def unlock_section() -> bytes:
    """An unlock list (section 0x6df5d2cf) holding a few cheats, the story marker and a legendary finish, all at 0."""
    import json as _json
    from pathlib import Path as _Path
    data = _json.loads((_Path(__file__).resolve().parents[1] / "xboxlab" / "data" / "arsenal.json").read_text())
    ids = [int(c["unlock"], 16) for c in data["cheats"][:5]] + [int(data["storyMarker"], 16),
                                                              int(data["legendary"][0]["kit"], 16)]
    ids.append(wardrobe_ids()[0]["garments"][0])
    body = {"$0xc17a88eb": {"$content": "int_array", "$data": ids},
            "$0xd681b464": {"$content": "char_array", "$data": [0] * len(ids)}, "$0x56585b94": 0}
    return json.dumps({CODE: {"$0x6df5d2cf": body}}, separators=(",", ":")).encode()


def fog_section() -> bytes:
    regions = [{"$0xbf2c8a79": joaat("region_vicecity"), "$0x9e96c714": 2}, {"$0xbf2c8a79": 3191252, "$0x9e96c714": 1}]
    return json.dumps({CODE: {"$0x6ac593ca": {"$0x3521b964": 9, "$0x31bfd061": regions}}}, separators=(",", ":")).encode()


def ledger_section() -> bytes:
    def entry(eid, owner, delta, balance):
        return {"$0x9d8e7980": eid, "$0x6d0bd92f": owner, "$0xa662d8be": delta, "$0x818f6f6d": balance}
    book = {"$0x1e1e8a08": [entry(1, 0xC0000002, 3000, 3000), entry(2, 0xC0000003, 2000, 5000)],
            "$0xf4a14422": [entry(3, 0xC0000002, 2000, 2000)],
            # the BuckMe pending queue: one deposit already paid in, one still waiting ($1,000)
            "$0x92a8e532": [entry(4, 0xC0000002, 500, 500), entry(5, 0xC0000002, 1000, -1)]}
    return json.dumps({"$0x24d043f2": {"$0x6296c122": {"$0x45a134ec": book}}}, separators=(",", ":")).encode()


GARAGE_PROPERTY = 0x72254FB4
CAR_RECORD = 0x0BADCAFE
CAR_ITEM = 0x83E6FB1E  # akane
TRACKER_WORD = 0xBCD8A25F


def _s32(v: int) -> int:
    v &= 0xFFFFFFFF
    return v - (1 << 32) if v & 0x80000000 else v


def car_words() -> list[int]:
    from pathlib import Path as _Path
    data = json.loads((_Path(__file__).resolve().parents[1] / "xboxlab" / "data" / "garage.json").read_text())
    b = data["builds"]["8777ee43"]
    words = [int(b["parts"][i:i + 8], 16) for i in range(0, len(b["parts"]), 8)]
    return [w for w in words if w != 0x41C9FAC3] + [TRACKER_WORD]


def vehicles_section() -> bytes:
    """The vehicle records (section 0x7e56d644): one garage-form record for the parked Akane, with a tracker."""
    from xboxlab.save import records
    rec = records.build(0xBCB17D6C, 0x8777EE43, car_words(), records.plate_bytes("SYN  123"), 0x4242, 2)
    token = records.token(CAR_RECORD, rec.to_bytes())
    return ('{"%s":{"$0x7e56d644":{"$0x74b31be3":[%s]}}}' % (CODE, token)).encode()


def wardrobe_ids() -> list[dict]:
    """Ids the synthetic wardrobes use, picked from STUMF's own catalogue so tests follow it."""
    from xboxlab.save import wardrobe as w
    d = w.data()
    out = []
    for letter, key in (("L", "lucia"), ("J", "jason")):
        g = [it for it in d["byId"].values() if it["who"] == letter and it["kind"] == "clothing" and "g" in it["tags"]]
        g.sort(key=lambda it: it["id"])
        t = sorted(x["id"] for x in d["tattooById"].values() if x["who"] == letter and x["parlour"] and x["name"])
        entry = {"garments": [int(g[i]["id"], 16) for i in range(4)], "garmentSlots": [g[i]["slot"] for i in range(4)],
                 "tattoo": int(t[0], 16), "tattoos": [int(x, 16) for x in t[1:4]],
                 "style": int(d["barber"]["styles"][key][0][0], 16), "colour": int(d["barber"]["colours"][key][0][0], 16)}
        if letter == "J":
            beard = sorted(d["barber"]["beardWorn"])[0]
            colour = sorted(d["barber"]["beardColourWorn"])[0]
            entry.update(beard=int(beard, 16), beardKit=int(d["barber"]["beardWorn"][beard], 16),
                         beardColour=int(colour, 16), beardColourKits=[int(x, 16) for x in [
                             d["barber"]["beardColourWorn"][colour][0]] + d["barber"]["beardColourWorn"][colour][1]])
        out.append(entry)
    return out


LOOK_RECORDS = (0x13CBED55, 0x2750D0B2, 0x3DB5F65A, 0xA714BF1A, 0x765D2DBE)
OUTFIT_SLOTS = (0x563E915A, 0x6D89BEDC, 0x880274E1, 0x9C0B9D3B, 0x9DC7A0B3, 0xA1205245, 0xB8A05664, 0xCA6379EA,
                0xE251A9C6, 0xFD375F91, 0xFEFD631D)


def looks_section() -> bytes:
    """PlayerAppearance (0x9653b39d): Jason's entry then Lucia's, each with look records and the 11 outfit slots.
    The base look 0x3db5f65a and 0x13cbed55 hold hair and the owned tattoo; slot 1 holds a player-saved outfit, slot 2
    a leftover name with no garments."""
    def kit(n, s=0x44E21C90):
        return {"$0x65121749": {"$data": "0x%08x" % n}, "$0x3eaddcd7": {"$data": "0x%08x" % s}}

    def rec(key, kits, label=0, flag=0):
        return {"$key": "0x%08x" % key, "$0xfb5bb20d": kits, "$0x890aca98": [], "$0xce95106e": {"$data": "0x%08x" % label},
                "$0xd690d968": flag}

    entries = []
    for n in (1, 0):
        wd = wardrobe_ids()[n]
        hair = [kit(wd["style"]), kit(wd["colour"])]
        if n == 1:
            hair += [kit(wd["beardKit"])] + [kit(x) for x in wd["beardColourKits"]]
        records = []
        for key in LOOK_RECORDS:
            if key in (0x3DB5F65A, 0x13CBED55):
                records.append(rec(key, [kit(wd["garments"][1], 0xD0E9DCBF)] + hair + [kit(wd["tattoo"])]))
            elif key == 0x765D2DBE:
                records.append(rec(key, [kit(wd["garments"][1])]))
            else:
                records.append(rec(key, []))
        for i, key in enumerate(OUTFIT_SLOTS):
            if i == 0:
                records.append(rec(key, [kit(wd["garments"][1])], 0xCBE62F7C))
            elif i == 1:
                records.append(rec(key, [], 0xE4CDBFA1))
            else:
                records.append(rec(key, []))
        parts = [{"$0x45b925e3": "@A@", "$0x9f8e2fa0": "@A@", "$0x8034969a": False} for _ in range(6)]
        entries.append({"$key": "0x%08x" % (joaat("player_jason") if n == 1 else joaat("player_lucia")),
                        "$0x05d6ce7c": records, "$0x6a7e136d": {"$data": "0x00000000"},
                        "$0x5e8a4ee1": parts, "$0x65be54f8": False})
    text = json.dumps({CODE: {"$0x9653b39d": {"$0x32fe6867": entries}}}, separators=(",", ":"))
    return text.replace('"@A@"', "0.000000").encode()


def character_section() -> bytes:
    """PlayerCharacter (0x22a87829): attributeSet with Lucia's and Jason's 37 attributes and criminal profile."""
    def attrs(health, stamina):
        a = [50] * 37
        a[0], a[1], a[2], a[3] = health, stamina, 40, 30
        a[30], a[31], a[32], a[33] = health, stamina, 40, 30
        a[14], a[29], a[24], a[17], a[23] = 40, 60, 50, 7, 3
        return {"$content": "int_array", "$data": a}
    entries = [{"$0xacec22be": {"$data": "0x%08x" % joaat("lucia")}, "$0x749dbb9e": attrs(60, 50), "$0x177caa16": "@P@"},
               {"$0xacec22be": {"$data": "0x%08x" % joaat("jason")}, "$0x749dbb9e": attrs(70, 55), "$0x177caa16": "@P@"}]
    text = json.dumps({CODE: {"$0x22a87829": {"$0x%08x" % joaat_exact("attributeSet"): entries}}}, separators=(",", ":"))
    return text.replace('"@P@"', "-25.000000").encode()


def physique_section() -> bytes:
    """ScriptCharacterPhysique (script 0x46f14889): one record per protagonist with level/points pairs."""
    def rec(strength, cardio, focus, weight):
        return {"$0x2c4379f2": strength, "$0x6d5fdcac": 0, "$0x381bd0ae": cardio, "$0xbbacaf36": 55,
                "$0xd3de8c6b": focus, "$0x168792d9": 12, "$0x1f03ac22": weight, "$0x08afad69": 0,
                "$0x98a91935": 4 * strength + weight, "$0x9e5680ec": 2, "$0x62d12a89": 1, "$0xd8540c1f": "@C@"}
    book = {"$0x149f1b42": rec(1, 0, 0, 2), "$0x6e3c5198": rec(2, 1, 0, 0)}
    text = json.dumps({"$0x24d043f2": {"$0x46f14889": {"$0x45a134ec": book}}}, separators=(",", ":"))
    return text.replace('"@C@"', "12.500000").encode()


def compendium_section() -> bytes:
    """DiscoverableMemoryData (0xdbf71c51): one entry per type; weapons (5) list the hunting knife and the Hind."""
    def arr(values):
        return {"$content": "int_array", "$data": values} if values else {"$content": "int_array"}
    entries = []
    for t in range(7):
        names = [joaat("weaponspec_melee_knife_default"), 0x01B42DD9] if t == 5 else []
        entries.append({"$0x%08x" % joaat_exact("DiscoverableType"): t, "$0x%08x" % joaat_exact("NameHashes"): arr(names),
                        "$0x%08x" % joaat_exact("Flags"): arr([1] * len(names))})
    return json.dumps({CODE: {"$0xdbf71c51": {"$0x%08x" % joaat_exact("DiscoverableMemoryData"): entries}}},
                      separators=(",", ":")).encode()


def other_section() -> bytes:
    return json.dumps({"$0x12345678": {"$0x9abcdef0": True, "$0x0bad0bad": [1, 2, 3]}}, separators=(",", ":")).encode()


def jsav(code: list | None = None, script: list | None = None, foreign: bool = False, vest: bool = False) -> bytes:
    """A JSAV v3 body. With no section lists it holds the standard test sections; completion_save.jsav() passes its own."""
    if code is None:
        code = [(0x0635CBD9, stats_section()), (0xD3F59A5E, inventory_section(foreign, vest)), (0x6DF5D2CF, unlock_section()),
                (0x6AC593CA, fog_section()), (0x7E56D644, vehicles_section()), (0x9653B39D, looks_section()),
                (0x22A87829, character_section()), (0xDBF71C51, compendium_section())]
    if script is None:
        script = [(0x12345678, other_section()), (0x6296C122, ledger_section()), (0x46F14889, physique_section())]
    count = len(code) + len(script)
    body = bytearray(b"JSAV" + struct.pack("<3I", 3, len(code), len(script)) + bytes(20 * count))
    body += b'{"CodeSaveBlocks":['
    entries = []
    for group, (blocks, closing) in enumerate(((code, b'],"ScriptSaveBlocks":['), (script, b"]}"))):
        for i, (h, text) in enumerate(blocks):
            entries.append((h, 1, 0, len(body), len(text)))
            body += text
            body += b"," if i < len(blocks) - 1 else closing
    for i, e in enumerate(entries):
        struct.pack_into("<5I", body, 16 + 20 * i, *e)
    body += bytes(2 + (-(len(body) + 2)) % 16)
    return bytes(body)


def asav(version: int = container.XBOX, keys: SaveKeys | None = None, body: bytes | None = None) -> bytes:
    keys = keys or test_keys()
    header = bytearray(container.HEADER_SIZE)
    header[0:4] = b"ASAV"
    struct.pack_into("<6I", header, 4, version, 1, 3, 0x180, container.HEADER_SIZE, 0)
    struct.pack_into("<Q", header, 0x20, 1_765_000_000)
    title = "(Autosave) Test Run".encode("utf-16-le")
    header[0x28:0x28 + len(title)] = title
    header[0x128:0x130] = b"SARC0003"
    struct.pack_into("<f", header, 0x158, 42.5)
    struct.pack_into("<I", header, 0x15C, 3)
    data = body if body is not None else jsav()
    packed = container.lz4_compress(data)
    struct.pack_into("<II", header, 0x18, container.HEADER_SIZE + len(packed), container.HEADER_SIZE + len(data))
    pad = 16 - len(packed) % 16
    from xboxlab.save.crypto import aes_ctr
    cipher = aes_ctr(keys.key, keys.counter, packed + bytes([pad]) * pad)
    return container._seal(header, cipher, keys)


def random_blob(n: int) -> bytes:
    return os.urandom(n)
