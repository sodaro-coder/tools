"""Completion and story: the 100% checklist, the categories behind it, story fixes, missed events, gang hideout
watches and teleport.

THE CHECKLIST. The game keeps one cached percentage per checklist line, totalprogressmade.<line> (owner story000,
float), and the overall '100% COMPLETION' figure as totalprogressmade with no qualifier. The overall figure is the sum,
in screen order, of float32(weight / 100) * percentage, accumulated in float32. A line's percentage is
float32(min(n, total) / total) * 100 of its counter; optional tasks count 0.99 a task instead. STUMF works the figure out
the same way and writes it back after every completion edit, so the save reads consistently before the game's next save
recomputes it anyway.

THE ENGINE. Every category is data (data/completion.json: hashes, ids and totals from public research). An edit only
changes stat rows, table entries and records the game has already written into this save. A row the save doesn't have
is never invented: it is reported back as missing, and the rest of the edit still goes ahead. The one place an edit
can add structure is behind the Experimental switch: a robbery location with no map state yet can be given the entry
the game writes for a hit location.
Content-pool records (race, range and drone results the game keeps per content id) are left out on purpose: they need
pools the game creates as you play, so STUMF writes the stats rows only.

Every write goes through the batched _Writer (arsenal.py), is read back and compared with the plan, and leaves the save
exactly as it was if anything doesn't match.
"""
from __future__ import annotations

import json
import struct
import time
from functools import lru_cache
from pathlib import Path
from typing import Any, Callable

from . import names
from .arsenal import _Writer, _array_span, _element_spans, _restore, _snapshot, _unlock_entries, _values
from .editors import TYPE_RANGE
from .jsav import CODE_BLOCK, EditError, JsavDocument
from .statsedit import StatTable

M32 = 0xFFFFFFFF
SCRIPT, INNER = "$0x24d043f2", "$0x45a134ec"
DATA = Path(__file__).resolve().parents[1] / "data" / "completion.json"
ST = names.joaat("story000")
TPM = names.joaat("totalprogressmade")
LUCIA, JASON = names.joaat("charlucia"), names.joaat("charjason")


def key(name: str) -> str:
    """A JSON key as the game writes it: "$0x%08x" of the exact-case name."""
    return "$0x%08x" % names.joaat_exact(name)


def hkey(h: int) -> str:
    return "$0x%08x" % (h & M32)


@lru_cache(maxsize=1)
def data() -> dict:
    return json.loads(DATA.read_text(encoding="utf-8"))


def H(v: Any) -> int:
    """A hash from a number, an 8-digit hex string (the data file's hashes) or a name (joaat)."""
    if v is None:
        return 0
    if isinstance(v, int):
        return v & M32
    s = str(v)
    if len(s) == 8 and all(c in "0123456789abcdef" for c in s):
        return int(s, 16)
    return names.joaat(s)


def hv(x: Any) -> int:
    """A hash value as the save writes it: a number, "0x..." or {"$data": "0x..."}."""
    if isinstance(x, dict):
        x = x.get("$data")
    if isinstance(x, str):
        return int(x, 16) & M32 if x.lower().startswith("0x") else int(x) & M32
    if isinstance(x, bool) or x is None:
        return 0
    return int(x) & M32


def s32(v: int) -> int:
    v &= M32
    return v - (1 << 32) if v & 0x80000000 else v


def f32(x: float) -> float:
    return struct.unpack("<f", struct.pack("<f", float(x)))[0]


def pct32(n: float, total: float) -> float:
    if not total:
        return 0.0
    return f32(f32(min(float(n), float(total)) / float(total)) * 100.0)


def task_pct(n: float) -> float:
    """Optional tasks: 0.99 a task, in three float32 steps, capped at 100."""
    return min(100.0, f32(f32(f32(float(n) / 100.0) * 0.99) * 100.0))


def overall_of(pcts: list[tuple[int, float]]) -> float:
    """The overall figure from (weight, percentage) pairs in screen order, accumulated in float32."""
    acc = f32(0.0)
    for weight, pct in pcts:
        acc = f32(acc + f32(f32(weight / 100.0) * f32(pct)))
    return acc


def _label(base: Any, qual: Any, owner: Any) -> str:
    def one(v: Any, *tables: str) -> str:
        if isinstance(v, str) and not (len(v) == 8 and all(c in "0123456789abcdef" for c in v)):
            return v
        return names.name(H(v), *tables)
    out = one(base, "stat_bases")
    if qual:
        out += "." + one(qual, "stat_qualifiers", "items")
    if owner is not None and H(owner) != ST:
        out += "/" + one(owner, "stat_owners")
    return out


# ------------------------------------------------------------------------------------------------ stats by owner hash
class Board:
    """The stats table indexed by (base, qualifier, owner hash). StatTable rows hold the owner's index into the owners
    table; the game's owners are hashes (story000, charlucia, a venue, a range), so rows are matched on the hash."""

    def __init__(self, doc: JsavDocument) -> None:
        self.t = StatTable(doc)
        self.by: dict[tuple[int, int, int], dict] = {}
        for r in self.t.rows:
            o = r["owner"]
            r["ownerHash"] = self.t.owners[o] if 0 <= o < len(self.t.owners) else -1
            self.by.setdefault((r["base"], r["qual"], r["ownerHash"]), r)

    def row(self, base: Any, qual: Any = 0, owner: Any = ST) -> dict | None:
        return self.by.get((H(base), H(qual), H(owner)))

    def get(self, base: Any, qual: Any = 0, owner: Any = ST, default: Any = None) -> Any:
        r = self.row(base, qual, owner)
        return default if r is None else r["value"]

    def num(self, base: Any, qual: Any = 0, owner: Any = ST) -> float:
        v = self.get(base, qual, owner, 0)
        return float(v) if not isinstance(v, bool) else float(int(v))


def _token(r: dict, value: Any) -> tuple[str, Any]:
    kind = r["kind"]
    if kind == "bool":
        return ("true" if value else "false"), bool(value)
    if kind == "float":
        value = f32(value)
        return f"{value:.6f}", value
    lo, hi = TYPE_RANGE.get(kind, (0, 2**63 - 1))
    value = max(int(lo), min(int(hi), int(value)))
    return str(value), value


class Plan:
    """One completion edit: queued writes on the batched writer, the rows the save didn't have, the checklist lines to
    work out again, and checks to run on the written result. finish() writes, verifies and refreshes the figure; on
    any failure the caller's snapshot puts the save back."""

    def __init__(self, doc: JsavDocument) -> None:
        self.doc = doc
        self.w = _Writer(None, doc)
        self.b = Board(doc)
        self.missing: list[str] = []
        self.expect: dict[tuple[str, int], Any] = {}
        self.lines: set[str] = set()
        self.checks: list[Callable[[], None]] = []
        self.done: list[str] = []
        self.writes = 0

    # -- stats
    def _write(self, r: dict, value: Any) -> None:
        token, value = _token(r, value)
        self.w.set(self.b.t.index, self.b.t.path(r), token)
        r["value"] = value
        self.expect[(r["group"], r["row"])] = value
        self.writes += 1

    def row(self, base: Any, qual: Any = 0, owner: Any = ST, report: bool = True) -> dict | None:
        r = self.b.row(base, qual, owner)
        if r is None and report:
            label = _label(base, qual, owner)
            if label not in self.missing:
                self.missing.append(label)
        return r

    def set(self, base: Any, qual: Any, owner: Any, value: Any, report: bool = True) -> bool:
        r = self.row(base, qual, owner, report)
        if r is None:
            return False
        _, want = _token(r, value)
        if r["value"] == want or (r["kind"] == "float" and abs(float(r["value"]) - want) < 5e-7):
            return False
        self._write(r, want)
        return True

    def at_least(self, base: Any, qual: Any, owner: Any, value: Any, report: bool = True) -> bool:
        r = self.row(base, qual, owner, report)
        if r is None or float(r["value"]) >= float(value):
            return False
        self._write(r, value)
        return True

    def add(self, base: Any, qual: Any, owner: Any, n: int, report: bool = True) -> bool:
        if not n:
            return False
        r = self.row(base, qual, owner, report)
        if r is None:
            return False
        self._write(r, int(r["value"]) + n)
        return True

    def flag(self, base: Any, qual: Any = 0, owner: Any = ST, report: bool = True) -> bool:
        r = self.row(base, qual, owner, report)
        if r is None or bool(r["value"]):
            return False
        self._write(r, True)
        return True

    def bits(self, base: Any, qual: Any, owner: Any, mask: int, report: bool = True) -> bool:
        r = self.row(base, qual, owner, report)
        if r is None or int(r["value"]) & mask == mask:
            return False
        self._write(r, int(r["value"]) | mask)
        return True

    def set_pct(self, cat: Any, value: float) -> bool:
        return self.at_least(TPM, cat, ST, value, report=False)

    def absent(self, n: int, what: str) -> None:
        """Report n per-item rows the save hasn't written yet as one line."""
        if n:
            self.missing.append(f"{n} {what} the save hasn't recorded yet")

    # -- finishing
    def refresh(self, keys: set[str] | None = None) -> None:
        """Work the touched lines' percentages out from their counters, then the overall figure."""
        for line in data()["lines"]:
            if line["key"] not in (keys if keys is not None else self.lines):
                continue
            if not line["counter"] or not line["total"]:
                continue
            base, qual, owner = line["counter"]
            r = self.b.row(base, qual or 0, owner)
            if r is None:
                continue
            n = float(r["value"])
            pct = task_pct(n) if line["key"] == "optionaltasks" else pct32(n, line["total"])
            self.at_least(TPM, line["cat"], ST, pct, report=False)
        # the overall figure only ever goes up here; refresh_overall() writes it exactly
        self.at_least(TPM, 0, ST, overall_of(_line_pcts(self.b)), report=False)

    def finish(self, refresh: bool = True) -> None:
        if refresh and (self.writes or self.lines):
            self.refresh()
        self.w.verify()
        after = Board(self.doc)
        by_pos = {(r["group"], r["row"]): r for r in after.t.rows}
        for pos, value in self.expect.items():
            r = by_pos.get(pos)
            got = None if r is None else r["value"]
            ok = r is not None and (abs(float(got) - float(value)) < 1e-5 if r["kind"] == "float" else got == value)
            if not ok:
                raise EditError("verify_failed", "A stat didn't come out as planned, so nothing was changed.")
        for check in self.checks:
            check()


