# GTA VI Studio — Save Garage integration

STUMF’s MODS FOR XBOX provides an Xbox-first workflow and launcher for the official Save Garage editor. Save Garage remains the actual save parser and editor. The latest upstream release checked on 13 December 2026 is Save Garage 1.60.1. Version 1.60.1 is a hotfix for save removal, damaged settings/sign-in persistence, slow GarlicSaves downloads, tattoo removal and Windows access to opening local saves. Version 1.60.0 added a refreshed Wardrobe preview, NPC-look wardrobe support, built-in HD car models, display settings, shooting-range medal controls and other editor refinements. Check the official release feed before each session.

- Project: https://github.com/NotHGM/save-garage
- Releases: https://github.com/NotHGM/save-garage/releases/latest
- Features and test status: https://savegarage.dev/features
- Vicki / character swap guide: https://savegarage.dev/play-as-characters
- Xbox cloud-save guide: https://savegarage.dev/guide
- Changelog: https://savegarage.dev/changelog

## Vicki: appearance swap versus player-model swap

These are distinct features and must not be conflated.

### 1. Full-body Vicki look — documented route

From Save Garage 1.57.0, the Play as another character / NPC swap feature includes Vicki under Looks for Lucia. In the current 1.59+ interface, look for the consolidated NPC swap section; exact placement can move between releases. It applies Vicki's face, hair, skin, body shape and tattoo to Lucia, together with the matching outfit and render-cache data. The upstream guide says this writes the same records as community Vicki saves reported working on Xbox and PS5.

This is a persistent save-based appearance replacement, not merely an outfit change. The save still identifies the player as Lucia, so Lucia's story, voice, missions, phone calls, stats and abilities remain. The feature is marked Experimental. The upstream project has not independently tested every console configuration.

### 2. Underlying Player model swap — unverified

Save Garage also exposes a separate Player model swap under Advanced / Tools & hair (the latest release notes group NPC swap and Player model swap in the character-editing area). This is intended to change the underlying model the save loads rather than only the face/hair/body appearance records.

The upstream documentation explicitly says nobody has demonstrated this underlying model swap working reliably and it may stop the save from loading. It is not established that Vicki is a valid target for it. Do not promise a literal Vicki player-model replacement or treat this option as safe/reliable. Test only on a disposable duplicate with a known-good original preserved.

### How to apply the documented Vicki look

1. Use the current official Save Garage release (1.60.1 at the time of this review).
2. Download the Xbox save through Save Garage on Windows, then open a manual save rather than Autosave. Keep your own separate copy as well as the upstream backup.
3. Open the character / NPC swap section (in older builds this is under Wardrobe and gear); enable Experimental options.
4. Choose Play as another character → Looks for Lucia → Vicki → Use this look.
5. Use Character looks to review which parts will be changed.
6. Save edits, then use Send to Xbox.
7. In GTA VI, load as Jason and switch to Lucia. If it does not appear, load the save a second time.
8. Check face, hair and body, save in-game, reload and verify that it persists.
9. To revert, use Put Lucia's own look back and save/send the result, or restore the untouched original save.

The 3D preview may continue to show Lucia's original appearance; verify in-game.

## Other upstream features

- Story-mode money, ammo, weapons, consumables and character stats.
- Cars, garages, vehicle parts, plates, paint and Car Editor Studio.
- Clothing, outfits, hair, tattoos and accessories.
- Completion checklist and selected world/map tools.
- Xbox Series X|S cloud-save download and send-back on Windows.

Feature availability varies by version and test status. Read upstream feature labels and changelog before editing.

## Xbox cloud-save workflow

1. Install the official Windows release.
2. Sign in to the Xbox app on Windows with the same Microsoft account used on Xbox.
3. On Xbox, save GTA VI Story Mode, fully quit GTA VI (including Quick Resume) and wait for cloud sync.
4. In Save Garage, select Xbox Series X|S and download the cloud saves.
5. Preserve the untouched original backup. Use a duplicate/manual save for experiments.
6. Make one edit and save it.
7. Use Send to Xbox and wait for transfer/read-back verification. Do not interrupt.
8. Load GTA VI on Xbox and verify the change in Story Mode. Restore the original if it fails.

## Limitations and safety

- Xbox cloud-save support is experimental and Windows-only.
- Save Garage is a separate, substantially larger editor. On a 4 GB RAM laptop, close browsers and other heavy applications before launching it; STUMF itself remains lightweight.
- It relies on Xbox app sign-in components and an undocumented cloud-save replacement path.
- It is for GTA VI Story Mode, not GTA Online.
- Never test on your only copy of an important save.
- This repository currently launches and documents the upstream editor; it does not independently implement its save-editing engine or cloud transfer.

## Licensing

Save Garage is GPL-3.0 with additional terms in its NOTICE. This repository does not currently bundle or copy Save Garage source. Any future integration or redistribution must preserve all required attribution, notices, naming/logo separation and GPL-3.0 obligations.
