"""Vehicle records (section 0x7e56d644): read, build and change the packed bytes the game keeps for each car.

A record is {id, version 1, crc, bytes}: crc is the zlib CRC-32 of bytes, and bytes is a char_array. The bytes:
    u32 total length, u32 0, u32 10, u32 1, u32 spec, u32 model, u16 record number (nonzero in every game record),
    then TLVs {u32 tag 1-9, u32 length, u32 flag, data}: tag 1 is the parts (u32 word count, then that many u32 part
    words), tag 7 the plate (8 bytes); a record of a car parked in a garage holds just those two (the garage form),
    one out on the street has tags 2-9 too. The record ends with {0xffffffff, u32 footer, u32 0}.
Plates: A-Z and 0-9 in 8 positions; the state emblem covers positions 4 and 5, so the game lays a plate out as up to 3
characters, 2 blanks and up to 3 characters ("EN4  76T"), a short right half ending at position 8. 7 or 8 characters
with no space are one block ending at position 8. "BOB  RU" is the game's placeholder for "no plate".
"""
from __future__ import annotations

import re
import struct
import zlib
from dataclasses import dataclass, field

from .jsav import EditError

M32 = 0xFFFFFFFF
SEC_VEHICLES = 0x7E56D644
K_RECORDS, K_REC_ID, K_REC_VER, K_REC_CRC, K_REC_BYTES = "$0x74b31be3", "$0x1b60404d", "$0x68c27e33", "$0x5405a4f4", "$0x08ccb621"
END = 0xFFFFFFFF
PARTS_TAG, PLATE_TAG, PLATE_LEN = 1, 7, 8
PLACEHOLDER = b"BOB  RU"
DEFAULT_PLATE = "STU  MFS"
DEFAULT_FOOTER = 2
FUEL_TAG, DIRT_TAG, DAMAGE_TAGS = 5, 6, (2, 3, 4, 8, 9)
DIRT_DEFINITION = 0x947EC73D  # joaat("default_veh_dirt_definition")
# damage tags as the game writes them for a repaired (or never damaged) car: an empty deformation list, empty counts
REPAIRED = {2: struct.pack("<IIII", 0x10, 0, 0, 0), 3: bytes(4), 4: bytes(4), 8: bytes(4), 9: bytes(4)}
PLATE_CHARS = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789")


