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
    bases = [joaat("moneyownednowpocket"), joaat("moneyownednow"), joaat("accuracy")]
    owners = [0x1, 0x2, 0x3]
    body = {
        "$0x97232209": {"$0x92f37a48": [0, 0, 1, 1], "$0x4d20ff5b": [0, 0, 0, 0], "$0x46be9d78": [1, 2, 1, 2],
                        "$0x450ce2f0": [1500, 300, 6500, 900]},
        "$0x0d49085d": {"$0x92f37a48": [2], "$0x4d20ff5b": [0], "$0x46be9d78": [1], "$0x450ce2f0": ["@F1@"]},
        "$0x50983a95": bases, "$0x592f1d24": [0], "$0xe93457ea": owners,
    }
    text = json.dumps({CODE: {"$0x0635cbd9": body}}, separators=(",", ":"))
    return text.replace('"@F1@"', "32.670002").encode()


def inventory_section() -> bytes:
    def inv(cash: int, ammo: int) -> dict:
        guids = [10, 11, 12, 13, 14]
        items = [joaat("character"), joaat("wallet"), joaat("currency_container_wallet"), joaat("currency_cash"),
                 joaat("ammo_pistol")]
        slots = [joaat("slotid_character_0"), joaat("slotid_wallet"), joaat("slotid_currency_cash_container"),
                 joaat("slotid_currency_cash_20000"), joaat("slotid_ammo")]
        return {"$0xfc8f2620": {"$0xb4bfeab1": guids, "$0xc5730137": [0, 0, 1, 2, 0], "$0xbe8e255c": items,
                                "$0x12ae4287": slots, "$0xe3fead7a": [1, 1, 1, cash, ammo],
                                "$0x63b44f39": [False] * 5},
                "$0xd558e4da": [10, 11, 12], "$0xabb1e011": [1, 17, 33, 49, 65]}

    return json.dumps({CODE: {"$0xd3f59a5e": {"$0x789bdd41": [inv(1500, 48), inv(300, 120)]}}},
                      separators=(",", ":")).encode()


def other_section() -> bytes:
    return json.dumps({"$0x12345678": {"$0x9abcdef0": True, "$0x0bad0bad": [1, 2, 3]}}, separators=(",", ":")).encode()


def jsav() -> bytes:
    sections = [(0x0635CBD9, stats_section()), (0xD3F59A5E, inventory_section()), (0x12345678, other_section())]
    count = len(sections)
    head = bytearray(b"JSAV" + struct.pack("<3I", 3, 2, 1) + bytes(20 * count))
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
