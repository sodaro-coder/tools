# STUMF's Mods — feature roadmap

Goal: every feature Save Garage has, written as STUMF's own code in STUMF's UI, plus features it doesn't have.
Facts about how the game stores things come from public research (Save Garage's notes, gta6-hash-database,
gta6-ps5-to-victory). STUMF writes its own code. Save Garage's code is never copied (it is GPL-3.0; STUMF is MIT).

Status: ✅ done · 🟡 partial · ⬜ to do · ✖ not planned. "Tested" means confirmed on a real console. Until then every feature is
synthetic-tested only.

Save Garage tracked at commit `4232e85` (1.60.1). Check https://github.com/NotHGM/save-garage/releases for newer releases.

## Platform and safety
- ✅ Xbox Series container (ASAV v2) read/write, Save Game Header blob, PS5 container convert
- ✅ Xbox cloud: pull, edit, send back with lock, unchanged check and read-back (experimental, not yet run on a real Xbox)
- ✅ Auto-backup to the Save Vault, verify, export, reopen
- ✅ Undo, revert all, change history
- ⬜ "Put the originals back" in one click after a send (restore the cloud copy from the vault)
- ✖ PS5 GarlicSaves flow / jailbroken PS5 helper (not planned: Aj doesn't need PS5 support)
- ⬜ VIctory / Whiplash emulator saves
- ⬜ Signed releases and in-app update check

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
- ✅ 100% checklist view with the figure worked out like the game (1.7.0)
- ✅ Gym memberships (8)
- 🟡 Stunts, collectibles, robberies/vaults, hoops, ranges, races, Bret's Target Decks, compendium (1.7.0). Only rows the save already holds are changed; anything the game hasn't written yet is reported, not made up. Left out: content-pool result records for races, ranges and drones, and the Discovery map categories for hoops. Experimental: race challenges, Bret's Target Decks, compendium vehicles, cards, flamingos, street art, every large bank's vault, and map state for robbery locations the save has none for.
- ✅ 62 story cheats (unlock bit; option to use before the ending)
- 🟡 Missed events, story fixes (Raul's Plan softlock), gang hideout watches (1.7.0). The 1010 x Grotti collab post can be offered again; Raul's Plan, the Dumpster Lawyer cooldown and the hideout watch repair are experimental.
- ✅ Map reveal (889 regions, named regions marked visited)
- ✅ Teleport to the 28 save spots; custom position experimental (1.7.0)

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
- ⬜ Save diff: compare two saves value by value with names
- ⬜ Presets: one-click "story start kit" (cash, bank, ammo, guns) applied safely
