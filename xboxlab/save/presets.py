"""Presets: several edits applied as one change, through STUMF's own editors.

A preset says, for Lucia and/or Jason: guns to add, ammo types to add, whether to top up the ammo already carried, and
money to have in the wallet, BuckMe checking, Family Savings and the safehouse stash. Applying one calls the same
editors the tabs use (arsenal.add_guns and add_ammo, editors.set_cash and set_account); the ammo top-up goes through
arsenal's batched _Writer. The whole preset is wrapped in one snapshot: if any step fails its checks the save goes
back exactly as it was, and the session records the preset as a single change, so one undo takes it all back.

Presets only ever add or raise. Money is topped up to the preset's amount (never lowered) and clamped to what this save
can hold; ammo is topped up to a full load. A step this save can't take yet (no weapon locker, no bank slots) is
skipped and reported, never forced.

User presets are kept on this PC only (presets.json in the app's data folder), never in the repository.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

from . import arsenal, editors, names
from .jsav import EditError, JsavDocument

CHARACTERS = ("lucia", "jason")
ACCOUNTS = ("checking", "savings", "stash")
MAX_PRESETS = 50
NAME_MAX = 60
STARTER_CHECKING = 100_000

BUILTIN_ID = "story-start-kit"


def story_start_kit() -> dict:
    """The built-in kit: a full wallet, $100,000 in checking (or as much as the save holds), every verified gun the
    character is offered with its default parts, every standard ammo type, and a top-up of the ammo already carried."""
    data = arsenal.catalog()
    standard = [a["type"] for a in data["ammo"] if a["tier"] == "standard"]
    chars = {}
    for key in CHARACTERS:
        chars[key] = {"cash": "max", "checking": STARTER_CHECKING, "guns": list(data["offered"][key]),
                      "ammo": list(standard), "refillAmmo": True}
    return {"id": BUILTIN_ID, "name": "Story start kit", "builtin": True,
            "description": "Full wallet, $100,000 in BuckMe checking (as much as your save holds), every verified gun "
                           "with its default parts, every standard ammo type, and full loads of the ammo you carry.",
            "characters": chars}


# ------------------------------------------------------------------------------------------------ validation
def _amount(value: Any, field: str) -> int | str | None:
    if value is None or value == "":
        return None
    if value == "max":
        return "max"
    if isinstance(value, bool):
        raise EditError("bad_preset", f"{field} must be an amount or \"max\".")
    try:
        amount = int(value)
    except (TypeError, ValueError):
        raise EditError("bad_preset", f"{field} must be an amount or \"max\".") from None
    if not 0 <= amount <= 10_000_000_000:
        raise EditError("bad_preset", f"{field} is out of range.")
    return amount


def normalise(spec: dict) -> dict:
    """Check a preset from the UI or presets.json and return a clean copy. Unknown guns or ammo are refused."""
    if not isinstance(spec, dict):
        raise EditError("bad_preset", "A preset must be an object.")
    data = arsenal.catalog()
    known_guns = set(data["guns"]) | set(data.get("experimentalGuns", {})) | set(data["thrown"])
    known_ammo = {a["type"] for a in data["ammo"]}
    name = re.sub(r"\s+", " ", str(spec.get("name") or "")).strip()[:NAME_MAX]
    if not name:
        raise EditError("bad_preset", "Give the preset a name.")
    chars_in = spec.get("characters") or {}
    if not isinstance(chars_in, dict):
        raise EditError("bad_preset", "A preset's characters must be an object.")
    chars: dict[str, dict] = {}
    for key in CHARACTERS:
        c = chars_in.get(key)
        if not c:
            continue
        if not isinstance(c, dict):
            raise EditError("bad_preset", f"{key.title()}'s part of the preset is not an object.")
        guns = [str(g) for g in (c.get("guns") or [])]
        bad = [g for g in guns if g not in known_guns]
        if bad:
            raise EditError("bad_preset", f"Unknown gun in preset: {bad[0]}.")
        ammo = [str(a) for a in (c.get("ammo") or [])]
        bad = [a for a in ammo if a not in known_ammo]
        if bad:
            raise EditError("bad_preset", f"Unknown ammo type in preset: {bad[0]}.")
        entry = {"cash": _amount(c.get("cash"), "Cash"), "guns": list(dict.fromkeys(guns)),
                 "ammo": list(dict.fromkeys(ammo)), "refillAmmo": bool(c.get("refillAmmo"))}
        for acct in ACCOUNTS:
            entry[acct] = _amount(c.get(acct), acct.title())
        if any(entry[k] is not None for k in ("cash",) + ACCOUNTS) or entry["guns"] or entry["ammo"] or entry["refillAmmo"]:
            chars[key] = entry
    if not chars:
        raise EditError("bad_preset", "This preset doesn't change anything.")
    out = {"name": name, "characters": chars}
    pid = str(spec.get("id") or "")
    if re.fullmatch(r"[a-z0-9-]{1,64}", pid):
        out["id"] = pid
    return out


def describe(spec: dict) -> dict:
    """A preset with readable labels for the UI."""
    data = arsenal.catalog()
    out = dict(spec)
    lines = []
    experimental = False
    for key, c in spec["characters"].items():
        offered = set(data["offered"][key])
        guns = c.get("guns") or []
        if any(g not in offered for g in guns):
            experimental = True
        parts = []
        if c.get("cash") is not None:
            parts.append("full wallet" if c["cash"] == "max" else f"cash ${c['cash']:,}")
        for acct, label in (("checking", "checking"), ("savings", "savings"), ("stash", "stash")):
            if c.get(acct) is not None:
                parts.append(f"{label} {'max' if c[acct] == 'max' else '$' + format(c[acct], ',')}")
        if guns:
            parts.append(f"{len(guns)} gun{'s' if len(guns) != 1 else ''}")
        if c.get("ammo"):
            parts.append(f"{len(c['ammo'])} ammo type{'s' if len(c['ammo']) != 1 else ''}")
        if c.get("refillAmmo"):
            parts.append("ammo topped up")
        lines.append(f"{key.title()}: {', '.join(parts)}")
    out["summary"] = lines
    out["experimental"] = experimental
    return out


# ------------------------------------------------------------------------------------------------ storage
class PresetStore:
    """User presets, kept only on this PC."""

    def __init__(self, root: Path) -> None:
        self.path = Path(root) / "presets.json"

    def load(self) -> list[dict]:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return []
        out = []
        for item in raw.get("presets", []) if isinstance(raw, dict) else []:
            try:
                clean = normalise(item)
            except EditError:
                continue
            if "id" in clean:
                out.append(clean)
        return out[:MAX_PRESETS]

    def _write(self, presets: list[dict]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_name(self.path.name + ".tmp")
        tmp.write_text(json.dumps({"schema": 1, "presets": presets}, indent=2), encoding="utf-8")
        try:
            os.chmod(tmp, 0o600)
        except OSError:
            pass
        os.replace(tmp, self.path)

    def save(self, spec: dict) -> dict:
        clean = normalise(spec)
        presets = self.load()
        if clean.get("id") == BUILTIN_ID:
            clean.pop("id")
        if "id" not in clean or not any(p["id"] == clean["id"] for p in presets):
            if len(presets) >= MAX_PRESETS:
                raise EditError("too_many", f"You can keep up to {MAX_PRESETS} presets. Delete one first.")
            base = re.sub(r"[^a-z0-9]+", "-", clean["name"].lower()).strip("-")[:40] or "preset"
            taken = {p["id"] for p in presets} | {BUILTIN_ID}
            pid, n = base, 2
            while pid in taken:
                pid, n = f"{base}-{n}", n + 1
            clean["id"] = pid
            presets.append(clean)
        else:
            presets = [clean if p["id"] == clean["id"] else p for p in presets]
        self._write(presets)
        return clean

    def delete(self, pid: str) -> bool:
        presets = self.load()
        kept = [p for p in presets if p["id"] != pid]
        if len(kept) == len(presets):
            return False
        self._write(kept)
        return True

    def get(self, pid: str) -> dict:
        if pid == BUILTIN_ID:
            return story_start_kit()
        for p in self.load():
            if p["id"] == pid:
                return p
        raise EditError("not_found", "That preset no longer exists.")

    def all(self) -> list[dict]:
        return [describe(story_start_kit())] + [describe(p) for p in self.load()]


# ------------------------------------------------------------------------------------------------ capture
def capture(doc: JsavDocument, name: str) -> dict:
    """A preset from this save's current loadout: its guns, its ammo types and its money."""
    data = arsenal.catalog()
    specs = list(data["guns"]) + list(data.get("experimentalGuns", {})) + list(data["thrown"])
    by_hash = {names.joaat(s): s for s in specs}
    ammo_by_item = {names.joaat(a["item"]): a["type"] for a in data["ammo"]}
    balances = editors.Inventory(doc).balances()
    chars = {}
    for index, key in enumerate(CHARACTERS):
        try:
            view = arsenal.InventoryView(doc, index)
        except EditError:
            continue
        owned = arsenal._owned_weapon_rows(view)
        guns = [by_hash[h] for h in owned if h in by_hash]
        guns += [s for s in data["thrown"] if names.joaat(s) in view.weapons and s not in guns]
        b = balances.get(key.title(), {})
        entry: dict[str, Any] = {"guns": sorted(guns), "ammo": sorted(ammo_by_item[i] for i in view.ammo if i in ammo_by_item),
                                 "refillAmmo": True, "cash": b.get("cash") if b.get("cashRows") == 1 else None}
        for acct in ACCOUNTS:
            a = b.get(acct)
            entry[acct] = a.get("spendable") if isinstance(a, dict) and a.get("editableBoxes") else None
        chars[key] = entry
    return normalise({"name": name, "characters": chars})


