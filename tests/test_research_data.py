import hashlib
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

from xboxlab.research_data import DATASETS, download_dataset, download_all_datasets


class Response:
    def __init__(self, payload):
        self.stream = BytesIO(payload)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self, size=-1):
        return self.stream.read(size)


class ResearchDataTests(unittest.TestCase):
    def test_downloads_allowlisted_dataset_and_writes_manifest(self):
        payload = b"hash\tname\n0x1234\tphone_app_payments\n"
        with tempfile.TemporaryDirectory() as tmp:
            with patch("xboxlab.research_data.urllib.request.urlopen", return_value=Response(payload)):
                result = download_dataset("Save JSON keys", destination_root=Path(tmp))
            path = Path(result["path"])
            self.assertEqual(path.read_bytes(), payload)
            self.assertTrue(path.with_suffix(path.suffix + ".manifest.json").is_file())
            self.assertEqual(result["sha256"], hashlib.sha256(payload).hexdigest())

    def test_rejects_unlisted_dataset(self):
        with self.assertRaises(ValueError):
            download_dataset("arbitrary-url")

    def test_dataset_catalog_has_phone_and_stats(self):
        self.assertIn("Phone text and app labels", DATASETS)
        self.assertIn("Stat qualifiers", DATASETS)

    def test_download_all_processes_catalog(self):
        payload = b"hash\tname\n0x1234\tentry\n"
        with tempfile.TemporaryDirectory() as tmp:
            with patch("xboxlab.research_data.urllib.request.urlopen", side_effect=lambda *args, **kwargs: Response(payload)):
                result = download_all_datasets(destination_root=Path(tmp))
            self.assertEqual(result["downloaded_count"], len(DATASETS))
            self.assertEqual(result["error_count"], 0)


if __name__ == "__main__":
    unittest.main()
