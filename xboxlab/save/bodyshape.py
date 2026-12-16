"""Body shape: the game's body-shape controls (chest, hips, muscle and fat per region) on Lucia's or Jason's own body.

Where the game keeps them (facts from public save research and community-tested body-slider saves; STUMF's own code):
  * PlayerAppearance (0x9653b39d) holds each character's look records as lists of kits {KitName, StateName}. The
    records that draw the body hold body-shape kits: each kit belongs to one control (a layer of the game's body-shape
    table) and sets that control by one amount. xboxlab/data/bodyshape.json lists the 35 controls with the kit for
    each amount, and every body-shape kit of the kit catalogue by its layer.
  * A control holds at most one kit. The amount adds to the build's own shape, so the rest of the body (the build kit,
    skin, hands, feet) stays as it is.
  * Order matters to the game: body kits come before the hair and beard the barber appends. A slider kit written after
    them hid a long beard in the game until the beard was picked again, so STUMF puts slider kits right after the
    record's last body-shape kit and never after its first hair or beard kit, and moves a slider kit an older edit
    left behind the hair to that place too.

What STUMF writes: in every one of the character's own look records that already holds a body-shape kit (saved-outfit
slots are left alone), the picked controls' old kits come out and the picked kits go in (StateName BASE). Clearing
takes every slider kit out again. Each edit is checked after writing (every look record holds exactly the planned
kits, every other record is unchanged) and undone on any mismatch.

Experimental: written the way players' PS5- and Xbox-tested body-slider saves hold it; not tested by STUMF on a console.
"""
from __future__ import annotations

import base64
import json
import zlib
from functools import lru_cache
from pathlib import Path
from typing import Any

from .arsenal import _restore, _snapshot, _Writer
from .jsav import EditError, JsavDocument
from . import wardrobe
from .wardrobe import BASE_STATE, CHARACTERS, Looks, _KitPlan, _check_looks, _who

DATA = Path(__file__).resolve().parents[1] / "data" / "bodyshape.json"
CODE_PREFIX = "STUMF-BODY1-"


@lru_cache(maxsize=1)
def data() -> dict:
    d = json.loads(DATA.read_text(encoding="utf-8"))
    layer_of: dict[int, str] = {}
    for layer, kits in d["shapeKits"].items():
        for i in range(0, len(kits), 8):
            layer_of[int(kits[i:i + 8], 16)] = layer
    step_of: dict[int, tuple[str, float]] = {}
    controls: dict[str, dict] = {}
    for c in d["controls"]:
        controls[c["layer"]] = c
        for amount, kit in c["steps"]:
            k = int(kit, 16)
            step_of[k] = (c["layer"], float(amount))
            layer_of[k] = c["layer"]
    d["layerOf"], d["stepOf"], d["byLayer"] = layer_of, step_of, controls
    return d


def _groom_kits() -> set[int]:
    """Hair, hair colour, beard and beard colour kits: the barber appends these after the body."""
    w = wardrobe.data()
    subs = {s for v in w["beardColourKits"].values() for s in v}
    return set(w["hairStyles"]) | set(w["hairColours"]) | set(w["beardKits"]) | set(w["beardColourKits"]) | subs


def _body_records(looks: Looks, ch: int) -> list[dict]:
    layer_of = data()["layerOf"]
    return [r for r in looks.looks(ch) if any(n in layer_of for n, _ in r["kits"])]


def _current(records: list[dict]) -> dict[str, float]:
    step_of = data()["stepOf"]
    for r in records:
        return {step_of[n][0]: step_of[n][1] for n, _ in r["kits"] if n in step_of}
    return {}


def _kit_for(layer: str, amount: Any) -> int:
    c = data()["byLayer"].get(layer)
    if c is None:
        raise EditError("bad_request", f"'{layer}' isn't one of the body controls.")
    try:
        value = float(amount)
    except (TypeError, ValueError):
        raise EditError("bad_request", f"{c['label']} needs a number.") from None
    for a, kit in c["steps"]:
        if abs(float(a) - value) < 1e-6:
            return int(kit, 16)
    raise EditError("out_of_range", f"{c['label']} takes one of: {', '.join(str(a) for a, _ in c['steps'])}.")


def encode_code(shape: dict[str, float]) -> str:
    raw = json.dumps({"v": 1, "s": {k: shape[k] for k in sorted(shape)}}, separators=(",", ":")).encode()
    return CODE_PREFIX + base64.urlsafe_b64encode(zlib.compress(raw, 9)).decode().rstrip("=")


def decode_code(code: str) -> dict[str, float]:
    code = str(code or "").strip()
    if not code.startswith(CODE_PREFIX):
        raise EditError("bad_code", "That isn't a STUMF body code (they start with STUMF-BODY1-).")
    body = code[len(CODE_PREFIX):]
    try:
        raw = zlib.decompress(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)), bufsize=4096)
        d = json.loads(raw)
        shape = d["s"]
    except Exception:
        raise EditError("bad_code", "That body code is damaged.") from None
    if d.get("v") != 1 or not isinstance(shape, dict) or len(shape) > len(data()["controls"]):
        raise EditError("bad_code", "That body code is damaged.")
    for layer, amount in shape.items():
        _kit_for(layer, amount)
    return {k: float(v) for k, v in shape.items()}


