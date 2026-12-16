import json
import unittest

from synthetic_save import jsav

from xboxlab.save import character
from xboxlab.save.jsav import EditError, JsavDocument
from xboxlab.save.session import SaveSession


def session(**kw):
    return SaveSession(jsav(**kw), "t", None)


def stat(view, key):
    return next(s for s in view["stats"] if s["key"] == key)


def lucia(view):
    return view["people"][0]


def fresh(s):
    d = JsavDocument.parse(s.doc.to_bytes())
    for sec in d.sections:
        json.loads(sec.text)
    return character.view(d)


class DataTests(unittest.TestCase):
    def test_named_stats(self):
        d = character.data()
        self.assertGreaterEqual(len(d["stats"]), 90)
        self.assertEqual(len({s["key"] for s in d["stats"]}), len(d["stats"]))
        for s in d["stats"]:
            self.assertTrue(s["label"] and s["help"], s["key"])
        self.assertTrue(any(s["cat"] == "trophies" for s in d["stats"]))


class ViewTests(unittest.TestCase):
    def test_reads_the_save(self):
        v = character.view(JsavDocument.parse(jsav(vest=True)))
        self.assertEqual(stat(v, "weapon_kills")["values"]["total"]["value"], 42)
        self.assertEqual(stat(v, "dist_total")["values"]["lucia"]["value"], 12345.5)
        p = lucia(v)
        self.assertEqual([b["value"] for b in p["bars"]], [60, 50, 40, 30])
        self.assertFalse(any(b["outOfStep"] for b in p["bars"]))
        self.assertEqual({lv["key"]: lv["value"] for lv in p["levels"]}, {"strength": 1, "cardio": 0, "focus": 0, "weight": 2})
        self.assertEqual(p["body"], 6)
        self.assertTrue(p["armour"]["vest"])
        self.assertFalse(v["people"][1]["armour"]["vest"])


class StatTests(unittest.TestCase):
    def test_owner_value_moves_total(self):
        s = session()
        s.character_edit("stat", {"key": "weapon_kills", "who": "lucia", "value": 20})
        k = stat(fresh(s), "weapon_kills")["values"]
        self.assertEqual((k["total"]["value"], k["lucia"]["value"], k["jason"]["value"]), (50, 20, 30))
        s.character_edit("stat", {"key": "time_played", "who": "jason", "value": 5000000, "keepTotal": False})
        t = stat(fresh(s), "time_played")["values"]
        self.assertEqual((t["total"]["value"], t["jason"]["value"]), (7200000, 5000000))

    def test_flag_and_caps(self):
        s = session()
        s.character_edit("stat", {"key": "gadget_binoculars", "who": "lucia", "value": True})
        self.assertIs(stat(fresh(s), "gadget_binoculars")["values"]["lucia"]["value"], True)
        with self.assertRaises(EditError):
            s.character_edit("stat", {"key": "stunt_jumps", "who": "total", "value": 10 ** 6})
        with self.assertRaises(EditError):
            s.character_edit("stat", {"key": "stunt_jumps", "who": "lucia", "value": 5})
        with self.assertRaises(EditError):
            s.character_edit("stat", {"key": "nope", "who": "total", "value": 5})


