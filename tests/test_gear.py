import json
import unittest

from synthetic_save import jsav

from xboxlab.save import gear
from xboxlab.save.jsav import EditError, JsavDocument
from xboxlab.save.session import SaveSession
from xboxlab.save.statsedit import StatTable

NIPPER = "a0f6d6a7"          # weaponspec_pistol_civilian_default
HEAVY_BARREL, STD_BARREL = "d8d1a801", "a73204b2"
OVERSIZED_GRIP = "f1e22b6f"
ASSASSIN = "b1ac303b"        # a standout variant of the Nipper, only seen in edited saves


def session():
    s = SaveSession(jsav(), "t", None)
    s.add_guns(0, ["weaponspec_pistol_civilian_default"])
    return s


def slot(detail, sid):
    return next(x for x in detail["slots"] if x["slot"] == sid)


def stat(d, base, qual):
    rows = StatTable(d).find(base, qual)
    return rows[0]["value"] if rows else None


class DataTests(unittest.TestCase):
    def test_catalogue_loads(self):
        d = gear.data()
        self.assertGreater(len(d["parts"]), 1000)
        self.assertGreater(len(d["variants"]), 100)
        self.assertIn(HEAVY_BARREL, d["partById"])
        self.assertIn(ASSASSIN, d["variantById"])


class CompendiumTests(unittest.TestCase):
    def test_new_gun_is_discovered(self):
        d = JsavDocument.parse(jsav())
        self.assertEqual(gear.compendium_view(d)["listed"], 2)
        s = SaveSession(jsav(), "t", None)
        r = s.add_guns(0, ["weaponspec_pistol_civilian_default"])
        self.assertEqual(r["compendium"]["added"], 1)
        self.assertEqual(gear.compendium_view(s.doc)["listed"], 3)
        self.assertEqual(stat(s.doc, "studied", "weapons"), 4)
        again = gear.discover_owned(s.doc)
        self.assertEqual(again["added"], 0)


class PartTests(unittest.TestCase):
    def test_add_and_fit_parts(self):
        s = session()
        r = s.gear_edit("parts", {"character": 0, "gun": NIPPER, "ids": [HEAVY_BARREL, OVERSIZED_GRIP], "fit": True})
        self.assertEqual(r["done"], ["Heavy", "Oversized Polymer"])
        det = s.gear_gun(0, NIPPER)
        barrel = {p["id"]: p["fitted"] for p in slot(det, "d2d947ae")["held"]}
        self.assertEqual(barrel, {STD_BARREL: False, HEAVY_BARREL: True})
        s.gear_edit("fit", {"character": 0, "gun": NIPPER, "id": STD_BARREL})
        det = gear.gun_detail(JsavDocument.parse(s.doc.to_bytes()), 0, NIPPER)
        barrel = {p["id"]: p["fitted"] for p in slot(det, "d2d947ae")["held"]}
        self.assertEqual(barrel, {STD_BARREL: True, HEAVY_BARREL: False})
        for sec in s.doc.sections:
            json.loads(sec.text)

    def test_parts_are_not_added_twice(self):
        s = session()
        s.gear_edit("parts", {"character": 0, "gun": NIPPER, "ids": [HEAVY_BARREL]})
        r = s.gear_edit("parts", {"character": 0, "gun": NIPPER, "ids": [HEAVY_BARREL]})
        self.assertEqual(r["done"], [])
        held = [p["id"] for p in slot(s.gear_gun(0, NIPPER), "d2d947ae")["held"]]
        self.assertEqual(held.count(HEAVY_BARREL), 1)

    def test_edited_only_parts_need_experimental(self):
        s = session()
        det = s.gear_gun(0, NIPPER)
        exp = next(p for x in det["slots"] for p in x["offer"] if p["experimental"])
        with self.assertRaises(EditError):
            s.gear_edit("parts", {"character": 0, "gun": NIPPER, "ids": [exp["id"]]})
        r = s.gear_edit("parts", {"character": 0, "gun": NIPPER, "ids": [exp["id"]], "experimental": True})
        self.assertEqual(len(r["done"]), 1)

    def test_part_for_another_gun_is_refused(self):
        s = session()
        other = next(p for p in gear.data()["parts"] if NIPPER not in p.get("guns", [NIPPER]))
        with self.assertRaises(EditError):
            s.gear_edit("parts", {"character": 0, "gun": NIPPER, "ids": [other["id"]], "experimental": True})

    def test_unowned_gun(self):
        s = SaveSession(jsav(), "t", None)
        with self.assertRaises(EditError):
            s.gear_edit("parts", {"character": 0, "gun": NIPPER, "ids": [HEAVY_BARREL]})


class VariantTests(unittest.TestCase):
    def test_variant_needs_experimental_then_adds(self):
        s = session()
        with self.assertRaises(EditError):
            s.gear_edit("variants", {"character": 0, "ids": [ASSASSIN]})
        r = s.gear_edit("variants", {"character": 0, "ids": [ASSASSIN], "experimental": True})
        self.assertEqual(r["done"], ["Assassin Nipper .38"])
        v = next(x for x in r["gear"]["characters"][0]["variants"] if x["id"] == ASSASSIN)
        self.assertTrue(v["held"])
        kits = s.gear_gun(0, NIPPER)["kits"]
        self.assertEqual(len(kits), 2)
        self.assertTrue(any(k["id"] == ASSASSIN and not k["inUse"] for k in kits))

    def test_undo(self):
        s = session()
        n = len(s.summary()["changes"])
        s.gear_edit("parts", {"character": 0, "gun": NIPPER, "ids": [HEAVY_BARREL], "fit": True})
        self.assertEqual(s.summary()["changes"][-1]["label"], "Gear")
        s.undo()
        self.assertEqual(len(s.summary()["changes"]), n)
        held = [p["id"] for p in slot(s.gear_gun(0, NIPPER), "d2d947ae")["held"]]
        self.assertEqual(held, [STD_BARREL])


if __name__ == "__main__":
    unittest.main()
