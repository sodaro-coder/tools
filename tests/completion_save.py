"""A synthetic save for the Completion tab: the standard test sections plus a stats section with completion rows and
the sections the completion editors read. Ids and hashes are the public ones the editor looks for; every value is made
up, and some rows are left out on purpose so the 'not in this save' reporting can be tested."""
from __future__ import annotations

import json

import synthetic_save as ss

from xboxlab.save import completion as cp
from xboxlab.save.names import joaat, joaat_exact

CODE, SCRIPT, INNER = "$0x7a47cb05", "$0x24d043f2", "$0x45a134ec"
INT32, FLOAT, BOOL, U8, U32 = "$0x085ee24c", "$0x0d49085d", "$0x77096582", "$0x456ae73c", "$0x40ee3695"
D = cp.data()
LUCIA_PED = joaat("player_lucia")


def k(name: str) -> str:
    return "$0x%08x" % joaat_exact(name)


def H(v) -> int:
    return cp.H(v)


class Stats:
    """Builds a stats section: four parallel arrays per typed group over base, qualifier and owner hash tables."""

    def __init__(self) -> None:
        self.bases: list[int] = [0]
        self.quals: list[int] = [0]
        self.owners: list[int] = [0x1]
        self.groups: dict[str, list[list]] = {}

    def _i(self, table: list[int], h: int) -> int:
        if h not in table:
            table.append(h)
        return table.index(h)

    def add(self, group: str, base, qual=0, owner="story000", value=0) -> None:
        g = self.groups.setdefault(group, [[], [], [], []])
        g[0].append(self._i(self.bases, H(base)))
        g[1].append(self._i(self.quals, H(qual)))
        g[2].append(self._i(self.owners, H(owner)))
        g[3].append(value)

    def i(self, base, qual=0, owner="story000", value=0) -> None:
        self.add(INT32, base, qual, owner, value)

    def b(self, base, qual=0, owner="story000", value=False) -> None:
        self.add(BOOL, base, qual, owner, value)

    def f(self, base, qual=0, owner="story000", value=0.0) -> None:
        self.add(FLOAT, base, qual, owner, ("@F%r@" % float(value)))

    def section(self) -> bytes:
        body = {}
        for group, (b, q, o, v) in self.groups.items():
            # int32 values sit in a {"$content", "$data"} wrapper like some game-written groups, the rest are bare
            body[group] = {"$0x92f37a48": b, "$0x4d20ff5b": q, "$0x46be9d78": o,
                           "$0x450ce2f0": {"$content": "int_array", "$data": v} if group == INT32 else v}
        body["$0x50983a95"] = self.bases
        body["$0x592f1d24"] = self.quals
        body["$0xe93457ea"] = self.owners
        text = json.dumps({CODE: {"$0x0635cbd9": body}}, separators=(",", ":"))
        while "\"@F" in text:
            a = text.index("\"@F")
            e = text.index("@\"", a + 3)
            text = text[:a] + "%.6f" % float(text[a + 3:e]) + text[e + 2:]
        return text.encode()


STORY_PCT = 40.0
STUNT_JUMPS_PRESENT = 3
HOOP_COUNTY = D["hoops"]["counties"][0]  # Mariana
MEDITATION_SPOTS = 5
RACES_PRESENT = 5
ROBBERY_ENTRY = D["robberies"]["locations"][0]  # a Fleeca bank with a map state already
TAGS = [0x47B03A5C, 0x35C1167E, 0xCC9B51B9]  # in chapter 4, chapter 3 complete
HIDEOUT = "compoundkoltbowlingalley"
HIDEOUT_SLOT = D["hideouts"]["slotQuals"][1]
WATCH_LABEL = D["hideouts"]["watchLabels"][0]


