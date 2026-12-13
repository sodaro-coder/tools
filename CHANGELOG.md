# Changelog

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

### Known limits

- The user must provide accessible game files or save copies; the project does not include GTA VI proprietary game data.
- The built-in scanner does not decrypt or parse RPF9 archives. Use a legally owned game copy and an independently verified archive viewer to export accessible files first.
- Save Garage and SparkIV remain separate upstream tools; they are not bundled or represented as STUMF-authored engines.
- Xbox cloud save write-back and individual save edits remain experimental upstream features.
- The 4 GB physical laptop still needs a first-launch smoke test by the user; CI uses a Windows hosted runner, not the user's exact laptop.
