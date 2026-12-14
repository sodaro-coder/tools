"""Bank extras: checking past the tier's own boxes, $85,000 stacks, BuckMe pending deposits, Family Savings boxes, stash
money rows and a bank repair. Every change goes through the batched writer and is checked before it is kept.

How the game keeps money (from game-written saves): each protagonist's bank accounts sit under the character at
slotid_banks. Checking (bank_checking) holds one money box per tier the story has reached, Standard $15,000, Silver
$85,000, Gold $400,000 and Black $1,500,000, so the limits are $15,000, $100,000, $500,000 and $2,000,000. Each box holds
currency_cash in its own money slot and the game spends only the first money row of a box. Family Savings
(bank_savings) has five boxes of its own. BuckMe's pending account (0x72151ac3) holds currency_cash directly, paired
with a queue of pending deposits in the bank ledger (script section 0x6296c122). The safehouse stash keeps $20,000 per
box under property_storage.

What is experimental, and why:
  * adding checking boxes the story hasn't reached ("tier"): the game adds a box per tier; a box it hasn't added may
    not count toward what you can spend;
  * $85,000 stacks: extra money rows under the Silver box. A Save Garage user reported the money showed but couldn't be
    spent, and thousands of rows froze the game, so STUMF stops at 100 and says so;
  * pending deposits: the queue entries follow the game's own shape; tested on a PS5 by another editor's community,
    synthetic-tested only in STUMF.
"""
from __future__ import annotations

import uuid
from typing import Any

from . import names
from .arsenal import Q, InventoryView, _array_span, _element_spans, _restore, _snapshot, _Writer
from .jsav import SEC_LEDGER, EditError, JsavDocument
from .statsedit import StatTable

M32 = 0xFFFFFFFF
CHARACTERS = ("Lucia", "Jason")
MONEY = names.joaat("currency_cash")
CHECKING_ITEM, SAVINGS_ITEM = names.joaat("bank_checking"), names.joaat("bank_savings")
BANKS_SLOT = names.joaat("slotid_banks")
BOX_SLOT = names.joaat("slotid_currency_cash_container")
STORAGE_ITEM = names.joaat("property_storage")
STASH_MONEY_SLOT = names.joaat("slotid_currency_cash_20000")
PENDING_ACCOUNT = 0x72151AC3
PENDING_SLOT = names.joaat("slotid_currency")

# (box item, money slot, capacity, tier name) in the order the game fills them
CHECKING = ((0x26457C8E, 0x006854CF, 15_000, "Standard"), (0x33894998, 0x81CC2559, 85_000, "Silver"),
            (0x00FC0216, 0x9E5F7B71, 400_000, "Gold"), (0xDB44180C, 0x33AFF5CF, 1_500_000, "Black"))
SAVINGS = tuple((box, names.joaat(f"slotid_currency_cash_{cap}"), cap) for box, cap in (
    (0xCFEFDCF1, 5_000), (0xB84A2DA6, 95_000), (0xA61B8949, 400_000), (0x6AB81283, 500_000), (0x88E64EDF, 1_000_000)))
STACK_BOX, STACK_SLOT, STACK_SIZE = 0x33894998, 0x81CC2559, 85_000
STACK_CAP = 100                  # most extra stacks STUMF writes (thousands froze the game for one player)
STASH_BOX_CAP = 20_000
PREFERRED_STASH_BOX = 0xF03AF3B9
ITEM_LIMIT, ITEM_RESERVE = 4095, 300
BANK_CEILING = 999_999_999
PENDING_MAX = 100

# money stats the game keeps per protagonist (protected in the Stats editor; kept in step here)
STAT_BANK, STAT_COMBINED = "moneyownednowbank", "moneyownednow"
STAT_SAVINGS, STAT_STASH = "moneyownednowsavings", "moneyownednowstash"
OWNER_HASH = (names.joaat("charlucia"), names.joaat("charjason"))

# bank ledger (script section 0x6296c122)
SCRIPT_BLOCK, K_BOOK = "$0x24d043f2", "$0x45a134ec"
LEDGER_CHECKING, LEDGER_SAVINGS, LEDGER_PENDING = "$0x1e1e8a08", "$0xf4a14422", "$0x92a8e532"
L_ENTRY, L_OWNER, L_DELTA, L_BALANCE = "$0x9d8e7980", "$0x6d0bd92f", "$0xa662d8be", "$0x818f6f6d"
PROTAGONISTS = (0xC0000002, 0xC0000003)


