# Parity with Save Garage 1.63.1

STUMF's ROADMAP tracked Save Garage at 1.60.1. This page compares STUMF with Save Garage 1.63.1, feature by feature, and
says what STUMF does about each row. Save Garage is GPL-3.0 and STUMF is MIT: STUMF reads Save Garage's public notes and
data tables for **facts** (save layout, hash ids, kit ids, game rules) and writes its own code. No Save Garage code is
copied or adapted (see NOTICE.md).

Key: **OK** present and working · **Behind** present, but Save Garage has moved on (what changed is named) ·
**Missing** · **N/A** not applicable to STUMF (PS5-only, GarlicSaves, jailbroken PS5, Discord, 3D model viewers that
need game assets STUMF can't ship, translations). **Plan**: ✅ done in 1.12.0 · ⏭ later (with the reason).

Everything STUMF adds is synthetic-tested only and marked experimental until a console test is recorded.

## Platform and safety

| Save Garage feature | STUMF | Plan |
|---|---|---|
| PS5 Data Transfer, GarlicSaves decrypt and send-back, queue, Priority, worker pool | N/A (PS5-only) | – |
| Jailbroken PS5 helper / encrypted PS5 saves | N/A | – |
| Xbox cloud download / send back through the Xbox app (Windows) | OK | – |
| Put the originals back | OK | – |
| VIctory / Whiplash saves, move a save to another platform | OK (both ports; PS5 target N/A) | – |
| Backup before any change, Save Vault | OK | – |
| Signed releases, checked updates | Behind (STUMF checks SHA-256; nothing is code-signed, no key in the repo) | ⏭ needs a signing key the project doesn't have |
| Check my saves for cloud problems (re-pack a save stored uncompressed) | OK in effect: STUMF always writes the container compressed the way the game does | – |
| Unsaved edits kept across a restart (1.53.0), a save's own name and note (1.58.0), save taken out of the send-back (1.60.1) | Missing (UI/session conveniences, not save edits) | ⏭ UI rebuild |
| 16 languages | N/A (i18n) | – |
| Discord, tips | N/A | – |

## Money

| Save Garage feature | STUMF | Plan |
|---|---|---|
| Cash, bank, Family Savings, past the tier's boxes, $85,000 stacks, BuckMe pending, bank repair ("fix the BuckMe limit / make it spendable") | OK | – |

## Guns, ammo, consumables

| Save Garage feature | STUMF | Plan |
|---|---|---|
| Ammo refill, missing ammo, add guns, legendary weapons, finishes, extra parts, variants, compendium | OK | – |
| Consumables | OK | – |
| View in 3D (55 guns) | N/A (needs game models) | – |
| Fix weapon variants taken out of guns (repairs a save that crashed the game) | Missing | ⏭ needs the crash shape from a real save; not enough public facts to write it safely |

## Character and World tab

| Save Garage feature | STUMF | Plan |
|---|---|---|
| Four bars, armour for the vest, strength / cardio / focus / weight levels, skills, special meter | OK | – |
| Body value written 4 x strength + weight with slots 29 and 14 (1.53–1.57) | OK | – |
| **Repair body after an edit** (copies that disagree, the top-strength weight lock) | Missing | ✅ `character` action `repairBody`, view `people[].bodyCheck` |
| **Time of day** (SimpleVariables, Persistence, the spawn clock) | Missing | ✅ `/api/save/world` `time` |
| **Criminal profile** (score −100..4, Professional / Hardened, breaking-point level) | Missing | ✅ `/api/save/world` `profile` |
| **Remove body armour** (vests out of the save for the vest colour bug) | Missing | ✅ `/api/save/world` `removeVest` |
| Relationship (within the story's caps) | Missing | ⏭ needs a game-written save with the relationship record to test against |
| **Max all stats** (raise every capped stat, never lower) | Missing | ✅ `character` action `maxStats` |
| **Health** (up to the overpowered 250) | Missing | ✅ `/api/save/world` `health` |

## Wardrobe and looks

| Save Garage feature | STUMF | Plan |
|---|---|---|
| Clothing catalogue, unlock all, remove, barber, story hairstyles, tattoos, saved outfits, outfit editor, share codes, take off all clothes | OK | – |
| **Body sliders** (35 body-shape controls, 1.60–1.62; a body code) | Missing | ✅ `/api/save/body` |
| Fix look after a story hairstyle (piercings coming back) | OK (`repair`) | – |
| Shop piercings worn as look kits; hairstyle-row fixes (1.61) | OK for Play as: piercings come out of the look records with her face, face piercings out of the outfit she wears, and her barber hairstyle row comes out (and back with Put Lucia back). STUMF's repair handles barber rows | ✅ |
| Play as Mandy / Vicki / others, Put back (1.61–1.63.1 Vicki fixes) | OK: Vicki's own build and two shape kits, no Lucia upper-body skin under her, her bun's hair tints on, every Lucia body-shape, barber hair and piercing kit out | ✅ |
| Custom hashes with a look (1.62.0 anyhash) | Missing | ⏭ writing unknown hashes into a look can stop a save loading; STUMF only writes kits it can name |
| Equip item by hash / Add by item code | Missing (STUMF adds catalogue items by id, which covers Add by item code for known items) | ⏭ UI can call wardrobe `add` with any catalogue id |
| 3D wardrobe | N/A (needs game models) | – |

## Garage and vehicles

| Save Garage feature | STUMF | Plan |
|---|---|---|
| Add cars, edition cars, police / emergency looks, standouts, special vehicles, properties, trackers, trunks, paint finish, condition, mods, share codes | OK | – |
| **Make Bulletproof** (1.61.0: bulletproof glass, run-flat tyres, body armour _03, take it off again) | Missing | ✅ garage `edit` with `bulletproof` |
| **Plates on many cars at once** | Missing | ✅ garage action `plates` |
| Plate designs (94) and frames | Missing | ⏭ needs the design-word table per design |
| Police light bars (the studio's police parts), stickers, stacked liveries, glitch presets, handling from other cars, Force | Missing / partly (police looks are added whole) | ⏭ Car Editor Studio extras need the studio's part tables |
| Car Editor Studio 3D, HD models | N/A (needs game models) | – |
| Garage Trunk Editor (stash bags and loot in a trunk) | Behind (trunk size only) | ⏭ needs loot item ids |

## Completion and story

| Save Garage feature | STUMF | Plan |
|---|---|---|
| Checklist, stunts, hoops, collectibles, robberies, ranges, races, Bret, compendium, gyms, cheats, map reveal, missed 1010 x Grotti, Raul's Plan, hideout watches, teleport to save spots | OK | – |
| **News: mark every article read** (1.57) | Missing | ✅ `/api/save/world` `news` |
| **Radio: unlock story-gated tracks, The Vault Radio** (1.57) | Missing | ✅ `/api/save/world` `radio` |
| Map reveal leaving one region for The Goodtime State | Missing | ⏭ needs the cell-per-region table |
| No Paws Clause re-offer, clear gang operations, heist prep, mod shop intros, street encounters, record optional tasks, range rewards, stunt challenge map ticks, WAiNK magazine styles, phone contacts | Missing | ⏭ each needs its story ids; a later pass |
| Trophies page: 54 profile awards | Missing | ⏭ needs the award table |
| Teleport anywhere on a 3D map | Behind (save spots plus a custom position) | ⏭ needs ground data |
| Missions list, progress export | Missing | ⏭ read-only extras |

## Screens

Every ✅ row above has a screen in 1.12.0: body sliders and body codes in Looks → Body shape (body.js), Repair body and
Max all stats in Character (character.js), time, health, criminal profile, Remove body armour, news and radio in World
(world.js), and Make Bulletproof and plates on many cars in Garage (garage.js). The API is in docs/API.md.
