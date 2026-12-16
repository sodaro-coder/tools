"""Garage: cars, garages and properties, written the way the game writes them.

Every vehicle and property of both protagonists is in Lucia's inventory (section 0xd3f59a5e, inventory 0):
  * a property: its row at slotid_property under property_storage (impound lots: property_storage_impound), each garage
    container under it (slotid_garage_container, or slotid_garage_container_ambient for a safehouse's parking) and
    each container's garage_0N at slotid_garage; a garage_0N has N spots, slotid_vehicle_0 .. N-1;
  * a car: one row of the vehicles list (19 columns) under the garage row at its spot: its spec item, ParkingSpots
    (the spot), a SerialNumber of its own, SaveKey (the id of its record in section 0x7e56d644), VehicleBitSets 32 for
    an owned car parked with a record, Properties (the property), OriginalPresets (a standout's preset) and the
    columns the game writes as 0 or true; under it, in the main list, its five base wear rows (four-wheeled road cars)
    and its trunk (vehicle_trunk_storage_<2|4|6|10> at slotid_trunk), each not equipped;
  * its record: the parts (u32 words) and the plate (records.py). A car added without a record comes out without
    wheels, so STUMF only adds a car whose record it can build: the game's own stock part list of the model, a
    standout or police look of the game's, a share code, or a copy of a car of the same model already in the save.
Trackers: the record words advanced_tracker / integrated_tracker and a vehiclemod_*_tracker row under the car; a mod
shop refuses a car with one, so STUMF never adds one and can take one out.
Mods: a slot holds at most one part word in the record; a part the shop sells also has its item at
slotid_vmod_<model>_base_<slot> under the car. Paint finish: three type words, one per paint layer, and the shop's
manufacturer_paint_type row for a finish it sells.
Edition cars (GTA+ Elegy, Ultimate Edition Dominator Buggy, Vintage Vice City '55 Stanier) sit in
vehicle_storage_exclusive; STUMF writes them as the game does before delivery (no record yet), and the game delivers.
"""
from __future__ import annotations

import json
import struct
from functools import lru_cache
from pathlib import Path
from typing import Any

from . import names, records
from .arsenal import (F, G, I, LISTS, P, Q, S, InventoryView, _restore, _snapshot, _Writer, _values)
from .jsav import CODE_BLOCK, EditError, JsavDocument
from .statsedit import StatTable

M32 = 0xFFFFFFFF
J = names.joaat
DATA = Path(__file__).resolve().parents[1] / "data" / "garage.json"

(V_IMPOUND, V_PARK, V_SERIAL, V_B3, V_A5, V_KEY, V_BITS, V_OWNER, V_PROP, V_REPAIR, V_PRESET, V_X95, V_RADIO) = (
    "$0x3ac987de", "$0xc63eb2eb", "$0x851442d9", "$0xb3d46c50", "$0xa5a2cfed", "$0xd65b1f97", "$0x28ce0fff",
    "$0xfb1eff6a", "$0xb4ca9f4d", "$0xa0481ea1", "$0xcba9e511", "$0x953769aa", "$0x6a775761")
VEH_EXTRA = (V_IMPOUND, V_PARK, V_SERIAL, V_B3, V_A5, V_KEY, V_BITS, V_OWNER, V_PROP, V_REPAIR, V_PRESET, V_X95, V_RADIO)
PROPERTY_STORAGE, IMPOUND_STORAGE, EXCLUSIVE = J("property_storage"), J("property_storage_impound"), J("vehicle_storage_exclusive")
S_PROPERTY, S_CONTAINER, S_AMBIENT, S_GARAGE = (J("slotid_property"), J("slotid_garage_container"),
                                                J("slotid_garage_container_ambient"), J("slotid_garage"))
S_TRUNK, S_REGISTRATION = J("slotid_trunk"), J("slotid_registration")
GARAGES = {J("garage_01"): 1, J("garage_02"): 2, J("garage_03"): 3}
SPOT = [J(f"slotid_vehicle_{k}") for k in range(3)]
TRUNK_ITEM = {n: J(f"vehicle_trunk_storage_{n}") for n in (2, 4, 6, 10)}
TRUNK_SIZE = {v: k for k, v in TRUNK_ITEM.items()}
PARKED_BITS = 32
REPAIR_COST_MAX = 100000  # RepairCosts above this aren't a price, so they're left alone
MAX_VEHICLES = 40
ITEM_LIMIT = 4095
WEAR = (("bodywork", 0x7521F812), ("engine", 0xF976A238), ("interior", 0xD43AD209), ("wheels", 0x9B13BCEB),
        ("tires", 0x7E417C7C))
WEAR_CLASSES = {"Coupes", "Muscle Cars", "Pickups", "SUVs", "Sedans", "Sports", "Supercars", "Vans", "Off-Road Vehicles"}
TRACKER_WORDS = {0xBCD8A25F: "advanced", 0x3A402C7E: "integrated"}
TRACKER_ITEMS = {0x2650B00F: "advanced", 0x24532939: "integrated"}
MARKER = 0x41C9FAC3
OMITTED = {MARKER} | set(TRACKER_WORDS)
PAINT_TYPE_SLOT = "manufacturer_paint_type"
# Bulletproof parts: record words of the game's own armour parts (facts from public research and players' Xbox Series X
# tests). Glass cmn_windows_statmod_bulletproof_01; run-flat tyres _01 and _02; body armour is one family of grades,
# where _01 and _02 (the factory armour of a few cars) let bullets through and only _03 stopped them; _04 is a higher
# rating that is stacked with _03.
BP_GLASS = (0xB8F23806,)
BP_TYRES = (0x814A5969, 0x701436FD)
BP_BODY, BP_BODY_HIGH = 0xF9951EE2, 0x06F8B9A9
BP_BODY_LOW = (0xCDFB47AB, 0xDB37E224)
BP_WORDS = set(BP_GLASS) | set(BP_TYRES) | {BP_BODY, BP_BODY_HIGH} | set(BP_BODY_LOW)
UNLOCK_IDS, UNLOCK_STATES = "$0xc17a88eb", "$0xd681b464"


@lru_cache(maxsize=1)
def data() -> dict:
    d = json.loads(DATA.read_text(encoding="utf-8"))
    d["byHash"] = {int(m[1], 16): m for m in d["models"]}
    d["byName"] = {m[0]: m for m in d["models"] if m[0]}
    d["props"] = {int(p["id"], 16): p for p in d["properties"]}
    d["plateWords"] = {int(d["plates"]["textWords"][i:i + 8], 16) for i in range(0, len(d["plates"]["textWords"]), 8)}
    return d