# ------------------------------------------------------------------------------------------------ reading
def _children(view: InventoryView, guid: int) -> list[dict]:
    return [r for r in view.rows if r["parent_guid"] == guid and r["guid"] != guid]


def _account(view: InventoryView, item: int) -> dict | None:
    return next((r for r in view.rows if r["list"] == 1 and r["item"] == item and r["parent_guid"] == view.root), None)


def _box(view: InventoryView, row: dict, cap: int | None, slot: int | None) -> dict:
    money = [m for m in _children(view, row["guid"]) if m["item"] == MONEY]
    others = [m for m in _children(view, row["guid"]) if m["item"] != MONEY]
    first = money[0]["qty"] if money else 0
    return {"row": row, "item": row["item"], "money": money, "others": others, "first": first,
            "extra": sum(m["qty"] for m in money[1:]), "cap": None if cap is None else max(cap, first), "slot": slot}


def _checking(view: InventoryView) -> dict | None:
    root = _account(view, CHECKING_ITEM)
    if root is None:
        return None
    own = {box: (slot, cap, tier) for box, slot, cap, tier in CHECKING}
    savings_ids = {box for box, _, _ in SAVINGS}
    boxes, foreign, loose = [], [], []
    for child in _children(view, root["guid"]):
        if child["item"] in own:
            slot, cap, _ = own[child["item"]]
            boxes.append(_box(view, child, cap, slot))
        elif child["item"] in savings_ids:
            foreign.append(_box(view, child, None, None))
        elif child["item"] == MONEY:
            loose.append(child)
    order = [box for box, _, _, _ in CHECKING]
    boxes.sort(key=lambda b: order.index(b["item"]))
    return {"root": root, "boxes": boxes, "foreign": foreign, "loose": loose}


def _savings(view: InventoryView) -> dict | None:
    root = _account(view, SAVINGS_ITEM)
    if root is None:
        return None
    own = {box: (slot, cap) for box, slot, cap in SAVINGS}
    boxes = []
    for child in _children(view, root["guid"]):
        if child["item"] in own:
            slot, cap = own[child["item"]]
            boxes.append(_box(view, child, cap, slot))
    order = [box for box, _, _ in SAVINGS]
    boxes.sort(key=lambda b: order.index(b["item"]))
    return {"root": root, "boxes": boxes}


def _stash(view: InventoryView) -> dict | None:
    root = _account(view, STORAGE_ITEM)
    if root is None:
        return None
    boxes = [_box(view, c, STASH_BOX_CAP, STASH_MONEY_SLOT) for c in _children(view, root["guid"]) if c["slot"] == BOX_SLOT]
    boxes.sort(key=lambda b: (b["item"] != PREFERRED_STASH_BOX, b["row"]["guid"]))
    return {"root": root, "boxes": boxes}


def _pending(view: InventoryView) -> dict | None:
    root = next((r for r in view.rows if r["list"] == 1 and r["item"] == PENDING_ACCOUNT and r["slot"] == BANKS_SLOT), None)
    if root is None:
        return None
    money = [m for m in _children(view, root["guid"]) if m["item"] == MONEY]
    return {"root": root, "money": money, "value": sum(m["qty"] for m in money)}


def _stack_box(chk: dict) -> dict | None:
    return next((b for b in chk["boxes"] if b["item"] == STACK_BOX), None)


def _checking_numbers(chk: dict) -> dict:
    stack = _stack_box(chk)
    stacks = stack["money"][1:] if stack else []
    own_limit = sum(b["cap"] for b in chk["boxes"])
    spendable = sum(b["first"] for b in chk["boxes"])
    stuck = (sum(b["extra"] for b in chk["boxes"] if b["item"] != STACK_BOX)
             + sum(b["first"] + b["extra"] for b in chk["foreign"]) + sum(m["qty"] for m in chk["loose"]))
    return {"ownLimit": own_limit, "spendable": spendable, "stacks": len(stacks), "stacked": sum(m["qty"] for m in stacks),
            "stuck": stuck, "value": spendable + sum(m["qty"] for m in stacks) + stuck}


def _ledger(doc: JsavDocument) -> tuple[int, dict] | None:
    if not doc.has(SEC_LEDGER):
        return None
    index = doc.index_of(SEC_LEDGER)
    try:
        book = doc.sections[index].json()[SCRIPT_BLOCK][f"$0x{SEC_LEDGER:08x}"][K_BOOK]
    except (KeyError, TypeError, ValueError):
        return None
    return (index, book) if isinstance(book, dict) else None


