# STUMF’s MODS FOR XBOX

A free, lightweight, Windows-first Xbox modding and save research workstation, designed around Xbox Series X|S workflows, practical game customization and save safety.

> **Scope:** GTA VI save editing is Story Mode only. Save Garage’s Xbox cloud-save transfer is experimental and Windows-only. This project does not jailbreak retail Xbox consoles, modify GTA Online profiles, bypass anti-cheat or grant online entitlements.

## Current project capabilities

- STUMF-branded desktop hub designed for low-spec Windows PCs.
- GTA VI Studio with launch/discovery for the official Save Garage editor, Xbox-focused guidance and feature status.
- Local file inspection, SHA-256 hashing, metadata, hex preview, binary comparison, JSON validation and verified backups.
- Research ledger for reproducible experiments.
- Privacy-safe device profile recording the Xbox OS/shell baseline and the target laptop specifications.
- Large-file comparison using bounded memory, avoiding whole-save reads on the 4 GB laptop target.
- Direct links to upstream feature docs, character swap instructions, Xbox guide and changelog.

## GTA VI / Save Garage

Save Garage is the actual save parser and editor. STUMF currently organizes and launches the upstream app; it does not yet contain Save Garage's save-editing engine.

The latest upstream site reports Save Garage **1.58.0 (11 December 2026)**. Check the official release page for newer builds.

### Vicki: two different levels of replacement

**Documented full-body Vicki look:** Save Garage's Play as another character applies Vicki's face, hair, skin, body shape and tattoo to Lucia, along with the outfit and render-cache data. The project says it writes the same kind of records as community Vicki saves reported working on Xbox and PS5. It can persist in the save and can be reverted. This is still Lucia's story character: her voice, missions, abilities and identity remain Lucia's. The feature is experimental.

**Underlying Player model swap:** Save Garage separately exposes an experimental Player model swap under Advanced / Tools & hair. This changes the model the save loads as, rather than only the look records. The upstream documentation says nobody has demonstrated it working reliably and it may prevent the save from loading. It is not a verified Vicki replacement and must not be presented as a working feature.

Official links:
- [Latest Save Garage release](https://github.com/NotHGM/save-garage/releases/latest)
- [Play as Vicki / full-body character look guide](https://savegarage.dev/play-as-characters)
- [Features and compatibility status](https://savegarage.dev/features)
- [Xbox cloud-save guide](https://savegarage.dev/guide)
- [Changelog](https://savegarage.dev/changelog)

### Other documented editor areas

- Cars, garages, vehicle parts, plates, paint and Car Editor Studio.
- Wardrobe, outfits, hair, tattoos, accessories and 3D previews.
- Story-mode money, weapons, ammo, stats and progression.
- Completion checklist and selected world/map features.
- Xbox cloud-save download and write-back on Windows.

Save Garage is a separate GPL-3.0 project by NotHGM, with additional terms in its NOTICE. This repository does not copy or rebrand its editing engine. Any future source integration must comply with the full upstream licence and NOTICE.

## Recorded device baseline

The supplied Xbox System Console info photo records OS version `10.0.26100.9691` and shell version `2610.0.2612.1001`. The exact console model is not established by that screen. Console serial number, console ID, Xbox network device ID and global device ID are deliberately not stored.

The target Windows laptop is Windows 11 with an Intel Celeron N5095 and 4 GB RAM. The app therefore uses Python's built-in Tkinter, has no runtime third-party dependencies, does not require a GPU, Docker, Electron or a local AI model, and compares large files in bounded memory. This is a design target, not a claim that every upstream tool is compatible with this machine. See [Device profile](docs/DEVICE_PROFILE.md).

## Windows setup

Requires Python 3.11 or newer.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m xboxlab
```

Tests:

```powershell
python -m unittest discover -s tests -v
```

Build:

```powershell
pip install pyinstaller
pyinstaller --noconfirm --onefile --windowed --name "STUMFs-MODS-FOR-XBOX" xboxlab/__main__.py
```

## Xbox Story Mode safety workflow

1. Sign in to the Xbox app on the Windows PC with the same Microsoft account used on the console.
2. Save GTA VI Story Mode, fully quit the game (including Quick Resume) and wait for cloud sync.
3. Download the Xbox save in Save Garage and preserve the untouched original.
4. Apply one edit at a time. For Vicki, use the documented full-body look preset first; do not assume the underlying Player model swap works.
5. Send the save back and wait for the upstream read-back verification.
6. Load the save on Xbox. If needed, load as Jason and switch to Lucia; if the look does not appear, reload the save. Save in-game, reload and verify persistence.
7. If the save is broken, restore the untouched original. Do not stack further edits on a failed save.

Xbox cloud save replacement is experimental, Windows-only and relies on Xbox app sign-in components and an undocumented cloud-save path. It is not a Microsoft-supported save-editing API. Never test on your only copy of an important save.

## Other Xbox research

- [Microsoft Xbox UWP FAQ](https://learn.microsoft.com/en-us/windows/uwp/xbox-apps/frequently-asked-questions): Developer Mode and Retail Mode are separate environments.
- [VOID Interactive console FAQ](https://voidinteractive.net/vol-85-ready-or-not-development-briefing/) and [Mission Editor changelog](https://voidinteractive.net/ron-v1-5-update-mission-editor-changelog-v1-5-2/): Ready or Not console limitations and official in-game editor.
- [XBsync](https://github.com/D3FEKT/XBsync): Xbox cloud-save download and inspection; downloading does not imply write-back support.

## Evidence standard

- **VERIFIED:** independently reproduced with environment and evidence recorded.
- **DOCUMENTED:** supported by primary documentation or source, not independently reproduced here.
- **EXPERIMENTAL:** reported or plausible, with incomplete reproduction.
- **DISPROVED:** tested under stated conditions and failed the criterion.
- **UNKNOWN:** insufficient evidence.

## Security and data handling

- Never ask users to paste Microsoft passwords, access tokens, cookies or session files.
- Default to read-only. Any future write operation must back up first and require explicit confirmation.
- Never experiment on an irreplaceable save or primary online character.
- Do not publish exploit chains for attacking third-party systems.

## License

Original STUMF project code is MIT; see [LICENSE](LICENSE). Save Garage remains a separate GPL-3.0 project under its own licence and NOTICE.
