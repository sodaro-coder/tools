"""The decrypted GTA VI story save (JSAV) and safe, byte-preserving edits.

A JSAV is a small binary index followed by JSON text. Each index entry is five little-endian u32 values
(section hash, two flags, offset, size) pointing at one section's JSON text. The game is sensitive to formatting, so
STUMF never re-serialises a section: edits replace exactly one value's characters in place, every touched section is
re-parsed as a check, offsets are recomputed and the document is re-padded the way the game pads it.
"""
from __future__ import annotations

import json
import math
import struct
from dataclasses import dataclass, field
from typing import Any, Iterable

from . import names

CODE_BLOCK = "$0x7a47cb05"
SEC_STATS = 0x0635CBD9
SEC_INVENTORY = 0xD3F59A5E
SEC_LEDGER = 0x6296C122

_decoder = json.JSONDecoder()
_WS = " \t\r\n"


class EditError(Exception):
    def __init__(self, code: str, message: str = "") -> None:
        super().__init__(message or code)
        self.code = code


# ------------------------------------------------------------------------------------------------ JSON span locator
def _skip_ws(text: str, i: int) -> int:
    while i < len(text) and text[i] in _WS:
        i += 1
    return i


def locate(text: str, path: Iterable[str | int]) -> tuple[int, int]:
    """Character span of the value at `path` inside JSON `text` without building the whole tree."""
    i = _skip_ws(text, 0)
    for step in path:
        if isinstance(step, bool) or isinstance(step, int) and step < 0:
            raise EditError("path_missing", f"{step!r} is not a list position.")
        if isinstance(step, int):
            if text[i] != "[":
                raise EditError("path_missing", f"Expected an array at step {step!r}.")
            i = _skip_ws(text, i + 1)
            for _ in range(step):
                if text[i] == "]":
                    raise EditError("path_missing", f"Array index {step} is out of range.")
                _, i = _decoder.raw_decode(text, i)
                i = _skip_ws(text, i)
                if text[i] == ",":
                    i = _skip_ws(text, i + 1)
            if text[i] == "]":
                raise EditError("path_missing", f"Array index {step} is out of range.")
        else:
            if text[i] != "{":
                raise EditError("path_missing", f"Expected an object at key {step!r}.")
            i = _skip_ws(text, i + 1)
            while True:
                if text[i] == "}":
                    raise EditError("path_missing", f"Key {step!r} was not found.")
                key, i = _decoder.raw_decode(text, i)
                i = _skip_ws(text, i)
                if text[i] != ":":
                    raise EditError("bad_json", "Malformed object.")
                i = _skip_ws(text, i + 1)
                if key == step:
                    break
                _, i = _decoder.raw_decode(text, i)
                i = _skip_ws(text, i)
                if text[i] == ",":
                    i = _skip_ws(text, i + 1)
    _, end = _decoder.raw_decode(text, i)
    return i, end


def format_like(old_token: str, value: Any) -> str:
    """Format `value` the way the game wrote the token it replaces."""
    token = old_token.strip()
    if token in ("true", "false"):
        if not isinstance(value, bool):
            raise EditError("type", "This value is a true/false switch.")
        return "true" if value else "false"
    if isinstance(value, bool):
        raise EditError("type", "This value is a number.")
    if not isinstance(value, (int, float)) or (isinstance(value, float) and not math.isfinite(value)):
        raise EditError("type", "Enter a number.")
    if "." in token or "e" in token.lower():
        decimals = len(token.split(".", 1)[1]) if "." in token and "e" not in token.lower() else 6
        return f"{float(value):.{decimals}f}"
    if isinstance(value, float):
        if not value.is_integer():
            raise EditError("type", "This value must be a whole number.")
        value = int(value)
    return str(int(value))


# ------------------------------------------------------------------------------------------------ document
@dataclass
class Section:
    hash: int
    flags: tuple[int, int]
    text: bytes

    @property
    def name(self) -> str:
        return names.name(self.hash, "sections", "keys")

    def json(self) -> Any:
        return json.loads(self.text)


