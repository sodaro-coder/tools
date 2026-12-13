import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from xboxlab.savegarage import (
    OFFICIAL_RELEASE_URL, OFFICIAL_FEATURES_URL, VICKI_GUIDE_URL,
    XBOX_GUIDE_URL, bundled_installations, find_installations,
    launch_save_garage,
)


class SaveGarageTests(unittest.TestCase):
    def test_official_release_link_is_pinned_to_upstream(self):
        self.assertEqual(OFFICIAL_RELEASE_URL, "https://github.com/NotHGM/save-garage/releases/latest")

    def test_official_guides_are_first_party(self):
        self.assertEqual(OFFICIAL_FEATURES_URL, "https://savegarage.dev/features")
        self.assertEqual(VICKI_GUIDE_URL, "https://savegarage.dev/play-as-characters")
        self.assertEqual(XBOX_GUIDE_URL, "https://savegarage.dev/guide")

    def test_bundled_editor_is_discovered_beside_stumf_executable(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            exe = root / "STUMFs-MODS-FOR-XBOX.exe"
            exe.write_bytes(b"")
            editor_dir = root / "SaveGarage"
            editor_dir.mkdir()
            editor = editor_dir / "SaveGarage.exe"
            editor.write_bytes(b"")
            with patch("xboxlab.savegarage.sys.executable", str(exe)):
                self.assertEqual(bundled_installations(), [editor.resolve()])

    def test_discovery_checks_conventional_install_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            install = root / "SaveGarage"
            install.mkdir()
            launcher = install / "SaveGarage.exe"
            launcher.write_bytes(b"placeholder")
            with patch.dict(os.environ, {"LOCALAPPDATA": tmp, "APPDATA": "", "PROGRAMFILES": "", "PROGRAMFILES(X86)": ""}):
                with patch("xboxlab.savegarage.bundled_installations", return_value=[]):
                    found = find_installations()
            self.assertIn(launcher.resolve(), found)

    def test_discovery_finds_cmd_launcher(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            install = root / "Save Garage"
            install.mkdir()
            launcher = install / "Start Save Garage.cmd"
            launcher.write_text("@echo off", encoding="utf-8")
            with patch.dict(os.environ, {"LOCALAPPDATA": tmp, "APPDATA": "", "PROGRAMFILES": "", "PROGRAMFILES(X86)": ""}):
                with patch("xboxlab.savegarage.bundled_installations", return_value=[]):
                    found = find_installations()
            self.assertIn(launcher.resolve(), found)

    def test_rejects_unexpected_launcher_type(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "not-a-launcher.txt"
            path.write_text("no", encoding="utf-8")
            with self.assertRaises(ValueError):
                launch_save_garage(path)


if __name__ == "__main__":
    unittest.main()
