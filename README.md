# STUMF’s MODS FOR XBOX

Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage).

A free, lightweight Windows desktop workstation for Xbox game-customization research, save inspection, backup management and supported modding workflows. The app is branded STUMF’s MODS FOR XBOX only; it is an independent product with no STUMF AI integration, shared backend or account dependency.

## Product status

**Current release line: 0.5.0 — Windows CI verification is required for each change; physical 4 GB laptop smoke-testing remains the final hardware check.**

The application is designed for a Windows 11 laptop with an Intel Celeron N5095 and 4 GB RAM:
- Python standard-library runtime; no Electron, Docker, GPU, local LLM or cloud account.
- Tkinter desktop interface; background workers run only when the user starts a scan or dataset download; no always-on service.
- Bounded-memory file hashing and binary comparison.
- Local-only save backup library with SHA-256 manifests.
- Standalone Windows executable produced by GitHub Actions.

See [CHANGELOG.md](CHANGELOG.md) for the 0.5.0 release notes and known limitations.

## Included tools

### GTA VI Studio
- Windows release builds bundle a separately built, unmodified copy of the complete Save Garage upstream application; no separate download is required.
- Launches the full editor workspace, including money, weapons, stats, vehicles, Car Editor Studio, wardrobe and 3D previews, character looks, completion, map tools, save management and the experimental Xbox cloud bridge.
- The full editor opens its own local browser-based UI; STUMF remains the lightweight desktop control center.
- Includes upstream NOTICE, GPL-3.0 LICENSE and CREDITS with the bundled component.
- Distinguishes the documented Vicki full-body appearance preset from the separate, unverified underlying Player model swap.

### GTA VI Forensics
- Read-only, bounded scan of user-provided accessible files and Story Mode save copies.
- ASCII/UTF-16LE string extraction with keyword categories for markets, phone apps, abilities, economy, unlocks and world flags.
- Per-file SHA-256, byte offsets and exportable JSON evidence report.
- One-click download of one or all curated save/game research TSVs from a public MIT-licensed database, with per-file source URL and SHA-256 manifest.
- Streaming search of the downloaded or user-provided GTA VI hash TSV (million-row databases are not loaded into RAM).
- Links to public GTA VI hash database, phone-system research, RPF9 format notes and open questions.
- Does not decrypt protected archives, patch game files or claim keyword hits prove an in-game feature.

### Save Vault
- Create timestamped backups with SHA-256 verification and JSON manifests.
- Index a local backup folder and identify valid or tampered backups.
- Verify a selected backup again before export.
- Export a verified copy to a new path; existing files are never overwritten.
- Backups remain on the user's local storage. No upload or account sign-in.

### File Inspector
- File size, UTC modified timestamp, SHA-256 and first-byte hex preview.
- Folder inventory.
- Bounded-memory binary comparison with differing byte offsets.
- JSON validation with a size safety limit.

### Game Modules and Research Ledger
- Xbox-focused capability/evidence overview for GTA VI Story Mode, GTA Online, Ready or Not, Minecraft Bedrock and Xbox Developer Mode.
- Reproducible experiment records with evidence labels: VERIFIED, DOCUMENTED, EXPERIMENTAL, DISPROVED and UNKNOWN.
- Evidence standards intentionally distinguish documented claims from tests actually reproduced by this project.

### Device Profile
- Records only the supplied Xbox OS/shell baseline and target laptop specs.
- Does not collect console serial, console ID, network device ID or global device ID.

## GTA VI / Save Garage: exact scope

Save Garage is a separate upstream project. Its source is pinned as a Git submodule at `vendor/save-garage`. Windows release builds compile that unchanged source into its own `SaveGarage` application folder and ship it beside the STUMF executable. The upstream editor remains a separate component; it is not rebranded as original STUMF code.

The pinned upstream source is commit `4232e85db6fc4a2ecd35e8611f61f68902dd7c8b` (Save Garage 1.60.1 at integration time). Check the upstream changelog for subsequent changes.

**Vicki appearance preset:** Save Garage's Play as another character feature applies Vicki's face, hair, skin, body shape and tattoo to Lucia, with outfit and render-cache data. The result is intended to persist in the save and can be reverted. Lucia remains the story character: voice, missions, phone, stats and abilities remain Lucia's. The feature is experimental.

**Underlying Player model swap:** This is a separate experimental option. Upstream documentation says it has not been demonstrated working reliably and may prevent the save from loading. It is not a verified literal Vicki player-model replacement.

