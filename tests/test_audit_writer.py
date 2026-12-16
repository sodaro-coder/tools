"""Every save edit goes through the batched writer, and list positions are never negative."""
import unittest
from unittest import mock

import synthetic_save as ss

from xboxlab.save import arsenal, jsav as jsav_mod, world
from xboxlab.save.jsav import EditError, JsavDocument


class WriterRuleTests(unittest.TestCase):
    def test_locate_refuses_negative_and_true_false_indexes(self):
        text = '{"a":[10,20,30]}'
        self.assertEqual(jsav_mod.locate(text, ["a", 2]), (12, 14))
        for step in (-1, -3, True, False):
            with self.assertRaises(EditError):
                jsav_mod.locate(text, ["a", step])

    def test_set_value_refuses_a_negative_index_and_changes_nothing(self):
        doc = JsavDocument.parse(ss.jsav())
        index = doc.index_of(jsav_mod.SEC_STATS)
        group = next(g for g in doc.sections[index].json()[jsav_mod.CODE_BLOCK][f"$0x{jsav_mod.SEC_STATS:08x}"]
                     if g == "$0x97232209")
        before = [s.text for s in doc.sections]
        node = doc.sections[index].json()[jsav_mod.CODE_BLOCK][f"$0x{jsav_mod.SEC_STATS:08x}"][group]["$0x450ce2f0"]
        base = [jsav_mod.CODE_BLOCK, f"$0x{jsav_mod.SEC_STATS:08x}", group, "$0x450ce2f0"] + (
            ["$data"] if isinstance(node, dict) else [])
        with self.assertRaises(EditError):
            doc.set_value(index, base + [-1], 5)
        with self.assertRaises(EditError):
            doc.set_value(-1, base + [0], 5)
        self.assertEqual([s.text for s in doc.sections], before)

    def test_single_values_and_the_map_go_through_the_batched_writer(self):
        flushes = []
        real = arsenal._Writer.flush

        def counted(self):
            flushes.append(1)
            return real(self)

        doc = JsavDocument.parse(ss.jsav())
        index = doc.index_of(jsav_mod.SEC_STATS)
        node = doc.sections[index].json()[jsav_mod.CODE_BLOCK][f"$0x{jsav_mod.SEC_STATS:08x}"]["$0x97232209"]
        path = [jsav_mod.CODE_BLOCK, f"$0x{jsav_mod.SEC_STATS:08x}", "$0x97232209", "$0x450ce2f0"] + (
            ["$data"] if isinstance(node["$0x450ce2f0"], dict) else []) + [0]
        with mock.patch.object(arsenal._Writer, "flush", counted):
            old, new = doc.set_value(index, path, 7)
        self.assertEqual((new, doc.read(index, path)), (7, 7))
        self.assertTrue(flushes, "set_value wrote around the batched writer")
        flushes.clear()
        doc = JsavDocument.parse(ss.jsav())
        with mock.patch.object(arsenal._Writer, "flush", counted):
            result = world.reveal_map(doc)
        self.assertGreater(result["added"], 0)
        self.assertTrue(flushes, "the map reveal wrote around the batched writer")
        self.assertEqual(world.map_status(doc)["revealed"], world.map_status(doc)["total"])


if __name__ == "__main__":
    unittest.main()