# ------------------------------------------------------------------------------------------------ view
def view(doc: JsavDocument) -> dict:
    d = data()
    try:
        looks = Looks(doc)
        error = ""
    except EditError as exc:
        looks, error = None, str(exc)
    chars = []
    for ch, key in enumerate(CHARACTERS):
        records = _body_records(looks, ch) if looks is not None else []
        now = _current(records)
        controls = [{"layer": c["layer"], "group": c["group"], "label": c["label"],
                     "steps": [a for a, _ in c["steps"]], "value": now.get(c["layer"])} for c in d["controls"]]
        chars.append({"key": key, "name": key.title(), "available": bool(records),
                      "reason": "" if records else (error or "None of this character's looks holds a body yet."),
                      "records": len(records), "controls": controls, "set": len(now),
                      "code": encode_code(now) if now else ""})
    return {"characters": chars, "groups": [{"key": k, "label": v} for k, v in d["groups"]], "experimental": True}


# ------------------------------------------------------------------------------------------------ edits
def _plan_record(plan: _KitPlan, rec: dict, picks: dict[str, int | None], clear: bool, groom: set[int]) -> None:
    """Rewrite one record's kit plan: picked layers' kits out, picked kits in at the body's end, before the hair."""
    d = data()
    layer_of, step_of = d["layerOf"], d["stepOf"]
    entries = plan.get(rec)

    def goes(n: int) -> bool:
        layer = layer_of.get(n)
        if layer is None:
            return False
        if clear:
            return n in step_of
        if layer not in picks:
            return False
        return picks[layer] is not None or n in step_of   # a null pick takes the slider kit out, keeps the build's own

    kept = [e for e in entries if not goes(e[0])]
    first_groom = next((i for i, e in enumerate(kept) if e[0] in groom), None)
    # slider kits an older edit left after the hair move up with this edit
    late = [e for i, e in enumerate(kept) if first_groom is not None and i > first_groom and e[0] in step_of]
    kept = [e for e in kept if e not in late]
    first_groom = next((i for i, e in enumerate(kept) if e[0] in groom), None)
    shaped = [i for i, e in enumerate(kept) if e[0] in layer_of]
    at = shaped[-1] + 1 if shaped else len(kept)
    if first_groom is not None and first_groom < at:
        at = first_groom
    new = [] if clear else [(kit, BASE_STATE, None) for layer, kit in sorted(picks.items()) if kit is not None]
    plan.plans[(rec["ei"], rec["ri"])] = kept[:at] + late + new + kept[at:]


def _apply(doc: JsavDocument, who: str, picks: dict[str, int | None], clear: bool) -> dict:
    ch = _who(who)
    snap = _snapshot(doc)
    try:
        looks = Looks(doc)
        records = _body_records(looks, ch)
        if not records:
            raise EditError("no_body", "None of this character's looks holds a body yet, so there's nothing to shape.")
        writer = _Writer(None, doc)
        plan = _KitPlan(looks)
        groom = _groom_kits()
        for rec in records:
            _plan_record(plan, rec, picks, clear, groom)
        plan.write(writer)
        writer.verify()
        _check_looks(doc, looks, plan.expected())
        after = _current(_body_records(Looks(doc), ch))
        if not clear:
            for layer, kit in picks.items():
                want = None if kit is None else data()["stepOf"][kit][1]
                if after.get(layer) != want:
                    raise EditError("verify_failed", "The body shape didn't come out as planned, so nothing was changed.")
        elif after:
            raise EditError("verify_failed", "A body slider stayed in, so nothing was changed.")
    except Exception:
        _restore(doc, snap)
        raise
    return {"who": CHARACTERS[ch], "records": len(records), "shape": after, "code": encode_code(after) if after else ""}


def set_shape(doc: JsavDocument, who: str, shape: Any, experimental: bool = False) -> dict:
    """shape: {layer: amount, or None for the build's own}."""
    if not experimental:
        raise EditError("experimental_only", "Body sliders are experimental. Turn on experimental to use them.")
    if not isinstance(shape, dict) or not shape:
        raise EditError("bad_request", "Pick at least one body control.")
    picks = {}
    for layer, amount in shape.items():
        if layer not in data()["byLayer"]:
            raise EditError("bad_request", f"'{layer}' isn't one of the body controls.")
        picks[layer] = None if amount is None else _kit_for(layer, amount)
    return _apply(doc, who, picks, clear=False)


def clear(doc: JsavDocument, who: str) -> dict:
    return _apply(doc, who, {}, clear=True)


def apply_code(doc: JsavDocument, who: str, code: str, experimental: bool = False) -> dict:
    """A body code sets exactly its controls; every other slider comes out, so the body matches the code."""
    shape = decode_code(code)
    if not experimental:
        raise EditError("experimental_only", "Body sliders are experimental. Turn on experimental to use them.")
    picks: dict[str, int | None] = {c["layer"]: None for c in data()["controls"]}
    picks.update({layer: _kit_for(layer, amount) for layer, amount in shape.items()})
    return _apply(doc, who, picks, clear=False)
