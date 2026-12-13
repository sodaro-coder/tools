# Xbox Mod & Save Lab

A free, Windows-first research workstation for Xbox game-save analysis, reproducible offline experiments, supported game customization, and homebrew development research.

> **Scope:** This project is a research and save-management tool. It does not claim to jailbreak retail Xbox consoles, inject code into retail game processes, modify authoritative online profiles, bypass anti-cheat, or grant online entitlements. Experiments must be performed on owned files, offline test environments, and systems the operator is authorized to assess.

## Current status

This repository starts with a conservative, auditable foundation:
- Local save/file inventory, SHA-256 hashing, metadata, and hex preview.
- Immutable timestamped backups before any future edit operation.
- Byte-level comparison between two files.
- JSON inspection and validation.
- Experiment records with hypotheses, exact environment, steps, expected/observed results, evidence, and repeatability status.
- Game capability registry that distinguishes official support, documented constraints, experimental tools, and unknowns.
- No Xbox credentials, tokens, or cookies are collected or stored.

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
pyinstaller --noconfirm --onefile --windowed --name XboxResearchLab xboxlab/__main__.py
```

## Current verified platform facts

- Microsoft's Xbox UWP documentation describes Developer Mode and Retail Mode as separate environments; switching back to Retail Mode is required to play retail games. See [Microsoft's UWP Xbox FAQ](https://learn.microsoft.com/en-us/windows/uwp/xbox-apps/frequently-asked-questions).
- VOID Interactive explicitly states that Ready or Not console does not support mods and does not have cross-progression with PC. Its Mission Editor is an official in-game customization feature; it is not a route for importing arbitrary console assets. See [VOID Interactive's console FAQ](https://voidinteractive.net/vol-85-ready-or-not-development-briefing/) and [Mission Editor changelog](https://voidinteractive.net/ron-v1-5-update-mission-editor-changelog-v1-5-2/).
- **GTA VI Save Center:** the desktop app now has a simplified Save Garage launcher and guided Xbox workflow. It detects common installations, launches the selected official app, and links directly to official releases. The save-editing engine remains the official [Save Garage](https://github.com/NotHGM/save-garage) project; Xbox Series X|S support is experimental and applies to Story Mode only. See [the integration guide](docs/SAVE_GARAGE.md).
- [XBsync](https://github.com/D3FEKT/XBsync) documents Xbox cloud-save downloading and inspection. Its documented scope is download; do not assume arbitrary write-back is supported.

## Research evidence standard

Every finding must be labeled:
- **VERIFIED** — independently reproduced with recorded environment and evidence.
- **DOCUMENTED** — supported by primary documentation or source code but not independently reproduced here.
- **EXPERIMENTAL** — plausible or reported, with incomplete or inconsistent reproduction.
- **DISPROVED** — tested under stated conditions and failed the predefined criterion.
- **UNKNOWN** — insufficient evidence.

A report must include console model, OS build (when relevant), game title/version, tool version/commit, test date, exact steps, expected and observed results, logs/evidence references, and a repeatability count. A hypothesis is never promoted to VERIFIED solely because a forum post claims success.

## Roadmap

1. Local file/save inspector, backups, JSON viewer, hash and binary comparison.
2. Experiment ledger and evidence bundle export.
3. Read-only adapters for publicly documented Xbox cloud-save inventories where permitted.
4. Game-specific adapters for formats with published specifications or independently validated parsers.
5. Supported mod manager integrations and official in-game customization guides.
6. Hardware/firmware capability matrix and reproducible homebrew development notes.
7. Signed release builds and automated tests.

## Security and data handling

- Never ask users to paste Microsoft passwords, access tokens, cookies, or session files.
- Prefer official sign-in flows in trusted third-party tools; this project does not intercept them.
- Default to read-only. Future write operations must create and verify a backup first and require explicit confirmation.
- Never experiment on a primary online character or irreplaceable save.
- Do not publish weaponized exploit chains or instructions for attacking third-party systems.

## License

MIT. See [LICENSE](LICENSE).
