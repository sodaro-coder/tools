# STUMF's Mods

STUMF's mod menu for GTA VI **Story Mode** on Xbox Series X|S. It's a save editor with Xbox cloud sync built in, its own save engine, and the STUMF look.

- **Open, edit, export.** Open a `Save Game Data` file from Xbox, a PS5 container or a decrypted JSAV. Edit it, then export a rebuilt save that has been checked byte for byte.
- **Xbox cloud sync (experimental, Windows).** Pull a save through the Xbox app on your PC, edit it, and send it back. STUMF never sees your password.
- **Safety first.** Every save you open is backed up untouched to the Save Vault with a SHA-256 fingerprint. Every edit can be undone, and nothing is written back until you choose to.
- **Light enough for a 4 GB laptop.** It uses the Python standard library and Windows' built-in Edge in app mode. There's no Electron, no GPU requirement and no account.

Story Mode only. STUMF has no GTA Online features and never will.

## What you can edit

| Area | What it does |
|---|---|
| Money | Lucia's and Jason's wallet cash (up to the game's $20,000 wallet capacity), BuckMe checking, Family Savings and the safehouse stash. Accounts fill the money slots the game has already given you, in the game's own order, so the limit grows with your progress. Balance stats and the bank ledger's newest entry are updated with every change. Bank extras: add checking tiers' missing boxes, $85,000 stacks (experimental, may not be spendable), BuckMe pending deposits (experimental), Family Savings to $2,000,000, and a bank repair for boxes other editors left behind. |
| Arsenal | Add guns each protagonist doesn't own yet, with their default kit and parts, plus grenades and sticky bombs, and add any missing ammo type at a full load. Add any of 51 more guns (experimental), any of 61 finishes for guns you own, and any of the 64 legendary (standout) weapons as the finish in use on its gun, with the gun added first when needed. Only guns seen added this exact way in game-written saves are offered without the experimental label. Weapon gear: extra parts, camos and finishes from a 1,572-part catalogue with one fitted per slot, all 130 character, edition and standout variants, and weapons compendium discovery for what you add (edited-only parts and variants are experimental). |
| Garage | Every car against the 40-vehicle limit. Add cars into free garage spots (factory spec of 214 models, 55 standouts, 40 police looks, or a copy of one you own), edition cars, and any of 39 garages and properties. Change plates, take out trackers, set trunks and paint finishes, fit any part in the car editor, repair, refuel and clean, and share cars with `STUMF1-` codes. |
| Wardrobe | Lucia's and Jason's clothing, make-up, nails, piercings and phone mods (5,145 items): add, remove or unlock all within the item limit. Barber (hair, colour, beards, story styles, brows, lashes), all 772 parlour tattoos, and the 11 saved-outfit slots with ready outfits, an outfit editor and `STUMF-OUT1-` share codes. Play as another character (Lucia as Vicki, Mandy, Sexyy Red or Valentina, with Put Lucia back) and Take off all clothes, both experimental. |
| Completion | The 100% checklist with every line, its weight and count, and the overall figure worked out the way the game does. Complete stunts, hoops, meditation, arcade games, races, shooting ranges, pool, mini golf, drones, challenges, the compendium, robberies and vaults, and collectibles, one category or every safe one at once. Fix the Raul's Plan softlock, offer the missed 1010 x Grotti collab again, repair stuck gang hideout watches, and teleport to any save spot. Only what the save already holds is changed; the rest is listed. Several parts are experimental (see docs/COMPLETION.md). |
| World & cheats | Reveal the whole map (all 889 regions, every named region marked visited), get all 8 gym memberships, and unlock any or all of the 62 story cheats with their button codes, optionally usable before the story ends. |
| Consumables | Fill or set Adrenaline, Zombix, cigarettes, Macizo cigars, the Driip vape, joints, manifesticks and the coke baggie to the most the game itself carries (in the Arsenal tab). |
| Ammo & items | Ammo counts (up to 9,999) and other stackable items. Containers and single items are locked so the inventory's structure can't break. |
| Character | 91 named stats with the game's labels and caps, grouped (times in hours, distances in km, trophy counters marked), the four bars (health, stamina, melee stamina, special ability), strength, cardio, focus and weight levels, body armour (needs the vest), and skills and the special meter (experimental). |
| Stats | Every row of the save's stats table, named from public research and filterable by character and type. Money stats are protected and kept in sync by the Money editor. |
| Advanced | Browse every section of the save as a tree, search names and values across the whole save, and change any number or on/off value. |
| Presets | One-click **story start kit** (full wallet, $100,000 checking as far as the save holds, every verified gun, every standard ammo type, ammo topped up) and your own presets, saved on this PC only. Applied through the same checked editors as the other tabs, as one undoable change. Presets only add or top up, never lower. |
| Compare | Save diff: compare the open save with how it was opened, another save file or a vault backup, value by value, with names (stats and inventory rows are named, known hashes too), money side by side, and a jump into the Advanced tree. |
| Changes | A full history of your edits, with undo for the last one and a revert-all. |

Every edit replaces exactly one value in the game's own JSON text, so nothing else in the file is re-serialised. Each changed section is re-parsed, the JSAV index is rebuilt, and the result is padded the way the game pads it. Before any export, the rebuilt container is decrypted again and must reproduce your edits exactly.

## The app

It uses STUMF's look: the holographic boot sequence, cyan HUD panels, Orbitron headings and mono readouts. The fonts (Orbitron, Inter, JetBrains Mono, all under the SIL Open Font License) are bundled, so it works offline.

The app works in four steps, shown in the bar at the top, so there's always one clear next thing to do:

1. **Get a save** – pull one from Xbox cloud, open a file (or drop it anywhere in the window), or reopen a backup. The first time, this step also asks for your save keys.
2. **Edit** – pick an area from the list on the left. Areas are grouped: Money & items (Money, Weapons, Ammo & items), Vehicles (Garage & properties), Looks (Wardrobe), Progress (Completion, Character, World & cheats), Shortcuts (Presets) and Expert (All stats, Save tree). Every area has the same layout, and one **Experimental** switch in its header covers everything not yet confirmed on a console.
3. **Review** – every unsaved change in order with undo, plus Compare to check the save value by value against how it was opened, another save or a backup.
4. **Save & send** – send it back to Xbox (for saves pulled from the cloud), download it as a zip, or download it for a PC port.

While a save is open, the strip under the top bar always shows its slot, that its original is backed up, the number of unsaved changes, **Undo**, **Discard all**, links to the **Save vault** and **Put originals back**, and the button for the next step. The **More** menu holds Xbox cloud, the Save vault, Put originals back, PC ports, the File lab, Research and Settings & updates.

- **Xbox cloud** – connect the Xbox app, see your GTA VI cloud slots, and pull one to edit.
- **Put originals back** – restore a cloud slot to the copy pulled before a send.
- **Save vault** – every backup, re-verified against its fingerprint before it can be opened or exported.
- **PC ports** – open VIctory and Whiplash story saves (experimental): a VIctory export zip, the game's save folder or one slot file. Download the edited save as a VIctory import zip or a slot folder.
- **File lab** – inspect any file (identifies GTA VI saves without keys), compare two files byte by byte, or validate JSON.
- **Research** – look up names and hashes, download the public research datasets, scan folders for leads, see what works on Xbox, and keep an experiment ledger.
- **Settings & updates** – manage your save keys, and turn on the optional update check. Once a newer release is published on GitHub, **Update now** downloads it, checks it and restarts into it.

Keyboard: `Ctrl K` command palette, `Ctrl O` open, `Ctrl Z` undo, `Ctrl E` export.

## Save keys

GTA VI encrypts every story save with four fixed values. **STUMF doesn't include them.** In step 1 (or Settings) you can download them from their public source or load a key file. They're checked against a one-way fingerprint and stored only in your local app data folder. Opening a save also works without keys for identification (slot, title, platform, completion %).

## Xbox cloud sync (experimental)

1. On the Xbox, save in Story Mode, then fully quit GTA VI (including Quick Resume) and let it sync.
2. On a Windows PC with the Xbox app signed in to the same account, open **Xbox cloud** and choose **Connect Xbox app**.
3. Choose **Pull and edit** on a slot. Both cloud files are backed up to the vault first.
4. Make your edits, then choose **Send to Xbox**. STUMF takes the account's save lock and confirms the cloud copy hasn't changed since you pulled it. It then uploads the new files, points the save at them and reads everything back to compare.
5. Load the save on the Xbox, save again in game, and reload. If anything is wrong, use **Put the originals back** on the Xbox cloud page: it checks the vault copy against its fingerprint, backs up what's in the cloud now, and sends the original through the same lock, unchanged check and read-back. It only restores to the account the copy was pulled from.

See [docs/XBOX_CLOUD.md](docs/XBOX_CLOUD.md) for exactly what is sent and to where. None of this has run on a real Xbox yet: it's tested against a simulated service only.

## VIctory and Whiplash (experimental)

VIctory and Whiplash are PC ports of the Xbox Series build and keep the same story-save container, so STUMF opens them on the **PC ports** page. STUMF never writes into the game's folders: it gives you a VIctory import zip (your export with only the edited slot changed) or the slot's folder with a new version, to put in place with the game closed. Not tested on either port yet. See [docs/PC_PORTS.md](docs/PC_PORTS.md).

## Run from source

Windows 11, Python 3.11 or newer:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m xboxlab
```

Run the tests (the AES reference check needs `pip install cryptography`; the app itself doesn't):

```powershell
python -m unittest discover -s tests -v
```

Build the single-file Windows app:

```powershell
.\scripts\build_windows.ps1
```

GitHub Actions runs the tests on Linux and Windows for every push and uploads a ready-to-run `STUMFs-Mods-for-Xbox.exe`.

## Privacy and security

- The backend listens on `127.0.0.1` only. Every request needs a random per-launch token, and other websites are refused.
- No Microsoft password, token or cookie is ever requested or stored. Xbox requests are signed inside the Xbox app's own package, and only GTA VI storage for your own account is allowed.
- The save keys, the vault, your presets and the downloaded research data stay on your PC.
- The update check is off unless you turn it on. It's one anonymous, read-only request to GitHub's public releases API. STUMF downloads an update only when you press **Update now**: it takes the release's Windows exe from GitHub's own hosts only, refuses it unless its SHA-256 matches the release's `.sha256` file, then restarts into it and keeps your old exe as `.old`. Running from source, update with `git pull` instead. Releases aren't code-signed yet.

## Status and limits

- The engine is tested end to end on synthetic saves: encryption, integrity trailer, LZ4, JSAV index rebuild, edits, export and the Xbox cloud protocol against a simulated service. Each feature is labelled VERIFIED only after a real console round trip is recorded in the experiment ledger.
- Account editing only changes money slots that already exist. It never adds inventory rows, so an account the game hasn't opened for you yet can't be filled.
- An autosave can't grow without limit. Keep edits modest and test one change at a time.

## Roadmap

See [ROADMAP.md](ROADMAP.md) for every Save Garage feature and where STUMF's Mods stands on each.

## Credits

STUMF's save engine and app are original code. The format and Xbox storage behaviour come from public research. That research comes from: [gta6-ps5-to-victory](https://github.com/Noamb15/gta6-ps5-to-victory) (container format notes, MIT), [gta6-hash-database](https://github.com/NotHGM/gta6-hash-database) (save names, MIT, bundled in `xboxlab/data` with its licence), [xbox-cloud-save-downloader](https://github.com/ardax12/xbox-cloud-save-downloader) (Connected Storage notes, MIT), Save Garage's public documentation, and the [SaveRift native vehicle catalog](https://github.com/Joshhooger/HTOS-web/tree/main/static/gta6-cars/native) (stock car part lists, Apache-2.0). See [NOTICE.md](NOTICE.md).

Not affiliated with or endorsed by Rockstar Games, Take-Two Interactive or Microsoft. MIT licence; see [LICENSE](LICENSE).