@dataclass
class JsavDocument:
    head: bytes
    sections: list[Section]
    gaps: list[bytes]
    tail: bytes
    code_count: int
    script_count: int
    dirty: set[int] = field(default_factory=set)

    @classmethod
    def parse(cls, data: bytes) -> "JsavDocument":
        if len(data) < 16 or data[:4] != b"JSAV":
            raise EditError("not_jsav", "Not a decrypted GTA VI save.")
        version, code_count, script_count = struct.unpack_from("<3I", data, 4)
        if version != 3:
            raise EditError("jsav_version", f"Unsupported JSAV version {version}.")
        count = code_count + script_count
        if not 0 < count <= 4096 or 16 + 20 * count > len(data):
            raise EditError("jsav_index", "Damaged JSAV index.")
        entries = [struct.unpack_from("<5I", data, 16 + 20 * i) for i in range(count)]
        order = sorted(range(count), key=lambda k: entries[k][3])
        if order != list(range(count)):
            raise EditError("jsav_order", "Sections are not stored in index order.")
        for h, a, b, offset, size in entries:
            if offset < 16 + 20 * count or offset + size > len(data):
                raise EditError("jsav_index", "A section points outside the document.")
        sections = [Section(h, (a, b), bytes(data[o:o + s])) for h, a, b, o, s in entries]
        gaps = [bytes(data[entries[i][3] + entries[i][4]:entries[i + 1][3]]) for i in range(count - 1)]
        last_end = entries[-1][3] + entries[-1][4]
        tail = bytes(data[last_end:]).rstrip(b"\0")
        return cls(bytes(data[:entries[0][3]]), sections, gaps, tail, code_count, script_count)

    # -- access
    def index_of(self, section_hash: int) -> int:
        for i, section in enumerate(self.sections):
            if section.hash == section_hash:
                return i
        raise EditError("section_missing", f"This save has no section 0x{section_hash:08x}.")

    def has(self, section_hash: int) -> bool:
        return any(s.hash == section_hash for s in self.sections)

    def text(self, index: int) -> str:
        return self.sections[index].text.decode("utf-8")

    def read(self, index: int, path: list[str | int]) -> Any:
        text = self.text(index)
        start, end = locate(text, path)
        return json.loads(text[start:end])

    # -- editing
    def set_value(self, index: int, path: list[str | int], value: Any, *, expect: Any = None) -> tuple[Any, Any]:
        """Replace one scalar in place. Returns (old, new). `expect` guards against stale edits.

        The write goes through the batched writer (arsenal._Writer) like every other save edit: it is queued, written,
        the section is parsed again and the value is read back; on any failure the section is left as it was."""
        if isinstance(index, bool) or not isinstance(index, int) or not 0 <= index < len(self.sections):
            raise EditError("section_missing", "That section isn't in this save.")
        path = list(path)
        text = self.text(index)
        start, end = locate(text, path)
        old_token = text[start:end]
        old = json.loads(old_token)
        if isinstance(old, (dict, list)) or old is None or isinstance(old, str):
            raise EditError("not_scalar", "Only numbers and true/false values can be edited here.")
        if expect is not None and old != expect and not (isinstance(old, float) and isinstance(expect, (int, float))
                                                       and abs(old - expect) < 1e-6):
            raise EditError("stale", "The save changed since this value was read; reload and try again.")
        new_token = format_like(old_token, value)
        new = json.loads(new_token)
        from .arsenal import _Writer  # local import: arsenal builds on this module
        before = self.sections[index].text
        try:
            writer = _Writer(None, self)
            writer.set(index, path, new_token)
            writer.verify()
            if self.read(index, path) != new:
                raise EditError("verify_failed", "The value didn't come out as planned, so nothing was changed.")
        except Exception:
            self.sections[index].text = before
            raise
        return old, new

    def validate(self) -> None:
        for i in sorted(self.dirty):
            try:
                json.loads(self.sections[i].text)
            except ValueError as exc:
                raise EditError("bad_json", f"Section {self.sections[i].name} no longer parses: {exc}") from exc

    def to_bytes(self) -> bytes:
        self.validate()
        count = len(self.sections)
        out = bytearray(self.head)
        offsets = []
        for i, section in enumerate(self.sections):
            offsets.append((len(out), len(section.text)))
            out += section.text
            if i < count - 1:
                out += self.gaps[i]
        out += self.tail
        for i, section in enumerate(self.sections):
            struct.pack_into("<5I", out, 16 + 20 * i, section.hash, section.flags[0], section.flags[1], *offsets[i])
        out += bytes(2 + (-(len(out) + 2)) % 16)
        return bytes(out)

    def overview(self) -> list[dict]:
        return [{"index": i, "hash": f"{s.hash:08x}", "name": s.name, "bytes": len(s.text),
                 "kind": "code" if i < self.code_count else "script"} for i, s in enumerate(self.sections)]


