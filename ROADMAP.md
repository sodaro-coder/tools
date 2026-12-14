# STUMF's Mods — feature roadmap

Goal: every feature Save Garage has, written as STUMF's own code in STUMF's UI, plus features it doesn't have.
Facts about how the game stores things come from public research (Save Garage's notes, gta6-hash-database,
gta6-ps5-to-victory). STUMF writes its own code. Save Garage's code is never copied (it is GPL-3.0; STUMF is MIT).

Status: ✅ done · 🟡 partial · ⬜ to do. "Tested" means confirmed on a real console. Until then every feature is
synthetic-tested only.

Save Garage tracked at commit `4232e85` (1.60.1). Check https://github.com/NotHGM/save-garage/releases for newer releases.

## Platform and safety
- ✅ Xbox Series container (ASAV v2) read/write, Save Game Header blob, PS5 container convert
- ✅ Xbox cloud: pull, edit, send back with lock, unchanged check and read-back (experimental, not yet run on a real Xbox)
- ✅ Auto-backup to the Save Vault, verify, export, reopen
- ✅ Undo, revert all, change history
- ✅ "Put the originals back" in one click after a send: restore points per pull, re-verified vault copies, same-account check, current cloud copy backed up first, same guarded upload (1.9.0; experimental, synthetic-tested only, not yet run on a real Xbox)
- 🟡 VIctory / Whiplash emulator saves: find and open story saves in a VIctory export zip, the save folder or a slot file; download a VIctory import zip or a slot folder with a new version (1.9.0; same ASAV v2 container; experimental, synthetic-tested only, not tested on either port; see docs/PC_PORTS.md)
- 🟡 In-app update check: opt-in, read-only against GitHub's public releases API, never downloads or runs anything (1.9.0)
- ⬜ Signed releases: needs a code-signing certificate and private key that the project doesn't have; nothing is signed and no key is kept in the repo
- PS5 GarlicSaves flow / jailbroken PS5 helper: not planned (dropped)

## Money
- ✅ Cash, BuckMe checking, Family Savings, safehouse stash with stat and ledger mirroring
- ⬜ Checking past the tier's own boxes (new box rows when the game hasn't added them)
- ⬜ $85,000 stacks (experimental in Save Garage; players couldn't spend them)
- ⬜ BuckMe pending deposits
- ⬜ Bank repair (Family Savings boxes left under checking by other editors)

## Guns, ammo, consumables
- ✅ Refill/edit ammo counts; add missing ammo types at full loads (incl. special and non-lethal)
- ✅ Add guns (verified recipes per character, 51 more experimental) and thrown weapons with their ammo
- ✅ Legendary / standout weapons (64), base gun added first when a recipe is known; unlock state and award id written
- ✅ Finishes (61 kits) for owned guns, with owned-variant unlock state
- ⬜ Extra weapon parts beyond the default ones; full attachment catalogue
- 🟡 Character and edition weapon variants (the ones seen in saves are in Finishes; the rest to do)
- ⬜ Weapons compendium discovery when a gun is added
- ✅ Consumables: fill or set all 9 game-written ones (+5 experimental) to carry limits
- ⬜ View guns in 3D

## Stats and character
- ✅ Every stat in the save (named where research knows it)
- 🟡 Friendly stat screen: the 90 named stats with the game's own labels and caps, the trophy counters
- ⬜ Health, armour, strength, cardio, focus levels, skills and the four bars

## Completion and story
- ⬜ 100% checklist view with the figure worked out like the game
- ✅ Gym memberships (8)
- ⬜ Stunts, collectibles, robberies/vaults, hoops, ranges, races, Bret's Target Decks, compendium
- ✅ 62 story cheats (unlock bit; option to use before the ending)
- ⬜ Missed events, story fixes (Raul's Plan softlock), gang hideout watches
- ✅ Map reveal (889 regions, named regions marked visited)
- ⬜ Teleport

## Garage and vehicles
- ✅ Add cars/bikes to free garage spots (up to 40), edition cars, police/emergency looks, standout vehicles (1.5.0)
- ✅ Remove tracker, plates, paint finish, trunks, liveries, car editor (every mod slot), condition (repair, refuel, clean) and performance parts (1.5.0)
- ✅ Garages and properties; vehicle share codes (1.5.0)

## Wardrobe and looks
- ✅ Clothing catalogue (add items), unlock all clothing, saved outfits, outfit editor, share codes (1.6.0)
- ✅ Hair, make-up, tattoos, piercings, nails; barber; fix look after story hairstyle (1.6.0)
- ⬜ Play as another character (Vicki, Mandy, ...)
- ⬜ 3D wardrobe

## STUMF's Mods extras (not in Save Garage)
- ✅ One app window in STUMF's theme with command palette and keyboard shortcuts
- ✅ Zero-dependency runtime (Windows CNG crypto), single exe
- ✅ Advanced editor: browse and search every value in the whole save, edit any number or switch
- ✅ Research tools: name/hash lookup, datasets, file scan, experiment ledger, file compare
- ✅ Save diff: compare two saves value by value with names (stats and inventory rows named), money side by side, filter, jump to the Advanced tree (1.9.0)
- ✅ Presets: one-click "story start kit" (cash, bank, ammo, guns) through the existing editors and the batched writer, one undoable change; user presets saved on this PC only (1.9.0)