# ------------------------------------------------------------------------------------------------ apply
def _refill_ammo(doc: JsavDocument, character: int) -> list[str]:
    """Top up every ammo type the character carries to a full load, through the batched writer."""
    full = {names.joaat(a["item"]): a for a in arsenal.catalog()["ammo"]}
    view = arsenal.InventoryView(doc, character)
    writer = arsenal._Writer(view)
    done = []
    for r in view.rows:
        entry = full.get(r["item"])
        if (entry is None or r["list"] != 1 or r["slot"] != arsenal.AMMO_SLOT or r["parent_guid"] != view.root):
            continue
        target = min(int(entry["full"]), editors.AMMO_LIMIT)
        if r["qty"] < target:
            writer.set_column(r["guid"], arsenal.Q, target)
            done.append(entry["label"])
    writer.verify(view)
    return done


def _money_target(value: int | str, current: int, limit: int) -> int:
    target = limit if value == "max" else min(int(value), limit)
    return max(current, target)


def apply(doc: JsavDocument, spec: dict) -> dict:
    """Apply a (normalised) preset. Returns what was done and what was skipped; raises and leaves the save untouched
    when a step fails its checks."""
    spec = normalise(spec)
    snap = arsenal._snapshot(doc)
    done: list[str] = []
    skipped: list[str] = []
    try:
        for key, c in spec["characters"].items():
            index = CHARACTERS.index(key)
            who = key.title()
            if c["guns"]:
                try:
                    added = arsenal.add_guns(doc, index, c["guns"])
                    if added:
                        done.append(f"{who}: added {len(added)} gun{'s' if len(added) != 1 else ''}")
                except EditError as exc:
                    if exc.code != "inventory_layout":
                        raise
                    skipped.append(f"{who}'s guns: {exc}")
            if c["ammo"]:
                try:
                    added = arsenal.add_ammo(doc, index, c["ammo"])
                    if added:
                        done.append(f"{who}: added {len(added)} ammo type{'s' if len(added) != 1 else ''}")
                except EditError as exc:
                    if exc.code != "inventory_layout":
                        raise
                    skipped.append(f"{who}'s ammo: {exc}")
            if c["refillAmmo"]:
                try:
                    topped = _refill_ammo(doc, index)
                    if topped:
                        done.append(f"{who}: topped up {len(topped)} ammo type{'s' if len(topped) != 1 else ''}")
                except EditError as exc:
                    if exc.code != "inventory_layout":
                        raise
                    skipped.append(f"{who}'s ammo top-up: {exc}")
            balances = editors.Inventory(doc).balances().get(who, {})
            if c["cash"] is not None:
                if balances.get("cashRows") != 1:
                    skipped.append(f"{who}'s cash: the wallet isn't in the expected shape")
                else:
                    target = _money_target(c["cash"], balances["cash"], editors.CASH_LIMIT)
                    if target != balances["cash"]:
                        editors.set_cash(doc, index, target)
                        done.append(f"{who}: cash ${balances['cash']:,} → ${target:,}")
            for acct, label in (("checking", "checking"), ("savings", "Family Savings"), ("stash", "stash")):
                if c[acct] is None:
                    continue
                view = editors.account_view(editors.Inventory(doc), index, acct)
                if not view or not view.get("editableBoxes") or view.get("stuck"):
                    skipped.append(f"{who}'s {label}: no money slots STUMF can fill in this save yet")
                    continue
                target = _money_target(c[acct], view["spendable"], view["max"])
                if target != view["spendable"]:
                    editors.set_account(doc, index, acct, target)
                    done.append(f"{who}: {label} ${view['spendable']:,} → ${target:,}")
        # one last check over everything the preset touched
        check = arsenal._Writer(None, doc)
        check.touched = {i for i, (a, b) in enumerate(zip(doc.sections, snap)) if a.text != b}
        check.verify()
    except Exception:
        arsenal._restore(doc, snap)
        raise
    return {"name": spec["name"], "done": done, "skipped": skipped,
            "changed": any(a.text != b for a, b in zip(doc.sections, snap))}