def _hexwords(s: str) -> list[int]:
    return [int(s[i:i + 8], 16) for i in range(0, len(s), 8)]


def _s32(v: int) -> int:
    v &= M32
    return v - (1 << 32) if v & 0x80000000 else v


def model_entry(model: str | int) -> list:
    d = data()
    if isinstance(model, int):
        m = d["byHash"].get(model & M32)
    else:
        t = model.strip().lower()
        m = d["byName"].get(t)
        if m is None and all(c in "0123456789abcdef" for c in t.removeprefix("0x")):
            m = d["byHash"].get(int(t.removeprefix("0x"), 16))
    if m is None:
        raise EditError("unknown_model", "STUMF doesn't know that vehicle model.")
    return m


def model_label(mh: int) -> str:
    m = data()["byHash"].get(mh & M32)
    return (m[3] or m[0]) if m else f"0x{mh & M32:08x}"


def _spec(m: list) -> int:
    b = data()["builds"].get(m[1])
    if b:
        return int(b["spec"], 16)
    return J(f"{m[0]}_base_spec") if m[0] else 0


# ------------------------------------------------------------------------------------------------ reading
class GarageState:
    """A checked view of every car, garage and property in the save, and the vehicle records."""

    def __init__(self, doc: JsavDocument) -> None:
        self.doc = doc
        self.view = InventoryView(doc, 0)
        inv = self.view.inv
        vlist = inv[LISTS[1]]
        cols = tuple(vlist)
        if any(c not in cols for c in VEH_EXTRA):
            raise EditError("garage_layout", "This save's vehicle list isn't laid out the way STUMF expects.")
        self.vcols = {k: _values(v) for k, v in vlist.items()}
        self.by_guid = {r["guid"]: r for r in self.view.rows}
        self.children: dict[int, list[dict]] = {}
        for r in self.view.rows:
            self.children.setdefault(r["parent_guid"], []).append(r)
        main = [r for r in self.view.rows if r["list"] == 1]
        self.storage = [r for r in main if r["item"] == PROPERTY_STORAGE]
        self.impound_storage = [r for r in main if r["item"] == IMPOUND_STORAGE]
        self.exclusive = [r for r in main if r["item"] == EXCLUSIVE]
        props = data()["props"]
        self.properties = {r["item"]: r for r in main if r["slot"] == S_PROPERTY and r["item"] in props}
        self.garages = []
        for pid, prow in self.properties.items():
            for c in self.children.get(prow["guid"], []):
                if c["list"] != 1:
                    continue
                for g in self.children.get(c["guid"], []):
                    if g["list"] == 1 and g["item"] in GARAGES and g["slot"] == S_GARAGE:
                        self.garages.append({"guid": g["guid"], "property": pid, "spots": GARAGES[g["item"]],
                                             "parking": c["slot"] == S_AMBIENT, "kind": props[pid]["kind"]})
        self.garage_by_guid = {g["guid"]: g for g in self.garages}
        self.vehicles = []
        for r in self.view.rows:
            if r["list"] != 2:
                continue
            c = {k: int(self.vcols[k][r["pos"]]) if not isinstance(self.vcols[k][r["pos"]], bool)
                 else self.vcols[k][r["pos"]] for k in VEH_EXTRA}
            self.vehicles.append(dict(r, cols=c))
        self.records: dict[int, dict] = {}
        self.record_list: list = []
        self.record_numbers: set[int] = set()
        self.footer = records.DEFAULT_FOOTER
        if doc.has(records.SEC_VEHICLES):
            self.rindex = doc.index_of(records.SEC_VEHICLES)
            try:
                self.record_list = doc.sections[self.rindex].json()[CODE_BLOCK][f"$0x{records.SEC_VEHICLES:08x}"][records.K_RECORDS]
            except (KeyError, TypeError):
                raise EditError("garage_layout", "This save's vehicle records aren't laid out as expected.") from None
            for i, rec in enumerate(self.record_list):
                raw = records.record_bytes(rec)
                rid = int(rec.get(records.K_REC_ID, 0)) & M32 if isinstance(rec, dict) else 0
                parsed = None
                if raw is not None:
                    try:
                        parsed = records.parse(raw)
                        self.footer = parsed.footer
                        self.record_numbers.add(parsed.number)
                    except EditError:
                        parsed = None
                self.records.setdefault(rid, {"index": i, "raw": raw, "rec": parsed, "count": 0,
                                              "signed": int(rec.get(records.K_REC_CRC, 0)) < 0 if isinstance(rec, dict) else False})
                self.records[rid]["count"] += 1
        else:
            self.rindex = None
        self.taken_spots: set[tuple[int, int]] = set()
        for v in self.vehicles:
            g = self.garage_by_guid.get(v["parent_guid"])
            if g:
                if v["slot"] in SPOT:
                    self.taken_spots.add((g["guid"], SPOT.index(v["slot"])))
                continue
            # a car out of its garage (on the street, at the impound) still holds the spot its row names
            park, prop = v["cols"][V_PARK] & M32, v["cols"][V_PROP] & M32
            if park in SPOT and prop in self.properties:
                for gg in self.garages:
                    if gg["property"] == prop:
                        self.taken_spots.add((gg["guid"], SPOT.index(park)))

    # -- spots
    def free_spots(self, experimental: bool = False) -> list[tuple[dict, int]]:
        order = {"garage": 0, "safehouse": 1, "edition": 2}
        out = []
        for g in sorted(self.garages, key=lambda g: (g["parking"], order.get(g["kind"], 3))):
            if (g["parking"] or g["kind"] not in ("garage", "edition")) and not experimental:
                continue
            seq = (1, 0) if g["spots"] == 2 else tuple(range(g["spots"]))
            for k in seq:
                if (g["guid"], k) not in self.taken_spots:
                    out.append((g, k))
        return out

    # -- per car
    def car_record(self, v: dict) -> dict | None:
        key = v["cols"][V_KEY] & M32
        if not key:
            return None
        return self.records.get(key)

    def where(self, v: dict) -> str:
        g = self.garage_by_guid.get(v["parent_guid"])
        if g:
            p = data()["props"][g["property"]]
            name = p["label"] or p["name"] or f"Property {g['property']:08x}"
            return f"{name}{' parking' if g['parking'] else ''}, spot {SPOT.index(v['slot']) + 1 if v['slot'] in SPOT else '?'}"
        parent = self.by_guid.get(v["parent_guid"])
        if parent and parent["item"] == EXCLUSIVE:
            return "Edition garage"
        if parent and parent["item"] == IMPOUND_STORAGE:
            return "Impound"
        return "Phone list"

    def parked(self, v: dict) -> bool:
        g = self.garage_by_guid.get(v["parent_guid"])
        return bool(g) and v["slot"] in SPOT

    def next_values(self) -> tuple[set[int], set[int]]:
        serials = {v["cols"][V_SERIAL] & M32 for v in self.vehicles}
        serials |= {int(e["serial"], 16) for e in data()["edition"].values()}
        serials |= {int(e["kit"], 16) for e in data()["edition"].values()}
        keys = set(self.records) | {v["cols"][V_KEY] & M32 for v in self.vehicles}
        return serials, keys


