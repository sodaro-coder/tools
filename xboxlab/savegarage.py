"""Bundled Save Garage discovery and safe process launch.
The full upstream editor is included as a separate, unmodified component in release builds.
STUMF does not fork, rebrand, or claim ownership of its save-editing engine.
"""
from __future__ import annotations
import os
import subprocess
import sys
from pathlib import Path

OFFICIAL_PROJECT_URL = "https://github.com/NotHGM/save-garage"
OFFICIAL_RELEASE_URL = OFFICIAL_PROJECT_URL + "/releases/latest"
OFFICIAL_FEATURES_URL = "https://savegarage.dev/features"
VICKI_GUIDE_URL = "https://savegarage.dev/play-as-characters"
XBOX_GUIDE_URL = "https://savegarage.dev/guide"
CHANGELOG_URL = "https://savegarage.dev/changelog"

def bundled_installations() -> list[Path]:
    """Find the separately packaged upstream executable without scanning the disk."""
    candidates: list[Path] = []
    executable_dir = Path(sys.executable).resolve().parent
    candidates.append(executable_dir / "SaveGarage" / "SaveGarage.exe")
    repo_root = Path(__file__).resolve().parents[1]
    candidates.extend([
        repo_root / "vendor" / "save-garage" / "build_out" / "dist" / "SaveGarage" / "SaveGarage.exe",
        repo_root / "vendor" / "save-garage" / "SaveGarage.exe",
    ])
    found: list[Path] = []
    seen: set[str] = set()
    for path in candidates:
        if path.is_file():
            resolved = path.resolve()
            key = str(resolved).casefold()
            if key not in seen:
                seen.add(key)
                found.append(resolved)
    return found

def find_installations() -> list[Path]:
    """Prefer the bundled copy, then check shallow conventional install folders."""
    candidates = bundled_installations()
    roots: list[Path] = []
    for key in ("LOCALAPPDATA", "APPDATA", "PROGRAMFILES", "PROGRAMFILES(X86)"):
        value = os.environ.get(key)
        if value:
            roots.append(Path(value))
    home = Path.home()
    roots.extend([home / "Downloads", home / "Desktop", home / "Applications"])
    names = ("Save Garage.exe", "SaveGarage.exe", "Start Save Garage.bat", "Start Save Garage.cmd", "Save Garage.bat", "Save Garage.cmd")
    for root in roots:
        if not root.exists():
            continue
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
    """Launch the selected Save Garage desktop executable or official start batch file."""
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
