# Notices

STUMF's Mods is MIT-licensed original code (see [LICENSE](LICENSE)). It bundles facts and data from these sources.

| Source | Licence | What STUMF uses |
| --- | --- | --- |
| [gta6-hash-database](https://github.com/NotHGM/gta6-hash-database) | MIT | Save names (`xboxlab/data/names.json.gz`, licence in `xboxlab/data/NAMES-LICENSE.txt`). |
| [SaveRift native vehicle catalog](https://github.com/Joshhooger/HTOS-web/tree/main/static/gta6-cars/native) (SaveRift contributors) | Apache-2.0 | Stock vehicle part lists and spec hashes in `xboxlab/data/garage.json` (`builds`), so added cars come out complete. Converted to STUMF's own format; part words unchanged. |
| [gta6-ps5-to-victory](https://github.com/Noamb15/gta6-ps5-to-victory) | MIT | Container format notes. |
| [xbox-cloud-save-downloader](https://github.com/ardax12/xbox-cloud-save-downloader) | MIT | Connected Storage notes. |
| [Save Garage](https://github.com/NotHGM/save-garage) public notes | n/a (facts only) | Save layouts, hashes and ids described in its documentation and data tables. No Save Garage code is included or adapted. The wardrobe data (`xboxlab/data/wardrobe.json.gz`: item ids, slots, the game's item, tattoo, hair and outfit names and kits) is recorded from those tables as facts, in STUMF's own format. So are the weapon gear facts (`xboxlab/data/gear.json`: part, camo, finish and variant ids, the slots and guns they belong to, award ids, compendium entries) and the stat names, caps and attribute slots in `xboxlab/data/character.json` (labels and help text are STUMF's own wording). The completion data (`xboxlab/data/completion.json`: checklist lines and weights, stunt, hoop, collectible, robbery and activity ids, save spots, story flow ids) is recorded the same way, and so is the play-as data (`xboxlab/data/playas.json.gz`: the kit ids and render-cache entries working community play-as saves hold for each look, and Lucia's own kits by role). The body-shape table (`xboxlab/data/bodyshape.json`: each body control's layer id and the kit id for each amount, and every body-shape kit by layer) is recorded the same way, with STUMF's own labels. |

Facts about the game (hashes, ids, names and how the game lays out its save) are not copyrightable expression; STUMF
records them in its own data files and reads them with its own code.

The bundled fonts (Orbitron, Inter, JetBrains Mono) are under the SIL Open Font License.

Not affiliated with or endorsed by Rockstar Games, Take-Two Interactive or Microsoft.