def _line_pcts(b: Board) -> list[tuple[int, float]]:
    return [(line["weight"], float(b.get(TPM, line["cat"], ST, 0.0) or 0.0)) for line in data()["lines"]]


def _run(doc: JsavDocument, work: Callable[[Plan], Any], refresh: bool = True) -> tuple[Plan, Any]:
    snap = _snapshot(doc)
    try:
        plan = Plan(doc)
        out = work(plan)
        plan.finish(refresh)
    except Exception:
        _restore(doc, snap)
        raise
    return plan, out


# ------------------------------------------------------------------------------------------------ sections
def _code(doc: JsavDocument, h: int) -> tuple[int, list, Any] | None:
    if not doc.has(h):
        return None
    idx = doc.index_of(h)
    try:
        obj = doc.sections[idx].json()[CODE_BLOCK][hkey(h)]
    except (KeyError, TypeError, ValueError):
        return None
    return idx, [CODE_BLOCK, hkey(h)], obj


def _script(doc: JsavDocument, h: int) -> tuple[int, list, Any] | None:
    if not doc.has(h):
        return None
    idx = doc.index_of(h)
    try:
        obj = doc.sections[idx].json()[SCRIPT][hkey(h)][INNER]
    except (KeyError, TypeError, ValueError):
        return None
    return idx, [SCRIPT, hkey(h), INNER], obj


def _list(node: Any) -> list:
    if isinstance(node, list):
        return node
    if isinstance(node, dict):
        return node.get("$data") or []
    return []


SEC_TAGS, K_ACTIVE_TAGS, K_TAG_ID = 0x8496351D, "$0x87fcfc4b", "$0x964561c1"
SEC_GAMECOMPLETION, K_RECORDS, K_RECORD_ID = 0x5299E475, "$0x7ed0c5af", "$0xea0ddfb4"


def _tags(doc: JsavDocument) -> set[int] | None:
    sec = _code(doc, SEC_TAGS)
    if sec is None or not isinstance(sec[2], dict) or K_ACTIVE_TAGS not in sec[2]:
        return None
    out = set()
    for t in _list(sec[2][K_ACTIVE_TAGS]):
        out.add(hv(t.get(K_TAG_ID)) if isinstance(t, dict) else hv(t))
    return out


def _records(doc: JsavDocument) -> set[int] | None:
    sec = _script(doc, SEC_GAMECOMPLETION)
    if sec is None or not isinstance(sec[2], dict) or K_RECORDS not in sec[2]:
        return None
    return {hv(r.get(K_RECORD_ID)) for r in _list(sec[2][K_RECORDS]) if isinstance(r, dict)}


def chapter(doc: JsavDocument) -> dict:
    """The story chapter from the content tags: flowchapterN while in chapter N, flowchapterNcomplete after it."""
    tags = _tags(doc)
    if tags is None:
        return {"known": False, "chapter": None, "complete": []}
    at = [n for h, n in data()["chapterTags"].items() if int(h, 16) in tags]
    done = sorted(n for h, n in data()["chapterDoneTags"].items() if int(h, 16) in tags)
    return {"known": True, "chapter": max(at) if at else None, "complete": done}


# ------------------------------------------------------------------------------------------------ the checklist
LINE_FEATURE = {"bankjobs": "robberies", "paydayloans": "robberies", "smashngrabs": "robberies", "stickups": "robberies",
                "vaults": "robberies", "meditation": "meditation", "races": "races", "racechallenges": "racechallenges",
                "shootingranges": "ranges", "videogames": "arcade", "pool": "pool", "minigolf": "minigolf",
                "hoops": "hoops", "drones": "drones", "stunts": "stunts", "challenges": "challenges", "bret": "bret",
                "vehicles": "compendium", "weapons": "compendium", "animals": "compendium",
                "magazines": "collectibles", "styles": "collectibles", "cardsets": "collectibles"}


def checklist(doc: JsavDocument) -> dict:
    try:
        b = Board(doc)
    except EditError as exc:
        return {"available": False, "reason": str(exc)}
    lines = []
    for line in data()["lines"]:
        pct_row = b.row(TPM, line["cat"], ST)
        pct = float(pct_row["value"]) if pct_row else None
        count = None
        if line["counter"]:
            base, qual, owner = line["counter"]
            r = b.row(base, qual or 0, owner)
            count = None if r is None else r["value"]
        if count is None and pct is not None and line["total"]:
            shown = round(pct * line["total"] / 100)
            derived = True
        else:
            shown = None if count is None else (min(count, line["total"]) if line["total"] else count)
            derived = False
        lines.append({"key": line["key"], "label": line["label"], "page": line["page"], "weight": line["weight"],
                      "total": line["total"], "unit": line["unit"], "pct": pct, "count": count, "shown": shown,
                      "derived": derived, "hasRow": pct_row is not None,
                      "contribution": f32(f32(line["weight"] / 100.0) * f32(pct or 0.0)),
                      "feature": LINE_FEATURE.get(line["key"])})
    stored = b.get(TPM, 0, ST)
    computed = overall_of(_line_pcts(b))
    return {"available": True, "lines": lines, "computed": round(computed, 6),
            "stored": None if stored is None else round(float(stored), 6),
            "inStep": stored is not None and abs(float(stored) - computed) < 1e-4}


def refresh_overall(doc: JsavDocument) -> dict:
    """Write the overall figure worked out from the cached line percentages (nothing else)."""
    def work(p: Plan) -> dict:
        if p.b.row(TPM, 0, ST) is None:
            raise EditError("no_row", "This save has no overall completion figure yet.")
        before = float(p.b.get(TPM, 0, ST))
        p.set(TPM, 0, ST, overall_of(_line_pcts(p.b)), report=False)
        return {"from": round(before, 6), "to": round(float(p.b.get(TPM, 0, ST)), 6)}
    _, out = _run(doc, work, refresh=False)
    return {"done": [f"Overall figure {out['from']:.2f}% → {out['to']:.2f}%"] if out["from"] != out["to"] else []}


# ------------------------------------------------------------------------------------------------ stunts
def stunts_status(doc: JsavDocument) -> dict:
    b = Board(doc)
    kinds = []
    for kid, k in data()["stunts"].items():
        rows = [b.row("completionstate", h) for h in k["ids"]]
        present = [r for r in rows if r is not None]
        kinds.append({"id": kid, "label": k["label"], "total": k["total"], "rows": len(present),
                      "done": sum(1 for r in present if int(r["value"])),
                      "found": sum(1 for h in k["ids"] if b.get("found", h)),
                      "counter": b.get("uniquestuntscompleted", kid)})
    return {"kinds": kinds, "unique": b.get("uniquestuntscompleted", "totalstunts"), "forHundred": 300}


def stunts_apply(p: Plan, opts: dict) -> list[str]:
    chosen = opts.get("kinds") or list(data()["stunts"])
    out = []
    for kid in chosen:
        k = data()["stunts"].get(kid)
        if k is None:
            raise EditError("bad_request", f"Unknown stunt type {kid}.")
        newly = 0
        for h in k["ids"]:
            st = p.row("completionstate", h, ST, report=False)
            if st is None:
                continue
            p.flag("found", h)
            if not int(st["value"]):
                p.set("completionstate", h, ST, 1)
                newly += 1
            p.at_least("numtimescompleted", h, ST, 1)
        missing_rows = sum(1 for h in k["ids"] if p.b.row("completionstate", h) is None)
        p.absent(missing_rows, k["label"].lower())
        if missing_rows == len(k["ids"]):
            continue
        done = sum(1 for h in k["ids"] if int(p.b.get("completionstate", h, ST, 0) or 0))
        found = sum(1 for h in k["ids"] if p.b.get("found", h))
        p.at_least("numfound", kid, ST, found)
        p.at_least("uniquestuntscompleted", kid, ST, done)
        p.at_least("stuntscompleted", kid, ST, done)
        if done >= len(k["ids"]):
            for prefix, counties in (k.get("counties") or {}).items():
                for county, n in counties.items():
                    p.at_least("uniquestuntscompleted", f"{prefix}{county}countylocations", ST, n)
        if newly:
            out.append(f"{newly} {k['label'].lower()}")
    total = sum(int(p.b.get("uniquestuntscompleted", kid, ST, 0) or 0) for kid in data()["stunts"])
    p.at_least("uniquestuntscompleted", "totalstunts", ST, total)
    p.at_least("stuntscompleted", "totalstunts", ST, total)
    p.lines.add("stunts")
    return out


# ------------------------------------------------------------------------------------------------ keyed collectible tables
SEC_COLLECT = 0xE4FCC5FA
K_UNIQUE, K_INFINITE = key("UniqueCollectibles"), key("InfiniteCollectibles")
K_KEYS, K_TIME, K_STATE, K_FOUND, K_TURNED = (key("keys"), key("timestampsSec"), key("stateFlags"), key("foundCounts"),
                                              key("turnedInCounts"))
FOUND = 5


