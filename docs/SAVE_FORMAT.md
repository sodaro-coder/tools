# GTA VI story-save format (as STUMF reads it)

## Container (ASAV)

| Offset | Size | Meaning |
|---|---|---|
| 0x000 | 4 | `ASAV` |
| 0x004 | u32 | version: 1 PS5, 2 Xbox Series |
| 0x008 | u32 | kind: 1 story save |
| 0x00C | u32 | 3 on a story save |
| 0x010 | u32 | flags: 0x80 encrypted, 0x100 integrity trailer |
| 0x014 | u32 | header size (0x170) |
| 0x018 | u32 | 0x170 + packed LZ4 length |
| 0x01C | u32 | 0x170 + JSAV length |
| 0x020 | u64 | save time, Unix seconds |
| 0x028 | 256 | title, UTF-16LE |
| 0x128 | 40 | slot name (`SARC0000`–`SARC0015`; 15 is the autosave) |
| 0x158 | f32 | completion % |
| 0x15C | u32 | slot number |
| 0x160 | u32 | header checksum: Jenkins one-at-a-time over signed bytes, seed 0x4BF672ED, this field zeroed |
| 0x168 | u32 | logical end |
| 0x170 | … | AES-256-CTR( PKCS#7( LZ4 block( JSAV ) ) ) |
| end−32 | 32 | SHA-256 trailer: HMAC-style, with the inner and outer pad states given as resumable SHA-256 states |

On Xbox each slot is a Connected Storage container with two files: **Save Game Data** (the container above, version 2) and **Save Game Header** (296 bytes derived from it: version 6, size, hash, time, sizes, title and a chained hash).

## Content (JSAV)

`JSAV`, version 3, code-block count, script-block count, then one 20-byte index entry per section (hash, two flags, offset, size), then JSON text. STUMF edits values in place inside a section's text, re-parses every changed section, recomputes offsets and pads the end with 2–17 zero bytes to a 16-byte boundary, as the game does.

## Where STUMF's editors look

- **Stats**, section `0x0635cbd9`: typed groups with parallel arrays (base-name index, qualifier index, owner index, value) and three name tables. Floats are written with six decimals.
- **Inventory**, section `0xd3f59a5e`: one inventory per protagonist (0 Lucia, 1 Jason). Each has parallel arrays (GUID, parent, item, slot, quantity, equipped) and a parent-GUID table. Cash is `currency_cash` inside the wallet's money box.

Sources: gta6-ps5-to-victory (container, MIT), gta6-hash-database (names, MIT) and Save Garage's public notes on stats and inventory layout.