def _fresh(seed: str, taken: set[int]) -> int:
    k = 0
    while True:
        x = J(f"stumf/{seed}/{k}")
        if x not in taken and x not in (0, M32):
            taken.add(x)
            return x
        k += 1


def _mods_model(mh: int) -> dict:
    return data()["mods"]["models"].get(f"0x{mh:08x}", {})


@lru_cache(maxsize=1)
def _mod_items() -> dict[int, int]:
    s = data()["mods"]["items"]
    return {int(s[i:i + 8], 16): int(s[i + 8:i + 16], 16) for i in range(0, len(s), 16)}


def _slot_options(mh: int, suffix: str) -> tuple[list[int], list[int], bool]:
    """(options, stock words, nullable) of one mod slot of a model."""
    entry = _mods_model(mh).get(suffix)
    if not entry:
        return [], [], False
    options_s, stock_s, nullable = entry
    lists = data()["mods"]["lists"]
    words: list[int] = []
    parts = options_s.split("|")
    words += _hexwords(parts[0])
    for ref in parts[1:]:
        words += _hexwords(lists.get(ref, ""))
    stock = _hexwords(stock_s.split("|")[0]) if stock_s else []
    loose = _hexwords(data()["mods"]["loose"].get(suffix, ""))
    seen, out = set(), []
    for w in words + loose:
        if w not in seen:
            seen.add(w)
            out.append(w)
    return out, stock, bool(nullable)


@lru_cache(maxsize=1)
def _part_names() -> dict[int, str]:
    out = {}
    for name, ws in data()["mods"]["names"].items():
        for w in _hexwords(ws):
            out.setdefault(w, name)
    return out


def part_label(w: int) -> str:
    return _part_names().get(w) or names.label(w, "items")


@lru_cache(maxsize=1)
def _paint_layers() -> list[set[int]]:
    layers: list[set[int]] = [set(), set(), set()]
    for f in data()["paint"]["finishes"].values():
        for i, w in enumerate(f["parts"][:3]):
            layers[i].add(int(w, 16))
    return layers


def _paint_finish(words: list[int]) -> tuple[str | None, list[int | None]]:
    layers = _paint_layers()
    found: list[int | None] = [None, None, None]
    for i, layer in enumerate(layers):
        hits = [w for w in words if w in layer]
        if len(hits) == 1:
            found[i] = hits[0]
    offer = data()["paint"]["offer"]
    hits = [item for item, f in data()["paint"]["finishes"].items() if [int(w, 16) for w in f["parts"][:3]] == found]
    hits.sort(key=lambda i: (i not in offer, i))  # two finishes share one set: the shop's is the one a car shows
    return (hits[0] if hits else None), found


def protection(words: list[int]) -> dict:
    glass = any(w in BP_GLASS for w in words)
    tyres = any(w in BP_TYRES for w in words)
    body = BP_BODY in words
    return {"glass": glass, "tyres": tyres, "body": body, "full": glass and tyres and body}


def _stock_words(model: int) -> set[int]:
    b = data()["builds"].get(f"{model:08x}")
    return set(_hexwords(b["parts"])) if b else set()


def bulletproof_words(words: list[int], model: int, on: bool) -> list[int]:
    """The record's words with the armour parts put on (glass, run-flats, the body grade that stops bullets) or taken
    off again, the model's own factory armour put back where the stock build has it."""
    out = list(words)
    if on:
        if not any(w in BP_GLASS for w in out):
            out.append(BP_GLASS[0])
        if not any(w in BP_TYRES for w in out):
            out.append(BP_TYRES[0])
        if BP_BODY not in out:
            low = [i for i, w in enumerate(out) if w in BP_BODY_LOW]
            if low:  # the grade that lets bullets through is swapped where it stands, the way a part swap is written
                out[low[0]] = BP_BODY
                out = [w for i, w in enumerate(out) if i == low[0] or w not in BP_BODY_LOW]
            elif BP_BODY_HIGH in out:
                out.insert(out.index(BP_BODY_HIGH), BP_BODY)
            else:
                out.append(BP_BODY)
        return out
    stock = _stock_words(model)
    at = next((i for i, w in enumerate(out) if w == BP_BODY), None)
    out = [w for w in out if w not in BP_WORDS or w in stock]
    for w in [x for x in _hexwords(data()["builds"].get(f"{model:08x}", {}).get("parts", "")) if x in BP_WORDS]:
        if w not in out:
            if w in BP_BODY_LOW and at is not None:
                out.insert(min(at, len(out)), w)
            else:
                out.append(w)
    return out