class Table:
    """One keyed table of the collectibles section: parallel columns, one entry per collectible."""

    def __init__(self, doc: JsavDocument, which: str) -> None:
        sec = _code(doc, SEC_COLLECT)
        k = K_UNIQUE if which == "U" else K_INFINITE
        if sec is None or not isinstance(sec[2], dict) or k not in sec[2]:
            raise EditError("collectibles_layout", "This save has no collectibles table yet.")
        self.doc, self.idx = doc, sec[0]
        self.base = sec[1] + [k]
        obj = sec[2][k]
        self.cols = {c: [int(v) for v in _list(obj.get(c))] for c in (K_KEYS, K_TIME, K_STATE, K_FOUND, K_TURNED)
                     if c in obj}
        if K_KEYS not in self.cols or K_STATE not in self.cols or K_TIME not in self.cols:
            raise EditError("collectibles_layout", "The collectibles table isn't laid out as the game writes it.")
        n = len(self.cols[K_KEYS])
        if any(len(v) != n for v in self.cols.values()):
            raise EditError("collectibles_layout", "The collectibles table's columns have different lengths.")
        self.at = {}
        for i, h in enumerate(self.cols[K_KEYS]):
            self.at.setdefault(h & M32, i)

    def state(self, h: int) -> int | None:
        i = self.at.get(h & M32)
        return None if i is None else self.cols[K_STATE][i]

    def mark(self, p: Plan, h: int, values: dict[str, int]) -> None:
        i = self.at[h & M32]
        for col, v in values.items():
            if col in self.cols and self.cols[col][i] != v:
                p.w.set(self.idx, self.base + [col, i], str(int(v)))
                self.cols[col][i] = v

    def expect_after(self, p: Plan, which: str, want: dict[int, dict[str, int]]) -> None:
        def check() -> None:
            again = Table(self.doc, which)
            for h, values in want.items():
                i = again.at[h & M32]
                if any(c in again.cols and again.cols[c][i] != v for c, v in values.items()):
                    raise EditError("verify_failed", "The collectibles table didn't come out as planned.")
        p.checks.append(check)


def _table(doc: JsavDocument, which: str) -> Table | None:
    try:
        return Table(doc, which)
    except EditError:
        return None


# ------------------------------------------------------------------------------------------------ hoops
def _hoop(n: int) -> str:
    return f"basketballhoop{n}"


def hoops_status(doc: JsavDocument) -> dict:
    b = Board(doc)
    counties = []
    for c in data()["hoops"]["counties"]:
        counties.append({"id": c["qual"], "label": c["label"], "total": len(c["hoops"]),
                         "scored": sum(1 for n in c["hoops"] if b.get("hoopscored", _hoop(n))),
                         "rows": sum(1 for n in c["hoops"] if b.row("hoopscored", _hoop(n)) is not None)})
    return {"counties": counties, "scored": b.get("hoopscored", "basketballhoopalllocations"), "forHundred": 90,
            "eris": b.get("challengescompleted", "basketball")}


def hoops_apply(p: Plan, opts: dict) -> list[str]:
    chosen = set(opts.get("counties") or [c["qual"] for c in data()["hoops"]["counties"]])
    table = _table(p.doc, "U")
    want: dict[int, dict[str, int]] = {}
    newly_scored = newly_found = absent = 0
    for c in data()["hoops"]["counties"]:
        if c["qual"] not in chosen:
            continue
        add_found = add_scored = 0
        for n in c["hoops"]:
            if p.b.row("hoopscored", _hoop(n)) is None:
                absent += 1
                continue
            if p.flag("hoopfound", _hoop(n), report=False):
                add_found += 1
            if p.flag("hoopscored", _hoop(n)):
                add_scored += 1
            if table is not None and table.state(names.joaat(_hoop(n))) == 0:
                want[names.joaat(_hoop(n))] = {K_TIME: 1, K_STATE: FOUND}
        p.add("hoopfound", c["qual"], ST, add_found)
        p.add("hoopscored", c["qual"], ST, add_scored)
        newly_found += add_found
        newly_scored += add_scored
    p.absent(absent, "hoops")
    p.add("hoopfound", "basketballhoopalllocations", ST, newly_found)
    p.add("hoopscored", "basketballhoopalllocations", ST, newly_scored)
    if table is not None:
        for h, values in want.items():
            table.mark(p, h, values)
        table.expect_after(p, "U", want)
    else:
        p.missing.append("collectibles table (hoop pickups)")
    scored = sum(1 for n in range(100) if p.b.get("hoopscored", _hoop(n)))
    shots = int(p.b.get("timesscored", "basketball", ST, 0) or 0)
    if scored > shots:
        p.add("timesscored", "basketball", ST, scored - shots)
        p.add("timesscored", "basketballshot", ST, scored - shots)
    if scored and not int(p.b.get("streakbest", "basketballscore", ST, 0) or 0):
        p.set("streakbest", "basketballscore", ST, 1)
    if scored >= 100:
        p.flag("challengescompleted", "basketball")
    p.lines.add("hoops")
    return [f"{newly_scored} hoops scored"] if newly_scored else []


# ------------------------------------------------------------------------------------------------ meditation
def meditation_status(doc: JsavDocument) -> dict:
    b = Board(doc)
    m = data()["meditation"]
    return {"spots": len(m["spots"]), "rows": sum(1 for s in m["spots"] if b.row(m["base"], s) is not None),
            "done": sum(1 for s in m["spots"] if b.get(m["base"], s)), "counter": b.get("uniquemeditations"),
            "forHundred": 15}


def meditation_apply(p: Plan, opts: dict) -> list[str]:
    m = data()["meditation"]
    who = LUCIA if opts.get("character", "lucia") == "lucia" else JASON
    p.absent(sum(1 for s in m["spots"] if p.b.row(m["base"], s) is None), "meditation spots")
    n = sum(1 for s in m["spots"] if p.flag(m["base"], s, report=False))
    if n:
        p.add("uniquemeditations", 0, ST, n)
        p.add("totalmeditations", 0, ST, n)
        p.add("totalmeditations", 0, who, n)
    p.lines.add("meditation")
    return [f"{n} meditation spots"] if n else []


# ------------------------------------------------------------------------------------------------ activities
ARCADE_UNLOCKS = (0x016D229F, 0x2E3041C2, 0xCC1652C7, 0xEE48EBC0)
ARCADE_ANY = "arcadegameany"


def arcade_status(doc: JsavDocument) -> dict:
    b = Board(doc)
    games = [{"id": g["id"], "label": g["label"], "started": bool(b.get("started", g["id"], g["id"])),
              "row": b.row("started", g["id"], g["id"]) is not None} for g in data()["activities"]["arcade"]]
    return {"games": games, "counter": b.get(0x40AF8ECA, 0, ARCADE_ANY), "forHundred": 4}


def arcade_apply(p: Plan, opts: dict) -> list[str]:
    started = []
    p.absent(sum(1 for g in data()["activities"]["arcade"] if p.b.row("started", g["id"], g["id"]) is None),
             "video games")
    for g in data()["activities"]["arcade"]:
        if p.flag("started", g["id"], g["id"], report=False):
            started.append(g["label"])
    count = sum(1 for g in data()["activities"]["arcade"] if p.b.get("started", g["id"], g["id"]))
    if count:
        p.flag("started", 0, ARCADE_ANY)
    p.at_least(0x40AF8ECA, 0, ARCADE_ANY, count)
    entries = _unlock_entries(p.doc)
    for uid in ARCADE_UNLOCKS:
        e = entries.get(uid)
        if e is not None and not e[2] & 2:
            p.w.set(e[0], e[1], str(e[2] | 2))
    p.lines.add("videogames")
    return [f"started {', '.join(started)}"] if started else []


def races_status(doc: JsavDocument) -> dict:
    b = Board(doc)
    a = data()["activities"]
    return {"races": len(a["races"]), "rows": sum(1 for r in a["races"] if b.row("raceswon", r) is not None),
            "won": sum(1 for r in a["races"] if (b.get("raceswon", r) or 0) > 0), "counter": b.get("uniqueraceswon"),
            "groups": [{"id": g["qual"], "label": g["label"], "size": g["size"],
                        "won": b.get("uniqueraceswon", g["qual"])} for g in a["raceGroups"]], "forHundred": 30}


def races_apply(p: Plan, opts: dict) -> list[str]:
    a = data()["activities"]
    newly = 0
    p.absent(sum(1 for r in a["races"] if p.b.row("raceswon", r) is None), "races")
    for r in a["races"]:
        if p.b.row("raceswon", r) is None:
            continue
        if p.at_least("raceswon", r, ST, 1):
            newly += 1
        p.at_least("racesplayed", r, ST, 1)
    won = sum(1 for r in a["races"] if (p.b.get("raceswon", r) or 0) > 0)
    p.at_least("uniqueraceswon", 0, ST, won)
    for g in a["raceGroups"]:
        for field in ("uniqueraceswon", "uniqueracesplayed", "raceswon", "racesplayed", "racescompleted",
                      "firstplacereached"):
            p.at_least(field, g["qual"], ST, g["size"], report=False)
    p.lines.add("races")
    return [f"{newly} races won"] if newly else []


GOLD = 4


def racechallenges_status(doc: JsavDocument) -> dict:
    b = Board(doc)
    rc = data()["activities"]["raceChallenges"]
    return {"challenges": [{"id": c["id"], "label": c["label"] or f"Challenge {c['id']}",
                            "medal": b.get("highestmedal", c["id"]), "row": b.row("highestmedal", c["id"]) is not None}
                           for c in rc], "counter": b.get("numgoldmedals", "racechallenges"), "forHundred": 10}