@dataclass
class Record:
    """A parsed record. tlvs keeps every TLV after the header in order: (tag, flag, data)."""
    spec: int
    model: int
    number: int
    tlvs: list[tuple[int, int, bytes]]
    footer: int
    head: bytes = field(default=b"", repr=False)

    @property
    def words(self) -> list[int]:
        for tag, _, data in self.tlvs:
            if tag == PARTS_TAG:
                count = struct.unpack_from("<I", data, 0)[0]
                return list(struct.unpack_from("<%dI" % count, data, 4))
        return []

    def with_words(self, words: list[int]) -> "Record":
        data = struct.pack("<I%dI" % len(words), len(words), *[w & M32 for w in words])
        tlvs = [(t, f, data if t == PARTS_TAG else d) for t, f, d in self.tlvs]
        return Record(self.spec, self.model, self.number, tlvs, self.footer, self.head)

    @property
    def plate(self) -> bytes | None:
        for tag, _, data in self.tlvs:
            if tag == PLATE_TAG:
                return data
        return None

    def with_plate(self, plate: bytes) -> "Record":
        if len(plate) != PLATE_LEN:
            raise EditError("bad_plate", "A plate is 8 positions.")
        if self.plate is None:
            raise EditError("read_only", "This car's record holds no plate.")
        tlvs = [(t, f, plate if t == PLATE_TAG else d) for t, f, d in self.tlvs]
        return Record(self.spec, self.model, self.number, tlvs, self.footer, self.head)

    @property
    def garage_form(self) -> bool:
        return [t for t, _, _ in self.tlvs] == [PARTS_TAG, PLATE_TAG]

    def _tag(self, tag: int) -> bytes | None:
        return next((d for t, _, d in self.tlvs if t == tag), None)

    @property
    def condition(self) -> dict | None:
        """A car out in the world (the street form) carries its fuel (tag 5's first float, 0 to 1), dirt (tag 6: the
        dirt definition and a float) and damage (tags 2, 3, 4, 8, 9). A parked car's garage form has none: None."""
        if self.garage_form:
            return None
        fuel = self._tag(FUEL_TAG)
        dirt = self._tag(DIRT_TAG)
        out = {"fuel": None, "dirt": None, "damaged": False}
        if fuel is not None and len(fuel) >= 4:
            out["fuel"] = round(struct.unpack_from("<f", fuel, 0)[0], 3)
        if dirt is not None and len(dirt) == 12 and struct.unpack_from("<I", dirt, 0)[0] == DIRT_DEFINITION:
            out["dirt"] = round(struct.unpack_from("<f", dirt, 8)[0], 3)
        for tag in DAMAGE_TAGS:
            data = self._tag(tag)
            if data is not None and data not in (REPAIRED[tag], bytes(len(REPAIRED[tag]))):
                out["damaged"] = True
        return out

    def restored(self, repair: bool, refuel: bool, clean: bool) -> "Record":
        """Repair (damage tags written as the game's own repair writes them), refuel (fuel 1.0) and clean (dirt 0.0).
        Every other byte stays."""
        if self.condition is None:
            raise EditError("read_only", "A parked car's record holds no fuel, dirt or damage.")
        tlvs = []
        for tag, flag, data in self.tlvs:
            if repair and tag in DAMAGE_TAGS:
                data = REPAIRED[tag]
            elif refuel and tag == FUEL_TAG and len(data) >= 4:
                data = struct.pack("<f", 1.0) + data[4:]
            elif clean and tag == DIRT_TAG and len(data) == 12 and struct.unpack_from("<I", data, 0)[0] == DIRT_DEFINITION:
                data = data[:8] + struct.pack("<f", 0.0)
            tlvs.append((tag, flag, data))
        return Record(self.spec, self.model, self.number, tlvs, self.footer, self.head)

    def to_bytes(self) -> bytes:
        body = bytearray()
        for tag, flag, data in self.tlvs:
            body += struct.pack("<III", tag, len(data), flag) + data
        total = 26 + len(body) + 12
        out = bytearray(struct.pack("<IIIIII", total, 0, 10, 1, self.spec & M32, self.model & M32))
        out += struct.pack("<H", self.number & 0xFFFF)
        out += body
        out += struct.pack("<III", END, self.footer & M32, 0)
        return bytes(out)


def parse(raw: bytes) -> Record:
    """Parse record bytes; EditError('record_layout') when they aren't shaped as the game writes them."""
    try:
        total, z, ten, one, spec, model = struct.unpack_from("<IIIIII", raw, 0)
        number = struct.unpack_from("<H", raw, 24)[0]
        if total != len(raw) or z != 0 or ten != 10 or one != 1:
            raise ValueError
        i, tlvs = 26, []
        while True:
            tag, length, flag = struct.unpack_from("<III", raw, i)
            if tag == END:
                if i + 12 != len(raw) or flag != 0:
                    raise ValueError
                return Record(spec, model, number, tlvs, length, raw[:26])
            if not 1 <= tag <= 9 or i + 12 + length > len(raw):
                raise ValueError
            data = raw[i + 12:i + 12 + length]
            if tag == PARTS_TAG:
                count = struct.unpack_from("<I", data, 0)[0]
                if 4 + 4 * count != length:
                    raise ValueError
            tlvs.append((tag, flag, data))
            i += 12 + length
    except (struct.error, ValueError):
        raise EditError("record_layout", "A vehicle record isn't laid out the way the game writes it.") from None


def build(spec: int, model: int, words: list[int], plate: bytes, number: int, footer: int = DEFAULT_FOOTER) -> Record:
    """A garage-form record: the parts and the plate, as the game writes a car it parks."""
    data = struct.pack("<I%dI" % len(words), len(words), *[w & M32 for w in words])
    return Record(spec, model, number, [(PARTS_TAG, 0, data), (PLATE_TAG, 0, plate)], footer)


def record_bytes(rec: dict) -> bytes | None:
    """The bytes of a record object when it is {id, version 1, crc, bytes} with a matching CRC-32, else None."""
    if not isinstance(rec, dict) or rec.get(K_REC_VER) != 1:
        return None
    node = rec.get(K_REC_BYTES)
    if not isinstance(node, dict) or not isinstance(node.get("$data"), list):
        return None
    try:
        raw = bytes(int(c) & 0xFF for c in node["$data"])
    except (TypeError, ValueError):
        return None
    return raw if zlib.crc32(raw) & M32 == int(rec.get(K_REC_CRC, -1)) & M32 else None