def stats() -> Stats:
    s = Stats()
    s.f("totalprogressmade", 0, "story000", 20.0)
    for line in D["lines"]:
        s.f("totalprogressmade", line["cat"], "story000", STORY_PCT if line["key"] == "story" else 0.0)
    # stunts: three stunt jumps recorded, every base jump, no knife flights or bridges
    for kind, ids in (("stuntjumps", D["stunts"]["stuntjumps"]["ids"][:STUNT_JUMPS_PRESENT]),
                      ("basejumps", D["stunts"]["basejumps"]["ids"])):
        for h in ids:
            s.b("found", h)
            s.i("completionstate", h)
            s.i("numtimescompleted", h)
        for base in ("numfound", "uniquestuntscompleted", "stuntscompleted"):
            s.i(base, kind)
    s.i("uniquestuntscompleted", "totalstunts")
    s.i("stuntscompleted", "totalstunts")
    # hoops: one county
    for n in HOOP_COUNTY["hoops"]:
        s.b("hoopfound", f"basketballhoop{n}")
        s.b("hoopscored", f"basketballhoop{n}")
    for q in (HOOP_COUNTY["qual"], "basketballhoopalllocations"):
        s.i("hoopfound", q)
        s.i("hoopscored", q)
    s.i("timesscored", "basketball", value=2)
    s.i("timesscored", "basketballshot", value=2)
    s.i("streakbest", "basketballscore")
    s.b("challengescompleted", "basketball")
    # meditation
    for h in D["meditation"]["spots"][:MEDITATION_SPOTS]:
        s.b(D["meditation"]["base"], h)
    s.add(U8, "uniquemeditations", 0, "story000", 0)
    s.i("totalmeditations", 0, "story000")
    s.i("totalmeditations", 0, "charlucia")
    # arcade
    for g in D["activities"]["arcade"]:
        s.b("started", g["id"], g["id"])
    s.b("started", 0, "arcadegameany")
    s.i(0x40AF8ECA, 0, "arcadegameany")
    # races
    for r in D["activities"]["races"][:RACES_PRESENT]:
        s.i("raceswon", r)
        s.i("racesplayed", r)
    s.i("uniqueraceswon")
    g = D["activities"]["raceGroups"][0]
    for base in ("uniqueraceswon", "uniqueracesplayed", "raceswon", "racesplayed"):
        s.i(base, g["qual"], value=1)
    for c in D["activities"]["raceChallenges"]:
        s.i("highestmedal", c["id"], value=2)
    s.i("numgoldmedals", "racechallenges")
    # ranges: one range's three courses
    rg = D["activities"]["ranges"][0]
    owner = f"{rg['venue']}{rg['range']}range"
    for t in rg["tiers"]:
        s.i("highestmedal", t, owner, 1)
        s.b("unlocked", t, owner)
        s.i("timescompleted", t, owner)
    for o in (owner, rg["venue"], "story000"):
        for base, _ in cp.MEDALS:
            s.i(base, 0, o)
        s.i("shootingrangetotalmedals", 0, o)
    # pool
    for v in D["activities"]["poolVenues"][:2]:
        s.b(cp.POOL_FLAG, v)
        s.i("gameswon", v)
    for base in ("gameswon", "gamesstarted", "opponentsdefeated"):
        s.i(base, "pool", value=1)
    # minigolf: one course
    mg = D["activities"]["minigolf"][0]["id"]
    s.b("coursecompleted", 0, mg)
    s.i("gamescompleted", "holes18", mg)
    s.i("gamescompleted", "holes18")
    s.i("gamesstarted", "holes18")
    s.i("golfcoursescompleted")
    # drones: one venue
    dv = D["activities"]["droneVenues"][0]
    s.b("found", 0, dv)
    for r in D["activities"]["droneRoutes"]:
        s.i("completionstate", r, dv, 1 if r == "routea" else 0)
        s.i("attempts", r, dv)
    s.i("routescompleted", 0, dv, 1)
    s.i("droneracesfound")
    s.i("droneracesroutescompleted", 0, "story000", 1)
    # Bret
    s.i(cp.BRET, 0, "story000", 3)
    s.i(cp.BRET, "cs_bret_vogel", "story000", 3)
    # challenges
    for c in D["challenges"][:2]:
        s.i("challengescompleted", c["set"])
    s.i("challengescompleted", 0, "story000", 1)
    # compendium
    for q in ("animals", 0x4FA68FA3, "weapons", 0x8DC8C123, "vehicles", 0x2B12592F):
        s.i("studied", q)
    # robberies
    s.i(cp.LOCATIONS_HIT)
    for t in D["robberies"]["types"].values():
        s.i(cp.LOCATIONS_HIT, t["qual"])
    for q in ("bankrobbery", "paydayloanrobbery", "smashngrabsrobbery", "holdupsrobbery"):
        s.i(cp.LOCATIONS_HIT, q)
    for base in ("robbedvaultsunique", "robbedvaults", "robbedtillsunique", "robbedtills", "robbedsafesunique",
                 "robbedsafes"):
        s.i(base)
        s.i(base, "fleecabanklocations")
    # collectibles
    s.i("numcollected", "collectibles")
    s.i("numcollected", "collectiblecards")
    # gang hideout watch
    s.add(U32, cp.GANG_LABEL, HIDEOUT_SLOT, HIDEOUT, int(WATCH_LABEL, 16))
    s.b(cp.GANG_TAKEN, HIDEOUT_SLOT, HIDEOUT)
    return s


