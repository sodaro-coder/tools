import tempfile
import unittest
from pathlib import Path

from xboxlab.forensics import scan_research_files, write_scan_report


class ForensicsTests(unittest.TestCase):
    def test_finds_ascii_and_utf16le_leads_without_modifying_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sample = root / "sample.dat"
            original = b"header stock market portfolio\0" + "phone app unlock ability".encode("utf-16le")
            sample.write_bytes(original)
            report = scan_research_files(root)
            categories = {item["category"] for item in report["findings"]}
            self.assertIn("market_economy", categories)
            self.assertIn("phone_apps", categories)
            self.assertIn("abilities", categories)
            self.assertEqual(sample.read_bytes(), original)
            self.assertEqual(report["files_scanned"], 1)

    def test_report_refuses_to_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            report_path = root / "report.json"
            report_path.write_text("keep", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                write_scan_report({}, report_path)
            self.assertEqual(report_path.read_text(encoding="utf-8"), "keep")

    def test_rejects_invalid_limits(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                scan_research_files(Path(tmp), max_files=0)

    def test_total_input_limit_skips_oversized_corpus(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "a.bin").write_bytes(b"a" * 10)
            (root / "b.bin").write_bytes(b"b" * 10)
            report = scan_research_files(root, max_total_bytes=10)
            self.assertEqual(report["bytes_scanned"], 10)
            self.assertEqual(report["files_scanned"], 1)
            self.assertEqual(report["skipped_count"], 1)

    def test_rejects_non_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            file_path = Path(tmp) / "file"
            file_path.write_text("x")
            with self.assertRaises(ValueError):
                scan_research_files(file_path)


if __name__ == "__main__":
    unittest.main()
