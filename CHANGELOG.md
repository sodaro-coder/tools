# Changelog

## 1.12.0 — Vicki fixed, a rebuilt app, Save Garage 1.63.1 features and a bug sweep

- **Play as Vicki now gives Vicki.** Lucia came out as herself with a fuller body because STUMF left her own body
  underneath. Vicki's look now carries her own build (4f23a9d1, on the same body-shape layer as Lucia's build) and two
  more shape kits, and leaves out Lucia's upper-body skin (Vicki brings her own). Under every look, Lucia's own
  body-shape and slider kits, barber hairstyles, hair colours, brows, lashes and piercings now come out with her face
  (face piercings also out of the outfit she wears; earrings stay), and her barber hairstyle row comes out so the game
  doesn't bring her hair back after it saves. Vicki's bun is written with its hair tints on, so it no longer shows
  black. Put Lucia back still returns her look, and her barber row, byte for byte. A save that already has the old
  Vicki look needs Put Lucia back first, then Play as Vicki again. Facts from Save Garage's 1.60–1.63.1 notes; no code.
- **A rebuilt app**: every area redone in the style of the sodaro sites, one file per area, clearer headers and
  messages, and 14 front-end bugs fixed (among them Send to Xbox calling revert, the trunk size default, buttons that
  could submit twice, experimental items not gated, and number boxes that could send NaN).
- **New from Save Garage 1.63.1** (docs/PARITY.md lists every feature): body sliders (35 controls, body codes, take
  them all out), Repair body and Max all stats, time of day, health, criminal profile, Remove body armour, mark the
  news read, unlock radio tracks and The Vault Radio, Make Bulletproof and one plate on many cars. Each has a screen.
- **Code audit, 13 fixes with tests**: single values and the map reveal now go through the batched writer; negative or
  true/false list positions are refused; Save Vault backups made in the same clock tick no longer clash and a bad
  manifest no longer breaks the list; the updater never installs a build that isn't newer; bad input to the local API
  is a 400 instead of a 500; the open save is locked per request; Redo; edits that change nothing aren't recorded;
  export names are cleaned; Play as takes the look off again if its kept copy can't be written. docs/API.md lists
  every endpoint.

## 1.11.0 — A new, step-by-step app layout and one-click updates

- The app now works in four steps, shown in a bar at the top: **Get a save → Edit → Review → Save & send**. The left rail and the 13-tab strip are gone.
- **Get a save** is the first screen: Xbox cloud, open a file or reopen a backup, side by side, with the save keys set up right there the first time and a short "how it works" guide.
- **Edit** lists the areas on the left in plain groups (Money & items, Vehicles, Looks, Progress, Shortcuts, Expert), each with a one-line description. Every area opens with the same header. Arsenal is now called Weapons, Stats is All stats and Advanced is Save tree.
- One **Experimental** switch replaces the six separate checkboxes. It sits in the header of every area that has experimental items, says what it covers there, and shows a warning while it's on. It starts off each time the app opens.
- **Review** puts the change list (with undo and discard all) and Compare together. **Save & send** shows only the ways out that fit where the save came from.
- A save strip under the top bar is always visible: the open slot, "Original backed up", the number of unsaved changes, Undo, Discard all, Close, links to the vault and **Put originals back**, and the button for the next step. With no save open it still links to the vault and Put originals back.
- A **More** menu holds Xbox cloud, the Save vault, Put originals back (now its own page), PC ports, the File lab, Research and Settings & updates. The command palette (Ctrl K) knows every area and step. Old links like `#/editor/money` still work.
- **Update now** (Settings & updates): once a newer release is published on GitHub, one click downloads its Windows exe from GitHub's own hosts only, refuses it unless its SHA-256 matches the release's `.sha256` file, restarts into it and keeps the old exe as `.old`. Nothing downloads unless you press it. Running from source, the app tells you to `git pull` instead. A new workflow attaches the exe and its `.sha256` to a release when one is published; it never creates releases or tags itself.
- 1.10.1 and older can only tell you a release exists and link to it, so moving to 1.11.0 takes one manual download. Updates after that can be done from inside the app.

## 1.10.1 — Money on the batched writer, play-as limits

- The Money tab's cash, Family Savings and stash editors (and presets, which use them) now write through the same batched writer as every other editor: each value is checked against what was read, every change is written in one pass and read back, and a failed check leaves the save as it was. The bytes written are the same as before.
- Play as another character: Sexyy Red's look is modelled on a real person, so it is only worn with its own clothes (no keeping Lucia's clothes), and Take off all clothes is turned off while Lucia wears it. Both stay available for the fictional characters' looks (Vicki, Mandy, Valentina) and for Lucia and Jason themselves.

## 1.10.0 — Play as another character, take off all clothes

- Wardrobe tab → **Play as another character** (experimental): Lucia wears Vicki's, Mandy's, Sexyy Red's or Valentina's whole look, written the way working community play-as saves do it. Only Lucia's PlayerAppearance entry changes and the game still loads her as Lucia: her face, hair and body kits are swapped for the look's in the three face records, the outfit she has on gets the look's drawn pieces and clothes (or keeps her own clothes if you tick that), both outfit pointers point at it, and the render cache is laid out as the game writes it. Her skin overlays, teeth, eye caps, make-up and tattoos stay.
- **Put Lucia back**: before a look is written STUMF keeps the exact text of everything it changes, on this PC only, so her own look comes back byte for byte, also after the save has been written and opened again. If her looks changed in between, STUMF refuses rather than guess.
- Wardrobe tab → **Take off all clothes** (experimental), for Lucia or Jason: every catalogue garment comes out of every look the game draws and no wardrobe garment stays marked worn. Hair, tattoos, make-up and saved outfits stay and nothing is added, so the game's own base body shows. The game may dress the character again when the save loads.
- Both go through the batched, verified writer, are checked after writing and show in Changes with undo. New tests on a test save laid out like a game-written one (worn outfit record, both pointers, 23-entry render cache), including every look worn and put back byte for byte. Neither has been confirmed on a console yet.

