# STUMF’s MODS FOR XBOX

A free, lightweight, Windows-first Xbox modding and save research workstation. The project prioritizes Xbox Series X|S workflows, practical game customization, save safety, and evidence-based compatibility notes.

> **Important scope:** GTA VI save editing is for Story Mode only. Save Garage’s Xbox cloud-save transfer is experimental and Windows-only. This project does not claim to jailbreak retail Xbox consoles, inject code into retail game processes, modify GTA Online profiles, bypass anti-cheat, or grant online entitlements.

## What this project does

- Provides a lightweight STUMF-branded desktop hub designed for low-spec Windows PCs.
- Offers a dedicated GTA VI Studio that launches the official Save Garage editor and organizes its major capabilities into Xbox-focused workflows.
- Provides direct links to the current official Save Garage release, feature documentation, Vicki/character-look guide, and Xbox workflow guide.
- Includes local file inspection, SHA-256 hashing, metadata, hex preview, binary comparison, JSON validation, and verified backups.
- Includes a research ledger with reproducible experiment records and conservative evidence labels.
- Keeps the actual GTA VI save parser and editor in the upstream Save Garage project rather than pretending this launcher independently edits saves.

## GTA VI: Save Garage integration

The GTA VI Studio organizes the upstream editor's feature areas:

- Character looks / NPC appearance swaps (including Vicki on Lucia; experimental).
- Cars, garages, parts, plates, paint and Car Editor Studio.
- Wardrobe, outfits, hair, tattoos and accessories.
- Story-mode money, weapons, ammo, stats and progression.
- Completion checklist, map tools and selected story fixes.
- Xbox cloud-save download and write-back on Windows.

**Vicki is an appearance swap, not a new story character.** The save still loads Lucia and retains Lucia’s story, voice, missions and abilities. Save Garage documents that Vicki’s look is based on community saves reported working on PS5 and Xbox; the broader NPC-look catalogue includes many entries not yet console-tested. Always check the status shown by the current upstream editor and keep an untouched backup.

Official links:
- [Save Garage releases](https://github.com/NotHGM/save-garage/releases/latest)
- [Save Garage features and test status](https://savegarage.dev/features)
- [Play as Vicki / character looks guide](https://savegarage.dev/play-as-characters)
- [Xbox cloud-save guide](https://savegarage.dev/guide)
- [Save Garage changelog](https://savegarage.dev/changelog)

Save Garage is a separate, free, open-source GPL-3.0 project by NotHGM. This repository currently links to and launches the official editor; it does not copy, fork, or rebrand its editing engine. Any future source-code integration must comply with the upstream GPL-3.0 licence and its additional NOTICE terms.

## Start on Windows

Requires Python 3.11 or newer. Tkinter is included with standard Windows Python distributions.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m xboxlab
```

Run tests:

```powershell
python -m unittest discover -s tests -v
```

Optional standalone Windows executable:

```powershell
pip install pyinstaller
pyinstaller --noconfirm --onefile --windowed --name "STUMFs-MODS-FOR-XBOX" xboxlab/__main__.py
```

## Xbox save safety workflow

1. Use the same Microsoft account in the Xbox app on the Windows PC as on the console.
2. Save GTA VI Story Mode on Xbox, fully quit the game (including Quick Resume), and wait for cloud sync.
3. In Save Garage, select Xbox Series X|S and download the saves.
4. Preserve the untouched original backup. Make one change at a time.
5. Save edits, use the editor's Xbox send-back process, and wait for its read-back verification.
6. Load the save on Xbox and verify the result in-game. If it fails, restore the original rather than stacking more edits.

Xbox cloud save replacement is experimental, Windows-only, relies on Xbox app sign-in components, and may stop working if Microsoft changes its implementation. It is not an officially supported Microsoft save-editing API. Never use it on an irreplaceable only-copy save.

## Other Xbox research modules

- Microsoft's Xbox UWP documentation describes Developer Mode and Retail Mode as separate environments; switching back to Retail Mode is required to play retail games. See [Microsoft's Xbox UWP FAQ](https://learn.microsoft.com/en-us/windows/uwp/xbox-apps/frequently-asked-questions).
- VOID Interactive states that Ready or Not console does not support arbitrary mods. Its Mission Editor is an official in-game customization feature, not a route for importing arbitrary console assets. See [VOID Interactive's console FAQ](https://voidinteractive.net/vol-85-ready-or-not-development-briefing/) and [Mission Editor changelog](https://voidinteractive.net/ron-v1-5-update-mission-editor-changelog-v1-5-2/).
- [XBsync](https://github.com/D3FEKT/XBsync) documents Xbox cloud-save downloading and inspection. Do not assume download capability means arbitrary write-back is supported.

## Evidence standard

Every finding must be labeled:

- **VERIFIED** — independently reproduced with recorded environment and evidence.
- **DOCUMENTED** — supported by primary documentation or source code but not independently reproduced here.
- **EXPERIMENTAL** — plausible or reported, with incomplete or inconsistent reproduction.
- **DISPROVED** — tested under stated conditions and failed the predefined criterion.
- **UNKNOWN** — insufficient evidence.

A report must include console model, OS build (when relevant), game title/version, tool version/commit, test date, exact steps, expected and observed results, evidence references, and repeatability count.

## Security and data handling

- Never ask users to paste Microsoft passwords, access tokens, cookies, or session files.
- Prefer official sign-in flows in trusted third-party tools; this project does not intercept them.
- Default to read-only. Any future write operation must create and verify a backup first and require explicit confirmation.
- Never experiment on a primary online character or irreplaceable save.
- Do not publish weaponized exploit chains or instructions for attacking third-party systems.

## License

This project's original code is MIT. See [LICENSE](LICENSE). Save Garage remains a separate GPL-3.0 project under its own licence and NOTICE.