def _car_view(st: GarageState, v: dict) -> dict:
    mh_item = v["item"]
    rec = st.car_record(v)
    parsed = rec["rec"] if rec else None
    model = parsed.model if parsed else None
    m = data()["byHash"].get(model) if model else None
    if m is None:
        m = next((x for x in data()["models"] if int(x[2], 16) == mh_item), None)
    words = parsed.words if parsed else []
    trackers = sorted({TRACKER_WORDS[w] for w in words if w in TRACKER_WORDS} |
                      {TRACKER_ITEMS[c["item"]] for c in st.children.get(v["guid"], []) if c["item"] in TRACKER_ITEMS})
    trunk = next((TRUNK_SIZE[c["item"]] for c in st.children.get(v["guid"], [])
                  if c["slot"] == S_TRUNK and c["item"] in TRUNK_SIZE), None)
    finish, _ = _paint_finish(words)
    f = data()["paint"]["finishes"].get(finish) if finish else None
    parked = st.parked(v)
    editable = bool(parsed and parsed.garage_form and rec["count"] == 1 and parked)
    return {
        "guid": str(v["guid"]), "model": m[1] if m else (f"{model:08x}" if model else None),
        "label": (m[3] or m[0]) if m else names.label(mh_item, "items"), "class": m[4] if m else "",
        "where": st.where(v), "parked": parked, "record": f"{v['cols'][V_KEY] & M32:08x}" if rec else None,
        "plate": records.plate_text(parsed.plate) if parsed else "", "plateState": records.plate_state(parsed.plate) if parsed else "none",
        "plateWord": any(w in data()["plateWords"] for w in words), "trackers": trackers, "trunk": trunk,
        "paint": (f["name"] or f"Finish {finish}") if f else None, "editable": editable,
        "noRecord": rec is None, "bits": v["cols"][V_BITS], "condition": parsed.condition if parsed else None,
        "repairCost": v["cols"][V_REPAIR] if 0 < v["cols"][V_REPAIR] <= REPAIR_COST_MAX else 0, "preset": f"{v['cols'][V_PRESET] & M32:08x}",
        "bulletproof": protection(words) if parsed else None,
    }


def view(doc: JsavDocument) -> dict:
    st = GarageState(doc)
    d = data()
    cars = [_car_view(st, v) for v in st.vehicles]
    props = []
    for p in d["properties"]:
        pid = int(p["id"], 16)
        gs = [g for g in st.garages if g["property"] == pid]
        props.append({"id": p["id"], "kind": p["kind"], "label": p["label"] or p["name"] or f"Property {p['id']}",
                      "owned": pid in st.properties, "experimental": p["kind"] != "garage" or p["layout"] != "game",
                      "spots": sum(g["spots"] for g in gs),
                      "free": sum(1 for g in gs for k in range(g["spots"]) if (g["guid"], k) not in st.taken_spots)})
    builds = d["builds"]
    standouts: dict[str, list] = {}
    for s in d["standouts"]:
        standouts.setdefault(s["model"], []).append({"key": f"{s['model']}:{s['preset']}", "name": s["name"]})
    police: dict[str, list] = {}
    for s in d["police"]:
        police.setdefault(s["model"], []).append({"key": s["key"], "name": f"{s['label']} ({s['kind']})"})
    owned_models = {c["model"] for c in cars if c["model"]}
    catalogue = []
    for m in d["models"]:
        mh = m[1]
        if m[5] == "edition":
            continue
        looks = (["stock"] if mh in builds else []) + (["copy"] if mh in owned_models else [])
        catalogue.append({"model": mh, "name": m[0], "label": m[3] or m[0] or mh, "class": m[4],
                          "experimental": m[5] != "garage_seen", "looks": looks,
                          "standouts": standouts.get(mh, []), "police": police.get(mh, [])})
    editions = []
    for key, e in d["edition"].items():
        mh = int(e["model"], 16) if e.get("model") else 0
        have = any(c["model"] == e.get("model") for c in cars) or any(
            v["slot"] == int(e["slot"], 16) for v in st.vehicles)
        editions.append({"key": key, "label": model_label(mh), "edition": e["edition"], "owned": have,
                         "experimental": key == "elegy"})
    return {"cars": cars, "count": len(st.vehicles), "max": MAX_VEHICLES, "properties": props,
            "freeSpots": len(st.free_spots()), "catalogue": catalogue, "editions": editions,
            "paintFinishes": [{"item": i, "name": d["paint"]["finishes"][i]["name"] or f"Unnamed finish {i}",
                               "shop": d["paint"]["finishes"][i]["shop"]} for i in d["paint"]["offer"]],
            "trunkSizes": sorted(TRUNK_ITEM), "items": len(st.view.items), "itemLimit": ITEM_LIMIT}


# ------------------------------------------------------------------------------------------------ building a car
def _build_for(st: GarageState, m: list, look: str) -> dict:
    """The record recipe for an add: {spec, words, rows, preset, source}."""
    d = data()
    mh = int(m[1], 16)
    if look == "stock":
        b = d["builds"].get(m[1])
        if not b:
            raise EditError("no_parts_record", f"STUMF has no stock part list for the {m[3] or m[0]}.")
        return {"spec": int(b["spec"], 16), "words": _hexwords(b["parts"]), "rows": None, "preset": 0, "source": "stock"}
    if look == "copy":
        for v in st.vehicles:
            rec = st.car_record(v)
            if rec and rec["rec"] and rec["rec"].model == mh:
                return {"spec": rec["rec"].spec, "words": rec["rec"].words, "rows": None, "preset": 0, "source": "copy"}
        raise EditError("no_parts_record", "There's no car of that model in this save to copy.")
    if look.startswith("police:"):
        key = look.split(":", 1)[1].lower()
        for s in d["police"]:
            if s["key"] == key and s["model"] == m[1]:
                return {"spec": _spec(m), "words": _hexwords(s["parts"]), "rows": None, "preset": 0, "source": "police"}
        raise EditError("no_police_variant", "That police look isn't one of this model's.")
    if look.startswith("standout:"):
        key = look.split(":", 1)[1].lower()
        for s in d["standouts"]:
            if f"{s['model']}:{s['preset']}" == key and s["model"] == m[1]:
                return {"spec": int(s["spec"], 16), "words": _hexwords(s["parts"]), "preset": int(s["preset"], 16),
                        "rows": [(int(a, 16), int(b, 16), bool(c)) for a, b, c in s["rows"]], "source": "standout",
                        "item": int(s["item"], 16)}
        raise EditError("unknown_standout", "That standout isn't one of this model's.")
    raise EditError("bad_request", "Pick a look: stock, a copy, a standout or a police look.")


def _child_rows(m: list, trunk: int | None) -> list[tuple[int, int, bool]]:
    rows = []
    name = m[0]
    if name and m[4] in WEAR_CLASSES:
        for kind, item in WEAR:
            rows.append((item, J(f"slotid_vmod_{name}_base_wear_{kind}"), False))
    if trunk:
        rows.append((TRUNK_ITEM[trunk], S_TRUNK, False))
    return rows