def racechallenges_apply(p: Plan, opts: dict) -> list[str]:
    rc = data()["activities"]["raceChallenges"]
    p.absent(sum(1 for c in rc if p.b.row("highestmedal", c["id"]) is None), "race challenges")
    n = sum(1 for c in rc if p.at_least("highestmedal", c["id"], ST, GOLD, report=False))
    gold = sum(1 for c in rc if int(p.b.get("highestmedal", c["id"], ST, 0) or 0) >= GOLD)
    p.at_least("numgoldmedals", "racechallenges", ST, gold)
    p.lines.add("racechallenges")
    return [f"{n} race challenges at gold"] if n else []


def _courses() -> list[tuple[str, str, str, str]]:
    """(venue, range owner, tier, label) for the 42 shooting range courses."""
    out = []
    for r in data()["activities"]["ranges"]:
        for tier in r["tiers"]:
            out.append((r["venue"], f"{r['venue']}{r['range']}range", tier, f"{r['label']} {tier}"))
    return out


def ranges_status(doc: JsavDocument) -> dict:
    b = Board(doc)
    cs = _courses()
    present = [c for c in cs if b.row("highestmedal", c[2], c[1]) is not None]
    return {"courses": len(cs), "rows": len(present),
            "gold": sum(1 for c in present if int(b.get("highestmedal", c[2], c[1]) or 0) >= GOLD),
            "counter": b.get("shootingrangegoldmedals"), "forHundred": 42}


MEDALS = (("shootingrangebronzemedals", 2), ("shootingrangesilvermedals", 3), ("shootingrangegoldmedals", 4))


def ranges_apply(p: Plan, opts: dict) -> list[str]:
    cs = _courses()
    n = 0
    p.absent(sum(1 for c in cs if p.b.row("highestmedal", c[2], c[1]) is None), "shooting range courses")
    for venue, owner, tier, _ in cs:
        if p.b.row("highestmedal", tier, owner) is None:
            continue
        if p.at_least("highestmedal", tier, owner, GOLD):
            n += 1
        p.flag("unlocked", tier, owner, report=False)
        p.at_least("timescompleted", tier, owner, 1, report=False)

    def medals(group: list) -> dict[str, int]:
        ms = [int(p.b.get("highestmedal", t, o, 0) or 0) for _, o, t, _ in group]
        out = {base: sum(1 for m in ms if m >= at) for base, at in MEDALS}
        out["shootingrangetotalmedals"] = sum(max(0, m - 1) for m in ms)
        return out

    def raise_counts(group: list, owner: Any, qual: Any = 0) -> None:
        for base, value in medals(group).items():
            p.at_least(base, qual, owner, value, report=False)

    for owner in {c[1] for c in cs}:
        group = [c for c in cs if c[1] == owner]
        raise_counts(group, owner)
        p.flag("unlocked", 0, owner, report=False)
    for venue in {c[0] for c in cs}:
        group = [c for c in cs if c[0] == venue]
        raise_counts(group, venue)
        for tier in {c[2] for c in group}:
            raise_counts([c for c in group if c[2] == tier], venue, tier)
        p.flag("unlocked", 0, venue, report=False)
        p.at_least("shootingrangecoursesunlocked", 0, venue, len({c[1] for c in group}), report=False)
    raise_counts(cs, ST)
    p.row("shootingrangegoldmedals")
    p.at_least("shootingrangecoursesunlocked", 0, ST, len({c[1] for c in cs}), report=False)
    p.at_least("shootingrangelocationsunlocked", 0, ST, len({c[0] for c in cs}), report=False)
    p.at_least("shootingrangechallengesunlocked", 0, ST, len(cs), report=False)
    p.lines.add("shootingranges")
    return [f"{n} range courses at gold"] if n else []


POOL_FLAG = 0x68EA5B9F


def pool_status(doc: JsavDocument) -> dict:
    b = Board(doc)
    v = data()["activities"]["poolVenues"]
    return {"venues": len(v), "rows": sum(1 for x in v if b.row(POOL_FLAG, x) is not None),
            "beaten": sum(1 for x in v if b.get(POOL_FLAG, x)), "counter": b.get("opponentsdefeated", "pool"),
            "forHundred": 5}


def pool_apply(p: Plan, opts: dict) -> list[str]:
    n = 0
    p.absent(sum(1 for x in data()["activities"]["poolVenues"] if p.b.row(POOL_FLAG, x) is None), "pool opponents")
    for x in data()["activities"]["poolVenues"]:
        if p.flag(POOL_FLAG, x, report=False):
            n += 1
            p.add("gameswon", x, ST, 1)
    p.add("gameswon", "pool", ST, n)
    p.add("gamesstarted", "pool", ST, n)
    p.add("opponentsdefeated", "pool", ST, n)
    p.lines.add("pool")
    return [f"{n} pool opponents beaten"] if n else []


def minigolf_status(doc: JsavDocument) -> dict:
    b = Board(doc)
    return {"courses": [{"id": c["id"], "label": c["label"], "done": bool(b.get("coursecompleted", 0, c["id"])),
                         "row": b.row("coursecompleted", 0, c["id"]) is not None}
                        for c in data()["activities"]["minigolf"]],
            "counter": b.get("golfcoursescompleted"), "forHundred": 2}


def minigolf_apply(p: Plan, opts: dict) -> list[str]:
    done = []
    p.absent(sum(1 for c in data()["activities"]["minigolf"] if p.b.row("coursecompleted", 0, c["id"]) is None),
             "mini golf courses")
    for c in data()["activities"]["minigolf"]:
        if p.flag("coursecompleted", 0, c["id"], report=False):
            done.append(c["label"])
            p.add("gamescompleted", "holes18", c["id"], 1)
            p.add("gamescompleted", "holes18", ST, 1)
            p.add("gamesstarted", "holes18", ST, 1)
            p.add("golfcoursescompleted", 0, ST, 1)
    p.lines.add("minigolf")
    return done


ROUTE_FLOWN, ROUTE_UNDER_PAR = 1, 3


def drones_status(doc: JsavDocument) -> dict:
    b = Board(doc)
    a = data()["activities"]
    venues = []
    for v in a["droneVenues"]:
        venues.append({"id": v, "found": bool(b.get("found", 0, v)),
                       "routes": sum(1 for r in a["droneRoutes"] if int(b.get("completionstate", r, v, 0) or 0)),
                       "row": b.row("found", 0, v) is not None})
    return {"venues": venues, "counter": b.get("droneracesroutescompleted"), "forHundred": 42}


def drones_apply(p: Plan, opts: dict) -> list[str]:
    a = data()["activities"]
    n = 0
    p.absent(sum(1 for v in a["droneVenues"] if p.b.row("found", 0, v) is None), "drone venues")
    for v in a["droneVenues"]:
        if p.b.row("found", 0, v) is None:
            continue
        p.flag("found", 0, v)
        for r in a["droneRoutes"]:
            if p.bits("completionstate", r, v, ROUTE_UNDER_PAR):
                n += 1
            p.at_least("attempts", r, v, 1, report=False)
        flown = sum(1 for r in a["droneRoutes"] if int(p.b.get("completionstate", r, v, 0) or 0))
        p.at_least("routescompleted", 0, v, flown)
    venues = sum(1 for v in a["droneVenues"] if p.b.get("found", 0, v))
    routes = sum(1 for v in a["droneVenues"] for r in a["droneRoutes"] if int(p.b.get("completionstate", r, v, 0) or 0))
    p.at_least("droneracesfound", 0, ST, venues)
    p.at_least("droneracesroutescompleted", 0, ST, routes)
    p.lines.add("drones")
    return [f"{n} drone routes"] if n else []


BRET = 0xA49F352B


def bret_status(doc: JsavDocument) -> dict:
    b = Board(doc)
    return {"total": b.get(BRET), "contact": b.get(BRET, "cs_bret_vogel"), "forHundred": 15}


def bret_apply(p: Plan, opts: dict) -> list[str]:
    a = p.at_least(BRET, 0, ST, 15)
    p.at_least(BRET, "cs_bret_vogel", ST, 15)
    p.lines.add("bret")
    return ["Bret's target decks 15 / 15"] if a else []


# ------------------------------------------------------------------------------------------------ challenges
SEC_CHALLENGES = 0x3000010D
K_SETS, K_SETID, K_CLIST = key("savedChallengeSets"), key("challengeSetId"), key("savedChallenges")
K_CID, K_DONE, K_PARAM = key("challengeId"), key("isComplete"), key("pSaveParam")
EMPTY_PARAM = '{"$type":"0x209f39e2"}'


def _challenge_sets(doc: JsavDocument) -> tuple[int, list, list] | None:
    sec = _code(doc, SEC_CHALLENGES)
    if sec is None or not isinstance(sec[2], dict) or not isinstance(sec[2].get(K_SETS), list):
        return None
    return sec[0], sec[1], sec[2][K_SETS]


def challenges_status(doc: JsavDocument) -> dict:
    sets = _challenge_sets(doc)
    if sets is None:
        return {"available": False, "reason": "This save has no challenges section yet."}
    b = Board(doc)
    by = {hv(s.get(K_SETID)): s for s in sets[2] if isinstance(s, dict)}
    cats = []
    for c in data()["challenges"]:
        s = by.get(int(c["set"], 16))
        recs = [r for r in (s or {}).get(K_CLIST, []) if isinstance(r, dict)]
        cats.append({"id": c["id"], "label": c["label"], "present": s is not None, "total": len(recs),
                     "done": sum(1 for r in recs if r.get(K_DONE) is True),
                     "counter": b.get("challengescompleted", c["set"])})
    return {"available": True, "categories": cats, "counter": b.get("challengescompleted"), "forHundred": 70}


