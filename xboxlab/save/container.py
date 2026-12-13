"""GTA VI story-save container (ASAV) reader and writer.

Layout facts come from public research: the ASAV header, checksum and integrity trailer were documented by
gta6-ps5-to-victory (Noamb15, MIT). This module is STUMF's own implementation of that published format.

    0x000  b"ASAV"
    0x004  u32 version            1 = PS5, 2 = Xbox Series
    0x008  u32 kind               1 = story save
    0x00C  u32 mode               3 = story save
    0x010  u32 flags              0x80 encrypted | 0x100 integrity trailer
    0x014  u32 header size        0x170
    0x018  u32 0x170 + packed (LZ4) length
    0x01C  u32 0x170 + JSAV length
    0x020  u64 save time (Unix seconds, UTC)
    0x028  title, UTF-16LE, 128 code units
    0x128  slot name, ASCII ("SARC0000" .. "SARC0015"; 15 is the Autosave)
    0x150  u32 autosave marker
    0x154  u32 list value
    0x158  f32 completion percentage
    0x15C  u32 slot number
    0x160  u32 header checksum: Jenkins one-at-a-time over signed bytes, seed 0x4BF672ED, this field zeroed
    0x168  u32 logical end (0x170 + ciphertext + 32)
    0x170  AES-256-CTR(PKCS#7(LZ4 block(JSAV)))
    end-32 SHA-256 trailer: an HMAC-SHA256 whose inner/outer pad states are given as resumable SHA-256 states

The four secret values (AES key, counter start, inner and outer state) are never shipped with STUMF. The user supplies
them; they are checked against a one-way fingerprint before use.
"""
from __future__ import annotations

import hashlib
import json
import re
import struct
from dataclasses import dataclass
from datetime import datetime, timezone

from .crypto import aes_ctr

M32 = 0xFFFFFFFF
HEADER_SIZE = 0x170
TRAILER_SIZE = 32
CHECKSUM_SEED = 0x4BF672ED
FLAG_ENCRYPTED, FLAG_INTEGRITY = 0x80, 0x100
PS5, XBOX = 1, 2
PLATFORM_NAMES = {PS5: "PS5", XBOX: "Xbox Series X|S"}
MAX_CONTAINER = 32 * 1024 * 1024
MAX_JSAV = 64 * 1024 * 1024
SLOT_PATTERN = re.compile(r"SARC\d{4}")
AUTOSAVE_SLOT = "SARC0015"
XBOX_HEADER_BLOB_SIZE = 0x128
XBOX_HEADER_BLOB_VERSION = 6
BLOB_DATA, BLOB_HEADER = "Save Game Data", "Save Game Header"

# One-way fingerprint of the correct key values (SHA-256 over a fixed label and the four values). It identifies the
# right values without revealing them; the same derivation is used by other open GTA VI tools, so key files they
# accept are accepted here too.
KEYS_FINGERPRINT = "b988fa760a79070220eefecbf274a5fc549f49d4d983a1d54cb6ac878ec09ebb"
_FINGERPRINT_LABEL = b"save-garage xbox keys v1\0"
KEYS_SOURCE_URL = ("https://raw.githubusercontent.com/alfizari/GTA-6-Save-decrypt/"
                   "ea3b8f4b83cd50c49c253016258994c5e912d7a9/gta6_save_tool.py")
MAX_KEY_FILE = 256 * 1024


class SaveFormatError(Exception):
    """A file that is not, or no longer, a well-formed save. `code` is stable for the UI; the message is English."""

    def __init__(self, code: str, message: str = "") -> None:
        super().__init__(message or code)
        self.code = code


# ------------------------------------------------------------------------------------------------ keys
@dataclass(frozen=True)
class SaveKeys:
    key: bytes
    counter: bytes
    inner: tuple[int, ...]
    outer: tuple[int, ...]

    def fingerprint(self) -> str:
        return hashlib.sha256(_FINGERPRINT_LABEL + self.key + self.counter + struct.pack(">8I", *self.inner)
                              + struct.pack(">8I", *self.outer)).hexdigest()

    def to_json(self) -> str:
        return json.dumps({"key": self.key.hex(), "counter": self.counter.hex(),
                           "inner": [f"{w:08x}" for w in self.inner], "outer": [f"{w:08x}" for w in self.outer],
                           "fingerprint": self.fingerprint()}, indent=1)


