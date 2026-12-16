import json
import unittest

from synthetic_save import jsav

from xboxlab.save import bodyshape, wardrobe
from xboxlab.save.jsav import EditError, JsavDocument
from xboxlab.save.session import SaveSession

BUILD = int(bodyshape.data()["shapeKits"]["1e047664"][:8], 16)   # a build kit: a body-shape kit no slider offers


def body_save() -> bytes:
    """The standard synthetic save with a build kit in Lucia's and Jason's base and 0x13cbed55 looks, before the hair,
    as game-written saves hold their body."""
    doc = JsavDocument.parse(jsav())
    looks = wardrobe.Looks(doc)
    w = wardrobe._Writer(None, doc)
    plan = wardrobe._KitPlan(looks)
    for ch in (0, 1):
        for rec in looks.looks(ch):
            if rec["key"] in (0x3DB5F65A, 0x13CBED55):
                entries = plan.get(rec)
                plan.plans[(rec["ei"], rec["ri"])] = entries[:1] + [(BUILD, wardrobe.BASE_STATE, None)] + entries[1:]
    plan.write(w)
    w.flush()
    return doc.to_bytes()


def session(raw=None):
    return SaveSession(raw or body_save(), "t", None)


def kits(s, ch=0, key=0x3DB5F65A):
    looks = wardrobe.Looks(JsavDocument.parse(s.doc.to_bytes()))
    return [n for n, _ in looks.record(ch, key)["kits"]]


def control(label):
    return next(c for c in bodyshape.data()["controls"] if c["label"] == label)


class DataTests(unittest.TestCase):
    def test_table(self):
        d = bodyshape.data()
        self.assertEqual(len(d["controls"]), 35)
        self.assertEqual(len({c["layer"] for c in d["controls"]}), 35)
        for c in d["controls"]:
            self.assertGreaterEqual(len(c["steps"]), 5, c["label"])
            for _, kit in c["steps"]:
                self.assertEqual(d["layerOf"][int(kit, 16)], c["layer"])

    def test_code_round_trip(self):
        shape = {control("Chest volume")["layer"]: 0.5, control("Biceps muscle")["layer"]: 1.0}
        self.assertEqual(bodyshape.decode_code(bodyshape.encode_code(shape)), shape)
        for bad in ("", "SG2-xyz", "STUMF-BODY1-!!!!"):
            with self.assertRaises(EditError):
                bodyshape.decode_code(bad)


class ViewTests(unittest.TestCase):
    def test_no_body_yet(self):
        v = bodyshape.view(JsavDocument.parse(jsav()))
        self.assertFalse(v["characters"][0]["available"])
        self.assertTrue(v["characters"][0]["reason"])

    def test_view(self):
        v = bodyshape.view(JsavDocument.parse(body_save()))
        lucia = v["characters"][0]
        self.assertTrue(lucia["available"])
        self.assertEqual(lucia["records"], 2)
        self.assertEqual(len(lucia["controls"]), 35)
        self.assertTrue(all(c["value"] is None for c in lucia["controls"]))


