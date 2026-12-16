# Parity with Save Garage 1.63.1

STUMF's ROADMAP tracked Save Garage at 1.60.1. This page compares STUMF with Save Garage 1.63.1, feature by feature, and
says what STUMF does about each row. Save Garage is GPL-3.0 and STUMF is MIT: STUMF reads Save Garage's public notes and
data tables for **facts** (save layout, hash ids, kit ids, game rules) and writes its own code. No Save Garage code is
copied or adapted (see NOTICE.md).

Key: **OK** present and working · **Behind** present, but Save Garage has moved on (what changed is named) ·
**Missing** · **N/A** not applicable to STUMF (PS5-only, GarlicSaves, jailbroken PS5, Discord, 3D model viewers that
need game assets STUMF can't ship, translations). **Plan**: ✅ done on branch `parity` · ⏭ later (with the reason).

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
| Shop piercings worn as look kits; hairstyle-row fixes (1.61) | Behind (STUMF's repair handles barber rows; the 1.61 piercing kit rules aren't in) | ⏭ needs the piercing kit table; the Play-as owner covers the Vicki side |
| Play as Mandy / Vicki / others, Put back (1.61–1.63.1 Vicki fixes) | Behind | ⏭ owned by the Play-as work (not this branch) |
| Custom hashes with a look (1.62.0 anyhash) | Missing | ⏭ with Play-as |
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

## UI needed

Every endpoint below is live on the backend. The UI (being rebuilt) needs these controls. All edits take
`"experimental": true` where marked, reply with `summary` (undo history) and a fresh view of their page, and refuse with
`400 {"error", "message"}` leaving the save unchanged.

### Body sliders (Looks area, new "Body shape" panel) — experimental

- Read `GET /api/save/body`. For each of Lucia and Jason (`characters[]`, `key`, `name`, `available`, `reason`) show
  the 35 controls in `controls[]` grouped by `group` (Chest, Hips and butt, Muscle, Weight, Other). Each control:
  `layer`, `label`, `steps` (the amounts the game offers, e.g. `[-1, -0.8, … 1]`), `value` (the amount the character
  wears now, or `null` for the build's own) and a **Reset** link.
- Control per row: a stepped slider over `steps` plus a "Build's own" toggle (null).
- Buttons: **Apply body shape** → `POST /api/save/body {"action":"set","who":"lucia","shape":{"<layer>": 0.4,
  "<layer2>": null},"experimental":true}`. **Take every slider out** → `{"action":"clear","who":"lucia"}`.
- **Copy body code** shows `characters[].code` (`STUMF-BODY1-…`); **Paste a body code** → `{"action":"code","who",
  "code","experimental":true}`.
- Show the note: "Experimental. Written the way players' tested body-slider saves hold it; not tested by STUMF on an
  Xbox. Load the save as the other character, then switch back, if the body doesn't change."

### Repair body (Character area, per character)

- `GET /api/save/character` → `people[].bodyCheck`: `{"needsRepair", "problems": [codes], "pick", "expected", "value",
  "top"}`. When `needsRepair` is true show a warning card "This body's values disagree (after an edit), so the game
  can't change muscle or fat any more", with a strength picker (0 to `top`, default `pick`) and **Repair body** →
  `POST /api/save/character {"action":"repairBody","who":"lucia","strength":3}`. Problem codes and their text:
  `body_value` "the body value doesn't match strength and weight", `copies` "the stats and the record disagree",
  `slots` "the muscle and body-fat slots disagree", `top_weight` "top strength with a weight above the lowest",
  `above_top` "past this character's top strength".

### Max all stats (Character area, Stats card) — experimental

- Button **Max all stats** → `POST /api/save/character {"action":"maxStats","experimental":true}`; reply `raised`
  (count). Note: "Raises every named stat with a cap to that cap; never lowers one; percentages are left to Completion."

### World (World & cheats area, new cards) — experimental where marked

- `GET /api/save/world` → `{clock, health, profiles, characters[], news, radio}` (each part `null` with `errors[part]`
  when the save can't show it).
- **Time of day**: hour (0–23) and minute (0–59) inputs showing `clock`; **Set time** →
  `POST /api/save/world {"time":{"hour":21,"minute":30}}`. Note: "the date stays the same".
- **Health**: number input 1–250 (`health.value`, `health.max`); **Set health** → `{"health":250}`.
- **Criminal profile** (per character, experimental): show `characters[].profile` and `profileLevel`; picker of
  `profiles[]` (`key`, `name`, `tested`) or a number −100..4; **Set profile** →
  `{"lucia":{"profile":"professional"},"experimental":true}` or `{"lucia":{"profile":4.0}}`. A checkbox **Clear the
  breaking points** adds `"profileLevel":0`. Lucia's note: "may stay where the story holds it".
- **Remove body armour** (per character, experimental; shown when `characters[].vests` > 0): **Remove vests** →
  `{"jason":{"removeVest":true},"experimental":true}`. Note: "for the vest colour bug: buy a new vest in game".
- **News**: "N unread of M"; **Mark all read** → `{"news":"read","experimental":true}`.
- **Radio**: "N locked tracks"; **Unlock music** → `{"radio":"music","experimental":true}`, **Unlock talk too** →
  `{"radio":"all",...}`, **Unlock The Vault Radio** (when `radio.vault.canUnlock`) → `{"radio":"vault",...}`.

### Garage: Make Bulletproof and plates on many cars — experimental

- `GET /api/save/garage` → each car has `bulletproof`: `{"glass", "tyres", "body", "full"}` (booleans). Car card:
  toggle **Bulletproof** → `POST /api/save/garage {"action":"edit","edits":[{"guid":"…","bulletproof":true}],
  "experimental":true}` (`false` takes the parts off and puts a factory body grade back).
- **Change plates on many cars**: a text input (up to 8 characters, A–Z 0–9 and space), car checkboxes (default: every
  car with `editable`), **Set plates** → `POST /api/save/garage {"action":"plates","plate":"STUMF","guids":[…]}`
  (omit `guids` for every editable car). Reply `done` lists each car changed and `skipped` each one left (with why).
