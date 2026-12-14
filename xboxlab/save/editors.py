"""High-level editors built on JsavDocument: stats, inventory quantities, cash and balances.

Layout facts (from public research on game-written saves):

Stats (section 0x0635cbd9, under the code-block wrapper): typed groups, each holding four parallel arrays
    0x92f37a48 base-name index · 0x4d20ff5b qualifier index · 0x46be9d78 owner index · 0x450ce2f0 value
and three name tables (joaat hashes): 0x50983a95 bases · 0x592f1d24 qualifiers · 0xe93457ea owners.

Inventory (section 0xd3f59a5e, list 0x789bdd41, one inventory per protagonist: 0 Lucia, 1 Jason): a main list of
parallel arrays (GUID, parent index, item id, slot id, quantity, equipped flag) plus a parent-GUID table. Money is the
item currency_cash inside a money box under an account (wallet, bank_checking, bank_savings).
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from . import names
from .jsav import CODE_BLOCK, SEC_INVENTORY, SEC_LEDGER, SEC_STATS, EditError, JsavDocument, _array_values, format_like, locate

GROUP_TYPES = {
    "$0x085ee24c": "int32", "$0x0d49085d": "float", "$0x77096582": "bool", "$0x21b27639": "bool",
    "$0x456ae73c": "u8", "$0xa17a2c2b": "int16", "$0x40ee3695": "u32", "$0x97232209": "int64", "$0x35e4daa8": "int64",
}
TYPE_RANGE = {"int32": (0, 2**31 - 1), "u32": (0, 2**32 - 1), "int64": (0, 2**63 - 1), "int16": (0, 2**15 - 1),
              "u8": (0, 127), "float": (0.0, 1e12)}
K_BASE, K_QUAL, K_OWNER, K_VALUE = "$0x92f37a48", "$0x4d20ff5b", "$0x46be9d78", "$0x450ce2f0"
T_BASES, T_QUALS, T_OWNERS = "$0x50983a95", "$0x592f1d24", "$0xe93457ea"

K_INVENTORIES = "$0x789bdd41"
K_MAIN = "$0xfc8f2620"
K_GUID, K_PARENT, K_ITEM, K_SLOT, K_QTY, K_FLAG = ("$0xb4bfeab1", "$0xc5730137", "$0xbe8e255c", "$0x12ae4287",
                                                  "$0xe3fead7a", "$0x63b44f39")
K_PARENTS = "$0xd558e4da"

CHARACTERS = ("Lucia", "Jason")
CASH_LIMIT = 20_000
AMMO_LIMIT = 9_999
QUANTITY_LIMIT = 2**31 - 1
MONEY_ITEM = names.joaat("currency_cash")
WALLET_ITEM = names.joaat("wallet")
CHECKING_ITEM = names.joaat("bank_checking")
SAVINGS_ITEM = names.joaat("bank_savings")
CASH_SLOT = names.joaat("slotid_currency_cash_20000")
AMMO_SLOT = names.joaat("slotid_ammo")
PROPERTY_STORAGE_ITEM = names.joaat("property_storage")
BOX_SLOT = names.joaat("slotid_currency_cash_container")
# Money boxes per account, in the game's fill order: (box item id, capacity). Checking's boxes are added by the game
# one per BuckMe tier; savings' first two are standard and the large three appear as savings goals are set.
CHECKING_BOXES = ((0x26457C8E, 15_000), (0x33894998, 85_000), (0x00FC0216, 400_000), (0xDB44180C, 1_500_000))
SAVINGS_BOXES = ((0xCFEFDCF1, 5_000), (0xB84A2DA6, 95_000), (0xA61B8949, 400_000), (0x6AB81283, 500_000),
                 (0x88E64EDF, 1_000_000))
STASH_BOX_CAP = 20_000
TIERS = ("Standard", "Silver", "Gold", "Black")
# Money stats mirrored by money edits (base names).
STAT_CASH, STAT_COMBINED = "moneyownednowpocket", "moneyownednow"
STAT_BANK, STAT_SAVINGS, STAT_STASH = "moneyownednowbank", "moneyownednowsavings", "moneyownednowstash"
# Bank ledger (script block section 0x6296c122): one running list per account.
SCRIPT_BLOCK = "$0x24d043f2"
K_BOOK = "$0x45a134ec"
LEDGER_CHECKING, LEDGER_SAVINGS = "$0x1e1e8a08", "$0xf4a14422"
L_ENTRY, L_OWNER, L_DELTA, L_BALANCE = "$0x9d8e7980", "$0x6d0bd92f", "$0xa662d8be", "$0x818f6f6d"
PROTAGONIST_OWNERS = (0xC0000002, 0xC0000003)
PROTECTED_STATS = {"moneyownednowbank", "moneyownednowpocket", "moneyownednow", "moneyownednowsavings",
                   "moneyownednowstash"}


def _u32(value: Any) -> int:
    return int(value) & 0xFFFFFFFF


# ------------------------------------------------------------------------------------------------ stats
@dataclass
class StatRow:
    group: str
    row: int
    kind: str
    base: str
    qualifier: str
    owner: str
    owner_index: int
    value: Any

    def to_dict(self) -> dict:
        lo, hi = TYPE_RANGE.get(self.kind, (None, None))
        return {"id": f"{self.group}:{self.row}", "group": self.group, "row": self.row, "type": self.kind,
                "name": self.base, "qualifier": self.qualifier, "owner": self.owner, "ownerIndex": self.owner_index,
                "value": self.value, "min": lo, "max": hi, "protected": self.base in PROTECTED_STATS}


class Stats:
    def __init__(self, doc: JsavDocument) -> None:
        self.doc = doc
        self.index = doc.index_of(SEC_STATS)
        root = doc.sections[self.index].json()
        try:
            self.root = root[CODE_BLOCK][f"$0x{SEC_STATS:08x}"]
        except (KeyError, TypeError):
            raise EditError("stats_layout", "The stats section is not laid out as expected.") from None
        self.wrapped: dict[str, bool] = {}

    def _table(self, key: str) -> list[int]:
        return [_u32(v) for v in (_array_values(self.root.get(key)) or [])]

    def rows(self) -> list[StatRow]:
        bases, quals, owners = self._table(T_BASES), self._table(T_QUALS), self._table(T_OWNERS)
        out: list[StatRow] = []
        for group, kind in GROUP_TYPES.items():
            block = self.root.get(group)
            if not isinstance(block, dict):
                continue
            b, q, o, v = (_array_values(block.get(k)) or [] for k in (K_BASE, K_QUAL, K_OWNER, K_VALUE))
            self.wrapped[group] = isinstance(block.get(K_VALUE), dict)
            for row in range(min(len(b), len(q), len(o), len(v))):
                base_hash = bases[b[row]] if 0 <= b[row] < len(bases) else 0
                qual_hash = quals[q[row]] if 0 <= q[row] < len(quals) else 0
                owner_hash = owners[o[row]] if 0 <= o[row] < len(owners) else 0
                out.append(StatRow(
                    group, row, kind, names.name(base_hash, "stat_bases"),
                    "" if qual_hash == 0 else names.name(qual_hash, "stat_qualifiers", "items"),
                    _owner_label(o[row], owner_hash), o[row], v[row]))
        return out

    def path(self, group: str, row: int) -> list:
        path: list = [CODE_BLOCK, f"$0x{SEC_STATS:08x}", group, K_VALUE]
        if self.wrapped.get(group):
            path.append("$data")
        return path + [row]

    def set(self, group: str, row: int, value: Any, *, expect: Any = None, allow_protected: bool = False,
            batch: "_Batch | None" = None) -> tuple:
        kind = GROUP_TYPES.get(group)
        if kind is None:
            raise EditError("unknown_group", "Unknown stat group.")
        if not self.wrapped:
            self.rows()
        if kind == "bool":
            value = bool(value)
        else:
            lo, hi = TYPE_RANGE[kind]
            number = float(value) if kind == "float" else int(value)
            if not lo <= number <= hi:
                raise EditError("out_of_range", f"Value must be between {lo:,} and {hi:,}.")
            value = number
        if not allow_protected:
            names_by_row = {(r.group, r.row): r.base for r in self.rows()}
            if names_by_row.get((group, row)) in PROTECTED_STATS:
                raise EditError("protected", "Money stats are kept in sync by the Money editor; edit money there.")
        if batch is not None:
            return batch.set(self.index, self.path(group, row), value, expect=expect)
        return self.doc.set_value(self.index, self.path(group, row), value, expect=expect)

    def find(self, base: str, owner_index: int) -> StatRow | None:
        for row in self.rows():
            if row.base == base and row.owner_index == owner_index:
                return row
        return None


def _owner_label(index: int, owner_hash: int) -> str:
    known = names.lookup(owner_hash, "stat_owners")
    if known:
        return known[1] or known[0]
    return {0: "Game total", 1: "Lucia", 2: "Jason"}.get(index, f"Owner {index}")


# ------------------------------------------------------------------------------------------------ inventory
@dataclass
class ItemRow:
    character: int
    row: int
    item: int
    slot: int
    quantity: int
    parent_row: int | None
    equipped: bool

    def to_dict(self, inventory: "Inventory") -> dict:
        return {"id": f"{self.character}:{self.row}", "character": CHARACTERS[self.character] if self.character < 2
                else f"Inventory {self.character}", "characterIndex": self.character, "row": self.row,
                "item": names.name(self.item, "items"), "label": names.label(self.item, "items"),
                "itemHash": f"{self.item:08x}", "slot": names.name(self.slot, "slots"), "quantity": self.quantity,
                "parent": names.name(inventory.items[self.character][self.parent_row].item, "items")
                if self.parent_row is not None else "", "equipped": self.equipped,
                "category": inventory.category(self), "max": inventory.limit(self),
                "editable": inventory.editable(self)}


class Inventory:
    def __init__(self, doc: JsavDocument) -> None:
        self.doc = doc
        self.index = doc.index_of(SEC_INVENTORY)
        root = doc.sections[self.index].json()
        try:
            self.lists = root[CODE_BLOCK][f"$0x{SEC_INVENTORY:08x}"][K_INVENTORIES]
        except (KeyError, TypeError):
            raise EditError("inventory_layout", "The inventory section is not laid out as expected.") from None
        self.items: list[list[ItemRow]] = []
        self.qty_wrapped: list[bool] = []
        for n, inventory in enumerate(self.lists):
            main = inventory.get(K_MAIN) or {}
            guid = _array_values(main.get(K_GUID)) or []
            parent = _array_values(main.get(K_PARENT)) or []
            item = _array_values(main.get(K_ITEM)) or []
            slot = _array_values(main.get(K_SLOT)) or []
            qty = _array_values(main.get(K_QTY)) or []
            flags = _array_values(main.get(K_FLAG)) or []
            parents = _array_values(inventory.get(K_PARENTS)) or []
            self.qty_wrapped.append(isinstance(main.get(K_QTY), dict))
            row_of_guid = {g: r for r, g in enumerate(guid)}
            rows = []
            for r in range(min(len(guid), len(parent), len(item), len(slot), len(qty))):
                p = parent[r]
                parent_row = row_of_guid.get(parents[p]) if isinstance(p, int) and 0 <= p < len(parents) else None
                rows.append(ItemRow(n, r, _u32(item[r]), _u32(slot[r]), int(qty[r]), parent_row,
                                    bool(flags[r]) if r < len(flags) else False))
            self.items.append(rows)

    def ancestors(self, row: ItemRow) -> list[ItemRow]:
        chain, seen = [], set()
        current = row
        while current.parent_row is not None and current.parent_row not in seen and current.parent_row != current.row:
            seen.add(current.parent_row)
            current = self.items[row.character][current.parent_row]
            chain.append(current)
        return chain

    def category(self, row: ItemRow) -> str:
        if row.item == MONEY_ITEM:
            return "money"
        if row.slot == AMMO_SLOT or names.name(row.item, "items").startswith("ammo_"):
            return "ammo"
        item_name = names.name(row.item, "items")
        for prefix, category in (("weapon_", "weapons"), ("vehicle", "vehicles"), ("outfit", "wardrobe"),
                                 ("clothing", "wardrobe"), ("consumable", "consumables"), ("collectible", "collectibles")):
            if item_name.startswith(prefix):
                return category
        return "other"

    def limit(self, row: ItemRow) -> int:
        category = self.category(row)
        if category == "money":
            return CASH_LIMIT if self.is_wallet_cash(row) else QUANTITY_LIMIT
        if category == "ammo":
            return AMMO_LIMIT
        return 9_999

    def is_container(self, row: ItemRow) -> bool:
        return any(other.parent_row == row.row and other.row != row.row for other in self.items[row.character])

    def editable(self, row: ItemRow) -> bool:
        """Stack counts only: ammo, and stackable items already holding more than one. Containers and single items
        (weapons, accounts, the character itself) are structural and stay read-only."""
        category = self.category(row)
        if category == "money" or self.is_container(row):
            return False
        return category == "ammo" or row.quantity > 1

    def is_wallet_cash(self, row: ItemRow) -> bool:
        return row.item == MONEY_ITEM and any(a.item == WALLET_ITEM for a in self.ancestors(row))

    def all_rows(self) -> list[ItemRow]:
        return [row for rows in self.items for row in rows]

    def path(self, character: int, row: int) -> list:
        path: list = [CODE_BLOCK, f"$0x{SEC_INVENTORY:08x}", K_INVENTORIES, character, K_MAIN, K_QTY]
        if self.qty_wrapped[character]:
            path.append("$data")
        return path + [row]

    def set_quantity(self, character: int, row: int, quantity: int, *, expect: int | None = None) -> tuple:
        try:
            item = self.items[character][row]
        except IndexError:
            raise EditError("no_row", "That item no longer exists in this save.") from None
        if self.category(item) == "money":
            raise EditError("protected", "Use the Money editor for cash so the balance stats stay in sync.")
        if not self.editable(item):
            raise EditError("structural", "This entry holds other items or is a single item; its count isn't editable.")
        quantity = int(quantity)
        if not 0 <= quantity <= self.limit(item):
            raise EditError("out_of_range", f"Quantity must be between 0 and {self.limit(item):,}.")
        if quantity == 0 and item.quantity > 0:
            raise EditError("zero", "Set at least 1; removing items needs the game's own cleanup.")
        result = self.doc.set_value(self.index, self.path(character, row), quantity, expect=expect)
        item.quantity = quantity
        return result

    # -- money views
    def balances(self) -> dict:
        out = {}
        for character, rows in enumerate(self.items[:2]):
            wallet = [r for r in rows if self.is_wallet_cash(r)]
            out[CHARACTERS[character]] = {
                "index": character, "cash": sum(r.quantity for r in wallet), "cashRows": len(wallet),
                "cashLimit": CASH_LIMIT, "checking": account_view(self, character, "checking"),
                "savings": account_view(self, character, "savings"), "stash": account_view(self, character, "stash")}
        return out


# ------------------------------------------------------------------------------------------------ accounts
@dataclass
class MoneyBox:
    box_row: int
    box_item: int
    cap: int
    money_rows: list[int]
    amount: int          # first row: the only one the game spends from
    extra: int           # money in rows after the first (not spent by the game)


def _children(inventory: Inventory, character: int, row: int) -> list[ItemRow]:
    return [r for r in inventory.items[character] if r.parent_row == row and r.row != row]


def _boxes(inventory: Inventory, character: int, root_item: int, table: tuple) -> tuple[list[MoneyBox], int]:
    """(own boxes in fill order, money held in boxes that are not this account's own)."""
    rows = inventory.items[character]
    root = next((r for r in rows if r.item == root_item), None)
    if root is None:
        return [], 0
    caps = dict(table)
    order = {box: i for i, (box, _) in enumerate(table)}
    own: list[MoneyBox] = []
    foreign = 0
    for child in _children(inventory, character, root.row):
        money = [m for m in _children(inventory, character, child.row) if m.item == MONEY_ITEM]
        total = sum(m.quantity for m in money)
        if child.item in caps:
            own.append(MoneyBox(child.row, child.item, caps[child.item], [m.row for m in money],
                                money[0].quantity if money else 0, total - (money[0].quantity if money else 0)))
        elif child.item == MONEY_ITEM:
            foreign += child.quantity
        else:
            foreign += total
    own.sort(key=lambda b: order[b.box_item])
    return own, foreign


def _stash_boxes(inventory: Inventory, character: int) -> list[MoneyBox]:
    rows = inventory.items[character]
    root = next((r for r in rows if r.item == PROPERTY_STORAGE_ITEM), None)
    if root is None:
        return []
    out = []
    for child in _children(inventory, character, root.row):
        if child.slot != BOX_SLOT:
            continue
        money = [m for m in _children(inventory, character, child.row) if m.item == MONEY_ITEM]
        if money:
            out.append(MoneyBox(child.row, child.item, max(STASH_BOX_CAP, money[0].quantity), [m.row for m in money],
                                money[0].quantity, sum(m.quantity for m in money[1:])))
    return out


def account_view(inventory: Inventory, character: int, kind: str) -> dict | None:
    if kind == "stash":
        boxes, foreign = _stash_boxes(inventory, character), 0
    else:
        root, table = (CHECKING_ITEM, CHECKING_BOXES) if kind == "checking" else (SAVINGS_ITEM, SAVINGS_BOXES)
        boxes, foreign = _boxes(inventory, character, root, table)
    if not boxes:
        return None
    editable = [b for b in boxes if b.money_rows]
    view = {"value": sum(b.amount + b.extra for b in boxes) + foreign,
            "spendable": sum(b.amount for b in boxes),
            "max": sum(b.cap for b in editable), "boxes": len(boxes), "editableBoxes": len(editable),
            "stuck": foreign + sum(b.extra for b in boxes)}
    if kind == "checking":
        have = [i for i, (box, _) in enumerate(CHECKING_BOXES) if any(b.box_item == box for b in boxes)]
        view["tier"] = TIERS[max(have)] if have else ""
    return view


def _ledger_newest(doc: JsavDocument, list_key: str, owners: tuple | None) -> tuple[list, dict] | None:
    if not doc.has(SEC_LEDGER):
        return None
    index = doc.index_of(SEC_LEDGER)
    try:
        book = doc.sections[index].json()[SCRIPT_BLOCK][f"$0x{SEC_LEDGER:08x}"][K_BOOK]
        entries = book.get(list_key) or []
    except (KeyError, TypeError, AttributeError, ValueError):
        return None
    candidates = [(i, e) for i, e in enumerate(entries) if isinstance(e, dict) and L_ENTRY in e and L_BALANCE in e
                  and (owners is None or _u32(e.get(L_OWNER, 0)) in owners)]
    if not candidates:
        return None
    i, entry = max(candidates, key=lambda c: c[1][L_ENTRY]) if owners else candidates[-1]
    return [SCRIPT_BLOCK, f"$0x{SEC_LEDGER:08x}", K_BOOK, list_key, i], entry


class _Batch:
    """Money edits on the batched writer (arsenal._Writer): each value is checked against what the editor read, every
    change is queued and written in one pass, then each is read back. Callers snapshot first and restore on error."""

    def __init__(self, doc: JsavDocument) -> None:
        from .arsenal import _Writer
        self.doc = doc
        self.writer = _Writer(None, doc)
        self.want: dict[tuple, Any] = {}

    def set(self, index: int, path: list, value: Any, *, expect: Any = None) -> tuple[Any, Any]:
        text = self.doc.text(index)
        start, end = locate(text, path)
        old_token = text[start:end]
        old = json.loads(old_token)
        if isinstance(old, (dict, list, str)) or old is None:
            raise EditError("not_scalar", "Only numbers and true/false values can be edited here.")
        if expect is not None and old != expect and not (isinstance(old, float) and isinstance(expect, (int, float))
                                                       and abs(old - expect) < 1e-6):
            raise EditError("stale", "The save changed since this value was read; reload and try again.")
        token = format_like(old_token, value)
        new = json.loads(token)
        self.writer.set(index, list(path), token)
        self.want[(index, tuple(path))] = new
        return old, new

    def commit(self) -> None:
        self.writer.verify()
        for (index, path), value in self.want.items():
            text = self.doc.text(index)
            start, end = locate(text, list(path))
            if json.loads(text[start:end]) != value:
                raise EditError("verify_failed", "A money value didn't come out as planned, so nothing was changed.")


def set_account(doc: JsavDocument, character: int, kind: str, amount: int) -> dict:
    """Set checking, savings or the safehouse stash for one protagonist.

    Only money rows that already exist are changed (no rows are added), filling the account's boxes in the game's own
    order and emptying money the game would not spend. Balance stats and the account's newest ledger entry follow."""
    if kind not in ("checking", "savings", "stash"):
        raise EditError("bad_request", "Unknown account.")
    amount = int(amount)
    inventory = Inventory(doc)
    if kind == "stash":
        boxes, foreign = _stash_boxes(inventory, character), 0
    else:
        root, table = (CHECKING_ITEM, CHECKING_BOXES) if kind == "checking" else (SAVINGS_ITEM, SAVINGS_BOXES)
        boxes, foreign = _boxes(inventory, character, root, table)
    editable = [b for b in boxes if b.money_rows]
    if not editable:
        raise EditError("account_layout", "This account has no money slots in this save yet. Earn or deposit a little "
                                          "in game first, then edit it here.")
    limit = sum(b.cap for b in editable)
    if not 0 <= amount <= limit:
        raise EditError("out_of_range", f"This save can hold between $0 and ${limit:,} here. The game raises the limit "
                                        "as the story goes on.")
    if foreign:
        raise EditError("account_layout", "This account holds money in boxes the game doesn't spend from (left by "
                                          "another editor). Nothing was changed.")
    old_spendable = sum(b.amount for b in boxes)
    from .arsenal import _restore, _snapshot
    snap = _snapshot(doc)
    try:
        batch = _Batch(doc)
        result = _set_account(doc, inventory, batch, character, kind, amount, editable, boxes, old_spendable)
        batch.commit()
    except Exception:
        _restore(doc, snap)
        raise
    return result


def _set_account(doc, inventory, batch, character, kind, amount, editable, boxes, old_spendable) -> dict:
    left = amount
    for box in editable:
        target = min(box.cap, left)
        left -= target
        first, extras = box.money_rows[0], box.money_rows[1:]
        current = inventory.items[character][first].quantity
        if current != target:
            batch.set(inventory.index, inventory.path(character, first), target, expect=current)
            inventory.items[character][first].quantity = target
        for extra in extras:
            q = inventory.items[character][extra].quantity
            if q:
                batch.set(inventory.index, inventory.path(character, extra), 0, expect=q)
                inventory.items[character][extra].quantity = 0
    delta = amount - old_spendable
    stats = Stats(doc)
    mirrored = []
    owner = character + 1
    stat_name = {"checking": STAT_BANK, "savings": STAT_SAVINGS, "stash": STAT_STASH}[kind]
    for base in (stat_name, STAT_COMBINED) if kind != "savings" else (stat_name,):
        row = stats.find(base, owner)
        if row is None:
            continue
        new_value = amount if base == stat_name and kind != "checking" else int(row.value) + delta
        if base == stat_name and kind == "checking" and int(row.value) < old_spendable:
            new_value = amount
        stats.set(row.group, row.row, max(0, new_value), expect=row.value, allow_protected=True, batch=batch)
        mirrored.append(base)
    ledger = None
    if kind in ("checking", "savings"):
        found = _ledger_newest(doc, LEDGER_CHECKING if kind == "checking" else LEDGER_SAVINGS,
                               PROTAGONIST_OWNERS if kind == "checking" else None)
        if found:
            path, entry = found
            index = doc.index_of(SEC_LEDGER)
            new_delta = int(entry[L_DELTA]) + amount - int(entry[L_BALANCE])
            batch.set(index, path + [L_DELTA], new_delta, expect=entry[L_DELTA])
            batch.set(index, path + [L_BALANCE], amount, expect=entry[L_BALANCE])
            ledger = "updated"
    return {"changed": delta != 0, "from": old_spendable, "to": amount, "mirroredStats": mirrored, "ledger": ledger}


def set_cash(doc: JsavDocument, character: int, amount: int) -> dict:
    """Set a protagonist's wallet cash and keep the pocket / combined money stats in step."""
    amount = int(amount)
    if not 0 <= amount <= CASH_LIMIT:
        raise EditError("out_of_range", f"Cash must be between $0 and ${CASH_LIMIT:,} (the wallet's capacity).")
    inventory = Inventory(doc)
    wallet = [r for r in inventory.items[character] if inventory.is_wallet_cash(r)]
    if len(wallet) != 1:
        raise EditError("cash_layout", "This character's wallet is not in the expected shape; nothing was changed.")
    row = wallet[0]
    delta = amount - row.quantity
    if delta == 0:
        return {"changed": False}
    from .arsenal import _restore, _snapshot
    snap = _snapshot(doc)
    try:
        batch = _Batch(doc)
        stats = Stats(doc)
        owner = character + 1
        pocket = stats.find(STAT_CASH, owner)
        combined = stats.find(STAT_COMBINED, owner)
        batch.set(inventory.index, inventory.path(character, row.row), amount, expect=row.quantity)
        mirrored = []
        for stat in (pocket, combined):
            if stat is None:
                continue
            new_value = max(0, int(stat.value) + delta)
            stats.set(stat.group, stat.row, new_value, expect=stat.value, allow_protected=True, batch=batch)
            mirrored.append(stat.base)
        batch.commit()
    except Exception:
        _restore(doc, snap)
        raise
    return {"changed": True, "from": row.quantity, "to": amount, "mirroredStats": mirrored}
