import calendar
import json
import unittest

import synthetic_save as ss
from synthetic_save import CODE

from xboxlab.save import worldstate
from xboxlab.save.arsenal import InventoryView
from xboxlab.save.jsav import EditError, JsavDocument
from xboxlab.save.session import SaveSession

CLOCK = {"$0xc8893d05": 14, "$0xfb8c5018": 5, "$0xae65d6cb": 9, "$0xdbcb068b": 12, "$0xbb64a995": 6, "$0x9ebbbabf": 2026}
VCRR, OTHER = 0xA7E557A1, 0x11223344


def _js(obj) -> bytes:
    return json.dumps(obj, separators=(",", ":")).encode()


def world_jsav(vault: str = "0x00000000", vest: bool = True) -> bytes:
    def h(v):
        return {"$data": "0x%08x" % v}
    simple = _js({CODE: {"$0x765fb4e3": dict(CLOCK)}})
    persist = _js({CODE: {"$0x5399d3f4": dict(CLOCK)}})
    ped = _js({CODE: {"$0xe528fe31": {"$0x0834e1d0": "@H@", "$0x4802abf7": "@M@"}}}).replace(
        b'"@H@"', b"200.000000").replace(b'"@M@"', b"100.000000")
    epoch = calendar.timegm((2026, 7, 12, 14, 5, 9))
    spawn = _js({"$0x24d043f2": {"$0xec2a7ce9": {"$0x45a134ec": {"$0xdee94c27": {"$0x98775f68": epoch}}}}})
    news = _js({"$0x24d043f2": {"$0x94038a79": {"$0x45a134ec": {"$0xfd98f03c": [
        {"$0x4e58752b": h(0xA1), "$0x6fe7bcc4": 0}, {"$0x4e58752b": h(0xA2), "$0x6fe7bcc4": 1},
        {"$0x4e58752b": h(0xA3), "$0x6fe7bcc4": 0}], "$0x0acab837": [{"$0x4e58752b": h(0), "$0x6fe7bcc4": 0}]}}}})
    radio = _js({"$0x24d043f2": {"$0x1ed95b5e": {"$0x45a134ec": {"$0xbc15b440": [
        {"$0x3a1b32bb": h(OTHER), "$0x30712217": h(1), "$0xfc48fc80": False},
        {"$0x3a1b32bb": h(VCRR), "$0x30712217": h(2), "$0xfc48fc80": False},
        {"$0x3a1b32bb": h(OTHER), "$0x30712217": h(3), "$0xfc48fc80": True}],
        "$0x9628c93b": [{"$0x3a1b32bb": {"$data": vault}}]}}}})
    code = [(0x0635CBD9, ss.stats_section()), (0xD3F59A5E, ss.inventory_section(False, vest)),
            (0x6DF5D2CF, ss.unlock_section()), (0x6AC593CA, ss.fog_section()), (0x7E56D644, ss.vehicles_section()),
            (0x9653B39D, ss.looks_section()), (0x22A87829, ss.character_section()), (0xDBF71C51, ss.compendium_section()),
            (0x765FB4E3, simple), (0x5399D3F4, persist), (0xE528FE31, ped)]
    script = [(0x12345678, ss.other_section()), (0x6296C122, ss.ledger_section()), (0x46F14889, ss.physique_section()),
              (0xEC2A7CE9, spawn), (0x94038A79, news), (0x1ED95B5E, radio)]
    return ss.jsav(code=code, script=script)


def session(**kw):
    return SaveSession(world_jsav(**kw), "t", None)


def fresh(s):
    d = JsavDocument.parse(s.doc.to_bytes())
    for sec in d.sections:
        json.loads(sec.text)
    return worldstate.view(d)


class ViewTests(unittest.TestCase):
    def test_reads(self):
        v = worldstate.view(JsavDocument.parse(world_jsav()))
        self.assertEqual(v["clock"], {"hour": 14, "minute": 5, "second": 9, "day": 12, "month": 7, "year": 2026,
                                      "inStep": True})
        self.assertEqual(v["health"]["value"], 200.0)
        self.assertEqual(v["characters"][0]["profile"], -25.0)
        self.assertTrue(v["characters"][0]["vest"]["canRemove"])
        self.assertFalse(v["characters"][1]["vest"]["canRemove"])
        self.assertEqual(v["news"], {"articles": 3, "unread": 2})
        self.assertEqual((v["radio"]["lockedMusic"], v["radio"]["lockedTalk"]), (1, 1))
        self.assertTrue(v["radio"]["vault"]["canUnlock"])

    def test_missing_parts_are_reported(self):
        v = worldstate.view(JsavDocument.parse(ss.jsav()))
        self.assertIsNone(v["clock"])
        self.assertIsNone(v["news"])
        self.assertIn("clock", v["errors"])
        self.assertIn("radio", v["errors"])