# ------------------------------------------------------------------------------------------------ tree browsing
def _array_values(node: Any) -> list | None:
    if isinstance(node, list):
        return node
    if isinstance(node, dict) and isinstance(node.get("$data"), list):
        return node["$data"]
    return None


def browse(doc: JsavDocument, index: int, path: list[str | int], limit: int = 400) -> dict:
    """One level of the JSON tree, with readable names, for the Advanced editor."""
    node = doc.read(index, path) if path else doc.sections[index].json()
    children = []
    if isinstance(node, dict):
        items: Iterable[tuple[Any, Any]] = node.items()
        kind = "object"
        size = len(node)
    elif isinstance(node, list):
        items = enumerate(node)
        kind = "array"
        size = len(node)
    else:
        return {"kind": "scalar", "value": node, "path": path}
    for n, (key, value) in enumerate(items):
        if n >= limit:
            break
        entry: dict[str, Any] = {"key": key, "name": names.key_name(key) if isinstance(key, str) else f"[{key}]"}
        if isinstance(value, dict):
            entry.update(kind="object", size=len(value))
        elif isinstance(value, list):
            entry.update(kind="array", size=len(value))
        else:
            entry.update(kind="scalar", value=value, editable=isinstance(value, (bool, int, float)))
        children.append(entry)
    return {"kind": kind, "size": size, "truncated": size > limit, "children": children, "path": path}


def search(doc: JsavDocument, query: str, limit: int = 200) -> list[dict]:
    """Find keys/names/values matching `query` across every section (readable names included)."""
    needle = query.strip().lower()
    if not needle:
        return []
    hits: list[dict] = []
    named_values = names.hashes_matching(needle)

    def walk(node: Any, path: list, section: int) -> None:
        if len(hits) >= limit:
            return
        if isinstance(node, dict):
            for key, value in node.items():
                readable = names.key_name(key)
                if needle in key.lower() or needle in readable.lower():
                    hits.append({"section": section, "path": path + [key], "name": readable,
                                 "preview": _preview(value)})
                walk(value, path + [key], section)
        elif isinstance(node, list):
            for i, value in enumerate(node[:5000]):
                walk(value, path + [i], section)
        elif isinstance(node, (int, float, str)) and not isinstance(node, bool):
            if str(node).lower() == needle:
                hits.append({"section": section, "path": path, "name": "value match", "preview": _preview(node)})
            elif isinstance(node, int) and (node & 0xFFFFFFFF) in named_values:
                hits.append({"section": section, "path": path, "name": names.name(node),
                             "preview": f"{node} = {names.name(node)}"})

    for i, section in enumerate(doc.sections):
        if needle in section.name.lower():
            hits.append({"section": i, "path": [], "name": section.name, "preview": f"section, {len(section.text):,} bytes"})
        try:
            walk(section.json(), [], i)
        except ValueError:
            continue
        if len(hits) >= limit:
            break
    return hits[:limit]


def _preview(value: Any) -> str:
    if isinstance(value, dict):
        return f"object · {len(value)} keys"
    if isinstance(value, list):
        return f"array · {len(value)} items"
    return json.dumps(value)[:80]