def parse_keys(data: bytes | str, verify: bool = True) -> SaveKeys:
    """Read the four values from a STUMF key JSON or a published gta6_save_tool.py (read as text, never executed)."""
    if isinstance(data, bytes):
        if len(data) > MAX_KEY_FILE:
            raise SaveFormatError("keys_invalid", "Key file is larger than 256 KiB.")
        data = data.decode("utf-8", "replace")
    try:
        doc = json.loads(data)
    except ValueError:
        doc = None
    try:
        if isinstance(doc, dict):
            keys = SaveKeys(bytes.fromhex(doc["key"]), bytes.fromhex(doc["counter"]),
                            tuple(int(w, 16) for w in doc["inner"]), tuple(int(w, 16) for w in doc["outer"]))
        else:
            def hex_constant(name: str) -> bytes:
                found = re.search(rf'^{name}\s*=\s*bytes\.fromhex\(\s*["\']([0-9a-fA-F]+)["\']\s*\)', data, re.M)
                return bytes.fromhex(found.group(1))  # type: ignore[union-attr]

            def word_tuple(name: str) -> tuple[int, ...]:
                found = re.search(rf"^{name}\s*=\s*[\(\[]([^\)\]]*)[\)\]]", data, re.M)
                return tuple(int(w, 16) for w in re.findall(r"0[xX][0-9a-fA-F]{1,8}\b", found.group(1)))  # type: ignore[union-attr]

            keys = SaveKeys(hex_constant("SAVE_KEY"), hex_constant("INITIAL_COUNTER"),
                            word_tuple("INNER_STATE"), word_tuple("OUTER_STATE"))
    except (AttributeError, KeyError, TypeError, ValueError):
        raise SaveFormatError("keys_invalid", "No GTA VI save key values were found in that file.") from None
    if len(keys.key) != 32 or len(keys.counter) != 16 or len(keys.inner) != 8 or len(keys.outer) != 8:
        raise SaveFormatError("keys_invalid", "Key values have the wrong sizes.")
    if verify and keys.fingerprint() != KEYS_FINGERPRINT:
        raise SaveFormatError("keys_wrong", "These are not the values GTA VI uses for its saves.")
    return keys


# ------------------------------------------------------------------------------------------------ hashing
def joaat_signed(data: bytes, seed: int = CHECKSUM_SEED) -> int:
    """Jenkins one-at-a-time where bytes above 0x7F count as negative (the game's own variant)."""
    x = seed
    for byte in data:
        x = (x + (byte - 256 if byte > 127 else byte)) & M32
        x = (x + (x << 10)) & M32
        x ^= x >> 6
    x = (x + (x << 3)) & M32
    x ^= x >> 11
    return (x + (x << 15)) & M32


def header_checksum(header: bytes) -> int:
    buf = bytearray(header[:HEADER_SIZE])
    buf[0x160:0x164] = b"\0\0\0\0"
    return joaat_signed(bytes(buf))


_K = (
    0x428A2F98, 0x71374491, 0xB5C0FBCF, 0xE9B5DBA5, 0x3956C25B, 0x59F111F1, 0x923F82A4, 0xAB1C5ED5,
    0xD807AA98, 0x12835B01, 0x243185BE, 0x550C7DC3, 0x72BE5D74, 0x80DEB1FE, 0x9BDC06A7, 0xC19BF174,
    0xE49B69C1, 0xEFBE4786, 0x0FC19DC6, 0x240CA1CC, 0x2DE92C6F, 0x4A7484AA, 0x5CB0A9DC, 0x76F988DA,
    0x983E5152, 0xA831C66D, 0xB00327C8, 0xBF597FC7, 0xC6E00BF3, 0xD5A79147, 0x06CA6351, 0x14292967,
    0x27B70A85, 0x2E1B2138, 0x4D2C6DFC, 0x53380D13, 0x650A7354, 0x766A0ABB, 0x81C2C92E, 0x92722C85,
    0xA2BFE8A1, 0xA81A664B, 0xC24B8B70, 0xC76C51A3, 0xD192E819, 0xD6990624, 0xF40E3585, 0x106AA070,
    0x19A4C116, 0x1E376C08, 0x2748774C, 0x34B0BCB5, 0x391C0CB3, 0x4ED8AA4A, 0x5B9CCA4F, 0x682E6FF3,
    0x748F82EE, 0x78A5636F, 0x84C87814, 0x8CC70208, 0x90BEFFFA, 0xA4506CEB, 0xBEF9A3F7, 0xC67178F2,
)


