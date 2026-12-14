# Changelog

## 1.9.0 — Platforms and extras

- **Put the originals back** (Xbox cloud page): every pull now records a restore point (which vault backups hold it, their SHA-256, a one-way account tag). After a send, one click puts the pulled copy back: the backups are re-verified, the account must match, what's in the cloud now is backed up first (so a restore can be undone too), and the files go through the same lock, unchanged check and read-back as a send. Experimental: tested against a simulated service only.
- **Presets** tab: a one-click story start kit (full wallet, $100,000 BuckMe checking as far as the save holds, every verified gun with its default parts, every standard ammo type, ammo already carried topped up to a full load) and your own presets, made by hand or saved from a save's loadout, kept only on this PC. Presets call the Money and Arsenal editors and the batched writer, never lower anything, skip steps the save can't take yet, and are one change: a failed check leaves the save untouched and one undo takes it all back.
- **Compare** tab (save diff): compare the open save with how it was opened, another save file or a vault backup, value by value. Paths use the save's readable names, stats and inventory rows say what they are, known hashes are named, money is shown side by side, and any row opens in the Advanced tree.
- **PC ports** page (experimental): VIctory and Whiplash keep the Xbox build's own container, so STUMF finds and opens their story saves from a VIctory export zip, the save folder or a slot file, and downloads the edit as a VIctory import zip (only that slot changed) or the slot's folder with a new version. It never writes into the game's folders. Not tested on either port yet; docs/PC_PORTS.md lists what is still unknown.
- **Update check** (Settings): off unless you turn it on. One anonymous, read-only request to GitHub's public releases API; STUMF never downloads or runs an update. Releases are still not code-signed (that needs a certificate the project doesn't have).
- Xbox cloud tests now also cover restores, damaged backups, another account and a cloud change mid-restore; new tests for diff, presets, PC port saves and the update check (all synthetic, no network).

## 1.6.0 — Wardrobe, barber, tattoos and saved outfits

- New Wardrobe tab for Lucia and Jason: search 5,145 garments, make-up, nails, grillz, piercings and phone mods by name, colour or id, add or remove them, or unlock every item of a kind within the 4,095-item limit. Owned garments hidden in the wardrobe are shown again.
- Barber: hairstyles, hair colours, Jason's beards and beard colours, story hairstyles and beards, Lucia's brows and lashes. The one barber row is swapped and the hair changes in every look that has it. "Repair looks" fixes extra barber rows and the old hairstyle row left beside a story style.
- Tattoos: all 772 parlour tattoos (380 Lucia, 392 Jason). The row and the worn kit go in or out together; the newest is marked as the game marks it.
- Saved outfits: the 11 slots with what's in each, 227 ready outfits, an outfit editor built from owned garments, clear a slot, and `STUMF-OUT1-` share codes. Never more than 10, never the slot the game hides, never the outfit being worn.
- docs/WARDROBE.md explains the layout.

## 1.5.0 — Garage, cars and properties

- New Garage tab. See every car (where it's parked, plate, trunk, paint, trackers, condition) against the 40-vehicle limit.
- Add cars into free garage spots: the factory spec of 214 models, 55 standout vehicles, 40 police and emergency looks, or a copy of one you own. Each comes with its parts record, plate, wear and trunk rows, never a tracker, and is marked owned.
- Edition cars (Ultimate Edition Dominator Buggy, Vintage '55 Stanier; GTA+ Elegy experimental) in the form the game delivers.
- Garages and properties: 39 properties with their garages and parking, unlock state and the properties-owned stat.
- Change a parked car: plate, take out trackers, trunk size, paint finish, and a car editor for every mod slot (bodywork, rims, liveries, plates, tints, transmission, boost and more).
- Repair, refuel and clean a car out in the world (experimental).
- Share codes (`STUMF1-…`) to copy a car between saves.
- The batched writer can now change and remove rows and edit other sections, still verified and undoable as one change.
- NOTICE.md lists every bundled data source and licence; docs/GARAGE.md explains the layout.

## 1.4.0 — World, cheats, consumables and finishes

- Consumables: fill or set every game-written consumable to its carry limit (Arsenal tab).
- World & cheats tab: reveal the whole map, all 8 gym memberships, all 62 story cheats with button codes.
- Every known gun is offered (51 more, marked experimental), plus 61 weapon finishes for guns you own.
- Inventory writes are batched: hundreds of new rows in under a second on a late-game inventory.

## 1.3.0 — Arsenal and legendary weapons

- Rebranded as **STUMF's Mods**, STUMF's mod menu, keeping the STUMF theme.
- New Arsenal tab: add guns a character doesn't own (default kit and parts, owned-weapons history) and thrown weapons with their ammo, and add any missing ammo type at a full load.
- Legendary weapons: all 64 standout finishes. Each is written as the finish in use on its gun, other kits are unequipped, and its award id and unlock state are set the way the game sets them. The base gun is added first when a recipe is known.
- ROADMAP.md tracks every Save Garage feature.
- New inventory engine. Before writing it checks the inventory is intact (unique IDs, every row registered once, every parent present), then only appends. Afterwards it confirms the result is exactly the old inventory plus the new rows, and leaves the save untouched if not.
- The test saves now use the game's real five-list inventory layout.

## 1.1.0 — STUMF look, and every money account

- Restyled the whole app to match STUMF: holographic boot sequence with live system checks, a wireframe holosphere, cyan HUD panels with corner brackets, a blueprint grid and perspective floor, and Orbitron/Inter/JetBrains Mono bundled offline.
- Added BuckMe checking, Family Savings and safehouse stash editing for both protagonists. Money is filled in the game's own box order, money the game wouldn't spend is emptied, and the balance stats and newest ledger entry are kept in step. Only existing money slots are changed.
- A failed money edit now leaves the save exactly as it was.

## 1.0.0 — STUMF's own save editor and a new app window

- **New save engine, written from scratch.** It reads and writes the GTA VI story-save container: header checksum, AES-256-CTR, LZ4 and the SHA-256 integrity trailer. It also rebuilds the Xbox "Save Game Header" blob. AES uses Windows' built-in CNG, so the app needs no extra packages.
- **Byte-preserving edits.** Each edit replaces exactly one value in the game's own JSON text. Every changed section is re-parsed, the JSAV index is rebuilt, and each export is decrypted again and compared before it's written.
- **Editors:** cash with balance-stat mirroring, ammo and stackable items, every stat in the save, and an advanced tree editor with search across the whole save. Every edit can be undone.
- **Xbox cloud sync (experimental).** A new broker signs requests inside the Xbox app's package. Sends are guarded by the account lock and an unchanged-since-download check, and every file is read back afterwards.
- **Offline name library:** 10,000+ save names from the MIT gta6-hash-database.
- **New UI:** a local app window (Edge app mode) replaces the Tkinter interface. It has sidebar navigation, a save "plate" header, drag-and-drop, toasts, a command palette (Ctrl K) and keyboard shortcuts.
- **Auto-backup:** every save that is opened or pulled goes to the Save Vault first.
- Removed the bundled Save Garage component and its submodule. STUMF no longer ships or launches any third-party editor.
- File compare is roughly 50× faster on large files (big-integer XOR instead of a per-byte Python loop).
- The forensics scan no longer holds two copies of each file in memory. It stops walking once its file limit is reached and caps findings at 50,000.
- Fixed mismatched version numbers (README 0.5.0, package 0.6.0, User-Agent 0.4).
- Windows CI now runs the full test suite on Windows too and smoke-tests the packaged app with a crypto round trip.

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
