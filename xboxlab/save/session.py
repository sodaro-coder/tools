"""An open save: load, edit with undo, and write back safely."""
from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import container
from .container import SaveFormatError, SaveKeys
from . import arsenal, bank, bodyshape, character as character_mod, completion, gear, garage, playas, wardrobe, world, worldstate
from .editors import Inventory, Stats, set_account, set_cash
from .jsav import EditError, JsavDocument, browse, search


def data_dir() -> Path:
    if os.name == "nt" and os.environ.get("LOCALAPPDATA"):
        base = Path(os.environ["LOCALAPPDATA"])
    elif os.environ.get("XDG_DATA_HOME"):
        base = Path(os.environ["XDG_DATA_HOME"])
    else:
        base = Path.home() / ".local" / "share"
    path = base / "STUMF Mods for Xbox"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _write_private(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass
    os.replace(tmp, path)


class KeyStore:
    """The user's GTA VI save keys, kept only on this PC."""

    def __init__(self, root: Path | None = None) -> None:
        self.path = (root or data_dir()) / "keys.json"

    def load(self) -> SaveKeys | None:
        try:
            return container.parse_keys(self.path.read_bytes())
        except (OSError, SaveFormatError):
            return None

    def save(self, raw: bytes) -> SaveKeys:
        keys = container.parse_keys(raw)
        _write_private(self.path, keys.to_json())
        return keys

    def forget(self) -> None:
        self.path.unlink(missing_ok=True)


@dataclass
class Change:
    label: str
    detail: str
    at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class SaveSession:
    def __init__(self, raw: bytes, name: str, keys: SaveKeys | None, source: str = "file") -> None:
        self.name = name
        self.source = source
        self.original = bytes(raw)
        self.original_sha256 = hashlib.sha256(raw).hexdigest()
        self.info = container.describe(raw)
        self.header_raw: bytes | None = None
        if raw[:4] == b"ASAV":
            if keys is None:
                raise SaveFormatError("keys_missing", "This save is encrypted. Add your GTA VI save keys in Settings first.")
            jsav, header = container.decode(raw, keys)
            self.header_raw = raw[:container.HEADER_SIZE]
            self.header = header
        else:
            jsav = raw
            self.header = None
        self.keys = keys
        self.original_jsav = jsav
        self.doc = JsavDocument.parse(jsav)
        self.history: list[tuple[Change, list[bytes]]] = []
        # undone changes that can be redone: (change, the save before it, the save after it); a new edit clears it
        self.redo_stack: list[tuple[Change, list[bytes], list[bytes]]] = []

    # -- editing with undo
    def _snapshot(self) -> list[bytes]:
        return [s.text for s in self.doc.sections]

    def _restore(self, snapshot: list[bytes]) -> None:
        for section, text in zip(self.doc.sections, snapshot):
            section.text = text

    def _changed(self, snapshot: list[bytes]) -> bool:
        return any(a.text != b for a, b in zip(self.doc.sections, snapshot))

    def _record(self, label: str, detail: str, snapshot: list[bytes]) -> None:
        self.history.append((Change(label, detail), snapshot))
        self.redo_stack.clear()

    def undo(self) -> bool:
        if not self.history:
            return False
        change, snapshot = self.history.pop()
        self.redo_stack.append((change, snapshot, self._snapshot()))
        self._restore(snapshot)
        return True

    def redo(self) -> bool:
        if not self.redo_stack:
            return False
        change, before, after = self.redo_stack.pop()
        self._restore(after)
        self.history.append((change, before))
        return True

    def revert_all(self) -> None:
        self.doc = JsavDocument.parse(self.original_jsav)
        self.history.clear()
        self.redo_stack.clear()

    @staticmethod
    def _who(character: Any) -> int:
        """Lucia (0) or Jason (1); anything else is refused rather than wrapping round to the other one."""
        if isinstance(character, bool):
            raise EditError("bad_request", "Unknown character.")
        try:
            value = int(character)
        except (TypeError, ValueError):
            raise EditError("bad_request", "Unknown character.") from None
        if value not in (0, 1):
            raise EditError("bad_request", "Unknown character.")
        return value

    @staticmethod
    def _strings(value: Any, what: str = "item") -> list[str]:
        """A list of ids/names from the UI; anything that isn't a list of strings is a bad request."""
        if value is None:
            return []
        if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
            raise EditError("bad_request", f"Expected a list of {what} names.")
        return list(value)

    @staticmethod
    def _objects(value: Any, what: str = "change") -> list[dict]:
        if value is None:
            return []
        if not isinstance(value, list) or not all(isinstance(v, dict) for v in value):
            raise EditError("bad_request", f"Expected a list of {what}s.")
        return list(value)

    def _section(self, section: Any) -> int:
        if isinstance(section, bool) or not isinstance(section, int) or not 0 <= section < len(self.doc.sections):
            raise EditError("section_missing", "That section isn't in this save.")
        return section

    def edit_stat(self, group: str, row: int, value: Any, expect: Any) -> dict:
        snapshot = self._snapshot()
        stats = Stats(self.doc)
        stat = next((r for r in stats.rows() if r.group == group and r.row == row), None)
        if stat is None:
            raise EditError("no_row", "That stat no longer exists.")
        old, new = stats.set(group, row, value, expect=expect)
        if self._changed(snapshot):
            self._record("Stat", f"{stat.base} ({stat.owner}): {old} → {new}", snapshot)
        return {"old": old, "new": new}

    def edit_quantity(self, character: int, row: int, quantity: int, expect: int) -> dict:
        snapshot = self._snapshot()
        inventory = Inventory(self.doc)
        if (isinstance(character, bool) or not 0 <= character < len(inventory.items)
                or not 0 <= row < len(inventory.items[character])):
            raise EditError("no_row", "That item no longer exists in this save.")
        old, new = inventory.set_quantity(character, row, quantity, expect=expect)
        if self._changed(snapshot):
            self._record("Item", f"{inventory.items[character][row].to_dict(inventory)['label']}: {old} → {new}",
                         snapshot)
        return {"old": old, "new": new}

    def edit_cash(self, character: int, amount: int) -> dict:
        character = self._who(character)
        snapshot = self._snapshot()
        try:
            result = set_cash(self.doc, character, amount)
        except Exception:
            for section, text in zip(self.doc.sections, snapshot):
                section.text = text
            raise
        if result.get("changed"):
            who = ("Lucia", "Jason")[character]
            self._record("Cash", f"{who} cash: ${result['from']:,} → ${result['to']:,}", snapshot)
        return result

    def edit_account(self, character: int, kind: str, amount: int) -> dict:
        character = self._who(character)
        snapshot = self._snapshot()
        try:
            if kind == "checking":  # checking goes through the bank module, which also counts $85,000 stacks
                result = bank.set_checking(self.doc, character, amount)
            else:
                result = set_account(self.doc, character, kind, amount)
        except Exception:
            for section, text in zip(self.doc.sections, snapshot):
                section.text = text
            raise
        if result.get("changed"):
            who = ("Lucia", "Jason")[character]
            label = {"checking": "Bank", "savings": "Family Savings", "stash": "Stash"}[kind]
            self._record(label, f"{who} {label.lower()}: ${result['from']:,} → ${result['to']:,}", snapshot)
        else:
            for section, text in zip(self.doc.sections, snapshot):
                section.text = text
        return result

    def add_guns(self, character: int, specs: list[str]) -> dict:
        character, specs = self._who(character), self._strings(specs, "gun")
        snapshot = self._snapshot()
        before = gear.owned_weapon_items(self.doc)
        added = arsenal.add_guns(self.doc, character, specs)
        found = self._discover_new(before) if added else {}
        if added:
            self._record("Arsenal", f"{('Lucia', 'Jason')[character]} got {', '.join(added)}", snapshot)
        return {"added": added, "compendium": found}

    def add_ammo(self, character: int, types: list[str]) -> dict:
        character, types = self._who(character), self._strings(types, "ammo")
        snapshot = self._snapshot()
        added = arsenal.add_ammo(self.doc, character, types)
        if added:
            self._record("Arsenal", f"{('Lucia', 'Jason')[character]} got {', '.join(added)}", snapshot)
        return {"added": added}

    def add_legendary(self, character: int, kits: list[str]) -> dict:
        character, kits = self._who(character), self._strings(kits, "weapon")
        snapshot = self._snapshot()
        before = gear.owned_weapon_items(self.doc)
        added = arsenal.add_legendary(self.doc, character, kits)
        found = self._discover_new(before) if added else {}
        if added:
            self._record("Legendary", f"{('Lucia', 'Jason')[character]} got {', '.join(added)}", snapshot)
        return {"added": added, "compendium": found}

    def set_consumables(self, character: int, wanted: dict) -> dict:
        character = self._who(character)
        snapshot = self._snapshot()
        changed = arsenal.set_consumables(self.doc, character, wanted)
        if changed:
            self._record("Consumables", f"{('Lucia', 'Jason')[character]}: {', '.join(changed)}", snapshot)
        return {"changed": changed}

    def unlock_cheats(self, ids: list[str], story_flag: bool) -> dict:
        ids = self._strings(ids, "cheat")
        snapshot = self._snapshot()
        done = arsenal.unlock_cheats(self.doc, ids, story_flag)
        if done:
            self._record("Cheats", f"Unlocked {len(done)}: {', '.join(done[:4])}{'…' if len(done) > 4 else ''}", snapshot)
        return {"unlocked": done}

    def cheats(self) -> dict:
        out = arsenal.cheats_view(self.doc)
        out["map"] = world.map_status(self.doc)
        out["gyms"] = arsenal.gyms_view(self.doc)
        return out

    def add_finishes(self, character: int, kits: list[str]) -> dict:
        character, kits = self._who(character), self._strings(kits, "finish")
        snapshot = self._snapshot()
        before = gear.owned_weapon_items(self.doc)
        added = arsenal.add_finishes(self.doc, character, kits)
        found = self._discover_new(before) if added else {}
        if added:
            self._record("Finishes", f"{('Lucia', 'Jason')[character]} got {len(added)} finishes", snapshot)
        return {"added": added, "compendium": found}

    def add_gyms(self, ids: list[str]) -> dict:
        ids = self._strings(ids, "gym")
        snapshot = self._snapshot()
        added = arsenal.add_gyms(self.doc, ids)
        if added:
            self._record("Gyms", f"Memberships: {', '.join(added)}", snapshot)
        return {"added": added}

    def reveal_map(self) -> dict:
        snapshot = self._snapshot()
        result = world.reveal_map(self.doc)
        if result["added"] or result["visited"]:
            self._record("Map", f"Revealed {result['added']} map regions, {result['visited']} marked visited", snapshot)
        return result

    def world_state(self) -> dict:
        return worldstate.view(self.doc)

    def world_edit(self, d: dict) -> dict:
        """Time of day, health, criminal profile, vest removal, news and radio as one change, recorded for undo."""
        snapshot = self._snapshot()
        out = worldstate.edit(self.doc, d)
        if self._changed(snapshot):
            done = out["done"]
            self._record("World", "; ".join(done[:3]) + ("…" if len(done) > 3 else ""), snapshot)
        return out

    def garage(self) -> dict:
        return garage.view(self.doc)

    def garage_parts(self, guid: str) -> dict:
        return garage.car_parts(self.doc, guid)

    def garage_share(self, guid: str) -> dict:
        return {"code": garage.share_code(self.doc, guid)}

    def garage_edit(self, action: str, d: dict) -> dict:
        """One garage change, recorded for undo: add cars, edition cars, properties, car edits or a share code."""
        snapshot = self._snapshot()
        experimental = bool(d.get("experimental"))
        if action == "add":
            done = garage.add_cars(self.doc, self._objects(d.get("cars"), "car"), experimental)
            label = f"Added {', '.join(done)}"
        elif action == "edition":
            done = garage.add_edition(self.doc, self._strings(d.get("keys"), "edition car"), experimental)
            label = f"Edition cars: {', '.join(done)}"
        elif action == "properties":
            done = garage.give_properties(self.doc, self._strings(d.get("ids"), "property"), experimental)
            label = f"Properties: {', '.join(done)}"
        elif action == "edit":
            done = garage.edit_cars(self.doc, self._objects(d.get("edits"), "car change"), experimental)
            label = "; ".join(done[:3]) + ("…" if len(done) > 3 else "")
        elif action == "plates":
            out = garage.set_plates(self.doc, str(d.get("plate", "")), self._strings(d.get("guids"), "car") or None)
            if out["done"]:
                self._record("Garage", f"Plates: {len(out['done'])} car(s)", snapshot)
            return out
        elif action == "import":
            done = garage.import_share(self.doc, str(d.get("code", "")), d.get("plate") or None, d.get("spot"),
                                       experimental)
            label = f"Imported {', '.join(done)}"
        else:
            raise EditError("bad_request", "Unknown garage action.")
        if done:
            self._record("Garage", label, snapshot)
        return {"done": done}

    def wardrobe(self) -> dict:
        return wardrobe.view(self.doc)

    def wardrobe_catalogue(self, who: str, kind: str, q: str) -> dict:
        return wardrobe.catalogue(self.doc, who, kind, q)

    def wardrobe_wearable(self, who: str) -> dict:
        return {"items": wardrobe.wearable(self.doc, who)}

    def wardrobe_edit(self, action: str, d: dict) -> dict:
        """One wardrobe change, recorded for undo when it changed the save."""
        snapshot = self._snapshot()
        experimental = bool(d.get("experimental"))
        who = str(d.get("who", ""))
        name = who.title() or "Wardrobe"
        if action == "add":
            out = wardrobe.add_items(self.doc, who, list(d.get("ids") or []), experimental)
            label = f"{name}: added {len(out['added'])} item(s)"
        elif action == "unlock":
            out = wardrobe.unlock_all(self.doc, who, list(d.get("kinds") or []) or None, experimental)
            label = f"{name}: unlock all ({out['added']} added)"
        elif action == "remove":
            out = wardrobe.remove_items(self.doc, who, list(d.get("ids") or []))
            label = f"{name}: removed {len(out['removed'])} item(s)"
        elif action == "barber":
            out = wardrobe.barber(self.doc, who, str(d.get("kind", "")), str(d.get("item", "")))
            label = f"Barber: {out['done']}"
        elif action == "repair":
            out = wardrobe.repair_looks(self.doc, who)
            label = f"{name}: repair looks"
        elif action == "tattoos":
            out = wardrobe.tattoos(self.doc, who, list(d.get("add") or []), list(d.get("remove") or []))
            label = f"{name}: tattoos +{len(out['added'])} −{len(out['removed'])}"
        elif action == "undress":
            out = wardrobe.undress(self.doc, who, experimental)
            label = f"{name}: took off every piece of clothing"
        elif action == "outfit":
            sub = str(d.get("do", ""))
            out = wardrobe.outfits(self.doc, who, sub, d, experimental)
            label = f"{name}: outfit {sub}"
        else:
            raise EditError("bad_request", "Unknown wardrobe action.")
        if any(a.text != b for a, b in zip(self.doc.sections, snapshot)):
            self._record("Wardrobe", label, snapshot)
        return out

    def body(self) -> dict:
        return bodyshape.view(self.doc)

    def body_edit(self, action: str, d: dict) -> dict:
        """Body sliders: set controls, paste a body code or take every slider out; recorded for undo."""
        snapshot = self._snapshot()
        who = str(d.get("who", ""))
        experimental = bool(d.get("experimental"))
        if action == "set":
            out = bodyshape.set_shape(self.doc, who, d.get("shape"), experimental)
            label = f"{who.title()}: body shape ({len(d.get('shape') or {})} control(s))"
        elif action == "code":
            out = bodyshape.apply_code(self.doc, who, str(d.get("code", "")), experimental)
            label = f"{who.title()}: body code applied"
        elif action == "clear":
            out = bodyshape.clear(self.doc, who)
            label = f"{who.title()}: body sliders taken out"
        else:
            raise EditError("bad_request", "Unknown body shape action.")
        if self._changed(snapshot):
            self._record("Body shape", label, snapshot)
        return out

    # Kept copies for "Put Lucia back" live on this PC, named by the PlayerAppearance text the look left, so they
    # still fit after the save is written, closed and opened again. Tests point playas_root somewhere else.
    playas_root: Path | None = None

    def _kept_path(self) -> Path:
        return (self.playas_root or data_dir() / "playas") / f"{playas.fingerprint(self.doc)}.json"

    def _kept(self) -> dict | None:
        try:
            return json.loads(self._kept_path().read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None

    def playas(self) -> dict:
        return playas.view(self.doc, kept=self._kept() is not None)

    def playas_edit(self, action: str, d: dict) -> dict:
        """Wear another character's look on Lucia, or put her own look back; recorded for undo either way."""
        snapshot = self._snapshot()
        if action == "wear":
            out = playas.wear(self.doc, str(d.get("look", "")), keep_clothes=bool(d.get("keepClothes")),
                              experimental=bool(d.get("experimental")))
            try:  # without the kept copy there is no way back, so the look doesn't stay on
                _write_private(self._kept_path(), json.dumps(out.pop("kept")))
            except Exception:
                self._restore(snapshot)
                raise
            label = f"Lucia: playing as {out['name']}"
        elif action == "putback":
            kept = self._kept()
            if kept is None:
                raise EditError("restore_missing", "STUMF has no kept copy of Lucia's own look for this save. Open "
                                                   "the original from the Save Vault to get her look back.")
            out = playas.put_back(self.doc, kept)
            label = "Lucia: own look back"
        else:
            raise EditError("bad_request", "Unknown play-as action.")
        self._record("Play as", label, snapshot)
        return out

    def completion(self) -> dict:
        return completion.view(self.doc)

    def completion_edit(self, d: dict) -> dict:
        """One completion change (a checklist category, a story fix, teleport), recorded for undo when it changed
        the save. Collectibles found 'now' are stamped with the save's own time when the header has one."""
        snapshot = self._snapshot()
        feature = str(d.get("feature", ""))
        opts = dict(d.get("options") or {})
        opts["experimental"] = bool(d.get("experimental"))
        if self.header is not None and getattr(self.header, "saved_at", 0):
            opts.setdefault("now", int(self.header.saved_at))
        out = completion.apply(self.doc, feature, opts)
        if any(a.text != b for a, b in zip(self.doc.sections, snapshot)):
            label = completion.FEATURES.get(feature, {}).get("label") or {"all": "Every safe category",
                                                                            "overall": "Overall figure",
                                                                            "hideouts": "Gang hideout watches"}.get(
                feature, feature)
            done = out.get("done") or []
            self._record("Completion", f"{label}: " + ("; ".join(done[:3]) + ("…" if len(done) > 3 else "")
                                                        if done else "updated"), snapshot)
        return out

    def bank(self) -> dict:
        return bank.view(self.doc)

    def bank_edit(self, action: str, d: dict) -> dict:
        """One bank change (checking with tier or stacks, savings, stash, pending, repair), recorded for undo."""
        snapshot = self._snapshot()
        character = int(d.get("character", 0))
        if character not in (0, 1):
            raise EditError("bad_request", "Unknown character.")
        who = ("Lucia", "Jason")[character]
        if action == "checking":
            tier = d.get("tier")
            out = bank.set_checking(self.doc, character, d.get("amount"), tier=None if tier in (None, "") else int(tier),
                                    stacks=bool(d.get("stacks")))
            label = f"{who} bank: ${out['from']:,} → ${out['to']:,}"
            if out["addedBoxes"]:
                label += f" (added {', '.join(out['addedBoxes'])} box)"
        elif action == "savings":
            out = bank.set_savings(self.doc, character, d.get("amount"))
            label = f"{who} family savings: ${out['from']:,} → ${out['to']:,}"
        elif action == "stash":
            out = bank.set_stash(self.doc, character, d.get("amount"))
            label = f"{who} stash: ${out['from']:,} → ${out['to']:,}"
        elif action == "pending":
            out = bank.set_pending(self.doc, character, d.get("amount"))
            label = f"{who} BuckMe pending: ${out['from']:,} → ${out['to']:,}"
        elif action == "repair":
            out = bank.repair(self.doc, character)
            label = f"{who} bank repair: ${out['moved']:,} moved, {out['removedBoxes']} box(es) removed"
        else:
            raise EditError("bad_request", "Unknown bank action.")
        if out.get("changed"):
            self._record("Bank", label, snapshot)
        return out

    def _discover_new(self, before: set[int]) -> dict:
        """List newly added guns and variants in the weapons compendium (only entries the game itself lists). A
        compendium that can't be read leaves the edit as it is."""
        try:
            return gear.discover(self.doc, gear.owned_weapon_items(self.doc) - before)
        except EditError as exc:
            return {"added": 0, "error": str(exc)}

    def gear(self) -> dict:
        return gear.view(self.doc)

    def gear_gun(self, character: int, gun: str) -> dict:
        return gear.gun_detail(self.doc, self._who(character), gun)

    def gear_edit(self, action: str, d: dict) -> dict:
        """One weapon gear change (parts, fitting a part, variants, compendium), recorded for undo."""
        snapshot = self._snapshot()
        experimental = bool(d.get("experimental"))
        character = int(d.get("character", 0))
        if character not in (0, 1):
            raise EditError("bad_request", "Unknown character.")
        who = ("Lucia", "Jason")[character]
        out: dict = {}
        if action == "parts":
            done = gear.add_parts(self.doc, character, str(d.get("gun", "")), list(d.get("ids") or []),
                                  fit=bool(d.get("fit")), experimental=experimental)
            label = f"{who}: {', '.join(done[:3])}{'…' if len(done) > 3 else ''} on {gear._gun_label(gear._hex(d.get('gun', '')))}"
        elif action == "fit":
            done = gear.fit_part(self.doc, character, str(d.get("gun", "")), str(d.get("id", "")))
            label = f"{who}: fitted {', '.join(done)}"
        elif action == "variants":
            before = gear.owned_weapon_items(self.doc)
            done = gear.add_variants(self.doc, character, list(d.get("ids") or []), experimental=experimental)
            out["compendium"] = self._discover_new(before) if done else {}
            label = f"{who} got {', '.join(done[:3])}{'…' if len(done) > 3 else ''}"
        elif action == "discover":
            found = gear.discover_owned(self.doc, experimental=experimental)
            out["compendium"] = found
            done = [f"{found['added']} weapons"] if found.get("added") else []
            label = f"Compendium: {found.get('added', 0)} weapons discovered"
        else:
            raise EditError("bad_request", "Unknown gear action.")
        if any(a.text != b for a, b in zip(self.doc.sections, snapshot)):
            self._record("Gear", label, snapshot)
        return {"done": done, **out, "gear": gear.view(self.doc)}

    def character(self) -> dict:
        return character_mod.view(self.doc)

    def character_edit(self, action: str, d: dict) -> dict:
        """One character change (named stats, bars, levels, skills, armour), recorded for undo."""
        snapshot = self._snapshot()
        out = character_mod.edit(self.doc, action, d)
        if any(a.text != b for a, b in zip(self.doc.sections, snapshot)):
            self._record("Character", out.get("label", action), snapshot)
        return out

    def apply_preset(self, spec: dict) -> dict:
        """A preset as one change: one undo takes the whole preset back."""
        from . import presets
        snapshot = self._snapshot()
        result = presets.apply(self.doc, spec)
        if result["changed"]:
            self._record("Preset", f"{result['name']}: {'; '.join(result['done'][:3])}"
                                   f"{'…' if len(result['done']) > 3 else ''}", snapshot)
        return result

    def arsenal(self) -> dict:
        out = arsenal.offers(self.doc)
        out["consumables"] = arsenal.consumables_view(self.doc)
        return out

    def edit_raw(self, section: int, path: list, value: Any, expect: Any) -> dict:
        section = self._section(section)
        snapshot = self._snapshot()
        old, new = self.doc.set_value(section, path, value, expect=expect)
        label = " / ".join(str(p) for p in path[-3:])
        if self._changed(snapshot):
            self._record("Advanced", f"{self.doc.sections[section].name}: {label}: {old} → {new}", snapshot)
        return {"old": old, "new": new}

    # -- views
    def summary(self) -> dict:
        inventory_ok = stats_ok = True
        balances: dict = {}
        try:
            balances = Inventory(self.doc).balances()
        except EditError:
            inventory_ok = False
        try:
            Stats(self.doc)
        except EditError:
            stats_ok = False
        return {"name": self.name, "source": self.source, "info": self.info, "sha256": self.original_sha256,
                "sections": len(self.doc.sections), "jsavBytes": len(self.original_jsav), "balances": balances,
                "features": {"inventory": inventory_ok, "stats": stats_ok,
                             "export": self.header_raw is not None and self.keys is not None},
                "changes": [{"label": c.label, "detail": c.detail, "at": c.at} for c, _ in self.history],
                "redo": len(self.redo_stack)}

    def stats(self) -> list[dict]:
        return [r.to_dict() for r in Stats(self.doc).rows()]

    def inventory(self) -> list[dict]:
        inv = Inventory(self.doc)
        return [r.to_dict(inv) for r in inv.all_rows()]

    def browse(self, section: int, path: list) -> dict:
        return browse(self.doc, self._section(section), path)

    def search(self, query: str) -> list[dict]:
        return search(self.doc, query)

    # -- output
    def edited_jsav(self) -> bytes:
        return self.doc.to_bytes()

    def build_container(self, version: int | None = None) -> bytes:
        if self.header_raw is None:
            raise EditError("no_container", "This save was opened decrypted, so it can only be exported as JSAV.")
        if self.keys is None:
            raise EditError("keys_missing", "Add your GTA VI save keys to rebuild the encrypted save.")
        jsav = self.edited_jsav()
        if jsav == self.original_jsav and (version is None or version == self.header.version):
            return self.original
        return container.encode(jsav, self.original[:container.HEADER_SIZE], self.keys, version=version)

    def export_files(self, version: int | None = None) -> dict[str, bytes]:
        """Files to hand back: the container, plus the Xbox Save Game Header blob for Xbox saves."""
        data = self.build_container(version)
        files = {"Save Game Data": data}
        if container.parse_header(data).version == container.XBOX:
            files["Save Game Header"] = container.xbox_header_blob(data)
        return files

    def manifest(self) -> str:
        return json.dumps({"tool": "STUMF's Mods", "source": self.name, "originalSha256": self.original_sha256,
                           "changes": [c.__dict__ for c, _ in self.history]}, indent=2)
