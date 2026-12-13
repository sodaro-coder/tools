# Xbox Series X|S game capability matrix

Reviewed 13 December 2026. This matrix separates documented platform features from unsupported community claims. It does not certify every console firmware or title update.

## Grand Theft Auto VI — Story Mode

**Status: EXPERIMENTAL on Xbox Series X|S.**

STUMF opens Xbox Series story saves (the ASAV container, version 2), edits them in place and, on Windows, downloads and sends them back through Xbox cloud storage using the Xbox app's own sign-in. Uploads are only made when the cloud copy is unchanged since download, and every file is read back and compared afterwards. It is not a Microsoft-supported save-editing API.

Editing areas in 1.0: cash (with balance-stat mirroring), ammo and stackable items, every stat in the stats table, and an advanced raw-value editor. Bank and Family Savings are shown read-only until verified on real saves.

- Online mode: not supported and never will be.

Sources and format research:
- docs/SAVE_FORMAT.md and docs/XBOX_CLOUD.md in this repository
- https://github.com/Noamb15/gta6-ps5-to-victory (container format notes, MIT)
- https://github.com/NotHGM/gta6-hash-database (save names, MIT)

## Grand Theft Auto V — Story Mode and Online

**Status: no verified retail Xbox save-editing workflow in this project.**

Public GTA V save editors commonly target PC save files. At least one current editor explicitly states that PlayStation and Xbox saves are unsupported because console saves use different encryption and storage. Rockstar's official migration process supports moving a last-generation Story Mode save to Series X|S through the Rockstar account flow; it is a migration workflow, not a general save editor.

- Story Mode: use only official in-game save and Rockstar migration features unless a tool explicitly documents the exact Xbox Series build and independently verifiable write-back.
- Online: do not attempt local save editing; online character and inventory data are service-managed.

Sources:
- https://github.com/nikankad/GtaVEditor
- https://support.rockstargames.com/articles/4qpoUBQQGvZO3p1MXhHMA9/migrating-your-gtav-story-mode-save-game-from-playstation-4-or-xbox-one-to-playstation-5-or-xbox-series-x-s

## Ready or Not

**Status: console mods unsupported.**

VOID Interactive's console FAQ says the console version does not support mods. The official Mission Editor is an in-game customization feature, not a general-purpose console mod loader. Use it for supported mission customization; do not try to sideload PC mod files into the Xbox retail game.

Sources:
- https://voidinteractive.net/vol-85-ready-or-not-development-briefing/
- https://voidinteractive.net/ron-v1-5-update-mission-editor-changelog-v1-5-2/

## Minecraft Bedrock

**Status: DOCUMENTED supported add-on workflows.**

Minecraft Bedrock supports Marketplace add-ons on platforms that run Bedrock, including Xbox. Resource packs change textures, sounds and other assets; behavior packs change game behavior and can introduce mechanics. Add-ons can be activated on new or existing worlds through the in-game Resource Packs / Behavior Packs menus, and Realm owners can activate packs for Realm worlds.

This is not the Java Edition mod-loader ecosystem. Avoid assuming that arbitrary JAR mods, desktop mod loaders or manual PC package installation can be used on Xbox retail.

Sources:
- https://help.minecraft.net/hc/en-us/articles/24120525083533
- https://help.minecraft.net/hc/en-us/articles/4409140076813
- https://help.minecraft.net/hc/en-us/articles/31865156173965

## Xbox Developer Mode

**Status: DOCUMENTED separate development environment.**

Microsoft documents Developer Mode and Retail Mode as distinct states. App deployment through developer tools requires Developer Mode; retail games and Xbox network services require switching back to Retail Mode. Developer Mode is not a way to make unsigned code run inside retail games or bypass the console's retail security model.

Sources:
- https://learn.microsoft.com/en-us/windows/uwp/xbox-apps/frequently-asked-questions
- https://learn.microsoft.com/en-us/windows/uwp/xbox-apps/

## Research priorities

The lab can independently test only workflows that are legal, reversible and within the user's own files/accounts:

1. Compare two copies of a user-owned save and record exact changed byte ranges.
2. Verify backup/restore integrity and test recovery using a disposable copy.
3. Record version-specific behavior for official in-game editors and supported add-ons.
4. Validate whether a third-party tool explicitly supports the exact Xbox title/build before any write-back is attempted.
5. Keep each experimental hypothesis separate and repeat it before promoting it to VERIFIED.

A new or unusual technique remains UNKNOWN until it has a clear mechanism, a safe test target, a reproducible result and evidence. Novelty alone is not proof of functionality.
