# GTA VI Studio — bundled Save Garage workspace

STUMF's Windows release now ships the full upstream Save Garage application as a separate, unmodified component. The source is pinned as a Git submodule at `vendor/save-garage`; the Windows build compiles it using its own upstream build script and places the complete `SaveGarage` application folder beside the STUMF executable. The STUMF UI launches this bundled copy first, so users do not need to install or download Save Garage separately.

## Included upstream capabilities

The bundled editor exposes the complete feature set implemented by the pinned upstream source, including:
- Money, ammo, weapons, consumables and character stats.
- Vehicle collections, garages, parts, plates, paint, handling and Car Editor Studio.
- Wardrobe, outfits, hair, tattoos, accessories, 3D character previews and look presets.
- Completion checklist, activities, collectibles, selected world/map and teleport tools.
- Save browsing, editing, validation, backups, restore workflows and share codes.
- The Windows-only experimental Xbox Series X|S cloud-save download/edit/send-back flow.

The exact features and test labels are defined by the pinned upstream source and its own UI. STUMF does not silently change those labels or claim upstream experimental features are verified by STUMF.

## Launch

1. Extract the entire STUMF release folder.
2. Keep the `SaveGarage` folder beside `STUMFs-MODS-FOR-XBOX.exe`.
3. Run the STUMF executable.
4. Open **GTA VI Studio → OPEN FULL SAVE EDITOR**. The full editor opens its own local browser-based UI.
5. Do not move or delete the `SaveGarage` folder while using STUMF.

The Save Garage engine is a separate process and is not embedded into the Tkinter window. It is bundled, launched and documented from the STUMF workstation; its original local web UI is retained so no upstream editing functionality is lost.

## Xbox Series X|S transfer

The upstream Xbox workflow is Windows-only and experimental. It uses the Xbox app account on the PC to discover and access GTA VI cloud saves, creates local backups, allows edits, then sends changes back to Xbox cloud storage. The console receives the cloud save through normal synchronization.

This is not a Microsoft-supported save-editing API and success depends on the Xbox app, account, cloud-save availability and upstream compatibility. STUMF cannot guarantee it will work for every account or console. Always retain an untouched original, edit a disposable/manual save first, wait for send/read-back verification, then verify in Story Mode on console. Never use this for GTA Online.

## Hardware

The STUMF companion is lightweight. The upstream editor is substantially larger and includes a browser UI, 3D previews and multiple data catalogs. A 4 GB N5095 laptop is a constrained target; close browsers and other applications before launching the editor. The build workflow verifies the package on a GitHub-hosted Windows runner, not on the user's physical laptop.

## Licensing and attribution

Save Garage is GPL-3.0 with additional terms in its `NOTICE`. The submodule is pinned to an upstream commit and is not modified by STUMF. The build compiles that source into a separate application directory. The release retains upstream `NOTICE`, `LICENSE` and `CREDITS.md`. The upstream app retains its own name and branding; STUMF does not claim it is an original STUMF editor or an official Save Garage release.

Required attribution: **Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage)**.

The independently built component is not an official Save Garage release and is not made, checked or supported by NotHGM. Official releases and support are at https://github.com/NotHGM/save-garage/releases and https://savegarage.dev/support.
