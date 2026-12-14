"""The Money tab's cash, savings and stash editors write through the batched writer (arsenal._Writer)."""
import unittest
from unittest import mock

from synthetic_save import jsav

from xboxlab.save import arsenal, editors
from xboxlab.save.jsav import EditError, JsavDocument


def doc():
    return JsavDocument.parse(jsav())


class MoneyWriterTests(unittest.TestCase):
    def setUp(self):
        self.sets, self.verifies = [], []
        real_set, real_verify = arsenal._Writer.set, arsenal._Writer.verify
        test = self

        def spy_set(writer, section, path, token):
            test.sets.append((section, list(path), token))
            return real_set(writer, section, path, token)

        def spy_verify(writer, *a, **k):
            test.verifies.append(1)
            return real_verify(writer, *a, **k)

        patches = [mock.patch.object(arsenal._Writer, "set", spy_set), mock.patch.object(arsenal._Writer, "verify", spy_verify),
                   mock.patch.object(JsavDocument, "set_value", side_effect=AssertionError("set_value used"))]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)

    def test_cash_goes_through_the_writer_in_one_pass(self):
        d = doc()
        r = editors.set_cash(d, 0, 20000)
        self.assertEqual((r["from"], r["to"]), (1500, 20000))
        self.assertEqual(len(self.verifies), 1)
        self.assertEqual(len(self.sets), 3)            # wallet row, pocket stat, combined stat
        self.assertIn("20000", [t for _, _, t in self.sets])

    def test_savings_and_stash_go_through_the_writer(self):
        d = doc()
        editors.set_account(d, 0, "savings", 4000)
        editors.set_account(d, 0, "stash", 20000)
        editors.set_account(d, 0, "checking", 60000)
        self.assertEqual(len(self.verifies), 3)
        self.assertTrue(self.sets)

    def test_failed_read_back_leaves_the_save_untouched(self):
        d = doc()
        before = d.to_bytes()
        with mock.patch.object(editors._Batch, "commit", side_effect=EditError("verify_failed", "boom")):
            with self.assertRaises(EditError):
                editors.set_cash(d, 0, 20000)
            with self.assertRaises(EditError):
                editors.set_account(d, 0, "savings", 4000)
        self.assertEqual(d.to_bytes(), before)

    def test_out_of_range_and_stale_change_nothing(self):
        d = doc()
        before = d.to_bytes()
        with self.assertRaises(EditError):
            editors.set_cash(d, 0, editors.CASH_LIMIT + 1)
        with self.assertRaises(EditError):
            editors.set_account(d, 0, "savings", 10 ** 9)
        batch = editors._Batch(d)
        inv = editors.Inventory(d)
        wallet = next(r for r in inv.items[0] if inv.is_wallet_cash(r))
        with self.assertRaises(EditError) as c:
            batch.set(inv.index, inv.path(0, wallet.row), 5, expect=wallet.quantity + 1)
        self.assertEqual(c.exception.code, "stale")
        self.assertEqual(d.to_bytes(), before)



class SameBytesTests(unittest.TestCase):
    def test_cash_writes_what_one_value_at_a_time_wrote(self):
        """The batched writer gives exactly the bytes the old one-value-at-a-time edits gave."""
        new = doc()
        editors.set_cash(new, 0, 20000)
        old = doc()
        inv = editors.Inventory(old)
        wallet = next(r for r in inv.items[0] if inv.is_wallet_cash(r))
        old.set_value(inv.index, inv.path(0, wallet.row), 20000, expect=wallet.quantity)
        stats = editors.Stats(old)
        for base in (editors.STAT_CASH, editors.STAT_COMBINED):
            row = stats.find(base, 1)
            stats.set(row.group, row.row, int(row.value) + 20000 - wallet.quantity, expect=row.value, allow_protected=True)
        self.assertEqual(new.to_bytes(), old.to_bytes())

if __name__ == "__main__":
    unittest.main()