class EditTests(unittest.TestCase):
    def test_set_goes_after_the_body_before_the_hair(self):
        s = session()
        chest, biceps = control("Chest volume"), control("Biceps muscle")
        with self.assertRaises(EditError):
            s.body_edit("set", {"who": "lucia", "shape": {chest["layer"]: 0.5}})
        before = kits(s)
        s.body_edit("set", {"who": "lucia", "shape": {chest["layer"]: 0.5, biceps["layer"]: 1.0},
                            "experimental": True})
        after = kits(s)
        k_chest = int(dict((a, k) for a, k in chest["steps"])[0.5], 16)
        k_biceps = int(dict((a, k) for a, k in biceps["steps"])[1.0], 16)
        at = after.index(BUILD)
        self.assertEqual(set(after[at + 1:at + 3]), {k_chest, k_biceps})
        self.assertEqual([k for k in after if k not in (k_chest, k_biceps)], before)
        self.assertIn(k_chest, kits(s, key=0x13CBED55))
        self.assertNotIn(k_chest, kits(s, 1))                       # Jason untouched
        v = bodyshape.view(s.doc)["characters"][0]
        self.assertEqual({c["label"]: c["value"] for c in v["controls"] if c["value"] is not None},
                         {"Chest volume": 0.5, "Biceps muscle": 1.0})
        # a new amount replaces the old kit; one kit per control
        s.body_edit("set", {"who": "lucia", "shape": {chest["layer"]: -0.3}, "experimental": True})
        after2 = kits(s)
        self.assertNotIn(k_chest, after2)
        self.assertEqual(sum(1 for k in after2 if bodyshape.data()["stepOf"].get(k, ("",))[0] == chest["layer"]), 1)
        # null takes that control out
        s.body_edit("set", {"who": "lucia", "shape": {chest["layer"]: None}, "experimental": True})
        self.assertNotIn(chest["layer"], {bodyshape.data()["stepOf"][k][0] for k in kits(s)
                                          if k in bodyshape.data()["stepOf"]})
        for sec in JsavDocument.parse(s.doc.to_bytes()).sections:
            json.loads(sec.text)

    def test_clear_gives_the_record_back(self):
        s = session()
        before = kits(s)
        original = s.doc.to_bytes()
        s.body_edit("set", {"who": "lucia", "shape": {control("Butt fat")["layer"]: 1.0}, "experimental": True})
        s.body_edit("clear", {"who": "lucia"})
        self.assertEqual(kits(s), before)
        self.assertEqual(s.doc.to_bytes(), original)

    def test_code(self):
        s = session()
        s.body_edit("set", {"who": "jason", "shape": {control("Neck muscle")["layer"]: 0.6}, "experimental": True})
        code = bodyshape.view(s.doc)["characters"][1]["code"]
        self.assertTrue(code.startswith("STUMF-BODY1-"))
        s.body_edit("set", {"who": "jason", "shape": {control("Calf fat")["layer"]: 0.2}, "experimental": True})
        s.body_edit("code", {"who": "jason", "code": code, "experimental": True})
        v = bodyshape.view(s.doc)["characters"][1]
        self.assertEqual({c["label"]: c["value"] for c in v["controls"] if c["value"] is not None}, {"Neck muscle": 0.6})

    def test_refusals_leave_the_save(self):
        s = session()
        original = s.doc.to_bytes()
        for d in ({"who": "lucia", "shape": {"nope": 0.5}}, {"who": "lucia", "shape": {control("Chest volume")["layer"]: 0.55}},
                  {"who": "lucia", "shape": {}}, {"who": "nobody", "shape": {control("Chest volume")["layer"]: 0.5}}):
            with self.assertRaises(EditError):
                s.body_edit("set", {**d, "experimental": True})
        with self.assertRaises(EditError):
            SaveSession(jsav(), "t", None).body_edit("set", {"who": "lucia", "experimental": True,
                                                              "shape": {control("Chest volume")["layer"]: 0.5}})
        self.assertEqual(s.doc.to_bytes(), original)
        self.assertEqual(s.summary()["changes"], [])

    def test_slider_left_after_the_hair_moves_up(self):
        s = session()
        doc = s.doc
        looks = wardrobe.Looks(doc)
        rec = looks.record(0, 0x3DB5F65A)
        late = int(control("Hip fat")["steps"][0][1], 16)
        plan = wardrobe._KitPlan(looks)
        plan.get(rec)
        plan.add(rec, late)
        w = wardrobe._Writer(None, doc)
        plan.write(w)
        w.flush()
        self.assertEqual(kits(s)[-1], late)
        s.body_edit("set", {"who": "lucia", "shape": {control("Chest volume")["layer"]: 0.1}, "experimental": True})
        after = kits(s)
        self.assertEqual(after.index(late), after.index(BUILD) + 1)

    def test_undo(self):
        s = session()
        original = s.doc.to_bytes()
        s.body_edit("set", {"who": "lucia", "shape": {control("Chest volume")["layer"]: 1.0}, "experimental": True})
        self.assertEqual(s.summary()["changes"][-1]["label"], "Body shape")
        s.undo()
        self.assertEqual(s.doc.to_bytes(), original)


if __name__ == "__main__":
    unittest.main()
