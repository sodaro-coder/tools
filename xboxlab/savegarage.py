"""Safe launcher/discovery integration for the official Save Garage companion.

This project does not copy or reimplement Save Garage's save-editing engine.
"""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

OFFICIAL_PROJECT_URL = "https://github.com/NotHGM/save-garage"
OFFICIAL_RELEASE_URL = OFFICIAL_PROJECT_URL + "/releases/latest"
OFFICIAL_FEATURES_URL = "https://savegarage.dev/features"
VICKI_GUIDE_URL = "https://savegarage.dev/play-as-characters"
XBOX_GUIDE_URL = "https://savegarage.dev/guide"
CHANGELOG_URL = "https://savegarage.dev/changelog"


def find_installations() -> list[Path]:
    """Find likely official Save Garage launchers without scanning the whole disk."""
    roots: list[Path] = []
    for key in ("LOCALAPPDATA", "APPDATA", "PROGRAMFILES", "PROGRAMFILES(X86)"):
        value = os.environ.get(key)
        if value:
            roots.append(Path(value))
    home = Path.home()
    roots.extend([home / "Downloads", home / "Desktop", home / "Applications"])
    candidates: list[Path] = []
    names = ("Save Garage.exe", "SaveGarage.exe", "Start Save Garage.bat", "Start Save Garage.cmd", "Save Garage.bat", "Save Garage.cmd")
    for root in roots:
        if not root.exists():
            continue
        # Check only shallow, conventional locations to avoid slow disk-wide scans.
        for name in names:
            direct = root / name
            if direct.is_file():
                candidates.append(direct)
        for folder in ("Save Garage", "SaveGarage", "Programs/Save Garage", "Programs/SaveGarage"):
            base = root / folder
            if base.is_dir():
                for name in names:
                    candidate = base / name
                    if candidate.is_file():
                        candidates.append(candidate)
    unique: list[Path] = []
    seen: set[str] = set()
    for path in candidates:
        key = str(path.resolve()).casefold()
        if key not in seen:
            seen.add(key)
            unique.append(path.resolve())
    return unique


def launch_save_garage(path: Path) -> None:
    """Launch a user-selected Save Garage executable or official start batch file."""
    path = path.expanduser().resolve(strict=True)
    if not path.is_file():
        raise ValueError("Selected launcher is not a file.")
    suffix = path.suffix.casefold()
    if suffix not in {".exe", ".bat", ".cmd"}:
        raise ValueError("Choose the Save Garage .exe or its official .bat/.cmd launcher.")
    if suffix == ".exe":
        subprocess.Popen([str(path)], cwd=str(path.parent))
    else:
        if os.name != "nt":
            raise OSError("The .bat/.cmd launcher is supported on Windows only.")
        subprocess.Popen(["cmd.exe", "/c", str(path)], cwd=str(path.parent))