def _compress(state: tuple[int, ...], data: bytes) -> tuple[int, ...]:
    """FIPS 180-4 SHA-256 compression over whole 64-byte blocks, starting from an arbitrary state."""
    h0, h1, h2, h3, h4, h5, h6, h7 = state
    unpack = struct.Struct(">16I").unpack_from
    k = _K
    for offset in range(0, len(data), 64):
        w = list(unpack(data, offset))
        for i in range(16, 64):
            a, b = w[i - 15], w[i - 2]
            s0 = ((a >> 7) | (a << 25)) ^ ((a >> 18) | (a << 14)) ^ (a >> 3)
            s1 = ((b >> 17) | (b << 15)) ^ ((b >> 19) | (b << 13)) ^ (b >> 10)
            w.append((w[i - 16] + s0 + w[i - 7] + s1) & M32)
        a, b, c, d, e, f, g, h = h0, h1, h2, h3, h4, h5, h6, h7
        for i in range(64):
            t1 = (h + (((e >> 6) | (e << 26)) ^ ((e >> 11) | (e << 21)) ^ ((e >> 25) | (e << 7)))
                  + (g ^ (e & (f ^ g))) + k[i] + w[i])
            t2 = (((a >> 2) | (a << 30)) ^ ((a >> 13) | (a << 19)) ^ ((a >> 22) | (a << 10))) + ((a & b) | (c & (a | b)))
            h, g, f, e, d, c, b, a = g, f, e, (d + t1) & M32, c, b, a, (t1 + t2) & M32
        h0, h1, h2, h3 = (h0 + a) & M32, (h1 + b) & M32, (h2 + c) & M32, (h3 + d) & M32
        h4, h5, h6, h7 = (h4 + e) & M32, (h5 + f) & M32, (h6 + g) & M32, (h7 + h) & M32
    return h0, h1, h2, h3, h4, h5, h6, h7


def _sha256_after_first_block(state: tuple[int, ...], message: bytes) -> bytes:
    """SHA-256 digest of (unknown 64-byte block that produced `state`) + message."""
    total_bits = (64 + len(message)) * 8
    padded = message + b"\x80" + b"\0" * ((55 - (64 + len(message))) % 64) + struct.pack(">Q", total_bits)
    return struct.pack(">8I", *_compress(state, padded))


def integrity_trailer(keys: SaveKeys, covered: bytes) -> bytes:
    return _sha256_after_first_block(keys.outer, _sha256_after_first_block(keys.inner, covered))


# ------------------------------------------------------------------------------------------------ LZ4 block
def lz4_decompress(src: bytes, limit: int) -> bytes:
    out = bytearray()
    i, n = 0, len(src)
    try:
        while i < n:
            token = src[i]
            i += 1
            literal = token >> 4
            if literal == 15:
                while True:
                    extra = src[i]
                    i += 1
                    literal += extra
                    if extra != 255:
                        break
            if i + literal > n or len(out) + literal > limit:
                raise SaveFormatError("lz4_invalid", "Literal run is out of bounds.")
            out += src[i:i + literal]
            i += literal
            if i >= n:
                break
            distance = src[i] | (src[i + 1] << 8)
            i += 2
            length = token & 15
            if length == 15:
                while True:
                    extra = src[i]
                    i += 1
                    length += extra
                    if extra != 255:
                        break
            length += 4
            if distance == 0 or distance > len(out) or len(out) + length > limit:
                raise SaveFormatError("lz4_invalid", "Match reference is out of bounds.")
            start = len(out) - distance
            if distance >= length:
                out += out[start:start + length]
            else:
                pattern = bytes(out[start:])
                reps, rest = divmod(length, distance)
                out += pattern * reps + pattern[:rest]
    except IndexError:
        raise SaveFormatError("lz4_invalid", "Compressed block ends mid-sequence.") from None
    return bytes(out)


