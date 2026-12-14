"""Features from 1.7.0, 1.8.0 and 1.9.0 used together on one save: each edit stays undoable in order."""
import unittest

from synthetic_save import asav, test_keys
from xboxlab.save import presets
from xboxlab.save.session import SaveSession


class TogetherTests(unittest.TestCase):
    def test_completion_compendium_after_gear_discovery_and_undo_back(self):
        s = SaveSession(asav(), "SARC0003", test_keys())
        start = [bytes(sec.text) for sec in s.doc.sections]
        s.apply_preset(presets.story_start_kit())
        s.gear_edit("discover", {"experimental": True})
        r = s.completion_edit({"feature": "compendium", "options": {"types": ["weapons", "animals"]}})
        self.assertTrue(r["done"])
        s.character_edit("stat", {"key": "weapon_kills", "who": "lucia", "value": 20})
        n = len(s.history)
        self.assertGreaterEqual(n, 3)
        while s.undo():
            pass
        self.assertEqual([bytes(sec.text) for sec in s.doc.sections], start)


if __name__ == "__main__":
    unittest.main()