def _code(h: int, body) -> bytes:
    return json.dumps({CODE: {"$0x%08x" % h: body}}, separators=(",", ":")).encode()


def _script(h: int, body) -> bytes:
    return json.dumps({SCRIPT: {"$0x%08x" % h: {INNER: body}}}, separators=(",", ":")).encode()


def challenges() -> bytes:
    def rec(cid, done):
        return {k("challengeId"): cid, k("isComplete"): done,
                k("pSaveParam"): {"$type": "0x209f39e2"} if done else {"$type": "0x11223344", "$0x01020304": 3}}
    sets = [{k("challengeSetId"): {"$data": "0x" + D["challenges"][0]["set"]},
             k("savedChallenges"): [rec(1, True), rec(2, False), rec(3, False)]},
            {k("challengeSetId"): {"$data": "0x" + D["challenges"][1]["set"]},
             k("savedChallenges"): [rec(4, False), rec(5, False)]},
            {k("challengeSetId"): {"$data": "0x0badf00d"}, k("savedChallenges"): [rec(6, False)]}]
    return _code(cp.SEC_CHALLENGES, {k("savedChallengeSets"): sets, k("codeVersion"): 3})


def compendium() -> bytes:
    animal = int(D["compendium"]["seen"]["1"][0], 16)
    lists = [{k("DiscoverableType"): 1, k("NameHashes"): {"$content": "int_array", "$data": [animal]},
              k("Flags"): {"$content": "char_array", "$data": [1]}},
             {k("DiscoverableType"): 5, k("NameHashes"): {"$content": "int_array"},
              k("Flags"): {"$content": "char_array"}},
             {k("DiscoverableType"): 3, k("NameHashes"): {"$content": "int_array"},
              k("Flags"): {"$content": "char_array"}}]
    return _code(cp.SEC_COMPENDIUM, {k("DiscoverableMemoryData"): lists})


def discovery() -> bytes:
    entries = [{k("Name"): {"$data": "0x" + ROBBERY_ENTRY["id"]}, k("StateFlags"): cp.HIT},
               {k("Name"): {"$data": "0x12340000"}, k("StateFlags"): 7}]
    return _code(cp.SEC_DISCOVERY, {k("FlagState"): entries})


def collectibles() -> bytes:
    keys = [int(h, 16) for h in D["collectibles"]["magazines"]]
    keys += [int(w["id"], 16) for w in D["collectibles"]["watches"][:6]]
    keys += [joaat(f"basketballhoop{n}") for n in HOOP_COUNTY["hoops"]]
    keys += [int(h, 16) for h in D["collectibles"]["flamingos"][:4]]
    keys.append(0x0BADBEEF)
    n = len(keys)
    unique = {k("keys"): {"$content": "u32", "$data": keys}, k("timestampsSec"): {"$content": "u32", "$data": [0] * n},
              k("stateFlags"): [0] * (n - 1) + [5]}
    cards = [int(h, 16) for h in D["collectibles"]["cards"][:3]]
    infinite = {k("keys"): cards, k("timestampsSec"): [0] * 3, k("stateFlags"): [0] * 3, k("foundCounts"): [0] * 3,
                k("turnedInCounts"): [0] * 3}
    return _code(cp.SEC_COLLECT, {k("UniqueCollectibles"): unique, k("InfiniteCollectibles"): infinite})


