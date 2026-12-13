import tempfile
import unittest
from pathlib import Path

from xboxlab.hashdb import search_tsv_database


class HashDatabaseTests(unittest.TestCase):
    def test_searches_tsv_streaming(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "items.tsv"
            path.write_text("hash\tname\tconfidence\n0x1234\tphone_app_payments\tconfirmed\n0x5678\tstock_market\tlikely\n", encoding="utf-8")
            result = search_tsv_database(path, "stock_market")
            self.assertEqual(len(result["matches"]), 1)
            self.assertEqual(result["matches"][0]["line"], 3)
            self.assertEqual(result["matches"][0]["fields"][1], "stock_market")

    def test_empty_query_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "data.tsv"
            path.write_text("a\tb\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                search_tsv_database(path, " ")

    def test_result_limit_enforced(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "data.tsv"
            path.write_text("alpha\nalpha\n", encoding="utf-8")
            result = search_tsv_database(path, "alpha", limit=1)
            self.assertEqual(len(result["matches"]), 1)
            self.assertTrue(result["truncated"])


if __name__ == "__main__":
    unittest.main()
