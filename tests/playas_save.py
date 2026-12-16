"""A test save whose Lucia has what a game-written save gives her for playing as another character: her own face, hair
and hands in her look records, the outfit she has on (0x9d26590d) with both pointers on it, and a 23-entry render
cache (12, 10, 1). Built from synthetic_save's standard sections; only PlayerAppearance differs."""
import json

import synthetic_save as ss
from xboxlab.save import playas

WORN = 0x9D26590D
OWN_FACE = [0x9B098D4E, 0x144E6EE3, 0x492EEE75, 0x20EAFFA6, 0x5305781B, 0x10DB4714]  # eyes, head, hands, brows, lashes, complexion
OWN_KEEP = [0x00500C4F, 0x998D7603, 0xADB206B7, 0xC4A50FF5]  # overlay, teeth, eye caps, upper-body skin
LUCIA_BUILD, LUCIA_SLIDER = 0x22A15897, 0x452EA98B  # her build and a chest slider kit, both body-shape kits
NOSE_RING, EARRINGS = 0x01C26B79, 0x02D135CB  # a shop face piercing (list 1) and earrings (list 4)
USER_CACHE = 0x0BADCAFE  # a cache entry no look owns (a hat the game resolved): it moves along, never dropped


def kit(n, s=0x44E21C90):
    return {"$0x65121749": {"$data": "0x%08x" % n}, "$0x3eaddcd7": {"$data": "0x%08x" % s}}


def entry(n):
    return playas.EMPTY_ENTRY.replace('"0x00000000"', '"0x%08x"' % n, 1)


def looks_section(pointers: bool = True, worn: bool = True, extra: tuple = ()) -> bytes:
    data = json.loads(ss.looks_section().replace(b"0.000000", b'"@A@"'))
    entries = data[ss.CODE]["$0x9653b39d"]["$0x32fe6867"]
    lucia = next(e for e in entries if int(e["$key"], 16) == ss.joaat("player_lucia"))
    garment = ss.wardrobe_ids()[0]["garments"][1]
    for r in lucia["$0x05d6ce7c"]:
        if int(r["$key"], 16) in (0x3DB5F65A, 0x2750D0B2, 0x13CBED55):
            r["$0xfb5bb20d"] = [kit(n) for n in OWN_FACE + OWN_KEEP + list(extra)] + r["$0xfb5bb20d"]
    if worn:
        lucia["$0x05d6ce7c"].append({"$key": "0x%08x" % WORN, "$0xfb5bb20d": [kit(garment)] + [kit(n) for n in OWN_KEEP]
                                     + [kit(n) for n in extra if n in (NOSE_RING, EARRINGS)],
                                     "$0x890aca98": [], "$0xce95106e": {"$data": "0x00000000"}, "$0xd690d968": 0})
    if pointers:
        lucia["$0x6a7e136d"] = {"$data": "0x%08x" % WORN}
        lucia["$0x8272bc03"] = {"$data": "0x%08x" % WORN}
    lucia["$0xcabbe057"] = "@CACHE@"
    cache = [entry(n) for n in OWN_FACE + OWN_KEEP + [0x11111111, 0x22222222]] + [entry(USER_CACHE)] + \
            [playas.EMPTY_ENTRY] * 9 + [entry(0x33333333)]
    text = json.dumps(data, separators=(",", ":")).replace('"@A@"', "0.000000")
    return text.replace('"@CACHE@"', "[" + ",".join(cache) + "]").encode()


def jsav(**kw) -> bytes:
    code = [(0x0635CBD9, ss.stats_section()), (0xD3F59A5E, ss.inventory_section()), (0x6DF5D2CF, ss.unlock_section()),
            (0x6AC593CA, ss.fog_section()), (0x7E56D644, ss.vehicles_section()), (0x9653B39D, looks_section(**kw)),
            (0x22A87829, ss.character_section()), (0xDBF71C51, ss.compendium_section())]
    return ss.jsav(code=code)
