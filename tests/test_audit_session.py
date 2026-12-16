"""Audit regressions for SaveSession state: a failed edit leaves the save exactly as it was."""
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import playas_save as ps
from synthetic_save import asav, test_keys

from xboxlab.save import session as session_mod
from xboxlab.save.session import SaveSession


class PlayAsKeptCopyTests(unittest.TestCase):
    def test_wear_that_cannot_keep_the_copy_changes_nothing(self):
        root = Path(tempfile.mkdtemp())
        old = SaveSession.playas_root
        SaveSession.playas_root = root
        try:
            s = SaveSession(asav(body=ps.jsav()), "SARC0003", test_keys())
            start = s.edited_jsav()
            with mock.patch.object(session_mod, "_write_private", side_effect=OSError("disk full")):
                with self.assertRaises(OSError):
                    s.playas_edit("wear", {"look": "vicki", "experimental": True})
            # Without the kept copy there is no way to put Lucia back, so the look must not stay on, unrecorded.
            self.assertEqual(s.edited_jsav(), start)
            self.assertEqual(s.history, [])
            self.assertIsNone(s.playas()["wearing"])
        finally:
            SaveSession.playas_root = old


if __name__ == "__main__":
    unittest.main()
