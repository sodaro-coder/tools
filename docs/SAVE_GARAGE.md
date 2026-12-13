# GTA VI Studio — Save Garage integration

STUMF’s MODS FOR XBOX provides an Xbox-first workflow and launcher for the official Save Garage editor. Save Garage remains the actual save parser and editor.

- Official project: https://github.com/NotHGM/save-garage
- Official releases: https://github.com/NotHGM/save-garage/releases/latest
- Features and test status: https://savegarage.dev/features
- Vicki / character looks: https://savegarage.dev/play-as-characters
- Xbox cloud-save guide: https://savegarage.dev/guide
- Changelog: https://savegarage.dev/changelog

## Capabilities exposed by the current upstream editor

The upstream editor's documented feature set includes:

- Story-mode money, ammo, weapons, consumables and character stats.
- Cars, garages, vehicle parts, plates, paint and Car Editor Studio.
- Lucia and Jason clothing, outfits, hair, tattoos and accessories.
- Character appearance / NPC-look swaps, including Vicki on Lucia.
- Completion checklist, selected world/map features and story-fix options.
- Xbox Series X|S cloud-save download and send-back on Windows.

Feature availability and test status vary by option. The editor marks features that are experimental or not tested on a console. Read those labels before applying an edit.

## Vicki: what the edit actually does

Vicki is applied as Lucia's appearance: face, hair, body/look records, outfit and related render-cache data. The save still identifies the player as Lucia. It does not grant Vicki's own missions, voice, dialogue, abilities or story identity.

The upstream project reports Vicki's look among the community appearance swaps reported working on PS5 and Xbox. Its broader NPC-look catalogue contains many looks that are not proven on a console. Do not assume every selectable NPC look works just because it appears in the catalogue.

After sending the save back, follow the upstream guide's load/switch/reload steps if the appearance does not display immediately. Confirm the result in-game, save again, reload, and confirm it persists. If the result is broken, restore the untouched original.

## Xbox workflow

1. Install the official Windows release from the official GitHub Releases page.
2. Sign in to the Xbox app on the Windows PC with the same Microsoft account used on the console.
3. On Xbox, save GTA VI Story Mode, fully quit GTA VI (including Quick Resume), and wait for cloud sync.
4. In Save Garage, choose Xbox Series X|S, acknowledge the experimental workflow, check the account and download the cloud saves.
5. Keep the untouched original download and backup. Make one edit at a time.
6. Save the changes to the downloaded save and use Save Garage's Send to Xbox action.
7. Wait for the cloud transfer and read-back verification to complete. Do not interrupt the process.
8. Load GTA VI on Xbox and verify the result in Story Mode. If anything is wrong, use the editor's restore-backup function or put back the original save.

## Limitations and safety

- Xbox Series X|S cloud save support is experimental and Windows-only.
- It uses Xbox app sign-in components and an undocumented cloud-save replacement path; Microsoft may change or block it.
- It is for GTA VI Story Mode, not GTA Online.
- Save Garage is not affiliated with Rockstar Games, Take-Two Interactive or Microsoft.
- Never test on your only copy of an important save.
- This repository currently launches and documents the upstream editor; it does not independently implement the proprietary-to-upstream save-editing workflow.

## Licensing

Save Garage is GPL-3.0 with additional terms in its NOTICE. This project does not currently bundle or copy Save Garage source code. Any future source integration or redistribution must preserve the required attribution, modified-version notices, naming/logo separation, and all applicable GPL-3.0 obligations.