def challenges_apply(p: Plan, opts: dict) -> list[str]:
    sets = _challenge_sets(p.doc)
    if sets is None:
        raise EditError("challenges_layout", "This save has no challenges section yet.")
    idx, base, lst = sets
    chosen = set(opts.get("categories") or [c["id"] for c in data()["challenges"]])
    menu = {int(c["set"], 16): c for c in data()["challenges"] if c["id"] in chosen}
    planned: list[tuple[int, int]] = []
    total = 0
    out = []
    for i, s in enumerate(lst):
        if not isinstance(s, dict):
            continue
        c = menu.get(hv(s.get(K_SETID)))
        if c is None:
            continue
        recs = s.get(K_CLIST)
        if not isinstance(recs, list):
            raise EditError("challenges_layout", "A challenge set isn't laid out as the game writes it.")
        n = 0
        for j, r in enumerate(recs):
            if not isinstance(r, dict) or K_DONE not in r or K_PARAM not in r or not isinstance(r[K_DONE], bool):
                raise EditError("challenges_layout", "A challenge record has a shape STUMF doesn't know.")
            if r[K_DONE]:
                continue
            p.w.set(idx, base + [K_SETS, i, K_CLIST, j, K_DONE], "true")
            p.w.set(idx, base + [K_SETS, i, K_CLIST, j, K_PARAM], EMPTY_PARAM)
            planned.append((i, j))
            n += 1
        if n:
            p.add("challengescompleted", c["set"], ST, n)
            out.append(f"{c['label']} {n}")
        total += n
    p.add("challengescompleted", 0, ST, total)

    def check() -> None:
        again = _challenge_sets(p.doc)
        for i, j in planned:
            r = again[2][i][K_CLIST][j]
            if r[K_DONE] is not True or r[K_PARAM] != {"$type": "0x209f39e2"}:
                raise EditError("verify_failed", "A challenge didn't come out complete.")
    p.checks.append(check)
    p.lines.add("challenges")
    return [f"{total} challenges ({', '.join(out)})"] if total else []


# ------------------------------------------------------------------------------------------------ compendium
SEC_COMPENDIUM = 0xDBF71C51
K_DLIST, K_DTYPE, K_DNAMES, K_DFLAGS = key("DiscoverableMemoryData"), key("DiscoverableType"), key("NameHashes"), key("Flags")
COMPENDIUM_TYPES = {"animals": 1, "vehicles": 3, "weapons": 5}


def _compendium(doc: JsavDocument) -> tuple[int, list, dict[int, tuple[int, dict]]] | None:
    sec = _code(doc, SEC_COMPENDIUM)
    if sec is None or not isinstance(sec[2], dict) or not isinstance(sec[2].get(K_DLIST), list):
        return None
    out = {}
    for i, e in enumerate(sec[2][K_DLIST]):
        if isinstance(e, dict) and K_DTYPE in e:
            out[int(e[K_DTYPE])] = (i, e)
    return sec[0], sec[1], out


def _vehicle_kind(h: str) -> str:
    u = data()["compendium"]["unnamed"].get(h)
    if u is None:
        return "base"
    return {"uncounted": "none", "standout": "standout", "equipment": "none"}.get(u[1], "base")


def _weapon_kind(h: str) -> str:
    if h in data()["compendium"]["unnamed"]:
        return "none"
    n = names.name(int(h, 16), "items")
    if n.startswith("weaponkit_"):
        return "kit"
    if h in data()["compendium"]["notStandard"]:
        return "variant"
    return "standard"


def compendium_status(doc: JsavDocument) -> dict:
    c = _compendium(doc)
    if c is None:
        return {"available": False, "reason": "This save has no compendium section yet."}
    b = Board(doc)
    types = []
    for kind, t in COMPENDIUM_TYPES.items():
        have = {x & M32 for x in _list((c[2].get(t, (0, {}))[1]).get(K_DNAMES))}
        seen = data()["compendium"]["seen"].get(str(t), [])
        types.append({"id": kind, "listed": len(have), "known": len(seen),
                      "missing": sum(1 for h in seen if int(h, 16) not in have), "present": t in c[2],
                      "experimental": kind == "vehicles"})
    return {"available": True, "types": types, "animals": b.get("studied", "animals"),
            "weapons": b.get("studied", 0x8DC8C123), "vehicles": b.get("studied", 0x2B12592F)}


def compendium_apply(p: Plan, opts: dict) -> list[str]:
    c = _compendium(p.doc)
    if c is None:
        raise EditError("compendium_layout", "This save has no compendium section yet.")
    idx, base, by = c
    kinds = opts.get("types") or ["animals", "weapons"]
    if "vehicles" in kinds and not opts.get("experimental"):
        raise EditError("experimental_off", "Vehicles in the compendium are experimental: tick Experimental first.")
    out = []
    planned: dict[int, list[int]] = {}
    for kind in kinds:
        t = COMPENDIUM_TYPES.get(kind)
        if t is None:
            raise EditError("bad_request", f"Unknown compendium type {kind}.")
        if t not in by:
            p.missing.append(f"compendium list for {kind}")
            continue
        i, e = by[t]
        have = {x & M32 for x in _list(e.get(K_DNAMES))}
        new = [h for h in data()["compendium"]["seen"].get(str(t), []) if int(h, 16) not in have]
        if not new:
            continue
        names_node, flags_node = e.get(K_DNAMES), e.get(K_DFLAGS)
        if not isinstance(names_node, dict) or not isinstance(flags_node, dict) or \
                len(_list(names_node)) != len(_list(flags_node)):
            raise EditError("compendium_layout", "A compendium list isn't laid out as the game writes it.")
        tokens = [str(int(h, 16)) for h in new]
        for k, node, values in ((K_DNAMES, names_node, tokens), (K_DFLAGS, flags_node, ["1"] * len(tokens))):
            path = base + [K_DLIST, i, k]
            if "$data" in node:
                for tok in values:
                    p.w.append(idx, path, tok)
            else:
                content = json.dumps(node.get("$content", "int_array"))
                p.w.set(idx, path, '{"$content":%s,"$data":[%s]}' % (content, ",".join(values)))
        planned[t] = [int(h, 16) for h in new]
        n = len(new)
        if kind == "animals":
            counted = sum(1 for h in new if names.name(int(h, 16)).startswith("discoverable_name_"))
            p.add("studied", "animals", ST, counted)
            cur = int(p.b.get("studied", 0x4FA68FA3, ST, 0) or 0)
            p.add("studied", 0x4FA68FA3, ST, max(0, min(232, cur + counted) - cur))
        elif kind == "weapons":
            ks = [_weapon_kind(h) for h in new]
            std = ks.count("standard")
            p.add("studied", "weapons", ST, sum(1 for k in ks if k != "none"))
            p.add("studied", 0x8DC8C123, ST, std)
        else:
            ks = [_vehicle_kind(h) for h in new]
            p.add("studied", "vehicles", ST, sum(1 for k in ks if k != "none"))
            p.add("studied", 0x2B12592F, ST, ks.count("base"))
        p.lines.add(kind)
        out.append(f"{n} {kind}")

    def check() -> None:
        again = _compendium(p.doc)
        for t, hs in planned.items():
            e = again[2][t][1]
            have = [x & M32 for x in _list(e.get(K_DNAMES))]
            if not set(hs) <= set(have) or len(have) != len(_list(e.get(K_DFLAGS))):
                raise EditError("verify_failed", "The compendium didn't come out as planned.")
    p.checks.append(check)
    return out


# ------------------------------------------------------------------------------------------------ robberies
SEC_DISCOVERY = 0x940E954D
K_FLAGSTATE, K_FNAME, K_FFLAGS = key("FlagState"), key("Name"), key("StateFlags")
HIT, FULL, TILLS, SAFE, VAULT = 0x80000, 0x80, 0x200, 0x400, 0x800
LOCATIONS_HIT = 0x85209C63
ROBBERY_LINES = {"bankjobs": ("fleeca", "lombank", "shorefront", "otherbank"), "paydayloans": ("payday",),
                 "smashngrabs": ("jewelry", "pawn"), "stickups": ("convenience", "liquor")}
TILL_TYPES = {"fleeca", "lombank", "shorefront", "otherbank", "payday"}


def _flagstate(doc: JsavDocument) -> tuple[int, list, list] | None:
    sec = _code(doc, SEC_DISCOVERY)
    if sec is None or not isinstance(sec[2], dict) or not isinstance(sec[2].get(K_FLAGSTATE), list):
        return None
    return sec[0], sec[1] + [K_FLAGSTATE], sec[2][K_FLAGSTATE]


def _vault_banks(mode: str) -> set[str]:
    r = data()["robberies"]
    known = set(r["knownVaults"])
    if mode == "likely":
        known |= {l["id"] for l in r["locations"] if l["type"] in ROBBERY_LINES["bankjobs"] and l["size"] == "large"}
    return known


def robberies_status(doc: JsavDocument) -> dict:
    fs = _flagstate(doc)
    if fs is None:
        return {"available": False, "reason": "This save has no map state section yet."}
    flags = {hv(e.get(K_FNAME)): int(e.get(K_FFLAGS, 0)) for e in fs[2] if isinstance(e, dict)}
    r = data()["robberies"]
    lines = []
    for line, types in ROBBERY_LINES.items():
        locs = [l for l in r["locations"] if l["type"] in types]
        lines.append({"id": line, "locations": len(locs),
                      "full": sum(1 for l in locs if flags.get(int(l["id"], 16), 0) & FULL),
                      "noEntry": sum(1 for l in locs if int(l["id"], 16) not in flags)})
    vaults = _vault_banks("known")
    lines.append({"id": "vaults", "locations": len(vaults),
                  "full": sum(1 for v in vaults if flags.get(int(v, 16), 0) & VAULT), "noEntry": 0})
    b = Board(doc)
    return {"available": True, "lines": lines, "counters": {
        "bankjobs": b.get(LOCATIONS_HIT, "bankrobbery"), "paydayloans": b.get(LOCATIONS_HIT, "paydayloanrobbery"),
        "smashngrabs": b.get(LOCATIONS_HIT, "smashngrabsrobbery"), "stickups": b.get(LOCATIONS_HIT, "holdupsrobbery"),
        "vaults": b.get("robbedvaultsunique")}}


