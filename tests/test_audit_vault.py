"""Save Vault backups: no collisions within one clock tick, and odd manifests are skipped."""
import datetime as _dt
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

_TMP = tempfile.mkdtemp()
os.environ.setdefault("XDG_DATA_HOME", _TMP)
os.environ.pop("LOCALAPPDATA", None)

from xboxlab import core, server  # noqa: E402


class _FixedClock(_dt.datetime):
    @classmethod
    def now(cls, tz=None):
        return cls(2026, 1, 2, 3, 4, 5, 6, tzinfo=tz)


class VaultTests(unittest.TestCase):
    def test_backups_made_in_the_same_instant_do_not_collide(self):
        root = Path(tempfile.mkdtemp())
        with mock.patch.object(core, "datetime", _FixedClock):
            first = core.backup_bytes(b"one", "Save Game Data", root)
            second = core.backup_bytes(b"two", "Save Game Header", root)
            third = core.backup_bytes(b"three", "Save Game Data", root)
        self.assertEqual(len({first, second, third}), 3)
        for path, data in ((first, b"one"), (second, b"two"), (third, b"three")):
            self.assertTrue(core.verify_backup(path)["valid"])
            self.assertEqual(path.read_bytes(), data)

    def test_vault_listing_skips_a_manifest_that_is_not_an_object(self):
        root = Path(tempfile.mkdtemp())
        good = core.backup_bytes(b"data", "save", root)
        odd = root / "odd"
        odd.mkdir()
        (odd / "manifest.json").write_text("[]", encoding="utf-8")
        (odd / "save").write_bytes(b"x")
        reply = server.ROUTES[("GET", "/api/vault")]({"root": [str(root)]}, b"")
        self.assertEqual([b["path"] for b in reply["backups"]], [str(good.resolve())])
        with self.assertRaises(ValueError):
            core.verify_backup(odd / "save")


if __name__ == "__main__":
    unittest.main()