def _write_length(out: bytearray, value: int) -> None:
    while value >= 255:
        out.append(255)
        value -= 255
    out.append(value)


def lz4_compress(src: bytes) -> bytes:
    """Greedy LZ4 block compressor with skip acceleration; produces any valid block (the game accepts any)."""
    n = len(src)
    out = bytearray()
    anchor = pos = 0
    match_limit = n - 12
    end_limit = n - 5
    table: dict[bytes, int] = {}
    misses = 0
    while pos < match_limit:
        key = src[pos:pos + 4]
        candidate = table.get(key)
        table[key] = pos
        if candidate is None or pos - candidate > 0xFFFF:
            misses += 1
            pos += 1 + (misses >> 6)  # skip faster through incompressible stretches
            continue
        misses = 0
        length = 4
        cap = end_limit - pos
        while length + 64 <= cap and src[candidate + length:candidate + length + 64] == src[pos + length:pos + length + 64]:
            length += 64
        while length < cap and src[candidate + length] == src[pos + length]:
            length += 1
        literal = pos - anchor
        out.append((min(literal, 15) << 4) | min(length - 4, 15))
        if literal >= 15:
            _write_length(out, literal - 15)
        out += src[anchor:pos]
        out += struct.pack("<H", pos - candidate)
        if length - 4 >= 15:
            _write_length(out, length - 19)
        pos += length
        anchor = pos
    literal = n - anchor
    out.append(min(literal, 15) << 4)
    if literal >= 15:
        _write_length(out, literal - 15)
    out += src[anchor:]
    return bytes(out)


# ------------------------------------------------------------------------------------------------ header
@dataclass(frozen=True)
class Header:
    version: int
    kind: int
    mode: int
    flags: int
    header_size: int
    packed_end: int
    jsav_end: int
    saved_at: int
    title: str
    slot: str
    autosave_marker: int
    list_value: int
    completion: float
    slot_index: int
    checksum: int
    end: int

    @property
    def platform(self) -> str:
        return PLATFORM_NAMES.get(self.version, f"Unknown ({self.version})")

    @property
    def is_autosave(self) -> bool:
        return self.slot == AUTOSAVE_SLOT or self.slot_index == 15

    @property
    def saved_at_iso(self) -> str:
        try:
            return datetime.fromtimestamp(self.saved_at, timezone.utc).isoformat()
        except (OverflowError, OSError, ValueError):
            return ""

    def summary(self) -> dict:
        return {"platform": self.platform, "version": self.version, "title": self.title, "slot": self.slot,
                "slotIndex": self.slot_index, "autosave": self.is_autosave, "completion": round(self.completion, 2),
                "savedAt": self.saved_at_iso, "jsavBytes": self.jsav_end - HEADER_SIZE,
                "encrypted": bool(self.flags & FLAG_ENCRYPTED)}


def parse_header(raw: bytes) -> Header:
    if len(raw) < HEADER_SIZE or raw[:4] != b"ASAV":
        raise SaveFormatError("not_asav", "This is not a GTA VI save container (no ASAV header).")
    version, kind, mode, flags, hsize, packed_end, jsav_end = struct.unpack_from("<7I", raw, 4)
    saved_at = struct.unpack_from("<Q", raw, 0x20)[0]
    title = raw[0x28:0x128].decode("utf-16-le", "replace").split("\0", 1)[0]
    slot = raw[0x128:0x150].split(b"\0", 1)[0].decode("ascii", "replace")
    autosave_marker, list_value = struct.unpack_from("<II", raw, 0x150)
    completion = struct.unpack_from("<f", raw, 0x158)[0]
    slot_index, checksum, _, end = struct.unpack_from("<IIII", raw, 0x15C)
    return Header(version, kind, mode, flags, hsize, packed_end, jsav_end, saved_at, title, slot, autosave_marker,
                  list_value, completion, slot_index, checksum, end)