def _trunk_for(m: list) -> int | None:
    t = data()["trunks"].get(m[0]) if m[0] else None
    if t is None:
        t = m[6]
    if t is None and m[4] in WEAR_CLASSES:
        t = 2
    return t if t in TRUNK_ITEM else None


def _write_car(writer: _Writer, st: GarageState, m: list, build: dict, garage: dict, spot: int, plate: str | None,
               serials: set[int], keys: set[int], seed: str) -> dict:
    words = [w for w in build["words"] if w not in OMITTED]
    if plate:
        pb = records.plate_bytes(plate)
        words = [w for w in words if w not in data()["plateWords"]]
    else:
        pb = records.plate_bytes(records.DEFAULT_PLATE)
    if not words:
        raise EditError("no_parts_record", "That build has no parts.")
    rid = _fresh(f"key/{seed}", keys)
    serial = _fresh(f"serial/{seed}", serials)
    number = records.number_for(rid, st.record_numbers)
    rec = records.build(build["spec"], int(m[1], 16), words, pb, number, st.footer)
    raw = rec.to_bytes()
    if st.rindex is None:
        raise EditError("garage_layout", "This save has no vehicle records section.")
    writer.append(records.SEC_VEHICLES, [CODE_BLOCK, f"$0x{records.SEC_VEHICLES:08x}", records.K_RECORDS],
                  records.token(rid, raw))
    item = build.get("item") or int(m[2], 16)
    slot = SPOT[spot]
    guid = writer.add_row(2, garage["guid"], item, slot, 1, False, {
        V_IMPOUND: 0, V_PARK: _s32(slot), V_SERIAL: _s32(serial), V_B3: 0, V_A5: 0, V_KEY: _s32(rid),
        V_BITS: PARKED_BITS, V_OWNER: 0, V_PROP: _s32(garage["property"]), V_REPAIR: 0,
        V_PRESET: _s32(build.get("preset") or 0), V_X95: True, V_RADIO: 0})
    trunk = _trunk_for(m)
    rows = build["rows"] if build.get("rows") is not None else _child_rows(m, trunk)
    if build.get("rows") is not None and trunk and not any(r[1] == S_TRUNK for r in rows):
        rows = list(rows) + [(TRUNK_ITEM[trunk], S_TRUNK, False)]
    for item_, slot_, eq in rows:
        if item_ in TRACKER_ITEMS:
            continue
        writer.add_row(1, guid, item_, slot_, 1, eq)
    st.taken_spots.add((garage["guid"], spot))
    return {"guid": guid, "record": rid, "words": len(words)}


def _mark_owned(writer: _Writer, stats: StatTable | None, m: list) -> None:
    if stats is None or not m[0]:
        return
    for r in stats.find("ownednow", f"{m[0]}_base_spec"):
        if not r["value"]:
            stats.set(writer, r, True)


def _guard(st: GarageState, adding: int) -> None:
    if len(st.vehicles) + adding > MAX_VEHICLES:
        raise EditError("vehicle_limit", f"The phone holds {MAX_VEHICLES} vehicles. This save has {len(st.vehicles)}.")
    if len(st.view.items) + adding * 8 > ITEM_LIMIT:
        raise EditError("item_limit", "Lucia's inventory is too full to add more vehicles.")


def _pick_spot(st: GarageState, want: str | None, experimental: bool) -> tuple[dict, int]:
    free = st.free_spots(experimental)
    if want:
        try:
            gid, k = want.split(":")
            for g, kk in st.free_spots(True):
                if str(g["guid"]) == gid and kk == int(k):
                    if (g["parking"] or g["kind"] not in ("garage", "edition")) and not experimental:
                        raise EditError("experimental_only", "That spot is a safehouse's parking: turn on experimental.")
                    return g, kk
        except ValueError:
            pass
        raise EditError("spot_taken", "That spot isn't free.")
    if not free:
        raise EditError("no_free_spot", "Every garage spot is taken. Give yourself a garage first.")
    return free[0]


def add_cars(doc: JsavDocument, cars: list[dict], experimental: bool = False) -> list[str]:
    """Add cars into free garage spots. Each: {model, look: stock|copy|standout:<key>|police:<key>, plate?, spot?}."""
    snap = _snapshot(doc)
    try:
        st = GarageState(doc)
        _guard(st, len(cars))
        writer = _Writer(st.view)
        try:
            stats = StatTable(doc)
        except EditError:
            stats = None
        serials, keys = st.next_values()
        done = []
        for i, car in enumerate(cars):
            m = model_entry(car.get("model", ""))
            look = car.get("look") or ("stock" if m[1] in data()["builds"] else "copy")
            if m[5] == "edition":
                raise EditError("bad_request", "Edition cars are added from the Edition cars panel.")
            if m[5] != "garage_seen" and not look.startswith("police:") and not experimental:
                raise EditError("model_not_garageable",
                                f"The {m[3] or m[0]} isn't a car the game parks in a garage: turn on experimental to try it.")
            build = _build_for(st, m, look)
            g, k = _pick_spot(st, car.get("spot"), experimental)
            _write_car(writer, st, m, build, g, k, car.get("plate"), serials, keys,
                       f"{m[1]}/{len(st.vehicles)}/{i}/{st.view.next_guid}")
            _mark_owned(writer, stats, m)
            done.append(m[3] or m[0])
        writer.verify(st.view)
        GarageState(doc)
    except Exception:
        _restore(doc, snap)
        raise
    return done