def robberies_apply(p: Plan, opts: dict) -> list[str]:
    fs = _flagstate(p.doc)
    if fs is None:
        raise EditError("robberies_layout", "This save has no map state section yet.")
    idx, path, entries = fs
    r = data()["robberies"]
    chosen = opts.get("lines") or list(ROBBERY_LINES) + ["vaults"]
    vault_mode = opts.get("vaults", "known")
    if vault_mode == "likely" and not opts.get("experimental"):
        raise EditError("experimental_off", "Marking every large bank's vault is experimental: tick Experimental first.")
    types = {t for line in chosen for t in ROBBERY_LINES.get(line, ())}
    vaults = _vault_banks(vault_mode) if "vaults" in chosen else set()
    at = {}
    for i, e in enumerate(entries):
        if not isinstance(e, dict) or K_FNAME not in e or K_FFLAGS not in e:
            raise EditError("robberies_layout", "A map state entry isn't shaped the way the game writes it.")
        at.setdefault(hv(e[K_FNAME]), (i, int(e[K_FFLAGS])))
    want: dict[int, int] = {}
    counts = {"hit": 0, "appended": 0}
    no_entry = 0
    per: dict[str, dict[str, int]] = {}
    for loc in r["locations"]:
        h = int(loc["id"], 16)
        t = loc["type"]
        mask = 0
        if t in types:
            mask |= HIT | FULL | ((TILLS | SAFE) if t in TILL_TYPES else 0)
        if loc["id"] in vaults:
            mask |= HIT | VAULT
        if not mask:
            continue
        i, old = at.get(h, (None, 0))
        if i is None and not opts.get("experimental"):
            no_entry += 1
            continue
        new = old | mask
        if new == old:
            continue
        gained = new & ~old
        c = per.setdefault(t, {"full": 0, "vault": 0, "tills": 0, "safe": 0})
        c["full"] += bool(gained & FULL)
        c["vault"] += bool(gained & VAULT)
        c["tills"] += bool(gained & TILLS)
        c["safe"] += bool(gained & SAFE)
        counts["hit"] += bool(gained & HIT)
        if i is None:
            p.w.append(idx, path, '{"%s":{"$data":"0x%08x"},"%s":%d}' % (K_FNAME, h, K_FFLAGS, new))
            counts["appended"] += 1
        else:
            p.w.set(idx, path + [i, K_FFLAGS], str(new))
        want[h] = new
    if no_entry:
        p.missing.append(f"{no_entry} robbery locations with no map state yet (Experimental gives them one)")
    p.add(LOCATIONS_HIT, 0, ST, counts["hit"])
    tdefs = r["types"]
    for t, c in per.items():
        q, line = tdefs[t]["qual"], tdefs[t]["line"]
        p.add(LOCATIONS_HIT, q, ST, c["full"])
        p.add(LOCATIONS_HIT, line, ST, c["full"])
        if c["vault"]:
            for base in ("robbedvaultsunique", "robbedvaults"):
                p.add(base, q, ST, c["vault"])
                p.add(base, 0, ST, c["vault"])
        for unique, plain, n in (("robbedtillsunique", "robbedtills", c["tills"]),
                                 ("robbedsafesunique", "robbedsafes", c["safe"])):
            if n:
                p.add(unique, q, ST, n)
                p.add(unique, 0, ST, n)
                p.at_least(plain, q, ST, p.b.get(unique, q, ST, 0) or 0, report=False)
                p.at_least(plain, 0, ST, p.b.get(unique, 0, ST, 0) or 0, report=False)

    def check() -> None:
        again = _flagstate(p.doc)
        got = {hv(e[K_FNAME]): int(e[K_FFLAGS]) for e in again[2]}
        if any(got.get(h) != v for h, v in want.items()) or len(again[2]) != len(entries) + counts["appended"]:
            raise EditError("verify_failed", "The robbery map state didn't come out as planned.")
    p.checks.append(check)
    p.lines.update({"bankjobs", "paydayloans", "smashngrabs", "stickups", "vaults"})
    out = [f"{len(want)} robbery locations"] if want else []
    if counts["appended"]:
        out.append(f"{counts['appended']} given their first map state")
    return out


# ------------------------------------------------------------------------------------------------ collectibles
COLLECTIBLE_KINDS = {"magazines": False, "watches": False, "cards": True, "flamingos": True, "streetart": True}


def _collectible_keys(kind: str, include_hideout: bool = False) -> list[int]:
    c = data()["collectibles"]
    if kind == "watches":
        return [int(w["id"], 16) for w in c["watches"] if include_hideout or not w["hideout"]]
    return [int(h, 16) for h in c[kind]]


def collectibles_status(doc: JsavDocument) -> dict:
    u, i = _table(doc, "U"), _table(doc, "I")
    if u is None:
        return {"available": False, "reason": "This save has no collectibles table yet."}
    kinds = []
    for kind, exp in COLLECTIBLE_KINDS.items():
        t = i if kind == "cards" else u
        ks = _collectible_keys(kind, True)
        states = [None if t is None else t.state(h) for h in ks]
        kinds.append({"id": kind, "total": len(ks), "inTable": sum(1 for s in states if s is not None),
                      "found": sum(1 for s in states if s and s & FOUND == FOUND), "experimental": exp})
    return {"available": True, "kinds": kinds,
            "hideoutWatches": sum(1 for w in data()["collectibles"]["watches"] if w["hideout"])}


def _line_count(p: Plan, cat: str, total: int) -> int:
    return round(float(p.b.get(TPM, cat, ST, 0.0) or 0.0) * total / 100)


def collectibles_apply(p: Plan, opts: dict) -> list[str]:
    kinds = opts.get("kinds") or ["magazines", "watches"]
    if any(COLLECTIBLE_KINDS.get(k) for k in kinds) and not opts.get("experimental"):
        raise EditError("experimental_off", "Cards, flamingos and street art are experimental: tick Experimental first.")
    now = int(opts.get("now") or time.time())
    lines = {l["key"]: l for l in data()["lines"]}
    out = []
    for kind in kinds:
        if kind not in COLLECTIBLE_KINDS:
            raise EditError("bad_request", f"Unknown collectible kind {kind}.")
        t = _table(p.doc, "I" if kind == "cards" else "U")
        if t is None:
            p.missing.append(f"collectibles table ({kind})")
            continue
        if kind == "magazines":
            values = {K_TIME: 1, K_STATE: FOUND}
        elif kind == "cards":
            values = {K_TIME: now, K_STATE: FOUND, K_FOUND: 1}
        else:
            values = {K_TIME: now, K_STATE: FOUND}
        want = {}
        absent = 0
        for h in _collectible_keys(kind):
            s = t.state(h)
            if s is None:
                absent += 1
            elif s == 0:
                want[h] = values
        if absent:
            p.missing.append(f"{absent} {kind} keys not in this save's table")
        for h, v in want.items():
            t.mark(p, h, v)
        t.expect_after(p, "I" if kind == "cards" else "U", want)
        n = len(want)
        if not n:
            continue
        out.append(f"{n} {kind}")
        if kind == "magazines":
            line = lines["magazines"]
            p.set_pct(line["cat"], pct32(_line_count(p, line["cat"], 30) + n, 30))
        elif kind == "watches":
            p.add("numcollected", "collectibles", ST, n)
            line = lines["styles"]
            p.set_pct(line["cat"], pct32(_line_count(p, line["cat"], 70) + n, 70))
        elif kind == "cards":
            p.add("numcollected", "collectiblecards", ST, n)
            p.add("numcollected", "collectibles", ST, n)
            if all(t.cols[K_STATE][t.at[h]] for h in _collectible_keys("cards") if h in t.at):
                p.set_pct(lines["cardsets"]["cat"], 100.0)
    return out


# ------------------------------------------------------------------------------------------------ story fixes
SEC_FLOW = 0xD9851844
K_FLOW, K_CMDS, K_NODES = "$0xb1c573d9", "$0xaabfe8db", "$0xe528edb8"
K_ID, K_ACT, K_TRIG = "$0xe30a73b2", "$0xfd24cf9c", "$0x7c27f103"
RAUL_STEP = 0x377F9929
HEAVY_LIFTING, PHOTO_SHOOT, MAKING_GAINZ = 0xC78679A8, 0xB8033A30, 0x5184743F
CH4, CH4_DONE = 0x47B03A5C, 0x009DFBED


def _flow(doc: JsavDocument) -> tuple[int, list, list, list] | None:
    sec = _script(doc, SEC_FLOW)
    if sec is None or not isinstance(sec[2], dict) or not isinstance(sec[2].get(K_FLOW), dict):
        return None
    flow = sec[2][K_FLOW]
    if not isinstance(flow.get(K_CMDS), list) or not isinstance(flow.get(K_NODES), list):
        return None
    return sec[0], sec[1] + [K_FLOW], flow[K_CMDS], flow[K_NODES]


def raul_status(doc: JsavDocument) -> dict:
    flow, tags, recs = _flow(doc), _tags(doc), _records(doc)
    if flow is None or tags is None or recs is None:
        return {"state": "unknown", "photoShoot": None}
    cmds = {s32(int(r.get(K_ID, 0))) for r in flow[2] if isinstance(r, dict)}
    nodes = {s32(int(r.get(K_ID, 0))) for r in flow[3] if isinstance(r, dict)}
    step = s32(RAUL_STEP)
    if MAKING_GAINZ in recs:
        state = "done"
    elif step in cmds:
        state = "armed"
    elif CH4 not in tags or CH4_DONE in tags or HEAVY_LIFTING not in recs:
        state = "not_reached"
    elif step in nodes:
        state = "stuck"
    else:
        state = "no_sign"
    return {"state": state, "photoShoot": PHOTO_SHOOT in recs}


