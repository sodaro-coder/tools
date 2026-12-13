"""PyInstaller-safe entry point for STUMF's MODS FOR XBOX."""
from __future__ import annotations

import sys

from xboxlab import __version__
from xboxlab.app import main


def self_test() -> int:
    """Import the full desktop feature set and exit without opening a window."""
    from xboxlab.core import inspect_file, create_backup, verify_backup, restore_backup
    from xboxlab.forensics import scan_research_files
    from xboxlab.hashdb import search_tsv_database
    from xboxlab.research_data import DATASETS, download_dataset, download_all_datasets
    from xboxlab.savegarage import find_installations
    from xboxlab.vault import discover_backups

    _ = (
        inspect_file, create_backup, verify_backup, restore_backup,
        scan_research_files, search_tsv_database, DATASETS, download_dataset,
        download_all_datasets, find_installations, discover_backups,
    )
    return 0


if __name__ == "__main__":
    if "--self-test" in sys.argv:
        raise SystemExit(self_test())
    main()
