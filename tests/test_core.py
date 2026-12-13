import json
import tempfile
import unittest
from pathlib import Path

from xboxlab.core import inspect_file, create_backup, compare_files, parse_json_file, write_experiment


class CoreTests(unittest.TestCase):
    def test_inspect_and_backup(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "save.bin"
            source.write_bytes(b"hello world")
            report = inspect_file(source)
            self.assertEqual(report.size, 11)
            backup = create_backup(source, root / "backups")
            self.assertEqual(backup.read_bytes(), source.read_bytes())

    def test_compare(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            a, b = root / "a", root / "b"
            a.write_bytes(b"abc")
            b.write_bytes(b"axc!")
            result = compare_files(a, b)
            self.assertFalse(result["same"])
            self.assertEqual(result["first_different_offsets"], [1])

    def test_compare_large_files_with_small_chunks(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            a, b = root / "large-a.bin", root / "large-b.bin"
            a.write_bytes(b"abcdefgh")
            b.write_bytes(b"abXdefgh!")
            result = compare_files(a, b, chunk_size=3)
            self.assertFalse(result["same"])
            self.assertEqual(result["first_different_offsets"], [2])
            self.assertEqual(result["different_byte_count_in_overlap"], 1)
            self.assertEqual(result["length_difference"], -1)

    def test_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "data.json"
            path.write_text('{"money": 100}', encoding="utf-8")
            self.assertEqual(parse_json_file(path)["money"], 100)

    def test_experiment_requires_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                write_experiment(Path(tmp) / "e.json", {"title": "test"})


if __name__ == "__main__":
    unittest.main()