def add_edition(doc: JsavDocument, keys_: list[str], experimental: bool = False) -> list[str]:
    """Edition cars as the game writes them before delivery: the row in vehicle_storage_exclusive with its kit,
    registration and trunk under it, no record yet. The game delivers the car and writes its record."""
    snap = _snapshot(doc)
    try:
        st = GarageState(doc)
        if len(st.exclusive) != 1:
            raise EditError("garage_layout", "This save has no edition car storage yet.")
        _guard(st, len(keys_))
        writer = _Writer(st.view)
        done = []
        for key in keys_:
            e = data()["edition"].get(key)
            if e is None:
                raise EditError("no_edition_car", "Unknown edition car.")
            if key == "elegy" and not experimental:
                raise EditError("experimental_only", "The GTA+ Elegy is delivered by GTA+; turn on experimental to try it.")
            slot = int(e["slot"], 16)
            if any(v["slot"] == slot for v in st.vehicles):
                continue
            m = data()["byHash"].get(int(e["model"], 16)) if e.get("model") else None
            if m is None:
                raise EditError("no_edition_car", "STUMF doesn't know this edition car's model.")
            guid = writer.add_row(2, st.exclusive[0]["guid"], int(m[2], 16), slot, 1, False, {
                V_IMPOUND: 0, V_PARK: _s32(SPOT[0]), V_SERIAL: _s32(int(e["serial"], 16)), V_B3: 0, V_A5: 0, V_KEY: 0,
                V_BITS: 0, V_OWNER: 0, V_PROP: _s32(int(e["garage"], 16)), V_REPAIR: 0, V_PRESET: 0, V_X95: True,
                V_RADIO: 0})
            writer.add_row(1, guid, int(e["kit"], 16), int(e["kit_slot"], 16), 1, True)
            writer.add_row(1, guid, int(e["registration"], 16), S_REGISTRATION, 1, True)
            writer.add_row(1, guid, TRUNK_ITEM[int(e["trunk"])], S_TRUNK, 1, True)
            done.append(f"{model_label(int(m[1], 16))} ({e['edition']})")
        writer.verify(st.view)
    except Exception:
        _restore(doc, snap)
        raise
    return done


# ------------------------------------------------------------------------------------------------ properties
def give_properties(doc: JsavDocument, ids: list[str], experimental: bool = False) -> list[str]:
    """Give properties with their garages, laid out as every save that owns them holds them."""
    snap = _snapshot(doc)
    try:
        st = GarageState(doc)
        writer = _Writer(st.view)
        try:
            stats = StatTable(doc)
        except EditError:
            stats = None
        done, counted = [], 0
        for pid_s in ids:
            pid = int(pid_s.removeprefix("0x"), 16)
            p = data()["props"].get(pid)
            if p is None:
                raise EditError("unknown_property", "Unknown property.")
            if pid in st.properties:
                continue
            if (p["kind"] != "garage" or p["layout"] != "game") and not experimental:
                raise EditError("experimental_only", f"{p['label'] or p['name'] or 'That property'} needs experimental on.")
            storage = st.impound_storage if int(p["storage"], 16) == IMPOUND_STORAGE else st.storage
            if len(storage) != 1:
                raise EditError("garage_layout", "This save's property storage wasn't found.")
            prow = writer.add_row(1, storage[0]["guid"], pid, S_PROPERTY, 1, False)
            base = prow
            # containers and garages at the GUID offsets the game uses: container g+o, its garage g+o'
            plan = []
            for c, cs, co, gitem, go in p["containers"]:
                plan.append((co, "c", int(c, 16), int(cs, 16)))
                if gitem is not None:
                    plan.append((go, "g", int(gitem, 16), co))
            made: dict[int, int] = {0: prow}
            for off, kind, item, extra in sorted(plan):
                if writer.next_guid != base + off:
                    raise EditError("garage_layout", "STUMF couldn't lay this property out the game's way.")
                if kind == "c":
                    made[off] = writer.add_row(1, prow, item, extra, 1, False)
                else:
                    made[off] = writer.add_row(1, made[extra], item, S_GARAGE, 1, False)
            if p["section"] and p["state"]:
                _set_unlock(writer, doc, int(p["section"], 16), pid, int(p["state"]))
            if p["counted"]:
                counted += 1
            done.append(p["label"] or p["name"] or f"Property {p['id']}")
        if counted and stats is not None:
            for r in stats.find("propertiesowned"):
                stats.set(writer, r, int(r["value"]) + counted)
        writer.verify(st.view)
        GarageState(doc)
    except Exception:
        _restore(doc, snap)
        raise
    return done


def _set_unlock(writer: _Writer, doc: JsavDocument, section: int, item: int, state: int) -> None:
    if not doc.has(section):
        return
    idx = doc.index_of(section)
    try:
        block = doc.sections[idx].json()[CODE_BLOCK][f"$0x{section:08x}"]
        raw_ids = _values(block[UNLOCK_IDS])
        ids = [int(x) & M32 for x in raw_ids]
        states = _values(block[UNLOCK_STATES])
    except (KeyError, TypeError, EditError):
        return
    if len(ids) != len(states):
        raise EditError("unlock_layout", "An unlock list isn't laid out as the game writes it.")
    base = [CODE_BLOCK, f"$0x{section:08x}"]
    wrapped = isinstance(block[UNLOCK_STATES], dict)
    if item in ids:
        i = ids.index(item)
        if int(states[i]) != state:
            writer.set(idx, base + [UNLOCK_STATES] + (["$data"] if wrapped else []) + [i], str(state))
    else:
        signed = any(int(x) < 0 for x in raw_ids)
        writer.append(idx, base + [UNLOCK_IDS], str(_s32(item) if signed else item))
        writer.append(idx, base + [UNLOCK_STATES], str(state))


# ------------------------------------------------------------------------------------------------ changing a car
def _find_car(st: GarageState, guid: str) -> dict:
    for v in st.vehicles:
        if str(v["guid"]) == str(guid):
            return v
    raise EditError("stale_item", "That car isn't in this save any more.")


def _editable(st: GarageState, v: dict) -> dict:
    rec = st.car_record(v)
    if rec is None or rec["rec"] is None:
        raise EditError("no_record", "This car has no record yet: take it out in the game once, then save.")
    if rec["count"] != 1:
        raise EditError("record_shared", "Two cars share this record, so STUMF leaves it alone.")
    if not st.parked(v):
        raise EditError("not_parked", "Park the car in a garage spot first.")
    return rec


def _write_record(writer: _Writer, st: GarageState, v: dict, rec: dict, new: records.Record) -> None:
    raw = new.to_bytes()
    key = v["cols"][V_KEY] & M32
    old_id = st.record_list[rec["index"]].get(records.K_REC_ID)
    path = [CODE_BLOCK, f"$0x{records.SEC_VEHICLES:08x}", records.K_RECORDS, rec["index"]]
    text = records.token(key, raw, signed_crc=rec["signed"])
    if int(old_id) < 0:
        text = text.replace(f'"{records.K_REC_ID}":{key}', f'"{records.K_REC_ID}":{_s32(key)}', 1)
    writer.set(records.SEC_VEHICLES, path, text)
    rec["rec"], rec["raw"] = new, raw