def _rebuild(text: str, path: list, keep: Callable[[int, str], bool], insert: tuple[int, str] | None = None) -> str:
    """The array at path, element tokens kept byte for byte, filtered and with one token inserted at a position."""
    a0, _ = _array_span(text, path)
    tokens = [text[s:e] for s, e in _element_spans(text, a0)]
    tokens = [t for i, t in enumerate(tokens) if keep(i, t)]
    if insert is not None:
        tokens.insert(insert[0], insert[1])
    return "[" + ",".join(tokens) + "]"


def raul_apply(p: Plan, opts: dict) -> list[str]:
    if not opts.get("experimental"):
        raise EditError("experimental_off", "Story fixes are experimental: tick Experimental first.")
    if raul_status(p.doc)["state"] != "stuck":
        raise EditError("not_offered", "This save isn't stuck waiting for Raul's call.")
    idx, path, cmds, nodes = _flow(p.doc)
    step = s32(RAUL_STEP)
    text = p.doc.text(idx)
    drop = [i for i, r in enumerate(nodes) if s32(int(r.get(K_ID, 0))) == step]
    keys_order = list(cmds[0]) if cmds and set(cmds[0]) == {K_ID, K_ACT, K_TRIG} else [K_ID, K_ACT, K_TRIG]
    values = {K_ID: int(RAUL_STEP) if RAUL_STEP < 0x80000000 else s32(RAUL_STEP), K_ACT: 1, K_TRIG: 0}
    record = "{" + ",".join('"%s":%d' % (k, values[k]) for k in keys_order) + "}"
    pos = sum(1 for r in cmds if s32(int(r.get(K_ID, 0))) < step)
    new_nodes = _rebuild(text, path + [K_NODES], lambda i, _: i not in drop)
    new_cmds = _rebuild(text, path + [K_CMDS], lambda i, _: True, (pos, record))
    p.w.set(idx, path + [K_NODES], new_nodes)
    p.w.set(idx, path + [K_CMDS], new_cmds)
    old_cmds = [s32(int(r[K_ID])) for r in cmds]
    old_nodes = [s32(int(r[K_ID])) for r in nodes]

    def check() -> None:
        _, _, c2, n2 = _flow(p.doc)
        ids_c, ids_n = [s32(int(r[K_ID])) for r in c2], [s32(int(r[K_ID])) for r in n2]
        if sorted(ids_c) != ids_c or sorted(old_cmds + [step]) != ids_c or \
                [x for x in old_nodes if x != step] != ids_n or set(ids_c) & set(ids_n):
            raise EditError("verify_failed", "The story flow didn't come out as planned.")
    p.checks.append(check)
    return ["Raul's Plan: the call to Lucia is waiting again"]


# ------------------------------------------------------------------------------------------------ missed events
SEC_SOCIAL, K_POSTS, K_POSTID, K_PFLAGS = 0x557E6AEF, "$0x480afae2", "$0x08a36043", "$0x56350faf"
COLLAB_POST, COLLAB_DONE = 0x5F5EEB7E, 0x7EE3EB93
SEEN = 0x10001
MODES = {"read": 1, "delivered": 131075}
CH3_DONE = 0xCC9B51B9


def _posts(doc: JsavDocument) -> tuple[int, list, list] | None:
    sec = _script(doc, SEC_SOCIAL)
    if sec is None or not isinstance(sec[2], dict) or not isinstance(sec[2].get(K_POSTS), list):
        return None
    return sec[0], sec[1] + [K_POSTS], sec[2][K_POSTS]


def collab_status(doc: JsavDocument) -> dict:
    posts = _posts(doc)
    if posts is None:
        return {"state": "unknown"}
    slot = None
    ids = set()
    for i, e in enumerate(posts[2]):
        if isinstance(e, dict):
            h = hv(e.get(K_POSTID))
            ids.add(h)
            if h == COLLAB_POST and slot is None:
                slot = (i, int(e.get(K_PFLAGS, 0)))
    tags = _tags(doc)
    if COLLAB_DONE in ids:
        state = "done"
    elif slot is None:
        state = "not_reached"
    elif slot[1] & SEEN:
        state = "opened"
    elif tags is not None and CH3_DONE in tags:
        state = "missed"
    else:
        state = "unopened"
    return {"state": state, "slot": None if slot is None else slot[0], "flags": None if slot is None else slot[1],
            "canReoffer": state in ("missed", "unopened")}


def collab_apply(p: Plan, opts: dict) -> list[str]:
    st = collab_status(p.doc)
    if not st.get("canReoffer"):
        raise EditError("not_offered", "The 1010 x Grotti collab can't be offered again in this save.")
    mode = MODES.get(opts.get("mode", "read"))
    if mode is None:
        raise EditError("bad_request", "Unknown mode.")
    idx, path, _ = _posts(p.doc)
    new = st["flags"] | mode
    p.w.set(idx, path + [st["slot"], K_PFLAGS], str(new))

    def check() -> None:
        _, _, again = _posts(p.doc)
        e = again[st["slot"]]
        if hv(e[K_POSTID]) != COLLAB_POST or int(e[K_PFLAGS]) != new:
            raise EditError("verify_failed", "The post didn't come out as planned.")
    p.checks.append(check)
    return ["1010 x Grotti collab post marked read"]


# ------------------------------------------------------------------------------------------------ encounters
SEC_COOLDOWNS, K_FC, K_FNAMES, K_FEXPIRE = 0x749DFFA7, "$0x4eaa5ba8", "$0x126c38b0", "$0x3fe7456c"
DUMPSTER_LAWYER = 0x3A4319F1


def _cooldowns(doc: JsavDocument) -> tuple[int, list, list, list] | None:
    sec = _code(doc, SEC_COOLDOWNS)
    if sec is None or not isinstance(sec[2], dict) or not isinstance(sec[2].get(K_FC), dict):
        return None
    fc = sec[2][K_FC]
    n, e = [int(x) for x in _list(fc.get(K_FNAMES))], [int(x) for x in _list(fc.get(K_FEXPIRE))]
    if len(n) != len(e):
        return None
    return sec[0], sec[1] + [K_FC], n, e


def encounters_status(doc: JsavDocument) -> dict:
    cd = _cooldowns(doc)
    if cd is None:
        return {"available": False}
    rec = [(n & M32, e & M32) for n, e in zip(cd[2], cd[3])]
    lawyer = [e for n, e in rec if n == DUMPSTER_LAWYER]
    return {"available": True, "records": len(lawyer), "blocked": sum(1 for e in lawyer if e == M32),
            "otherFamilies": len({n for n, _ in rec if n != DUMPSTER_LAWYER})}


def encounters_apply(p: Plan, opts: dict) -> list[str]:
    if not opts.get("experimental"):
        raise EditError("experimental_off", "Street encounters are experimental: tick Experimental first.")
    cd = _cooldowns(p.doc)
    if cd is None:
        raise EditError("encounters_layout", "This save has no encounter cooldowns yet.")
    idx, path, ns, es = cd
    fix = [i for i, (n, e) in enumerate(zip(ns, es)) if n & M32 == DUMPSTER_LAWYER and e & M32 == M32]
    for i in fix:
        p.w.set(idx, path + [K_FEXPIRE, i], "0")

    def check() -> None:
        _, _, n2, e2 = _cooldowns(p.doc)
        if n2 != ns or any(e2[i] != (0 if i in fix else es[i]) for i in range(len(es))):
            raise EditError("verify_failed", "The cooldowns didn't come out as planned.")
    p.checks.append(check)
    return [f"Dumpster Lawyer can come back ({len(fix)} records)"] if fix else []


# ------------------------------------------------------------------------------------------------ hideout watches
GANG_TAKEN, GANG_LABEL = 0x0E3A164E, 0x6112A557


def hideouts_status(doc: JsavDocument) -> dict:
    from . import wardrobe
    b = Board(doc)
    h = data()["hideouts"]
    labels = {int(x, 16) for x in h["watchLabels"]}
    owned: dict[str, set[int]] = {}
    for who in ("lucia", "jason"):
        try:
            c = wardrobe.Closet(doc, 0 if who == "lucia" else 1)
            owned[who] = set(c.owned)
            owned[who + "_worn"] = {r["item"] for r in c.rows if c.flag.get(r["guid"])}
        except EditError:
            owned[who] = set()
            owned[who + "_worn"] = set()
    out = []
    for loc, info in h["locations"].items():
        garment = names.joaat(info["garment"])
        slot = None
        for q in h["slotQuals"]:
            label = b.get(GANG_LABEL, q, loc)
            if label is not None and hv(label) in labels:
                slot = q
                break
        if slot is None:
            state = "no_watch_seen"
        elif b.get(GANG_TAKEN, slot, loc):
            state = "taken"
        elif garment not in owned[info["who"]]:
            state = "not_owned"
        elif garment in owned[info["who"] + "_worn"]:
            state = "worn"
        else:
            state = "stuck"
        out.append({"id": loc, "who": info["who"], "garment": f"{garment:08x}",
                    "watch": wardrobe.item_name(garment), "state": state})
    return {"hideouts": out}