## 1.9.0 — Platforms and extras

- **Put the originals back** (Xbox cloud page): every pull now records a restore point (which vault backups hold it, their SHA-256, a one-way account tag). After a send, one click puts the pulled copy back: the backups are re-verified, the account must match, what's in the cloud now is backed up first (so a restore can be undone too), and the files go through the same lock, unchanged check and read-back as a send. Experimental: tested against a simulated service only.
- **Presets** tab: a one-click story start kit (full wallet, $100,000 BuckMe checking as far as the save holds, every verified gun with its default parts, every standard ammo type, ammo already carried topped up to a full load) and your own presets, made by hand or saved from a save's loadout, kept only on this PC. Presets call the Money and Arsenal editors and the batched writer, never lower anything, skip steps the save can't take yet, and are one change: a failed check leaves the save untouched and one undo takes it all back.
- **Compare** tab (save diff): compare the open save with how it was opened, another save file or a vault backup, value by value. Paths use the save's readable names, stats and inventory rows say what they are, known hashes are named, money is shown side by side, and any row opens in the Advanced tree.
- **PC ports** page (experimental): VIctory and Whiplash keep the Xbox build's own container, so STUMF finds and opens their story saves from a VIctory export zip, the save folder or a slot file, and downloads the edit as a VIctory import zip (only that slot changed) or the slot's folder with a new version. It never writes into the game's folders. Not tested on either port yet; docs/PC_PORTS.md lists what is still unknown.
- **Update check** (Settings): off unless you turn it on. One anonymous, read-only request to GitHub's public releases API; STUMF never downloads or runs an update. Releases are still not code-signed (that needs a certificate the project doesn't have).
- Xbox cloud tests now also cover restores, damaged backups, another account and a cloud change mid-restore; new tests for diff, presets, PC port saves and the update check (all synthetic, no network).

## 1.8.0 — Bank extras, weapon gear and the Character screen

- Money tab → Bank extras: pick a checking tier and STUMF adds the box rows the game hasn't given you yet; $85,000 stacks past the boxes (experimental, clearly labelled: they may not be spendable in game); BuckMe pending deposits with the game's deposit queue (experimental); Family Savings up to $2,000,000 with its missing boxes; and Repair bank, which moves money out of savings boxes other editors left under checking.
- Arsenal tab → Weapon gear: every part, camo and finish for each gun you own, grouped by slot, with Fit to choose the one fitted per slot (at most 5 per slot, 34 per gun). Parts seen in a game-written save are offered normally; edited-only parts need the experimental switch.
- Every character, edition and standout weapon variant (130), written as a kit row with its unlock state and award id. Most are edited-only, so they're experimental.
- Weapons compendium: guns, legendaries and variants you add are discovered in the compendium with its studied counters and weapons-discovered percentage, and one button discovers every weapon you own.
- New Character tab: 91 named stats in 8 groups with the game's labels, help text and caps (times in hours, distances in kilometres), the trophy counters marked; the four bars (every copy set alike); strength, cardio, focus and weight levels with the body and look values the game works out; skills and the special meter (experimental); and body armour for owners of the vest.
- Every change goes through the batched, verified writer and shows in Changes, so it can be undone.
- All of it is synthetic-tested only: none of 1.8.0 has been confirmed on a real console yet.

## 1.7.0 — Completion and story

- New Completion tab. The 100% checklist shows all 35 lines with their weight, count, cached percentage and what each adds, and works the overall figure out the way the game does (each line's share of its total, weighted and added up in single precision). It compares that with the figure in the save and can write the worked-out one.
- Category editors, each with its own panel: stunt jumps, base jumps, under-the-bridge and knife flights; basketball hoops by county; meditation spots; the four arcade games (with their cheat unlocks); races and race groups; shooting ranges (gold on every course, medal counts per range, venue and total); pool; mini golf; drone time trials; challenges (the eight menu categories); the compendium (animals, standard weapons and kits; vehicles experimental); robberies and vaults (banks, payday loans, smash and grabs, stick-ups, the five known vaults); and collectibles (magazines and watches; cards, flamingos and street art experimental). "Complete every safe category" runs every non-experimental one as a single change.
- The engine is data-driven (data/completion.json) and only changes stats, list entries and records the save already holds. Anything the game hasn't written yet is listed after the edit instead of being made up, and the checklist line and overall figure are refreshed from the counters. Per-event race, range and drone result records are left alone.
- Story fixes and missed events: the Raul's Plan softlock (Raul never calls Lucia after Heavy Lifting; experimental), offering the missed 1010 x Grotti collab post again, letting the Dumpster Lawyer encounter come back (experimental), and a repair for gang hideout watches that can't be picked up because the watch is already in the wardrobe (experimental).
- Teleport: move the player to any of 28 save spots, or to a custom position within the map's bounds (experimental). The player position and the last save position are both set.
- Every completion edit goes through the batched writer, is read back and checked against the plan, leaves the save untouched if anything doesn't match, and shows up in Changes with undo.
- ROADMAP: the PS5 GarlicSaves flow is marked not planned (not needed), with a new "✖ not planned" status.
- Everything here is synthetic-tested only: none of it has been confirmed on a real console save yet. docs/COMPLETION.md explains the layout.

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