def edit_cars(doc: JsavDocument, edits: list[dict], experimental: bool = False) -> list[str]:
    """Change parked cars. Each edit: {guid, plate?, untrack?, trunk?, paint?, mods?: {slot: part hex | null}}."""
    snap = _snapshot(doc)
    try:
        st = GarageState(doc)
        writer = _Writer(st.view)
        done, remove = [], []
        for e in edits:
            v = _find_car(st, e.get("guid", ""))
            label = _car_view(st, v)["label"]
            rec = st.car_record(v)
            if "trunk" in e and e["trunk"] is not None:
                size = int(e["trunk"])
                if size not in TRUNK_ITEM:
                    raise EditError("bad_request", "Trunk sizes are 2, 4, 6 and 10.")
                rows = [c for c in st.children.get(v["guid"], []) if c["slot"] == S_TRUNK]
                if rows:
                    if rows[0]["item"] != TRUNK_ITEM[size]:
                        writer.set_column(rows[0]["guid"], I, TRUNK_ITEM[size])
                        done.append(f"{label}: trunk {size}")
                else:
                    writer.add_row(1, v["guid"], TRUNK_ITEM[size], S_TRUNK, 1, False)
                    done.append(f"{label}: trunk {size}")
            cond = e.get("condition")
            if cond:
                rec = st.car_record(v)
                if rec is None or rec["rec"] is None:
                    raise EditError("no_record", "This car has no record yet.")
                if rec["count"] != 1:
                    raise EditError("record_shared", "Two cars share this record, so STUMF leaves it alone.")
                if rec["rec"].condition is None:
                    raise EditError("read_only", "A parked car is stored repaired, fuelled and clean already.")
                if not experimental:
                    raise EditError("experimental_only", "Repair, refuel and clean are experimental: turn on experimental.")
                new = rec["rec"].restored(bool(cond.get("repair")), bool(cond.get("refuel")), bool(cond.get("clean")))
                if new.to_bytes() != rec["raw"]:
                    _write_record(writer, st, v, rec, new)
                    done.append(f"{label}: " + ", ".join(k for k in ("repair", "refuel", "clean") if cond.get(k)))
                cost = v["cols"][V_REPAIR]
                if cond.get("repair") and 0 < cost <= REPAIR_COST_MAX:
                    writer.set_column(v["guid"], V_REPAIR, 0)
            needs_record = any(k in e for k in ("plate", "untrack", "paint", "mods", "bulletproof"))
            if not needs_record:
                continue
            rec = _editable(st, v)
            new = rec["rec"]
            words = list(new.words)
            if e.get("plate"):
                pb = records.plate_bytes(e["plate"])
                if new.plate != pb:
                    new = new.with_plate(pb)
                    words = [w for w in words if w not in data()["plateWords"]]
                    done.append(f"{label}: plate {records.plate_text(pb)}")
            if e.get("untrack"):
                kept = [w for w in words if w not in TRACKER_WORDS]
                rows = [c["guid"] for c in st.children.get(v["guid"], []) if c["item"] in TRACKER_ITEMS]
                if len(kept) != len(words) or rows:
                    words = kept
                    remove += [g for g in rows if not st.children.get(g)]
                    done.append(f"{label}: tracker removed")
            if e.get("paint"):
                if not experimental:
                    raise EditError("experimental_only", "Paint finishes are experimental: turn on experimental.")
                fid = e["paint"].lower().removeprefix("0x")
                f = data()["paint"]["finishes"].get(fid)
                if f is None:
                    raise EditError("paint_unknown", "That isn't one of the game's paint finishes.")
                _, found = _paint_finish(words)
                target = [int(w, 16) for w in f["parts"][:3]]
                if found == [None, None, None] and not any(w in layer for layer in _paint_layers() for w in words):
                    words = words + target  # factory paint: the record holds no type words yet
                elif None in found:
                    raise EditError("paint_layout", "This car's record doesn't hold one paint type per layer.")
                else:
                    words = [target[found.index(w)] if w in found else w for w in words]
                mname = data()["byHash"].get(new.model, [""])[0]
                if mname:
                    slot = J(f"slotid_vmod_{mname}_base_{PAINT_TYPE_SLOT}")
                    rows = [c for c in st.children.get(v["guid"], []) if c["slot"] == slot]
                    if f["shop"]:
                        if rows:
                            writer.set_column(rows[0]["guid"], I, int(fid, 16))
                        else:
                            writer.add_row(1, v["guid"], int(fid, 16), slot, 1, False)
                    else:
                        remove += [c["guid"] for c in rows if not st.children.get(c["guid"])]
                done.append(f"{label}: paint {f['name'] or 'finish ' + fid}")
            if e.get("mods"):
                if not experimental:
                    raise EditError("experimental_only", "The car editor is experimental: turn on experimental.")
                words, rows_done, rem = _apply_mods(writer, st, v, new.model, words, e["mods"])
                remove += rem
                done += [f"{label}: {x}" for x in rows_done]
            if e.get("bulletproof") is not None:
                if not experimental:
                    raise EditError("experimental_only", "Make Bulletproof is experimental: turn on experimental.")
                on = bool(e["bulletproof"])
                shielded = bulletproof_words(words, new.model, on)
                if shielded != words:
                    words = shielded
                    done.append(f"{label}: " + ("bulletproof" if on else "bulletproof parts off"))
                    if on and not protection(words)["full"]:
                        raise EditError("verify_failed", "The armour parts didn't come out as planned.")
            if words != new.words:
                new = new.with_words(words)
            if new.to_bytes() != rec["raw"]:
                _write_record(writer, st, v, rec, new)
        if remove:
            writer.flush()
            writer.remove_rows(remove)
        writer.verify(st.view)
        GarageState(doc)
    except Exception:
        _restore(doc, snap)
        raise
    return done


def set_plates(doc: JsavDocument, plate: str, guids: list[str] | None = None) -> dict:
    """One plate on many cars at once: every car picked (or every editable car) that can take it, in one change.
    Cars that can't (no record, a shared record, not parked) are listed with why, and the rest go ahead."""
    records.plate_bytes(plate)   # refuses a plate the game can't show before anything is looked at
    st = GarageState(doc)
    picked = [_find_car(st, g) for g in guids] if guids else list(st.vehicles)
    edits, skipped = [], []
    for v in picked:
        cv = _car_view(st, v)
        if cv["editable"]:
            edits.append({"guid": str(v["guid"]), "plate": plate})
        else:
            why = "no record yet" if cv["noRecord"] or cv["record"] is None else (
                "not parked in a garage spot" if not cv["parked"] else "its record can't be edited")
            skipped.append({"guid": str(v["guid"]), "label": cv["label"], "why": why})
    if not edits:
        raise EditError("no_cars", "None of the cars picked can take a plate.")
    done = edit_cars(doc, edits)
    return {"done": done, "skipped": skipped}


