# STUMF's Mods — feature roadmap

Goal: every feature Save Garage has, written as STUMF's own code in STUMF's UI, plus features it doesn't have.
Facts about how the game stores things come from public research (Save Garage's notes, gta6-hash-database,
gta6-ps5-to-victory). STUMF writes its own code. Save Garage's code is never copied (it is GPL-3.0; STUMF is MIT).

Status: ✅ done · 🟡 partial · ⬜ to do · ✖ not planned. "Tested" means confirmed on a real console. Until then every feature is
synthetic-tested only.

Save Garage tracked at commit `bdf5ee1` (1.63.1; feature by feature in docs/PARITY.md). Check https://github.com/NotHGM/save-garage/releases for newer releases.

## Platform and safety
- ✅ Xbox Series container (ASAV v2) read/write, Save Game Header blob, PS5 container convert
- ✅ Xbox cloud: pull, edit, send back with lock, unchanged check and read-back (experimental, not yet run on a real Xbox)
- ✅ Auto-backup to the Save Vault, verify, export, reopen
- ✅ Undo, revert all, change history
- ✅ "Put the originals back" in one click after a send: restore points per pull, re-verified vault copies, same-account check, current cloud copy backed up first, same guarded upload (1.9.0; experimental, synthetic-tested only, not yet run on a real Xbox)
- 🟡 VIctory / Whiplash emulator saves: find and open story saves in a VIctory export zip, the save folder or a slot file; download a VIctory import zip or a slot folder with a new version (1.9.0; same ASAV v2 container; experimental, synthetic-tested only, not tested on either port; see docs/PC_PORTS.md)
- 🟡 In-app update: opt-in check against GitHub's public releases API (1.9.0); downloads only when you press Update now, checked by SHA-256, then restarts into it (1.11.0, the Windows swap not yet run on a real PC)
- ⬜ Signed releases: needs a code-signing certificate and private key that the project doesn't have; nothing is signed and no key is kept in the repo
- ✖ PS5 GarlicSaves flow / jailbroken PS5 helper (not planned: Aj doesn't need PS5 support)

## Money
- ✅ Cash, BuckMe checking, Family Savings, safehouse stash with stat and ledger mirroring
- ✅ Checking past the tier's own boxes: pick a tier and STUMF adds the missing Silver/Gold/Black box rows with their money slots (1.8.0, experimental, synthetic-tested only)
- 🟡 $85,000 stacks: up to 100 extra money rows of $85,000 under the Silver box (1.8.0). Experimental and clearly labelled: players of another editor reported the game shows them but may not let you spend them
- ✅ BuckMe pending deposits: the pending account's money row and its deposit queue, in the game's chunk size (1.8.0, experimental, synthetic-tested only)
- ✅ Bank repair: moves money out of Family Savings boxes (and loose money rows) left under checking by other editors into checking's own boxes, then removes them (1.8.0, synthetic-tested only)

## Guns, ammo, consumables
- ✅ Refill/edit ammo counts; add missing ammo types at full loads (incl. special and non-lethal)
- ✅ Add guns (verified recipes per character, 51 more experimental) and thrown weapons with their ammo
- ✅ Legendary / standout weapons (64), base gun added first when a recipe is known; unlock state and award id written
- ✅ Finishes (61 kits) for owned guns, with owned-variant unlock state
- ✅ Extra weapon parts beyond the default ones, fitting one part per slot, camos and finishes; full catalogue of 1,572 parts (1.8.0). Parts seen in a game-written save are offered normally; the rest (most of the catalogue) are behind the experimental switch. Synthetic-tested only; many parts have no friendly name yet
- 🟡 Every character, edition and standout weapon variant (130, with award ids where known) under Arsenal → Weapon gear (1.8.0). Most were only seen in edited saves, so they sit behind the experimental switch; synthetic-tested only
- ✅ Weapons compendium discovery when a gun, legendary or variant is added, plus a "discover every weapon you own" button; studied counters and the weapons-discovered percentage follow (1.8.0, synthetic-tested only)
- ✅ Consumables: fill or set all 9 game-written ones (+5 experimental) to carry limits
- ⬜ View guns in 3D (out of scope for now: needs game models STUMF can't ship)

## Stats and character
- ✅ Every stat in the save (named where research knows it)
- ✅ Friendly stat screen (Editor → Character): 91 named stats in 8 groups with the game's labels, STUMF's help text and caps, per-character values that can move the game total, and the trophy counters marked (1.8.0). Trophy counters can disagree with the game's own checklists
- 🟡 Repair body after an edit (every body copy written again from a strength you pick) and Max all stats (1.12.0; experimental, synthetic-tested only)
- 🟡 The four bars (health, stamina, melee stamina, special ability; every copy set alike), body armour (needs the vest), strength, cardio, focus and weight levels, skills and the special meter (1.8.0). Bars and armour follow what another editor's players confirmed on a PS5; levels, skills and the meter are experimental. All synthetic-tested only in STUMF

## Completion and story
- ✅ 100% checklist view with the figure worked out like the game (1.7.0)
- ✅ Gym memberships (8)
- 🟡 Stunts, collectibles, robberies/vaults, hoops, ranges, races, Bret's Target Decks, compendium (1.7.0). Only rows the save already holds are changed; anything the game hasn't written yet is reported, not made up. Left out: content-pool result records for races, ranges and drones, and the Discovery map categories for hoops. Experimental: race challenges, Bret's Target Decks, compendium vehicles, cards, flamingos, street art, every large bank's vault, and map state for robbery locations the save has none for.
- ✅ 62 story cheats (unlock bit; option to use before the ending)
- 🟡 Missed events, story fixes (Raul's Plan softlock), gang hideout watches (1.7.0). The 1010 x Grotti collab post can be offered again; Raul's Plan, the Dumpster Lawyer cooldown and the hideout watch repair are experimental.
- ✅ Map reveal (889 regions, named regions marked visited)
- 🟡 Time of day, health, criminal profile (and its breaking-point level), Remove body armour, mark the news read, unlock story-gated radio tracks and The Vault Radio (1.12.0; experimental, synthetic-tested only)
- ✅ Teleport to the 28 save spots; custom position experimental (1.7.0)

## Garage and vehicles
- ✅ Add cars/bikes to free garage spots (up to 40), edition cars, police/emergency looks, standout vehicles (1.5.0)
- ✅ Remove tracker, plates, paint finish, trunks, liveries, car editor (every mod slot), condition (repair, refuel, clean) and performance parts (1.5.0)
- ✅ Garages and properties; vehicle share codes (1.5.0)
- 🟡 Make Bulletproof (glass, run-flat tyres, body armour, and off again) and one plate on many cars at once (1.12.0; bulletproof is experimental, synthetic-tested only)

## Wardrobe and looks
- ✅ Clothing catalogue (add items), unlock all clothing, saved outfits, outfit editor, share codes (1.6.0)
- ✅ Hair, make-up, tattoos, piercings, nails; barber; fix look after story hairstyle (1.6.0)
- 🟡 Play as another character: Lucia as Vicki, Mandy, Sexyy Red or Valentina, with or without her own clothes, and Put Lucia back byte for byte (1.10.0; Vicki's own full body, skin and hair tint, none of Lucia's body sliders, barber hair or piercings left underneath, 1.12.0; experimental: written the way working community saves do it, tested on a test save only)
- 🟡 Body sliders: 35 body-shape controls (chest, hips, muscle and fat per region) on Lucia's or Jason's own body, body codes, take every slider out (1.12.0; experimental, synthetic-tested only)
- 🟡 Take off all clothes: every garment out of the looks the game draws, none left marked worn, hair, tattoos and saved outfits kept (1.10.0, experimental: the game may dress the character again). Off while Lucia wears a look modelled on a real person (1.10.1)
- ⬜ 3D wardrobe (out of scope for now: needs game models STUMF can't ship)

## STUMF's Mods extras (not in Save Garage)
- ✅ One app window in STUMF's theme with command palette and keyboard shortcuts
- ✅ Step-by-step layout: Get a save → Edit → Review → Save & send, grouped areas, one Experimental switch, a save strip that always shows the backup and Put originals back (1.11.0)
- ✅ One-click update from a published GitHub release, checked by SHA-256, old exe kept (1.11.0, the Windows swap itself not yet run on a real PC)
- ✅ Zero-dependency runtime (Windows CNG crypto), single exe
- ✅ Advanced editor: browse and search every value in the whole save, edit any number or switch
- ✅ Research tools: name/hash lookup, datasets, file scan, experiment ledger, file compare
- ✅ Save diff: compare two saves value by value with names (stats and inventory rows named), money side by side, filter, jump to the Advanced tree (1.9.0)
- ✅ Presets: one-click "story start kit" (cash, bank, ammo, guns) through the existing editors and the batched writer, one undoable change; user presets saved on this PC only (1.9.0)
