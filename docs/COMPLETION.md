# Completion: how STUMF reads the 100% checklist and writes each category

Code: `xboxlab/save/completion.py`. Data: `xboxlab/data/completion.json` (checklist lines and weights, every stunt,
hoop, meditation spot, collectible, robbery location, activity and challenge set id, 28 save spots, story flow ids).
UI: the Completion tab (`xboxlab/web/completion.js`).

**Everything here is synthetic-tested only.** None of it has been confirmed on a real console save yet. Items marked
experimental are the ones where the layout is inferred rather than seen in a game-written save.

## The checklist
- Stats section `0x0635cbd9`. Each line keeps a cached percentage at `totalprogressmade.<line>` (owner `story000`,
  float). The overall figure is `totalprogressmade` with no qualifier.
- A line's percentage is `f32(f32(min(n, total) / total) * 100)` of its counter. Optional tasks count 0.99 a task.
- The overall figure is the sum, in screen order, of `f32(weight / 100) * percentage`, accumulated in float32. The 35
  weights add up to 100 (story 50, optional tasks 6, gangs 3, the robbery, sales and vault lines 2, the rest 1).
- Stats rows hold an index into the owners table; STUMF matches rows on the owner's hash (`story000`, `charlucia`, a
  venue, a range).
- After a category edit, the touched lines are worked out again from their counters and the overall figure is raised
  to match. Neither is ever lowered by a category edit. "Write the worked-out figure" sets the overall figure exactly.
- The save list's figure in the container header is left as it is; the game rewrites it on its next save.

## Rules STUMF keeps
- **Only what the save already holds is changed.** A stat row, table entry or record the game hasn't written is never
  made up. The edit goes ahead for the rest and the missing ones are listed afterwards.
- **Left out on purpose:** content-pool result records the game keeps per race, range course and drone route, and the
  Discovery map categories for hoops. The stats rows are written; the pools fill in when those events are played.
- Every write goes through the batched writer, is read back and compared with the plan. If anything differs the save
  is put back exactly as it was. Each edit is one entry in Changes and can be undone.

## Categories
- **Stunts:** `found` true, `completionstate` 1, `numtimescompleted` at least 1, per stunt id. Recounts
  `numfound`, `uniquestuntscompleted`, `stuntscompleted` per kind and `.totalstunts`; county rows only once a whole
  kind is done. 300 count for the line.
- **Hoops:** `hoopfound` / `hoopscored` per hoop, county and all-locations counters, the collectibles table entry
  (0, 0 → 1, 5), shots, best streak, and Eris's challenge when all 100 are scored. 90 count for the line.
- **Meditation:** flag `0xa74bee3d.<spot>`, `uniquemeditations`, `totalmeditations` (total and the chosen character).
- **Video games:** `started.<game>`, `started` and `0x40af8eca` for `arcadegameany`, and the four games' cheat unlocks
  (unlock bit 2).
- **Races:** `raceswon` / `racesplayed` at least 1, `uniqueraceswon` recount, the six race groups' counters.
- **Race challenges (experimental):** `highestmedal.<id>` 4 (gold), `numgoldmedals.racechallenges` recount.
- **Shooting ranges:** owner `<venue><range>range`, qualifier the tier: `highestmedal` 4, `unlocked`,
  `timescompleted`; bronze, silver, gold and total medal counts per range, venue and in total; courses, locations and
  challenges unlocked.
- **Pool:** flag `0x68ea5b9f.<venue>`, games won per venue, pool games won, started and opponents defeated.
- **Mini golf:** `coursecompleted` per course, games completed and started (18 holes), `golfcoursescompleted`.
- **Drones:** owner the venue: `found`, `completionstate.<route>` |= 3, `attempts`, `routescompleted`; the story
  totals `droneracesfound` and `droneracesroutescompleted`.
- **Bret's Target Decks (experimental):** `0xa49f352b` (total and `cs_bret_vogel`) 15.
- **Challenges:** section `0x3000010d`. Records in the eight menu sets get `isComplete` true and the empty parameter
  the game writes for a finished challenge; tracker sets are left alone. `challengescompleted` per set and in total.
- **Compendium:** section `0xdbf71c51`, one list per type (1 animals, 3 vehicles, 5 weapons) of NameHashes with a
  parallel Flags list (1). Names known from game-written saves are added; `studied` counters are raised. Vehicles are
  experimental because which ones count is inferred.
- **Robberies:** section `0x940e954d` FlagState. Hit locations get 0x80000 and 0x80 (fully robbed), banks and payday
  loan stores also tills and safe (0x600), the five known vaults 0x800. Counters `0x85209c63` per type and line,
  vaults, tills and safes. A location with no FlagState entry yet is only given one with Experimental on, as is every
  large bank's vault.
- **Collectibles:** section `0xe4fcc5fa`, keyed tables. Magazines (1, 5); watches (save time, 5) except the eight
  gang hideout watches; cards (experimental: save time, 5, found 1 in the Infinite table, and the card-sets line at
  100% once all 480 are found); flamingos and street art (experimental).

## Story fixes and missed events
- **Raul's Plan softlock (experimental):** offered only in chapter 4, after Heavy Lifting, before Making Gainz, with
  flow step `0x377f9929` still waiting as a node. The step moves to the flow's commands as
  `{Id, ActivationCount 1, TriggeredResults 0}`, sorted as signed ids, so Raul's call to Lucia fires again.
- **1010 x Grotti collab:** post `0x5f5eeb7e` in ScriptSocialMedia. When it was never opened (or chapter 3 ended
  first) it is marked read (1) or delivered and read (131075).
- **Dumpster Lawyer (experimental):** family cooldowns `0x749dffa7`; a record that never expires (0xffffffff) is set
  to 0 so the encounter can come back.
- **Gang hideout watches (experimental):** when a hideout's watch label is set, the slot isn't taken, and the watch is
  already in the wardrobe (not worn), the pickup can't give it. The repair takes it out of the wardrobe through the
  wardrobe editor so the pickup can give it again.

## Teleport
- PlayerPed `0xe528fe31` Position and ScriptInitialSpawn `0xec2a7ce9` LastSavePosition are both set (six decimals).
- Offered only when the player model is Lucia or Jason and matches the last saved character.
- 28 save spots from the data file. A custom position (experimental) must be within x −9840..2576,
  y −8184..9712, z −100..1000.