def token(record_id: int, raw: bytes, signed_crc: bool = False) -> str:
    """The JSON text of a record object, keys in the game's order. A new record is written with its id and CRC
    unsigned; a changed one keeps the sign its CRC had (game-written saves hold both)."""
    data = ",".join(str(b) for b in raw)
    crc = zlib.crc32(raw) & M32
    return ('{"%s":%d,"%s":1,"%s":%d,"%s":{"$content":"char_array","$data":[%s]}}'
            % (K_REC_ID, record_id, K_REC_VER, K_REC_CRC, _s32(crc) if signed_crc else crc, K_REC_BYTES, data))


def _s32(v: int) -> int:
    v &= M32
    return v - (1 << 32) if v & 0x80000000 else v


def number_for(record_id: int, taken: set[int]) -> int:
    """A nonzero 16-bit record number no record of the save has: the record id's halves XORed, or the next free one."""
    n = ((record_id >> 16) ^ record_id) & 0xFFFF or 1
    while n in taken or n == 0:
        n = (n * 40503 + 1) & 0xFFFF
    taken.add(n)
    return n


# ------------------------------------------------------------------------------------------------ plates
def plate_bytes(text: str) -> bytes:
    """Lay a plate out the game's way. Accepts "ABC DEF", "ABC  DEF", up to 6 characters ("ABCDEF": split before
    the last 3) or a block of 7 or 8 ("PARTYGRL")."""
    if not isinstance(text, str):
        raise EditError("bad_plate", "A plate is text.")
    t = text.strip().upper()
    if any(c not in PLATE_CHARS and c != " " for c in t):
        raise EditError("plate_characters", "Plates use A-Z and 0-9 only.")
    groups = t.split()
    if len(groups) == 1:
        g = groups[0]
        if len(g) in (7, 8):
            return g.rjust(8).encode()
        if len(g) < 4:
            raise EditError("bad_plate", "Put at least one character on each side of the state emblem.")
        groups = [g[:-3], g[-3:]]
    if len(groups) != 2:
        raise EditError("bad_plate", "A plate has a left and a right half.")
    left, right = groups
    if not 1 <= len(left) <= 3 or not 1 <= len(right) <= 3:
        raise EditError("plate_too_long", "Up to 3 characters fit on each side of the state emblem.")
    raw = (left.ljust(3) + "  " + right.rjust(3)).encode()
    if raw.replace(b" ", b"") == PLACEHOLDER.replace(b" ", b""):
        raise EditError("bad_plate", "That's the game's placeholder plate.")
    return raw


def plate_text(raw: bytes | None) -> str:
    if raw is None:
        return ""
    s = raw.rstrip(b"\x00").decode("latin-1")
    return re.sub(r" {2,}", "  ", s.strip())


def plate_state(raw: bytes | None) -> str:
    if raw is None:
        return "none"
    if raw.rstrip(b"\x00 ") == PLACEHOLDER.rstrip(b" ") or raw.startswith(PLACEHOLDER):
        return "placeholder"
    return "set"


# ------------------------------------------------------------------------------------------------ share codes
def encode_share(payload: bytes) -> str:
    """A STUMF share code: 'STUMF1-' and base32 of zlib-compressed bytes with a CRC-32 at the end."""
    import base64
    body = zlib.compress(payload, 9)
    body += struct.pack("<I", zlib.crc32(body) & M32)
    return "STUMF1-" + base64.b32encode(body).decode().rstrip("=")


def decode_share(code: str) -> bytes:
    import base64
    code = "".join(code.split())
    if not code.upper().startswith("STUMF1-"):
        raise EditError("bad_share", "That isn't a STUMF share code.")
    b = code[7:].upper()
    try:
        body = base64.b32decode(b + "=" * (-len(b) % 8))
    except ValueError:
        raise EditError("bad_share", "That share code is damaged.") from None
    if len(body) < 5 or zlib.crc32(body[:-4]) & M32 != struct.unpack("<I", body[-4:])[0]:
        raise EditError("bad_share", "That share code is damaged or incomplete.")
    try:
        return zlib.decompress(body[:-4])
    except zlib.error:
        raise EditError("bad_share", "That share code is damaged.") from None