class EditTests(unittest.TestCase):
    def test_time_and_health(self):
        s = session()
        s.world_edit({"time": {"hour": 21, "minute": 30}, "health": 250})
        v = fresh(s)
        self.assertEqual((v["clock"]["hour"], v["clock"]["minute"], v["clock"]["second"], v["clock"]["day"]),
                         (21, 30, 0, 12))
        self.assertTrue(v["clock"]["inStep"])
        book = s.doc.sections[s.doc.index_of(0xEC2A7CE9)].json()["$0x24d043f2"]["$0xec2a7ce9"]["$0x45a134ec"]
        self.assertEqual(book["$0xdee94c27"]["$0x98775f68"], calendar.timegm((2026, 7, 12, 21, 30, 0)))
        self.assertEqual(v["health"]["value"], 250.0)
        for bad in ({"time": {"hour": 24, "minute": 0}}, {"time": {"hour": 1, "minute": 60}}, {"health": 0},
                    {"health": 251}, {"time": "noon"}, {}):
            before = s.doc.to_bytes()
            with self.assertRaises(EditError):
                s.world_edit(bad)
            self.assertEqual(s.doc.to_bytes(), before)

    def test_profile(self):
        s = session()
        with self.assertRaises(EditError):
            s.world_edit({"jason": {"profile": "professional"}})
        s.world_edit({"jason": {"profile": "professional"}, "lucia": {"profile": -60.5}, "experimental": True})
        v = fresh(s)
        self.assertEqual((v["characters"][0]["profile"], v["characters"][1]["profile"]), (-60.5, 4.0))
        with self.assertRaises(EditError):
            s.world_edit({"lucia": {"profile": 5}, "experimental": True})
        with self.assertRaises(EditError):
            s.world_edit({"lucia": {"profileLevel": 0}, "experimental": True})   # this save holds no level
        with self.assertRaises(EditError):
            s.world_edit({"lucia": {"colour": 1}, "experimental": True})

    def test_remove_vest(self):
        s = session()
        doc = s.doc
        before = len(InventoryView(doc, 0).rows)
        # Lucia's armour as a vest wearer has it: 150 of 150 on the vest part, cached
        s.character_edit("armour", {"who": "lucia"})
        self.assertGreater(fresh(s)["characters"][0]["vest"]["armour"], 0)
        out = s.world_edit({"lucia": {"removeVest": True}, "experimental": True})
        self.assertIn("vest removed", out["done"][0])
        v = fresh(s)["characters"][0]["vest"]
        self.assertEqual((v["rows"], v["armour"], v["canRemove"]), (0, 0.0, False))
        self.assertEqual(len(InventoryView(s.doc, 0).rows), before - 1)
        again = s.world_edit({"lucia": {"removeVest": True}, "experimental": True})
        self.assertIn("no vest", again["done"][0])
        s.undo()
        s.undo()
        self.assertEqual(len(InventoryView(s.doc, 0).rows), before)

    def test_news_and_radio(self):
        s = session()
        with self.assertRaises(EditError):
            s.world_edit({"news": "read"})
        s.world_edit({"news": "read", "radio": "music", "experimental": True})
        v = fresh(s)
        self.assertEqual(v["news"]["unread"], 0)
        self.assertEqual((v["radio"]["lockedMusic"], v["radio"]["lockedTalk"]), (0, 1))
        sib = s.doc.sections[s.doc.index_of(0x94038A79)].json()["$0x24d043f2"]["$0x94038a79"]["$0x45a134ec"]["$0x0acab837"]
        self.assertEqual(sib[0]["$0x6fe7bcc4"], 0)    # the sibling row is never written
        s.world_edit({"radio": "all", "experimental": True})
        self.assertEqual(fresh(s)["radio"]["lockedTalk"], 0)
        s.world_edit({"radio": "vault", "experimental": True})
        self.assertTrue(fresh(s)["radio"]["vault"]["unlocked"])
        text = s.doc.text(s.doc.index_of(0x1ED95B5E))
        self.assertIn('"$0x9628c93b":[{"$0x3a1b32bb":{"$data":"0x914c61b6"}}]', text)
        with self.assertRaises(EditError):
            s.world_edit({"radio": "jazz", "experimental": True})

    def test_vault_in_another_shape_is_left(self):
        s = session(vault="0x12345678")
        with self.assertRaises(EditError):
            s.world_edit({"radio": "vault", "experimental": True})

    def test_one_undo_for_the_whole_edit(self):
        s = session()
        original = s.doc.to_bytes()
        s.world_edit({"time": {"hour": 3, "minute": 0}, "news": "read", "experimental": True})
        self.assertEqual(len(s.summary()["changes"]), 1)
        s.undo()
        self.assertEqual(s.doc.to_bytes(), original)


if __name__ == "__main__":
    unittest.main()