def check_header(header: Header, raw: bytes, *, sizes: bool = True) -> None:
    if header.version not in PLATFORM_NAMES:
        raise SaveFormatError("unknown_version", f"Unsupported container version {header.version}.")
    if header.kind != 1 or header.mode != 3:
        raise SaveFormatError("not_story", "This container is a settings/profile file, not a Story Mode save.")
    if header.flags & (FLAG_ENCRYPTED | FLAG_INTEGRITY) != FLAG_ENCRYPTED | FLAG_INTEGRITY:
        raise SaveFormatError("unexpected_flags", f"Unexpected container flags 0x{header.flags:x}.")
    if header.header_size != HEADER_SIZE:
        raise SaveFormatError("bad_header", "Unexpected header size.")
    if header_checksum(raw) != header.checksum:
        raise SaveFormatError("bad_checksum", "Header checksum does not match; the file is damaged.")
    if sizes:
        if not (HEADER_SIZE + TRAILER_SIZE <= header.end <= len(raw)) or (header.end - HEADER_SIZE - TRAILER_SIZE) % 16:
            raise SaveFormatError("truncated", "The container is shorter than its header says.")
        if header.jsav_end - HEADER_SIZE > MAX_JSAV:
            raise SaveFormatError("too_big", "Save content is larger than the safety limit.")


# ------------------------------------------------------------------------------------------------ JSAV sanity
def check_jsav(jsav: bytes) -> tuple[int, int]:
    if len(jsav) < 16 or jsav[:4] != b"JSAV":
        raise SaveFormatError("not_jsav", "Decrypted content is not a JSAV document.")
    version, code_blocks, script_blocks = struct.unpack_from("<3I", jsav, 4)
    if version != 3:
        raise SaveFormatError("jsav_version", f"Unsupported JSAV version {version}.")
    count = code_blocks + script_blocks
    if not 0 < count <= 4096 or 16 + 20 * count > len(jsav):
        raise SaveFormatError("jsav_index", "JSAV index is damaged.")
    for i in range(count):
        _, _, _, offset, size = struct.unpack_from("<5I", jsav, 16 + 20 * i)
        if offset < 16 + 20 * count or offset + size > len(jsav):
            raise SaveFormatError("jsav_index", f"Section {i} points outside the document.")
    return code_blocks, script_blocks


# ------------------------------------------------------------------------------------------------ decode / encode
def _pad(data: bytes) -> bytes:
    n = 16 - len(data) % 16
    return data + bytes([n]) * n


def _unpad(data: bytes) -> bytes | None:
    if not data or len(data) % 16:
        return None
    n = data[-1]
    if not 1 <= n <= 16 or data[-n:] != bytes([n]) * n:
        return None
    return data[:-n]


def decode(raw: bytes, keys: SaveKeys, *, verify_trailer: bool = True) -> tuple[bytes, Header]:
    """Return (JSAV bytes, header) after every integrity check the format allows."""
    if len(raw) > MAX_CONTAINER:
        raise SaveFormatError("too_big", "File is larger than any GTA VI save.")
    header = parse_header(raw)
    check_header(header, raw)
    body_end = header.end - TRAILER_SIZE
    if verify_trailer and integrity_trailer(keys, raw[:body_end]) != raw[body_end:header.end]:
        raise SaveFormatError("bad_trailer", "Integrity trailer mismatch: the file is damaged or the keys are wrong.")
    packed = _unpad(aes_ctr(keys.key, keys.counter, raw[HEADER_SIZE:body_end]))
    if packed is None:
        raise SaveFormatError("bad_padding", "Decryption produced invalid padding.")
    if HEADER_SIZE + len(packed) != header.packed_end:
        raise SaveFormatError("size_mismatch", "Packed size disagrees with the header.")
    jsav = lz4_decompress(packed, header.jsav_end - HEADER_SIZE)
    if HEADER_SIZE + len(jsav) != header.jsav_end:
        raise SaveFormatError("size_mismatch", "Unpacked size disagrees with the header.")
    check_jsav(jsav)
    return jsav, header


