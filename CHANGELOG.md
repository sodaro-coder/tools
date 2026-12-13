# Changelog

## 0.6.0 — Full Save Garage workspace bundle

- Added the complete Save Garage upstream source as a pinned Git submodule at `vendor/save-garage`.
- Windows builds now compile the upstream Save Garage application from its unchanged source and bundle its full onedir runtime beside the STUMF executable.
- Replaced the separate-install launcher-first workflow with bundled-editor discovery and a one-click **OPEN FULL SAVE EDITOR** action.
- Retained upstream NOTICE, GPL-3.0 LICENSE and CREDITS in the release package.
- Updated the GTA VI Studio screen and documentation to identify the separate upstream editor, its full feature surface, its own browser UI and experimental Xbox cloud transfer.
- Added tests for locating the bundled editor beside the STUMF executable.
- Windows CI now checks out the submodule, builds both applications, verifies the required bundle files and uploads the complete portable workstation folder.

### Known limits

- The Save Garage editor runs as a separate local process and opens its own browser-based UI; it is bundled and launched from STUMF, not embedded into the Tkinter window.
- Xbox Series X|S cloud-save transfer remains an experimental upstream Windows feature. It depends on Xbox app account access and cloud-save availability; STUMF cannot guarantee success for every account.
- The 4 GB N5095 laptop is a constrained target. The upstream editor's 3D previews and data catalogs may require closing other applications.
- GitHub-hosted Windows CI verifies compilation and packaging, not physical performance on the user's exact laptop or a live Xbox account.

## 0.5.0 — GTA VI research expansion

- Added GTA VI Forensics workspace with read-only ASCII / UTF-16LE triage, per-file SHA-256 and exportable JSON evidence reports.
- Added one-click download of one or all curated public save/game research TSV datasets, with per-file provenance manifests.
- Added streaming TSV lookup suitable for large hash databases without loading the entire dataset into RAM.
- Added sourced research notes for phone apps, save identifiers, stat fields, unlocks, collectibles, mission/task IDs and unresolved stock/crypto-market hypotheses.
- Added optional link to the experimental SparkIV RPF9 archive viewer; it remains external and is not bundled.
- Moved forensic scans and research downloads to on-demand background workers to keep the UI responsive on low-spec hardware.
- Added Save Vault backup indexing, integrity verification and safe export.
- Hardened save export against overwrite and manifest-link issues.
- Added a PyInstaller-safe root entry point and packaged executable self-test.
- Updated Windows CI to compile, test, build, smoke-test and upload the portable executable.