def _ledger_path(key: str) -> list:
    return [SCRIPT_BLOCK, f"$0x{SEC_LEDGER:08x}", K_BOOK, key]


def view(doc: JsavDocument) -> dict:
    """Everything the bank panel shows, per protagonist."""
    ledger = _ledger(doc)
    queue_ok = bool(ledger) and isinstance(ledger[1].get(LEDGER_PENDING), list)
    out = []
    for character, name in enumerate(CHARACTERS):
        try:
            v = InventoryView(doc, character)
        except EditError as exc:
            out.append({"index": character, "name": name, "error": str(exc)})
            continue
        entry: dict[str, Any] = {"index": character, "name": name, "items": len(v.items),
                                 "itemRoom": max(0, ITEM_LIMIT - ITEM_RESERVE - len(v.items))}
        chk = _checking(v)
        if chk:
            nums = _checking_numbers(chk)
            have = {b["item"] for b in chk["boxes"]}
            tier = max((i for i, (box, _, _, _) in enumerate(CHECKING) if box in have), default=-1)
            entry["checking"] = {
                **nums, "tier": CHECKING[tier][3] if tier >= 0 else "", "tierIndex": tier,
                "boxes": [{"tier": t, "cap": cap, "have": box in have,
                           "amount": next((b["first"] for b in chk["boxes"] if b["item"] == box), 0)}
                          for box, _, cap, t in CHECKING],
                "foreignBoxes": len(chk["foreign"]), "foreignMoney": sum(b["first"] + b["extra"] for b in chk["foreign"]),
                "stackCap": STACK_CAP, "stackSize": STACK_SIZE,
                "maxWithStacks": min(BANK_CEILING, nums["ownLimit"] + STACK_SIZE * STACK_CAP) if _stack_box(chk) else nums["ownLimit"],
                "needsRepair": nums["stuck"] > 0}
            pend = _pending(v)
            if pend is not None:
                chunk = max(1, nums["ownLimit"] // 2)
                entry["pending"] = {"value": pend["value"], "chunk": chunk, "max": min(BANK_CEILING, chunk * PENDING_MAX),
                                    "queue": queue_ok, "entries": _active_count(ledger[1]) if queue_ok else 0}
        sav = _savings(v)
        if sav:
            have = {b["item"] for b in sav["boxes"]}
            entry["savings"] = {"value": sum(b["first"] + b["extra"] for b in sav["boxes"]),
                                "spendable": sum(b["first"] for b in sav["boxes"]),
                                "limit": sum(b["cap"] for b in sav["boxes"]), "fullLimit": sum(c for _, _, c in SAVINGS),
                                "boxes": len(sav["boxes"]), "missing": sum(1 for box, _, _ in SAVINGS if box not in have)}
        st = _stash(v)
        if st:
            entry["stash"] = {"value": sum(b["first"] + b["extra"] for b in st["boxes"]),
                              "boxes": len(st["boxes"]), "emptyBoxes": sum(1 for b in st["boxes"] if not b["money"]),
                              "limit": STASH_BOX_CAP * len(st["boxes"])}
        out.append(entry)
    return {"characters": out, "ledger": bool(ledger), "pendingQueue": queue_ok}


def _active_count(book: dict) -> int:
    return sum(1 for e in book.get(LEDGER_PENDING) or [] if _active(e))


def _active(e: Any) -> bool:
    return isinstance(e, dict) and int(e.get(L_DELTA, 0)) > 0 and int(e.get(L_BALANCE, 0)) == -1


def _placeholder(e: Any) -> bool:
    return isinstance(e, dict) and not e.get(L_ENTRY) and not e.get(L_DELTA) and not e.get(L_BALANCE)


# ------------------------------------------------------------------------------------------------ helpers for edits
class _Stats:
    """The protagonist's money stats, changed through the writer."""

    def __init__(self, doc: JsavDocument, character: int, writer: _Writer) -> None:
        self.writer = writer
        try:
            self.table = StatTable(doc)
        except EditError:
            self.table = None
            return
        owners = self.table.owners
        self.owner = owners.index(OWNER_HASH[character]) if OWNER_HASH[character] in owners else character + 1
        self.mirrored: list[str] = []

    def add(self, base: str, delta: int) -> None:
        if self.table is None or not delta:
            return
        for r in self.table.find(base, owner=self.owner):
            self.table.set(self.writer, r, max(0, int(r["value"]) + delta))
            self.mirrored.append(base)

    def put(self, base: str, value: int) -> None:
        if self.table is None:
            return
        for r in self.table.find(base, owner=self.owner):
            if int(r["value"]) != value:
                self.table.set(self.writer, r, value)
                self.mirrored.append(base)


def _ledger_follow(doc: JsavDocument, writer: _Writer, key: str, new_balance: int, newest_of_protagonists: bool) -> str | None:
    """Bring the account's newest ledger entry in step with a new balance (delta grows by the change)."""
    ledger = _ledger(doc)
    if not ledger:
        return None
    index, book = ledger
    entries = book.get(key) or []
    found = [(i, e) for i, e in enumerate(entries) if isinstance(e, dict) and L_ENTRY in e and L_BALANCE in e
             and (not newest_of_protagonists or int(e.get(L_OWNER, 0)) & M32 in PROTAGONISTS)]
    if not found:
        return None
    i, e = max(found, key=lambda c: int(c[1][L_ENTRY])) if newest_of_protagonists else found[-1]
    if int(e[L_BALANCE]) == new_balance:
        return None
    writer.set(index, _ledger_path(key) + [i, L_DELTA], str(int(e[L_DELTA]) + new_balance - int(e[L_BALANCE])))
    writer.set(index, _ledger_path(key) + [i, L_BALANCE], str(new_balance))
    return "updated"


def _room(view: InventoryView, writer: _Writer, more: int) -> None:
    if len(view.items) + len(writer.added) + more > ITEM_LIMIT - ITEM_RESERVE:
        raise EditError("item_limit", f"{CHARACTERS[view.character]}'s inventory is nearly full ({len(view.items)} "
                                      f"items). STUMF keeps {ITEM_RESERVE} free for the game.")


def _fill(writer: _Writer, boxes: list[dict], amount: int, keep_extra: int | None = None) -> int:
    """Fill each box's first money row in order (up to its capacity) and empty its other money rows (except in the box
    keep_extra, whose other rows are stacks); a box with no money row gets one in its own money slot. Returns what was
    left over."""
    left = amount
    for b in boxes:
        put = min(b["cap"], left)
        left -= put
        if not b["money"]:
            if put:
                guid = writer.add_row(1, b["row"]["guid"], MONEY, b["slot"], put, False)
                b["money"] = [{"guid": guid, "qty": put}]
            continue
        if b["money"][0]["qty"] != put:
            writer.set_column(b["money"][0]["guid"], Q, put)
        if b["item"] != keep_extra:
            for m in b["money"][1:]:
                if m["qty"]:
                    writer.set_column(m["guid"], Q, 0)
    return left


def _new_rows(boxes: list[dict], amount: int) -> int:
    """How many money rows _fill will add for this amount."""
    left, n = amount, 0
    for b in boxes:
        put = min(b["cap"], left)
        left -= put
        n += bool(put and not b["money"])
    return n


def _run(doc: JsavDocument, character: int, body) -> dict:
    snap = _snapshot(doc)
    try:
        v = InventoryView(doc, character)
        writer = _Writer(v)
        stats = _Stats(doc, character, writer)
        result = body(v, writer, stats)
        writer.verify(v)
        InventoryView(doc, character)
    except Exception:
        _restore(doc, snap)
        raise
    result["changed"] = any(a.text != b for a, b in zip(doc.sections, snap))
    result["mirroredStats"] = sorted(set(stats.mirrored))
    return result


def _amount(value: Any) -> int:
    try:
        amount = int(value)
    except (TypeError, ValueError):
        raise EditError("bad_request", "Enter a whole dollar amount.") from None
    if amount < 0:
        raise EditError("out_of_range", "Amounts can't be negative.")
    return amount


# ------------------------------------------------------------------------------------------------ edits
def set_checking(doc: JsavDocument, character: int, amount: Any, *, tier: int | None = None, stacks: bool = False) -> dict:
    """Set checking. tier (0-3) first adds the own boxes up to that tier that the save doesn't have yet (experimental);
    stacks lets the amount go past the boxes' limit in extra $85,000 rows under the Silver box (experimental)."""
    amount = _amount(amount)

    def body(v, writer, stats):
        chk = _checking(v)
        if chk is None:
            raise EditError("account_layout", "This character has no checking account in this save yet.")
        if chk["foreign"] or chk["loose"]:
            raise EditError("needs_repair", "This bank holds money in boxes the game doesn't spend from (left by "
                                            "another editor). Run Repair bank first.")
        before = _checking_numbers(chk)
        added_boxes = []
        if tier is not None:
            if not 0 <= int(tier) < len(CHECKING):
                raise EditError("bad_request", "Unknown bank tier.")
            have = {b["item"] for b in chk["boxes"]}
            for box, slot, cap, name in CHECKING[:int(tier) + 1]:
                if box not in have:
                    _room(v, writer, 2)
                    row = writer.add_row(1, chk["root"]["guid"], box, BOX_SLOT, 1, False)
                    chk["boxes"].append({"row": {"guid": row}, "item": box, "money": [], "others": [], "first": 0,
                                         "extra": 0, "cap": cap, "slot": slot})
                    added_boxes.append(name)
            order = [b for b, _, _, _ in CHECKING]
            chk["boxes"].sort(key=lambda b: order.index(b["item"]))
        if not chk["boxes"]:
            raise EditError("account_layout", "This checking account has no money boxes yet. Raise its tier or earn a "
                                              "little in game first.")
        limit = sum(b["cap"] for b in chk["boxes"])
        stack = _stack_box(chk)
        old_stacks = stack["money"][1:] if stack else []
        if amount > limit:
            if not stacks:
                raise EditError("out_of_range", f"This account holds up to ${limit:,} in its own boxes. Turn on "
                                                "$85,000 stacks (experimental) or raise the tier to go higher.")
            if stack is None:
                raise EditError("account_layout", "Stacks go under the Silver box, which this account doesn't have. "
                                                  "Raise the tier to Silver first.")
            if amount > min(BANK_CEILING, limit + STACK_SIZE * STACK_CAP):
                raise EditError("out_of_range", f"With {STACK_CAP} stacks this account holds up to "
                                                f"${min(BANK_CEILING, limit + STACK_SIZE * STACK_CAP):,}.")
        _room(v, writer, _new_rows(chk["boxes"], amount))
        # own boxes' first rows; the Silver box's other rows are the stacks
        left = _fill(writer, chk["boxes"], amount, keep_extra=STACK_BOX)
        want = -(-left // STACK_SIZE) if left else 0
        if stack is not None and not stack["money"] and left:
            raise EditError("account_layout", "The Silver box needs its own money row before it can hold stacks.")
        for m in old_stacks:
            put = min(STACK_SIZE, left)
            left -= put
            if m["qty"] != put:
                writer.set_column(m["guid"], Q, put)
        new_rows = 0
        if left:
            more = -(-left // STACK_SIZE)
            _room(v, writer, more)
            for _ in range(more):
                put = min(STACK_SIZE, left)
                left -= put
                writer.add_row(1, stack["row"]["guid"], MONEY, STACK_SLOT, put, False)
                new_rows += 1
        new_value = amount
        delta = new_value - (before["spendable"] + before["stacked"])
        stats.add(STAT_BANK, delta)
        stats.add(STAT_COMBINED, delta)
        ledger = _ledger_follow(doc, writer, LEDGER_CHECKING, new_value, True)
        return {"from": before["spendable"] + before["stacked"], "to": amount, "addedBoxes": added_boxes,
                "stacks": max(want, 0), "newStackRows": new_rows, "ledger": ledger,
                "experimental": bool(added_boxes) or amount > limit}

    return _run(doc, character, body)


def repair(doc: JsavDocument, character: int) -> dict:
    """Move money the game doesn't spend (Family Savings boxes left under checking by other editors, loose money rows
    and extra rows in own boxes) into checking's own boxes, up to their limit, and take the empty foreign boxes out.
    Money past the own limit can't be kept in checking; how much is reported (put it in savings or stacks)."""

    def body(v, writer, stats):
        chk = _checking(v)
        if chk is None:
            raise EditError("account_layout", "This character has no checking account in this save yet.")
        before = _checking_numbers(chk)
        if not before["stuck"]:
            return {"moved": 0, "dropped": 0, "removedBoxes": 0, "from": before["spendable"], "to": before["spendable"]}
        if not chk["boxes"]:
            raise EditError("account_layout", "Checking has none of its own boxes to move the money into.")
        limit = sum(b["cap"] for b in chk["boxes"])
        target = min(limit, before["spendable"] + before["stuck"])
        _fill(writer, chk["boxes"], target, keep_extra=STACK_BOX)
        removable = [b for b in chk["foreign"] if not b["others"]]
        loose = list(chk["loose"])
        gone = [b["row"]["guid"] for b in removable] + [m["guid"] for b in removable for m in b["money"]]
        gone += [m["guid"] for m in loose]
        kept = [b for b in chk["foreign"] if b["others"]]
        for b in kept:   # a foreign box with something else under it stays, emptied
            for m in b["money"]:
                if m["qty"]:
                    writer.set_column(m["guid"], Q, 0)
        writer.remove_rows(gone)
        delta = target - before["spendable"]
        stats.add(STAT_BANK, delta)
        stats.add(STAT_COMBINED, delta)
        new_value = target + before["stacked"]
        _ledger_follow(doc, writer, LEDGER_CHECKING, new_value, True)
        return {"moved": before["stuck"], "dropped": before["spendable"] + before["stuck"] - target,
                "removedBoxes": len(removable), "from": before["spendable"], "to": target}

    return _run(doc, character, body)


def set_savings(doc: JsavDocument, character: int, amount: Any) -> dict:
    """Set Family Savings, adding any of its five boxes the save is missing (box row and money row), so it holds up to
    $2,000,000."""
    amount = _amount(amount)

    def body(v, writer, stats):
        sav = _savings(v)
        if sav is None:
            raise EditError("account_layout", "This character has no Family Savings account in this save yet.")
        old = sum(b["first"] + b["extra"] for b in sav["boxes"])
        full = sum(c for _, _, c in SAVINGS) if not sav["boxes"] else sum(b["cap"] for b in sav["boxes"]) + sum(
            c for box, _, c in SAVINGS if box not in {b["item"] for b in sav["boxes"]})
        if amount > full:
            raise EditError("out_of_range", f"Family Savings holds up to ${full:,}.")
        have = {b["item"] for b in sav["boxes"]}
        added = 0
        if amount > sum(b["cap"] for b in sav["boxes"]):
            for box, slot, cap in SAVINGS:
                if box not in have:
                    _room(v, writer, 2)
                    row = writer.add_row(1, sav["root"]["guid"], box, BOX_SLOT, 1, False)
                    sav["boxes"].append({"row": {"guid": row}, "item": box, "money": [], "others": [], "first": 0,
                                         "extra": 0, "cap": cap, "slot": slot})
                    added += 1
            order = [b for b, _, _ in SAVINGS]
            sav["boxes"].sort(key=lambda b: order.index(b["item"]))
        _room(v, writer, _new_rows(sav["boxes"], amount))
        _fill(writer, sav["boxes"], amount)
        stats.put(STAT_SAVINGS, amount)
        ledger = _ledger_follow(doc, writer, LEDGER_SAVINGS, amount, False)
        return {"from": old, "to": amount, "addedBoxes": added, "ledger": ledger}

    return _run(doc, character, body)


def set_stash(doc: JsavDocument, character: int, amount: Any) -> dict:
    """Set the safehouse stash, giving empty stash boxes a money row so every box can hold its $20,000."""
    amount = _amount(amount)

    def body(v, writer, stats):
        st = _stash(v)
        if st is None or not st["boxes"]:
            raise EditError("account_layout", "This character has no safehouse stash in this save yet.")
        old = sum(b["first"] + b["extra"] for b in st["boxes"])
        for b in st["boxes"]:
            b["cap"] = max(STASH_BOX_CAP, b["first"])
        limit = sum(b["cap"] for b in st["boxes"])
        if amount > limit:
            raise EditError("out_of_range", f"This stash holds up to ${limit:,} ({len(st['boxes'])} boxes).")
        added = _new_rows(st["boxes"], amount)
        _room(v, writer, added)
        _fill(writer, st["boxes"], amount)
        delta = amount - old
        stats.put(STAT_STASH, amount)
        stats.add(STAT_COMBINED, delta)
        return {"from": old, "to": amount, "addedRows": added}

    return _run(doc, character, body)


def _chunks(amount: int, size: int) -> list[int]:
    if amount <= 0:
        return []
    step = max(1, size, -(-amount // PENDING_MAX))
    n = -(-amount // step)
    return [step] * (n - 1) + [amount - step * (n - 1)]


def _entry_token(entry_id: int, owner: int, delta: int, uid: str) -> str:
    return ('{"$0x9d8e7980":%d,"$0x6d0bd92f":%d,"$0xf0e40798":{"$data":"0x00000000"},'
            '"$0x37f7ebed":{"$data":"0x00000000"},"$0xd876c338":{"$data":"0x00000000"},'
            '"$0xcfcdc72c":0,"$0x706a1287":0,"$0xa662d8be":%d,"$0x818f6f6d":-1,"$0x1d8ea5ae":{"$data":"%s"}}'
            % (entry_id, owner, delta, uid))


ZERO_ENTRY = ('{"$0x9d8e7980":0,"$0x6d0bd92f":0,"$0xf0e40798":{"$data":"0x00000000"},'
              '"$0x37f7ebed":{"$data":"0x00000000"},"$0xd876c338":{"$data":"0x00000000"},'
              '"$0xcfcdc72c":0,"$0x706a1287":0,"$0xa662d8be":0,"$0x818f6f6d":0,"$0x1d8ea5ae":{"$data":""}}')


def set_pending(doc: JsavDocument, character: int, amount: Any) -> dict:
    """Queue money as BuckMe pending deposits (experimental): the pending account's money row and the ledger's pending
    queue, in chunks of up to half the checking limit (at most 100 of them). The game pays queued money into checking."""
    amount = _amount(amount)

    def body(v, writer, stats):
        chk = _checking(v)
        pend = _pending(v)
        if chk is None or pend is None:
            raise EditError("account_layout", "This save has no BuckMe pending account for this character yet.")
        ledger = _ledger(doc)
        if not ledger or not isinstance(ledger[1].get(LEDGER_PENDING), list):
            raise EditError("account_layout", "This save's bank ledger has no pending queue, so pending money couldn't "
                                              "clear. Nothing was changed.")
        index, book = ledger
        chunk = max(1, _checking_numbers(chk)["ownLimit"] // 2)
        cap = min(BANK_CEILING, chunk * PENDING_MAX)
        if amount > cap:
            raise EditError("out_of_range", f"Pending deposits go up to ${cap:,} here ({PENDING_MAX} deposits of up to "
                                            f"${chunk:,}, half the checking limit).")
        old = pend["value"]
        if pend["money"]:
            if pend["money"][0]["qty"] != amount:
                writer.set_column(pend["money"][0]["guid"], Q, amount)
            for m in pend["money"][1:]:
                if m["qty"]:
                    writer.set_column(m["guid"], Q, 0)
        elif amount:
            _room(v, writer, 1)
            writer.add_row(1, pend["root"]["guid"], MONEY, PENDING_SLOT, amount, False)
        queue = book[LEDGER_PENDING]
        text = doc.text(index)
        a0, _ = _array_span(text, _ledger_path(LEDGER_PENDING))
        raw = [text[s0:e0] for s0, e0 in _element_spans(text, a0)]
        done = [r for r, e in zip(raw, queue) if not _active(e) and not _placeholder(e)]
        if amount == 0:
            keep = done[-PENDING_MAX:]
            tokens = list(keep) or [ZERO_ENTRY]
            entries = 0
        else:
            chunks = _chunks(amount, chunk)
            keep = done[-(PENDING_MAX - len(chunks)):] if len(chunks) < PENDING_MAX else []
            ids = [int(e.get(L_ENTRY, 0)) for k in (LEDGER_CHECKING, LEDGER_SAVINGS, LEDGER_PENDING)
                   for e in book.get(k) or [] if isinstance(e, dict)]
            next_id = max(ids, default=0) + 1
            newest = [e for e in book.get(LEDGER_CHECKING) or [] if isinstance(e, dict) and L_ENTRY in e]
            owner = int(max(newest, key=lambda e: int(e[L_ENTRY]))[L_OWNER]) if newest else PROTAGONISTS[0]
            tokens = list(keep)
            for k, part in enumerate(chunks):
                uid = str(uuid.uuid5(uuid.NAMESPACE_OID, f"stumf:pending:{next_id + k}:{part}:{k}"))
                tokens.append(_entry_token(next_id + k, owner, part, uid))
            entries = len(chunks)
        writer.set(index, _ledger_path(LEDGER_PENDING), "[" + ",".join(tokens) + "]")
        stats.add(STAT_BANK, amount - old)
        stats.add(STAT_COMBINED, amount - old)
        return {"from": old, "to": amount, "entries": entries, "chunk": chunk, "experimental": True}

    return _run(doc, character, body)