def _seal(header: bytearray, ciphertext: bytes, keys: SaveKeys) -> bytes:
    struct.pack_into("<I", header, 0x168, HEADER_SIZE + len(ciphertext) + TRAILER_SIZE)
    struct.pack_into("<I", header, 0x160, header_checksum(bytes(header)))
    covered = bytes(header) + ciphertext
    return covered + integrity_trailer(keys, covered)


def encode(jsav: bytes, template: bytes, keys: SaveKeys, *, version: int | None = None) -> bytes:
    """Pack `jsav` into a new container that keeps the template's title, slot, time and percentage.

    The result is decoded again and must reproduce `jsav` byte for byte before it is returned."""
    template_header = parse_header(template)
    check_header(template_header, template, sizes=False)
    check_jsav(jsav)
    target_version = template_header.version if version is None else version
    if target_version not in PLATFORM_NAMES:
        raise SaveFormatError("unknown_version", f"Unsupported container version {target_version}.")
    packed = lz4_compress(jsav)
    header = bytearray(template[:HEADER_SIZE])
    struct.pack_into("<I", header, 4, target_version)
    struct.pack_into("<II", header, 0x18, HEADER_SIZE + len(packed), HEADER_SIZE + len(jsav))
    result = _seal(header, aes_ctr(keys.key, keys.counter, _pad(packed)), keys)
    roundtrip, rheader = decode(result, keys, verify_trailer=False)
    if roundtrip != jsav or rheader.version != target_version:
        raise SaveFormatError("verify_failed", "The rebuilt container did not reproduce the edited save.")
    return result


def convert(raw: bytes, keys: SaveKeys, version: int) -> bytes:
    """Same save for the other platform: ciphertext untouched; version, checksum and trailer rewritten."""
    header = parse_header(raw)
    check_header(header, raw)
    before, _ = decode(raw, keys)
    head = bytearray(raw[:HEADER_SIZE])
    struct.pack_into("<I", head, 4, version)
    result = _seal(head, raw[HEADER_SIZE:header.end - TRAILER_SIZE], keys)
    after, _ = decode(result, keys, verify_trailer=False)
    if after != before:
        raise SaveFormatError("verify_failed", "Platform conversion changed the save content.")
    return result


# ------------------------------------------------------------------------------------------------ Xbox header blob
def _header_blob_chain(blob: bytes | bytearray) -> int:
    value = 0
    for lo, hi in ((0x10, 0x18), (0x24, 0x124), (0x18, 0x1C), (0x1C, 0x20), (0x20, 0x24), (0x08, 0x0C)):
        value = joaat_signed(bytes(blob[lo:hi]), value)
    return value


def xbox_header_blob(container: bytes) -> bytes:
    """The 296-byte "Save Game Header" that accompanies "Save Game Data" in Xbox connected storage."""
    header = parse_header(container)
    check_header(header, container)
    if header.version != XBOX or len(container) != header.end:
        raise SaveFormatError("not_xbox", "A Save Game Header can only be built for an exact Xbox container.")
    blob = bytearray(XBOX_HEADER_BLOB_SIZE)
    struct.pack_into("<III", blob, 0, XBOX_HEADER_BLOB_VERSION, len(container), joaat_signed(container, 0))
    blob[0x10:0x18] = container[0x20:0x28]
    blob[0x18:0x1C] = container[0x154:0x158]
    blob[0x1C:0x24] = container[0x18:0x20]
    blob[0x24:0x124] = container[0x28:0x128]
    struct.pack_into("<I", blob, 0x0C, _header_blob_chain(blob))
    return bytes(blob)


def describe(raw: bytes) -> dict:
    """Identify a file without keys."""
    if raw[:4] == b"ASAV":
        header = parse_header(raw)
        info = header.summary()
        info["kind"] = "asav"
        try:
            check_header(header, raw)
            info["headerOk"] = True
        except SaveFormatError as exc:
            info["headerOk"] = False
            info["problem"] = str(exc)
        return info
    if raw[:4] == b"JSAV":
        check_jsav(raw)
        return {"kind": "jsav", "jsavBytes": len(raw), "encrypted": False}
    raise SaveFormatError("unknown_file", "Not a GTA VI save (expected an ASAV container or a decrypted JSAV).")
