import tempfile
import unittest
from pathlib import Path

from xboxlab.core import create_backup
from xboxlab.vault import discover_backups


class VaultTests(unittest.TestCase):
    def test_discovers_and_verifies_backup(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "game-save.bin"
            source.write_bytes(b"save-data")
            vault = root / "vault"
            backup = create_backup(source, vault)
            entries = discover_backups(vault)
            self.assertEqual(len(entries), 1)
            self.assertEqual(entries[0]["path"], str(backup.resolve()))
            self.assertTrue(entries[0]["valid"])
            self.assertEqual(entries[0]["original_name"], "game-save.bin")

    def test_ignores_tampered_backup(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "save.bin"
            source.write_bytes(b"before")
            backup = create_backup(source, root / "vault")
            backup.write_bytes(b"changed")
            entries = discover_backups(root / "vault")
            self.assertEqual(len(entries), 1)
            self.assertFalse(entries[0]["valid"])

    def test_rejects_non_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "file"
            path.write_text("x")
            with self.assertRaises(ValueError):
                discover_backups(path)


if __name__ == "__main__":
    unittest.main()