Official resources:
- [Save Garage releases](https://github.com/NotHGM/save-garage/releases/latest)
- [Vicki / character look guide](https://savegarage.dev/play-as-characters)
- [Feature list and test status](https://savegarage.dev/features)
- [Xbox cloud-save guide](https://savegarage.dev/guide)
- [Changelog](https://savegarage.dev/changelog)

**Xbox cloud transfer is experimental and Windows-only.** It is for GTA VI Story Mode, not GTA Online. It relies on Xbox app sign-in components and an undocumented cloud-save replacement path; it is not a Microsoft-supported save-editing API. Always retain an untouched backup and never experiment on your only copy.

## What this app does not claim

- No retail Xbox jailbreak or firmware exploit.
- No GTA Online mod menu, money injection, anti-cheat bypass or online profile manipulation.
- No universal console-side arbitrary mod loader.
- No claim that a PC mod, save editor or Dev Mode app can be installed directly into Retail Mode.
- No claim that experimental or community-reported techniques are independently verified here.

The app focuses on local file safety and documented workflows. Save Garage is a separate editor and may use substantially more memory than this lightweight companion. A game feature is only marked VERIFIED after direct reproduction on the stated hardware/game/tool versions with evidence.

## Install and run from source

Windows 11, Python 3.11 or newer:

```powershell
git submodule update --init --recursive
py -3.11 -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
python -m xboxlab
```

Run tests:

```powershell
python -m unittest discover -s tests -v
```

Build the standalone executable:

```powershell
.\\scripts\\build_windows.ps1
```

The complete portable release is written to `dist\\STUMFs-MODS-FOR-XBOX-Windows-x64.zip` and includes the STUMF executable plus the full `SaveGarage` application folder. Keep both together when extracting. No Python installation is required to run either app.

## GitHub Actions build

Every push runs compilation and unit tests. Push builds also create a downloadable Windows x64 executable artifact in the Actions run. The artifact is a CI build; it is not a signed Microsoft Store package.

## Target hardware and performance

| Component | Target |
|---|---|
| OS | Windows 11 |
| CPU | Intel Celeron N5095 |
| RAM | 4 GB |
| GPU | Integrated graphics; no GPU acceleration required |
| Runtime | Python standard library + Tkinter |
| Network | Not required for local file tools; internet only for optional research dataset downloads and opening upstream resources |
| Storage | Save files and backups stored locally |

The application is intentionally conservative with memory. The actual packaged build still needs a launch and responsiveness check on the physical 4 GB laptop before hardware compatibility can be marked VERIFIED.

## Xbox Story Mode safety workflow

1. Save GTA VI Story Mode on Xbox, fully quit the game (including Quick Resume), and wait for cloud sync.
2. Use Save Garage on Windows with the same Xbox app account. Do not share credentials or session files.
3. Preserve the untouched original in Save Vault or another offline location.
4. Apply one edit at a time. Start with the documented Vicki appearance preset; do not assume the underlying Player model swap works.
5. Use Save Garage's send-back and read-back verification. Do not interrupt the transfer.
6. Load the save on Xbox and verify the change in Story Mode. Save in-game, reload and check persistence.
7. If the save fails, restore the untouched original. Do not layer additional edits onto a failed save.

## Security and privacy

- No Microsoft credentials, access tokens, cookies or session files are requested or stored.
- Local file tools operate on files the user explicitly selects.
- Backup integrity is checked by SHA-256; a valid hash proves file/manifest consistency, not that the save itself is valid or compatible.
- Export refuses to overwrite an existing file.
- Avoid running unknown binaries; use official release sources.
- Never use an irreplaceable save as an experiment target.

## GTA VI hidden-system research

See [GTA VI Save & File Forensics](docs/GTA_VI_FORENSICS.md) and [sourced public findings](research/gta6_public_findings.json) for the read-only scanner, evidence protocol, phone-app discoveries and unresolved market hypothesis. Current public research identifies a broad phone app ecosystem (including WhatUp, payments, fitness, gallery, Snapmatic/social, news, weather, property and settings) and a large save/hash database. A working stock/crypto market is not yet confirmed; it remains an explicit research hypothesis. For archive-level inspection, the app links to SparkIV, an independent and highly experimental RPF9 viewer; it is not bundled or treated as verified.

## Research sources

- [Microsoft Xbox UWP FAQ](https://learn.microsoft.com/en-us/windows/uwp/xbox-apps/frequently-asked-questions): Developer Mode and Retail Mode are separate environments.
- [VOID Interactive Ready or Not console FAQ](https://voidinteractive.net/vol-85-ready-or-not-development-briefing/) and [Mission Editor changelog](https://voidinteractive.net/ron-v1-5-update-mission-editor-changelog-v1-5-2/): console limitations and supported in-game editor.
- [XBsync](https://github.com/D3FEKT/XBsync): Xbox cloud-save download/inspection project; download capability does not imply verified write-back support.

## License

Original STUMF app code is MIT; see [LICENSE](LICENSE). Save Garage is a separate GPL-3.0 project with additional terms in its NOTICE. This repository does not copy or redistribute its source. Any future integration must comply with the complete upstream license and notice requirements.