class BodyTests(unittest.TestCase):
    def test_bar_sets_every_copy(self):
        s = session()
        s.character_edit("bar", {"who": "lucia", "bar": "health", "value": 100})
        b = lucia(fresh(s))["bars"][0]
        self.assertEqual(b["copies"], [100, 100, 100, 100])
        with self.assertRaises(EditError):
            s.character_edit("bar", {"who": "lucia", "bar": "health", "value": 101})

    def test_levels(self):
        s = session()
        s.character_edit("level", {"who": "lucia", "level": "strength", "value": 4})
        p = lucia(fresh(s))
        lv = {x["key"]: x for x in p["levels"]}
        self.assertEqual((lv["strength"]["value"], lv["strength"]["stat"]), (4, 4))
        self.assertEqual((lv["weight"]["value"], lv["weight"]["stat"]), (0, 0))
        self.assertEqual(p["body"], 16)
        with self.assertRaises(EditError):
            s.character_edit("level", {"who": "jason", "level": "strength", "value": 4})
        with self.assertRaises(EditError):
            s.character_edit("level", {"who": "lucia", "level": "weight", "value": 2})
        s.character_edit("level", {"who": "jason", "level": "cardio", "value": 3})
        self.assertEqual({x["key"]: x["value"] for x in fresh(s)["people"][1]["levels"]}["cardio"], 3)

    def test_skills_meter_armour(self):
        s = session(vest=True)
        with self.assertRaises(EditError):
            s.character_edit("skills", {"who": "lucia", "value": 99})
        s.character_edit("skills", {"who": "lucia", "value": 99, "experimental": True})
        s.character_edit("meter", {"who": "lucia"})
        s.character_edit("armour", {"who": "lucia"})
        p = lucia(fresh(s))
        self.assertEqual(p["skills"]["values"], [99] * 7)
        self.assertEqual(p["meter"]["value"], 100)
        self.assertEqual((p["armour"]["value"], p["armour"]["max"]), (150.0, 150.0))
        with self.assertRaises(EditError):
            s.character_edit("armour", {"who": "jason"})

    def test_repair_body(self):
        s = session()
        # break Lucia's body the way an older editor did: strength 4 and weight 3 with a body value of 0
        rec = ["$0x24d043f2", "$0x46f14889", "$0x45a134ec", "$0x149f1b42"]
        sec = s.doc.index_of(0x46F14889)
        for key, value in (("$0x2c4379f2", 4), ("$0x1f03ac22", 3), ("$0x98a91935", 0)):
            s.doc.set_value(sec, rec + [key], value)
        check = lucia(fresh(s))["bodyCheck"]
        self.assertTrue(check["needsRepair"])
        self.assertIn("top_weight", check["problems"])
        self.assertIn("body_value", check["problems"])
        self.assertEqual((check["pick"], check["expected"]), (3, 15))
        out = s.character_edit("repairBody", {"who": "lucia"})
        self.assertEqual((out["strength"], out["weight"], out["body"]), (3, 3, 15))
        p = lucia(fresh(s))
        lv = {x["key"]: x for x in p["levels"]}
        self.assertEqual((lv["strength"]["value"], lv["strength"]["stat"], lv["weight"]["value"], lv["weight"]["stat"]),
                         (3, 3, 3, 3))
        self.assertEqual(p["body"], 15)
        self.assertFalse(p["bodyCheck"]["needsRepair"], p["bodyCheck"])
        # the top strength takes the weight to 0
        s.character_edit("repairBody", {"who": "lucia", "strength": 4})
        p = lucia(fresh(s))
        self.assertEqual((p["body"], p["bodyCheck"]["problems"]), (16, []))
        with self.assertRaises(EditError):
            s.character_edit("repairBody", {"who": "lucia", "strength": 5})
        before = s.doc.to_bytes()
        with self.assertRaises(EditError):
            s.character_edit("repairBody", {"who": "jason", "strength": 4})
        self.assertEqual(s.doc.to_bytes(), before)
        s.undo()
        self.assertEqual(lucia(fresh(s))["body"], 15)

    def test_max_stats(self):
        s = session()
        with self.assertRaises(EditError):
            s.character_edit("maxStats", {})
        out = s.character_edit("maxStats", {"experimental": True})
        self.assertGreater(out["raised"], 0)
        v = fresh(s)
        k = stat(v, "weapon_kills")
        cap = next(x for x in character.data()["stats"] if x["key"] == "weapon_kills")["cap"]
        self.assertEqual(k["values"]["lucia"]["value"], cap)
        self.assertEqual(k["values"]["total"]["value"], 2 * cap)
        jumps = stat(v, "stunt_jumps")["values"]["total"]["value"]
        self.assertLess(jumps, 130)  # trophy counters only on request
        again = s.character_edit("maxStats", {"experimental": True})
        self.assertEqual(again["raised"], 0)
        s.character_edit("maxStats", {"experimental": True, "includeTrophies": True})
        self.assertEqual(stat(fresh(s), "stunt_jumps")["values"]["total"]["value"], 130)

    def test_undo(self):
        s = session()
        s.character_edit("bar", {"who": "lucia", "bar": "stamina", "value": 90})
        self.assertEqual(s.summary()["changes"][-1]["label"], "Character")
        s.undo()
        self.assertEqual(lucia(s.character())["bars"][1]["value"], 50)
        self.assertEqual(s.summary()["changes"], [])


if __name__ == "__main__":
    unittest.main()
