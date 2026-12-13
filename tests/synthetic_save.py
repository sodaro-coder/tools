"""Synthetic GTA VI saves for tests. Nothing here comes from a real save or from the game's real keys."""
from __future__ import annotations

import json
import os
import struct

from xboxlab.save import container
from xboxlab.save.container import SaveKeys
from xboxlab.save.names import joaat

CODE = "$0x7a47cb05"


def test_keys() -> SaveKeys:
    rnd = bytes(range(1, 33))
    return SaveKeys(rnd, bytes(range(100, 116)), tuple(0x11111111 * (i + 1) for i in range(8)),
                    tuple(0x01020304 + i for i in range(8)))


def stats_section() -> bytes:
    bases = [joaat("moneyownednowpocket"), joaat("moneyownednow"), joaat("accuracy"), joaat("moneyownednowbank"),
             joaat("moneyownednowsavings")]
    owners = [0x1, 0x2, 0x3]
    body = {
        "$0x97232209": {"$0x92f37a48": [0, 0, 1, 1, 3, 4], "$0x4d20ff5b": [0, 0, 0, 0, 0, 0],
                        "$0x46be9d78": [1, 2, 1, 2, 1, 1], "$0x450ce2f0": [1500, 300, 6500, 900, 5000, 2000]},
        "$0x0d49085d": {"$0x92f37a48": [2], "$0x4d20ff5b": [0], "$0x46be9d78": [1], "$0x450ce2f0": ["@F1@"]},
        "$0x50983a95": bases, "$0x592f1d24": [0], "$0xe93457ea": owners,
    }
    text = json.dumps({CODE: {"$0x0635cbd9": body}}, separators=(",", ":"))
    return text.replace('"@F1@"', "32.670002").encode()


def inventory_section() -> bytes:
    def inv(cash: int, ammo: int, bank: bool) -> dict:
        rows = [  # (guid, parent guid, item, slot, qty)
            (10, 10, joaat("character"), joaat("slotid_character_0"), 1),
            (11, 10, joaat("wallet"), joaat("slotid_wallet"), 1),
            (12, 11, joaat("currency_container_wallet"), joaat("slotid_currency_cash_container"), 1),
            (13, 12, joaat("currency_cash"), joaat("slotid_currency_cash_20000"), cash),
            (14, 10, joaat("ammo_pistol"), joaat("slotid_ammo"), ammo),
        ]
        if bank:
            rows += [
                (20, 10, joaat("bank_checking"), joaat("slotid_banks"), 1),
                (21, 20, 0x26457C8E, joaat("slotid_currency_cash_container"), 1),
                (22, 21, joaat("currency_cash"), 0x006854CF, 5000),
                (23, 20, 0x33894998, joaat("slotid_currency_cash_container"), 1),
                (24, 23, joaat("currency_cash"), 0x81CC2559, 0),
                (30, 10, joaat("bank_savings"), joaat("slotid_banks"), 1),
                (31, 30, 0xCFEFDCF1, joaat("slotid_currency_cash_container"), 1),
                (32, 31, joaat("currency_cash"), joaat("slotid_currency_cash_5000"), 2000),
                (40, 10, joaat("property_storage"), joaat("slotid_storage"), 1),
                (41, 40, 0xF03AF3B9, joaat("slotid_currency_cash_container"), 1),
                (42, 41, joaat("currency_cash"), joaat("slotid_currency_cash_20000"), 700),
            ]
        parents = sorted({r[1] for r in rows})
        return {"$0xfc8f2620": {"$0xb4bfeab1": [r[0] for r in rows],
                                "$0xc5730137": [parents.index(r[1]) for r in rows],
                                "$0xbe8e255c": [r[2] for r in rows], "$0x12ae4287": [r[3] for r in rows],
                                "$0xe3fead7a": [r[4] for r in rows], "$0x63b44f39": [False] * len(rows)},
                "$0xd558e4da": parents, "$0xabb1e011": [(i << 4) | 1 for i in range(len(rows))]}

    return json.dumps({CODE: {"$0xd3f59a5e": {"$0x789bdd41": [inv(1500, 48, True), inv(300, 120, False)]}}},
                      separators=(",", ":")).encode()


def ledger_section() -> bytes:
    def entry(eid, owner, delta, balance):
        return {"$0x9d8e7980": eid, "$0x6d0bd92f": owner, "$0xa662d8be": delta, "$0x818f6f6d": balance}
    book = {"$0x1e1e8a08": [entry(1, 0xC0000002, 3000, 3000), entry(2, 0xC0000003, 2000, 5000)],
            "$0xf4a14422": [entry(3, 0xC0000002, 2000, 2000)]}
    return json.dumps({"$0x24d043f2": {"$0x6296c122": {"$0x45a134ec": book}}}, separators=(",", ":")).encode()


def other_section() -> bytes:
    return json.dumps({"$0x12345678": {"$0x9abcdef0": True, "$0x0bad0bad": [1, 2, 3]}}, separators=(",", ":")).encode()


def jsav() -> bytes:
    sections = [(0x0635CBD9, stats_section()), (0xD3F59A5E, inventory_section()), (0x12345678, other_section()),
                (0x6296C122, ledger_section())]
    count = len(sections)
    head = bytearray(b"JSAV" + struct.pack("<3I", 3, 2, 2) + bytes(20 * count))
    head += b'{"CodeSaveBlocks":['
    entries = []
    body = bytearray(head)
    for i, (h, text) in enumerate(sections):
        entries.append((h, 1, 0, len(body), len(text)))
        body += text
        if i == 0:
            body += b","
        elif i == 1:
            body += b'],"ScriptSaveBlocks":['
        elif i == 2:
            body += b","
    body += b"]}"
    for i, e in enumerate(entries):
        struct.pack_into("<5I", body, 16 + 20 * i, *e)
    body += bytes(2 + (-(len(body) + 2)) % 16)
    return bytes(body)


def asav(version: int = container.XBOX, keys: SaveKeys | None = None) -> bytes:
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
    data = jsav()
    packed = container.lz4_compress(data)
    struct.pack_into("<II", header, 0x18, container.HEADER_SIZE + len(packed), container.HEADER_SIZE + len(data))
    pad = 16 - len(packed) % 16
    from xboxlab.save.crypto import aes_ctr
    cipher = aes_ctr(keys.key, keys.counter, packed + bytes([pad]) * pad)
    return container._seal(header, cipher, keys)


def random_blob(n: int) -> bytes:
    return os.urandom(n)
