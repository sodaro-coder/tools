"""Curated public GTA VI research TSV downloads with bounded, verified local caching."""
from __future__ import annotations

import hashlib
import json
import os
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

BASE_URL = "https://raw.githubusercontent.com/NotHGM/gta6-hash-database/main/"
DATASETS = {
    "Save JSON keys": "data/save/json_keys.tsv",
    "Save sections": "data/save/sections.tsv",
    "Stat bases": "data/save/stat_bases.tsv",
    "Stat qualifiers": "data/save/stat_qualifiers.tsv",
    "Stat owners": "data/save/stat_owners.tsv",
    "Stat screen labels": "data/save/stat_screen_labels.tsv",
    "Items and inventory": "data/save/items.tsv",
    "Inventory slots": "data/save/slots.tsv",
    "Phone text and app labels": "data/save/text_ids.tsv",
    "Social posts and account IDs": "data/save/suffix_text_ids.tsv",
    "Missions and tasks": "data/save/missions_and_tasks.tsv",
    "Collectibles": "data/save/collectibles.tsv",
    "Gang operations": "data/save/gang_operations.tsv",
    "Robbery locations": "data/save/robbery_locations.tsv",
    "Vehicle compendium": "data/save/vehicle_compendium.tsv",
    "Game data names": "data/game/game_data.tsv",
    "Vehicle names": "data/game/vehicles.tsv",
    "Radio track names": "data/radio/tracklist.tsv",
    "Radio stations": "data/radio/stations.tsv",
}
MAX_DOWNLOAD_BYTES = 25 * 1024 * 1024


def research_cache_dir() -> Path:
    if os.name == "nt" and os.environ.get("LOCALAPPDATA"):
        base = Path(os.environ["LOCALAPPDATA"])
    elif os.environ.get("XDG_DATA_HOME"):
        base = Path(os.environ["XDG_DATA_HOME"])
    else:
        base = Path.home() / ".local" / "share"
    return base / "STUMF Mods for Xbox" / "research-database"


def download_dataset(label: str, destination_root: Path | None = None) -> dict[str, Any]:
    """Download one allowlisted TSV, cap size, validate text and atomically cache it."""
    if label not in DATASETS:
        raise ValueError("Choose a dataset from the built-in allowlist.")
    relative = DATASETS[label]
    url = BASE_URL + relative
    root = (destination_root or research_cache_dir()).expanduser()
    root.mkdir(parents=True, exist_ok=True)
    filename = Path(relative).name
    destination = root / filename
    request = urllib.request.Request(url, headers={"User-Agent": "STUMFs-MODS-FOR-XBOX/0.4"})
    with urllib.request.urlopen(request, timeout=30) as response:
        content = response.read(MAX_DOWNLOAD_BYTES + 1)
    if len(content) > MAX_DOWNLOAD_BYTES:
        raise ValueError("Dataset exceeded the 25 MiB download safety limit.")
    if not content or b"\x00" in content:
        raise ValueError("Downloaded dataset is empty or not a plain text TSV.")
    text_sample = content[:4096].decode("utf-8-sig", errors="replace")
    if "\t" not in text_sample and "\n" not in text_sample:
        raise ValueError("Downloaded file does not look like a tab-separated text dataset.")

    digest = hashlib.sha256(content).hexdigest()
    temporary = destination.with_suffix(destination.suffix + ".download")
    try:
        with temporary.open("wb") as stream:
            stream.write(content)
            stream.flush()
        os.replace(temporary, destination)
    finally:
        temporary.unlink(missing_ok=True)

    manifest = {
        "dataset": label,
        "source_url": url,
        "relative_path": relative,
        "downloaded_utc": datetime.now(timezone.utc).isoformat(),
        "size_bytes": len(content),
        "sha256": digest,
        "license": "MIT repository license; consult upstream for data provenance and third-party dataset terms.",
    }
    manifest_path = destination.with_suffix(destination.suffix + ".manifest.json")
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return {"path": str(destination.resolve()), **manifest}


def download_all_datasets(destination_root: Path | None = None) -> dict[str, Any]:
    """Download the complete curated TSV catalog; continue and report per-file errors."""
    results = []
    errors = []
    for label in DATASETS:
        try:
            results.append(download_dataset(label, destination_root))
        except Exception as exc:
            errors.append({"dataset": label, "error": str(exc)})
    return {
        "downloaded": results,
        "errors": errors,
        "downloaded_count": len(results),
        "error_count": len(errors),
        "cache_dir": str((destination_root or research_cache_dir()).expanduser()),
    }