def tags() -> bytes:
    return _code(cp.SEC_TAGS, {k("ActiveContentTags"): [{k("TagId"): {"$data": "0x%08x" % t}} for t in TAGS]})


def cooldowns() -> bytes:
    return _code(cp.SEC_COOLDOWNS, {k("FamilyCooldowns"): {
        k("FamilyNames"): {"$content": "u32", "$data": [cp.DUMPSTER_LAWYER, 0x11110000, cp.DUMPSTER_LAWYER]},
        k("ExpireTimes"): {"$content": "u32", "$data": [4294967295, 4294967295, 120]}}})


def ped() -> bytes:
    return _code(cp.SEC_PED, {"$0x4e97df33": {"$data": "0x%08x" % LUCIA_PED},
                              k("Position"): {"$x": -100.5, "$y": 200.25, "$z": 5.0}})


def flow(stuck: bool = True) -> bytes:
    def cmd(i):
        return {k("Id"): i, k("ActivationCount"): 1, k("TriggeredResults"): 0}
    nodes = [{k("Id"): -5, "$0x00000001": 2}]
    if stuck:
        nodes.append({k("Id"): cp.RAUL_STEP, "$0x00000001": 1})
    nodes.append({k("Id"): 0x40000000, "$0x00000001": 0})
    return _script(cp.SEC_FLOW, {k("FlowSaveData"): {k("FlowCommandSaveData"): [cmd(-7), cmd(12), cmd(0x7F000000)],
                                                     k("FlowNodeSaveData"): nodes}})


def game_completion() -> bytes:
    recs = [{"$0xea0ddfb4": cp.s32(h), k("CompletionType"): 1} for h in sorted([cp.HEAVY_LIFTING, cp.PHOTO_SHOOT],
                                                                              key=cp.s32)]
    return _script(cp.SEC_GAMECOMPLETION, {"$0x7ed0c5af": recs})


def social() -> bytes:
    return _script(cp.SEC_SOCIAL, {k("SocialMediaPostSaveData"): [
        {k("PostId"): {"$data": "0x00c0ffee"}, k("PostStateFlags"): 65537},
        {k("PostId"): {"$data": "0x%08x" % cp.COLLAB_POST}, k("PostStateFlags"): 0}]})


def spawn() -> bytes:
    return _script(cp.SEC_SPAWN, {k("InitialSpawnSaveData"): {
        k("LastSavePosition"): {"$x": -100.5, "$y": 200.25, "$z": 5.0},
        k("LastPlayerCharacter"): {"$data": "0x%08x" % LUCIA_PED}}})


def unlocks() -> bytes:
    base = json.loads(ss.unlock_section())
    body = base[CODE]["$0x6df5d2cf"]
    body["$0xc17a88eb"]["$data"] += list(cp.ARCADE_UNLOCKS)
    body["$0xd681b464"]["$data"] += [0] * len(cp.ARCADE_UNLOCKS)
    return json.dumps(base, separators=(",", ":")).encode()


def jsav(stuck: bool = True) -> bytes:
    code = [(0x0635CBD9, stats().section()), (0xD3F59A5E, ss.inventory_section()), (0x6DF5D2CF, unlocks()),
            (0x9653B39D, ss.looks_section()), (cp.SEC_CHALLENGES, challenges()), (cp.SEC_COMPENDIUM, compendium()),
            (cp.SEC_DISCOVERY, discovery()), (cp.SEC_COLLECT, collectibles()), (cp.SEC_TAGS, tags()),
            (cp.SEC_COOLDOWNS, cooldowns()), (cp.SEC_PED, ped())]
    script = [(0x12345678, ss.other_section()), (cp.SEC_FLOW, flow(stuck)), (cp.SEC_GAMECOMPLETION, game_completion()),
              (cp.SEC_SOCIAL, social()), (cp.SEC_SPAWN, spawn())]
    return ss.jsav(code, script)