def hideouts_apply(doc: JsavDocument, opts: dict) -> dict:
    """Take the stuck hideout's watch out of the wardrobe, so the pickup can give it again (wardrobe removal, which
    checks and writes through the batched writer itself)."""
    from . import wardrobe
    if not opts.get("experimental"):
        raise EditError("experimental_off", "The hideout watch repair is experimental: tick Experimental first.")
    chosen = opts.get("hideouts") or []
    st = {h["id"]: h for h in hideouts_status(doc)["hideouts"]}
    by_who: dict[str, list[str]] = {}
    for loc in chosen:
        h = st.get(loc)
        if h is None or h["state"] != "stuck":
            raise EditError("not_offered", "That hideout isn't stuck on its watch.")
        by_who.setdefault(h["who"], []).append(h["garment"])
    snap = _snapshot(doc)
    done, kept = [], []
    try:
        for who, ids in by_who.items():
            r = wardrobe.remove_items(doc, who, ids)
            done += r["removed"]
            kept += r["kept"]
    except Exception:
        _restore(doc, snap)
        raise
    return {"done": [f"Took out {', '.join(done)}"] if done else [], "kept": kept, "missing": []}


# ------------------------------------------------------------------------------------------------ teleport
SEC_PED, SEC_SPAWN = 0xE528FE31, 0xEC2A7CE9
K_MODEL, K_POS = "$0x4e97df33", "$0x0c928991"
K_SPAWN_DATA, K_LAST_POS, K_LAST_CHAR = "$0xdee94c27", "$0x2118c848", "$0x72f469e2"
AXES = ("$x", "$y", "$z")
PLAYERS = {names.joaat("player_lucia"): "Lucia", names.joaat("player_jason"): "Jason"}
BOUNDS = {"x": (-9840.0, 2576.0), "y": (-8184.0, 9712.0), "z": (-100.0, 1000.0)}


def _positions(doc: JsavDocument) -> dict | None:
    ped, spawn = _code(doc, SEC_PED), _script(doc, SEC_SPAWN)
    if ped is None or spawn is None or not isinstance(ped[2], dict) or not isinstance(spawn[2], dict):
        return None
    try:
        pos = ped[2][K_POS]
        data_ = spawn[2][K_SPAWN_DATA]
        last = data_[K_LAST_POS]
        if not all(isinstance(pos.get(a), (int, float)) and isinstance(last.get(a), (int, float)) for a in AXES):
            return None
        return {"ped": (ped[0], ped[1] + [K_POS], pos), "spawn": (spawn[0], spawn[1] + [K_SPAWN_DATA, K_LAST_POS], last),
                "model": hv(ped[2].get(K_MODEL)), "last": hv(data_.get(K_LAST_CHAR))}
    except (KeyError, TypeError, AttributeError):
        return None


def teleport_status(doc: JsavDocument) -> dict:
    pos = _positions(doc)
    spots = [{"id": s["id"], "label": f"{s['area']}{' · ' + s['what'] if s['what'] else ''}"
              f"{' #' + str(s['n']) if s['n'] else ''}", "x": s["x"], "y": s["y"], "z": s["z"]}
             for s in data()["teleport"]]
    if pos is None:
        return {"available": False, "reason": "This save has no player position the editor can read.", "spots": spots}
    return {"available": True, "character": PLAYERS.get(pos["model"]),
            "position": {a[1]: pos["ped"][2][a] for a in AXES}, "spots": spots, "bounds": BOUNDS}


def teleport_apply(p: Plan, opts: dict) -> list[str]:
    pos = _positions(p.doc)
    if pos is None:
        raise EditError("teleport_layout", "This save has no player position the editor can read.")
    if pos["model"] not in PLAYERS or pos["model"] != pos["last"]:
        raise EditError("teleport_character", "The save's player isn't Lucia or Jason as the game last saved them.")
    if opts.get("spot"):
        spot = next((s for s in data()["teleport"] if s["id"] == opts["spot"]), None)
        if spot is None:
            raise EditError("bad_request", "Unknown save spot.")
        xyz, label = (spot["x"], spot["y"], spot["z"]), f"save spot {spot['area']}"
    elif opts.get("custom"):
        if not opts.get("experimental"):
            raise EditError("experimental_off", "A custom position is experimental: tick Experimental first.")
        try:
            xyz = tuple(float(opts["custom"][a]) for a in "xyz")
        except (KeyError, TypeError, ValueError):
            raise EditError("bad_request", "Enter x, y and z as numbers.") from None
        for a, v in zip("xyz", xyz):
            lo, hi = BOUNDS[a]
            if not lo <= v <= hi:
                raise EditError("out_of_range", f"{a} must be between {lo:g} and {hi:g}.")
        label = "a custom position"
    else:
        raise EditError("bad_request", "Pick a save spot or enter a position.")
    want = [float(f"{v:.6f}") for v in xyz]
    for which in ("ped", "spawn"):
        idx, path, old = pos[which]
        for a, v in zip(AXES, want):
            if abs(float(old[a]) - v) > 5e-7:
                p.w.set(idx, path + [a], f"{v:.6f}")

    def check() -> None:
        again = _positions(p.doc)
        for which in ("ped", "spawn"):
            if any(abs(float(again[which][2][a]) - v) > 1e-5 for a, v in zip(AXES, want)):
                raise EditError("verify_failed", "The position didn't come out as planned.")
    p.checks.append(check)
    return [f"{PLAYERS[pos['model']]} moved to {label}"]


# ------------------------------------------------------------------------------------------------ the registry
FEATURES: dict[str, dict] = {
    "stunts": {"label": "Stunts", "status": stunts_status, "apply": stunts_apply},
    "hoops": {"label": "Basketball hoops", "status": hoops_status, "apply": hoops_apply},
    "meditation": {"label": "Meditation spots", "status": meditation_status, "apply": meditation_apply},
    "arcade": {"label": "Video games", "status": arcade_status, "apply": arcade_apply},
    "races": {"label": "Races", "status": races_status, "apply": races_apply},
    "racechallenges": {"label": "Race challenges", "status": racechallenges_status, "apply": racechallenges_apply,
                       "experimental": True},
    "ranges": {"label": "Shooting ranges", "status": ranges_status, "apply": ranges_apply},
    "pool": {"label": "Pool", "status": pool_status, "apply": pool_apply},
    "minigolf": {"label": "Mini golf", "status": minigolf_status, "apply": minigolf_apply},
    "drones": {"label": "Drone time trials", "status": drones_status, "apply": drones_apply},
    "bret": {"label": "Bret's Target Decks", "status": bret_status, "apply": bret_apply, "experimental": True},
    "challenges": {"label": "Challenges", "status": challenges_status, "apply": challenges_apply},
    "compendium": {"label": "Compendium", "status": compendium_status, "apply": compendium_apply},
    "robberies": {"label": "Robberies and vaults", "status": robberies_status, "apply": robberies_apply},
    "collectibles": {"label": "Collectibles", "status": collectibles_status, "apply": collectibles_apply},
    "raul": {"label": "Raul's Plan softlock", "status": raul_status, "apply": raul_apply, "experimental": True,
             "story": True},
    "collab": {"label": "1010 x Grotti collab", "status": collab_status, "apply": collab_apply, "story": True},
    "encounters": {"label": "Dumpster Lawyer", "status": encounters_status, "apply": encounters_apply,
                   "experimental": True, "story": True},
    "teleport": {"label": "Teleport", "status": teleport_status, "apply": teleport_apply, "story": True},
}


def view(doc: JsavDocument) -> dict:
    out = {"checklist": checklist(doc), "chapter": chapter(doc), "features": {}}
    for k, f in FEATURES.items():
        try:
            st = f["status"](doc)
        except EditError as exc:
            st = {"available": False, "reason": str(exc)}
        out["features"][k] = {"label": f["label"], "experimental": bool(f.get("experimental")),
                              "story": bool(f.get("story")), **st}
    try:
        out["features"]["hideouts"] = {"label": "Gang hideout watches", "experimental": True, "story": True,
                                       **hideouts_status(doc)}
    except EditError as exc:
        out["features"]["hideouts"] = {"label": "Gang hideout watches", "available": False, "reason": str(exc)}
    return out


def apply(doc: JsavDocument, feature: str, opts: dict | None = None) -> dict:
    """Run one completion edit. Returns what changed, the rows the save didn't have, and the new overall figure."""
    opts = dict(opts or {})
    if feature == "overall":
        return {**refresh_overall(doc), "missing": []}
    if feature == "hideouts":
        return hideouts_apply(doc, opts)
    if feature == "all":
        return complete_all(doc, opts)
    f = FEATURES.get(feature)
    if f is None:
        raise EditError("bad_request", "Unknown completion feature.")
    if f.get("experimental") and not opts.get("experimental"):
        raise EditError("experimental_off", f"{f['label']} is experimental: tick Experimental first.")
    plan, done = _run(doc, lambda p: f["apply"](p, opts), refresh=not f.get("story"))
    return {"done": done, "missing": plan.missing}


SAFE_ALL = ("stunts", "hoops", "meditation", "arcade", "races", "ranges", "pool", "minigolf", "drones", "challenges",
            "compendium", "robberies", "collectibles")


# A category whose whole section the game hasn't written yet: "all" skips it (and lists it) instead of failing.
NOT_YET = ("challenges_layout", "compendium_layout", "robberies_layout", "collectibles_layout")


def complete_all(doc: JsavDocument, opts: dict) -> dict:
    """Every checklist category that isn't experimental, as one change."""
    def work(p: Plan) -> list[str]:
        out = []
        for k in SAFE_ALL:
            queued = (p.writes, len(p.w.added), len(p.w.changed), len(p.w.removed), sum(map(len, p.w.pending.values())))
            try:
                out += FEATURES[k]["apply"](p, {"now": opts.get("now")})
            except EditError as exc:
                untouched = queued == (p.writes, len(p.w.added), len(p.w.changed), len(p.w.removed), sum(map(len, p.w.pending.values())))
                if exc.code not in NOT_YET or not untouched:
                    raise
                p.missing.append(f"{FEATURES[k]['label']}: {exc}")
        return out
    plan, done = _run(doc, work)
    return {"done": done, "missing": plan.missing}
