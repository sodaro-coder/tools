import json
import unittest

from synthetic_save import jsav

from xboxlab.save import bank
from xboxlab.save.jsav import EditError, JsavDocument
from xboxlab.save.session import SaveSession
from xboxlab.save.statsedit import StatTable


def doc(**kw):
    return JsavDocument.parse(jsav(**kw))


def roundtrip(d):
    again = JsavDocument.parse(d.to_bytes())
    for s in again.sections:
        json.loads(s.text)
    return again


def lucia(d):
    return bank.view(d)["characters"][0]


def stat(d, base, owner):
    rows = StatTable(d).find(base, owner=owner)
    return rows[0]["value"] if rows else None


class ViewTests(unittest.TestCase):
    def test_reads_accounts(self):
        c = lucia(doc())
        self.assertEqual(c["checking"]["value"], 5000)
        self.assertEqual(c["checking"]["tier"], "Silver")
        self.assertFalse(c["checking"]["needsRepair"])
        self.assertEqual(c["pending"]["value"], 1000)
        self.assertTrue(c["pending"]["queue"])
        self.assertEqual(c["savings"]["missing"], 4)
        self.assertEqual(bank.view(doc())["characters"][1].get("checking"), None)

    def test_foreign_boxes_are_found(self):
        c = lucia(doc(foreign=True))["checking"]
        self.assertTrue(c["needsRepair"])
        self.assertEqual((c["foreignBoxes"], c["foreignMoney"]), (1, 30000))


class CheckingTests(unittest.TestCase):
    def test_tier_adds_the_missing_box(self):
        d = doc()
        r = bank.set_checking(d, 0, 300000, tier=2)
        self.assertEqual((r["from"], r["to"], r["addedBoxes"]), (5000, 300000, ["Gold"]))
        c = lucia(roundtrip(d))["checking"]
        self.assertEqual(c["tier"], "Gold")
        self.assertEqual(c["value"], 300000)
        self.assertEqual(stat(d, "moneyownednowbank", 1), 300000)

    def test_over_own_boxes_needs_stacks(self):
        d = doc()
        with self.assertRaises(EditError):
            bank.set_checking(d, 0, 200000)
        self.assertEqual(lucia(d)["checking"]["value"], 5000)

    def test_stacks(self):
        d = doc()
        bank.set_checking(d, 0, 300000, tier=2)
        r = bank.set_checking(d, 0, 1000000, stacks=True)
        self.assertEqual(r["stacks"], 6)
        self.assertTrue(r["experimental"])
        c = lucia(roundtrip(d))["checking"]
        self.assertEqual((c["value"], c["stacks"], c["stacked"]), (1000000, 6, 500000))
        # back down: stacks are emptied first
        bank.set_checking(d, 0, 100000, stacks=True)
        c = lucia(roundtrip(d))["checking"]
        self.assertEqual((c["value"], c["stacked"]), (100000, 0))

    def test_bad_amounts(self):
        d = doc()
        for bad in (-1, 10 ** 10, "x"):
            with self.assertRaises(EditError):
                bank.set_checking(d, 0, bad)
        with self.assertRaises(EditError):
            bank.set_checking(d, 1, 100)

    def test_refused_until_repaired(self):
        d = doc(foreign=True)
        with self.assertRaises(EditError) as e:
            bank.set_checking(d, 0, 50000)
        self.assertEqual(e.exception.code, "needs_repair")

    def test_repair(self):
        d = doc(foreign=True)
        r = bank.repair(d, 0)
        self.assertEqual((r["moved"], r["removedBoxes"], r["to"]), (30000, 1, 35000))
        c = lucia(roundtrip(d))["checking"]
        self.assertFalse(c["needsRepair"])
        self.assertEqual((c["spendable"], c["stuck"]), (35000, 0))
        bank.set_checking(d, 0, 90000)
        self.assertEqual(lucia(d)["checking"]["value"], 90000)


class OtherAccountTests(unittest.TestCase):
    def test_savings_adds_boxes(self):
        d = doc()
        r = bank.set_savings(d, 0, 2000000)
        self.assertEqual((r["to"], r["addedBoxes"]), (2000000, 4))
        s = lucia(roundtrip(d))["savings"]
        self.assertEqual((s["value"], s["missing"]), (2000000, 0))
        self.assertEqual(stat(d, "moneyownednowsavings", 1), 2000000)

    def test_stash(self):
        d = doc()
        bank.set_stash(d, 0, 15000)
        self.assertEqual(lucia(roundtrip(d))["stash"]["value"], 15000)
        with self.assertRaises(EditError):
            bank.set_stash(d, 0, 20001)

    def test_pending(self):
        d = doc()
        r = bank.set_pending(d, 0, 120000)
        self.assertEqual((r["to"], r["entries"], r["chunk"]), (120000, 3, 50000))
        p = lucia(roundtrip(d))["pending"]
        self.assertEqual((p["value"], p["entries"]), (120000, 3))
        r = bank.set_pending(d, 0, 0)
        self.assertEqual(lucia(roundtrip(d))["pending"]["entries"], 0)


class SessionTests(unittest.TestCase):
    def test_edit_and_undo(self):
        s = SaveSession(jsav(foreign=True), "t", None)
        s.bank_edit("repair", {"character": 0})
        s.bank_edit("checking", {"character": 0, "amount": 400000, "tier": 2})
        self.assertEqual([c["label"] for c in s.summary()["changes"]][-2:], ["Bank", "Bank"])
        self.assertEqual(s.bank()["characters"][0]["checking"]["value"], 400000)
        s.undo()
        self.assertEqual(s.bank()["characters"][0]["checking"]["value"], 35000)
        s.undo()
        self.assertTrue(s.bank()["characters"][0]["checking"]["needsRepair"])
        with self.assertRaises(EditError):
            s.bank_edit("nope", {"character": 0})


if __name__ == "__main__":
    unittest.main()