def _apply_mods(writer: _Writer, st: GarageState, v: dict, model: int, words: list[int], mods: dict) -> tuple:
    mname = data()["byHash"].get(model, [""])[0]
    if not mname:
        raise EditError("mod_no_model", "STUMF can't name this model's mod slots.")
    labels = dict(data()["mods"]["slots"])
    items = _mod_items()
    done, remove = [], []
    for suffix, part in mods.items():
        options, stock, nullable = _slot_options(model, suffix)
        if not options:
            raise EditError("mod_unknown_slot", f"This car has no {labels.get(suffix, suffix)} slot STUMF can change.")
        held = [w for w in words if w in options]
        if len(held) > 1:
            raise EditError("mod_slot_locked", f"This car holds two {labels.get(suffix, suffix)} parts.")
        slot = J(f"slotid_vmod_{mname}_base_{suffix}")
        rows = [c for c in st.children.get(v["guid"], []) if c["slot"] == slot]
        if len(rows) > 1:
            raise EditError("mod_slot_locked", f"This car holds two {labels.get(suffix, suffix)} rows.")
        if part is None:
            if not held:
                continue
            if not nullable:
                raise EditError("mod_no_stock", f"The {labels.get(suffix, suffix)} can't be left empty on this car.")
            words = [w for w in words if w != held[0]]
            remove += [c["guid"] for c in rows if not st.children.get(c["guid"])]
            done.append(f"{labels.get(suffix, suffix)} stock")
            continue
        w = int(str(part).removeprefix("0x"), 16)
        if w in TRACKER_WORDS or w in TRACKER_ITEMS:
            raise EditError("mod_tracker", "STUMF never fits a tracker.")
        if w not in options:
            raise EditError("mod_unknown_part", "That part doesn't fit that slot on this car.")
        if held and held[0] == w:
            continue
        words = [w if x == held[0] else x for x in words] if held else words + [w]
        item = items.get(w)
        if item:
            if rows:
                writer.set_column(rows[0]["guid"], I, item)
            else:
                writer.add_row(1, v["guid"], item, slot, 1, False)
        elif rows:
            remove += [c["guid"] for c in rows if not st.children.get(c["guid"])]
        done.append(f"{labels.get(suffix, suffix)} {part_label(w)}")
    return words, done, remove


def car_parts(doc: JsavDocument, guid: str) -> dict:
    """The car editor's view of one car: every slot STUMF can change, its options and what the car holds."""
    st = GarageState(doc)
    v = _find_car(st, guid)
    rec = st.car_record(v)
    if rec is None or rec["rec"] is None:
        return {"slots": [], "why": "This car has no record yet."}
    words = rec["rec"].words
    model = rec["rec"].model
    out = []
    for suffix, label in data()["mods"]["slots"]:
        options, stock, nullable = _slot_options(model, suffix)
        if not options:
            continue
        held = [w for w in words if w in options]
        out.append({"slot": suffix, "label": label, "nullable": nullable,
                    "current": f"{held[0]:08x}" if len(held) == 1 else None,
                    "options": [{"part": f"{w:08x}", "label": part_label(w)} for w in options[:400]]})
    return {"slots": out, "model": f"{model:08x}", "editable": _car_view(st, v)["editable"]}


# ------------------------------------------------------------------------------------------------ share codes
def share_code(doc: JsavDocument, guid: str) -> str:
    st = GarageState(doc)
    v = _find_car(st, guid)
    rec = st.car_record(v)
    if rec is None or rec["rec"] is None:
        raise EditError("no_record", "This car has no record to share yet.")
    r = rec["rec"]
    rows = [[c["item"], c["slot"], bool(_values(st.view.inv[LISTS[0]][F])[c["pos"]])]
            for c in st.children.get(v["guid"], []) if c["list"] == 1 and c["item"] not in TRACKER_ITEMS]
    payload = {"v": 1, "model": r.model, "spec": r.spec, "item": v["item"],
               "words": [w for w in r.words if w not in OMITTED], "plate": records.plate_text(r.plate),
               "preset": v["cols"][V_PRESET] & M32, "rows": rows}
    return records.encode_share(json.dumps(payload, separators=(",", ":")).encode())


def import_share(doc: JsavDocument, code: str, plate: str | None = None, spot: str | None = None,
                 experimental: bool = False) -> list[str]:
    try:
        p = json.loads(records.decode_share(code))
        m = model_entry(int(p["model"]))
        words = [int(w) & M32 for w in p["words"]]
        rows = [(int(a) & M32, int(b) & M32, bool(c)) for a, b, c in p.get("rows", [])]
        spec, item = int(p["spec"]) & M32, int(p.get("item", int(m[2], 16))) & M32
    except (ValueError, KeyError, TypeError):
        raise EditError("bad_share", "That share code doesn't hold a car STUMF can read.") from None
    if any(w in TRACKER_WORDS for w in words) or any(r[0] in TRACKER_ITEMS for r in rows):
        raise EditError("bad_share", "That share code holds a tracker.")
    if m[5] != "garage_seen" and not experimental:
        raise EditError("model_not_garageable", "That car isn't one the game parks in a garage: turn on experimental.")
    snap = _snapshot(doc)
    try:
        st = GarageState(doc)
        _guard(st, 1)
        writer = _Writer(st.view)
        serials, keys = st.next_values()
        g, k = _pick_spot(st, spot, experimental)
        old_plate = p.get("plate") or None
        use_plate = plate or (old_plate if old_plate and records.plate_state(old_plate.encode()) == "set" else None)
        build = {"spec": spec, "words": words, "rows": rows or None, "preset": int(p.get("preset", 0)) & M32,
                 "item": item}
        try:
            records.plate_bytes(use_plate) if use_plate else None
        except EditError:
            use_plate = None
        _write_car(writer, st, m, build, g, k, use_plate, serials, keys, f"share/{code[-12:]}/{st.view.next_guid}")
        writer.verify(st.view)
        GarageState(doc)
    except Exception:
        _restore(doc, snap)
        raise
    return [m[3] or m[0]]
