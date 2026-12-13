# GTA VI Story Mode Save & File Forensics

## Objective

Find save-backed and file-backed evidence for systems that may be undocumented, hidden, partially implemented or overlooked by existing editor interfaces. Research targets include:

- Stock, equity, crypto-style, betting or other simulated markets.
- Phone applications, web services, contacts, banking, messaging and hidden app states.
- Character abilities, skills, perks, attributes, cooldowns and upgrade flags.
- Money, balances, prices, rewards, payouts, purchases and economy state.
- Unlock flags, mission/event states, activities, collectibles, properties and world progression.
- Unused UI labels, localization strings, script names, configuration keys and save fields.

## Current capability in STUMF's MODS FOR XBOX

The **Research → File scan** panel performs a bounded, read-only scan of an explicitly selected folder. It:

1. Enumerates accessible regular files.
2. Records relative path, size, extension and SHA-256.
3. Extracts printable ASCII and UTF-16LE strings.
4. Tags candidate strings against research categories.
5. Records file path, byte offset, encoding and the matching text.
6. Exports a JSON report without overwriting an existing file.
7. Downloads one selected dataset or the entire curated save/game TSV catalog from an allowlisted public source into the user's local app-data cache, recording URL, timestamp and SHA-256 per file.
8. Searches a selected TSV hash database line-by-line, returning identifiers and confidence/provenance columns without loading a million-row corpus into RAM.

Default safety limits: 20,000 files, 128 MiB per file, 512 MiB total input. The scan does not modify source files.

## Important limitations

This is a triage scanner, not a complete reverse-engineering suite. It does not decrypt or unpack Rockstar archives, defeat console security or patch game executables (save editing is a separate, explicit feature). It only scans data already accessible in ordinary files and folders.

A keyword match is not proof of a real feature. A string such as 'stock_market' might be unused, debug-only, legacy, a localization string, or unrelated. A missing match does not prove absence: data may be compressed, encrypted, hashed, generated at runtime or stored in a different file.

The project does not currently have a lawful full dump of every GTA VI game asset, script, executable or save schema. Do not describe the game as fully scanned until a defined, accessible corpus has actually been processed and its manifest is recorded.

## Evidence protocol

For every candidate:

1. Preserve the original input folder and record its source, platform, game version/build and acquisition method.
2. Run the scanner on a duplicate or read-only copy.
3. Save the JSON report and record its SHA-256.
4. Group hits by file and nearby strings; identify whether the source appears to be script metadata, UI/localization, configuration, save data or another class.
5. Check for corroboration in at least one independent file or in-game UI/workflow.
6. If a save field is suspected, compare two user-owned Story Mode saves created before and after changing exactly one in-game variable.
7. Repeat the controlled test. Never write an unknown field into the only save.
8. Promote a finding to VERIFIED only after repeatable in-game behavior on a named game build and platform.

## Controlled save-diff research

For systems such as a possible stock market or hidden phone app:

- Start from a clean manual save and preserve it untouched.
- Change one variable through normal gameplay only (for example, open a phone app, make one legitimate purchase, or advance one in-game day).
- Save to a separate slot.
- Compare the two save copies and identify changed ranges/fields.
- Repeat with a control save where the target action is not performed.
- Determine whether the change is persistent, time-dependent, character-specific or merely UI state.
- Do not infer a working trading or investment mechanic from labels alone.

For abilities, record baseline attributes, perform one known unlock or upgrade, save, and compare. Distinguish persistent progression from temporary mission buffs and runtime-only values.

## Candidate evidence schema

Each candidate record should contain:

- candidate_id
- title
- category
- source_file
- byte_offset or structured field path
- game_build
- platform
- source_corpus_hash
- observation
- hypothesis
- reproduction_steps
- control_test
- evidence_files
- status (UNKNOWN, DOCUMENTED, EXPERIMENTAL, DISPROVED, VERIFIED)
- confidence
- limitations

## What the next research iteration should add

- A parser registry for openly documented formats and user-provided schemas.
- Structured JSON/XML/INI/SQLite inspection with bounded reads.
- Binary save diff with aligned changed ranges and entropy summaries.
- Localization string indexing and duplicate clustering.
- Candidate cross-reference view linking repeated names/IDs across files.
- Exportable evidence bundles with hashes.
- Optional user-supplied schema rules; never silently guess a save field's meaning.
- A reproducible corpus manifest so future scans can prove exactly what was examined.

## Scope

Research is limited to lawful access to user-owned files and documented formats. No retail Xbox exploit, unauthorized online manipulation, credential extraction, DRM bypass or anti-cheat evasion is part of this project. GTA Online is out of scope; this track concerns Story Mode saves and accessible game data.


## Public research corpus discovered (13 December 2026)

These are external research sources, not findings produced by STUMF. They should be tracked with source version and evidence grade before being used to label any feature.

### Named hash and save database

[NotHGM/gta6-hash-database](https://github.com/NotHGM/gta6-hash-database) is MIT-licensed and publishes searchable TSV indexes. Its 7 December 2026 update reports 1,731,544 merged hashes. The save-focused tables include:

- stat bases, qualifiers and owners;
- inventory items and slots;
- save sections and JSON keys;
- stat-screen labels;
- on-screen text IDs, social posts and account handles;
- collectibles, vehicle compendium entries, gang operations, missions/tasks and robbery locations.

The database reports that 615 of 843 JSON keys have names, 65 of 82 save sections are named, and many stat/item identifiers retain explicit confidence/provenance labels. It also includes game-file-derived vehicle modification names and phone-app vehicle-name fields. The database is a lookup corpus, not proof that every listed feature is accessible or editable on Xbox.

### Phone-system research

[Kerosene's GTA VI Game Systems Handbook](https://kerosene.gg/research/handbook/phone/) documents a native cellphone UI and a phone home grid. Its build-specific run notes identify apps including WhatUp, taxi, contacts, camera, payments, fitness, gallery, social media/Snapmatic, news, weather, property and settings. One grid entry remains unidentified. The same research describes reminders, message threads, social-feed pages and app/page state.

This is a concrete lead for further inspection of phone-app save state. It does **not** establish a stock-trading or cryptocurrency app. The current public notes do not confirm a functional stock/crypto market; keep that hypothesis UNKNOWN until an in-game market interface, save state or corroborated game-data record is found.

### Save and game-file research

- [Kerosene file-format notes](https://kerosene.gg/research/formats/) describe the RPF9 archive format and label the work by source/evidence.
- [Kerosene open questions](https://kerosene.gg/research/handbook/open-questions/) explicitly lists unresolved phone behavior, save-state questions and other unknowns.
- [Kerosene boot flow and saves](https://kerosene.gg/research/handbook/boot-and-saves/) describes save containers and a player-model-swap experiment sourced only from a community archive; its own page says the result's controls, cutscenes and save behavior were not checked.
- [WerG0D/gta6-save-editor](https://github.com/WerG0D/gta6-save-editor) provides read-only inspect/diff and controlled candidate-integer research for local Story Mode saves. It emphasizes that a field candidate needs independent in-game observation.
- [ViceHex](https://github.com/spk-c/ViceHex) publishes a separate feature/evidence matrix and offline analysis commands for already-decoded saves. Its own documentation distinguishes experimental paths from confirmed behavior.

### Current leads versus unknowns

| Research target | Public evidence found | STUMF status |
|---|---|---|
| Phone app ecosystem | Multiple app IDs/pages and a 14-item home grid documented | DOCUMENTED externally; independently reproduce |
| Unidentified phone grid entry | One app ID still unnamed in the handbook | UNKNOWN |
| Messages / reminders / social feed | Page and script-object structures documented | DOCUMENTED externally; persistence details partly unknown |
| Phone payments app | App identifier appears in the documented grid | DOCUMENTED as an app label; does not prove stocks or trading |
| Stock / crypto trading | No confirmed public evidence in the sources reviewed | UNKNOWN; active research target |
| Character abilities / stats | Save stat tables and editor categories exist | DOCUMENTED externally; map fields and Xbox persistence separately |
| Hidden unlocks / collectibles / missions | Hash database includes unlocks, collectibles, missions and task IDs | DOCUMENTED externally; verify actual in-game triggers |
| Player model swap | Community-archive-only memory/data approach; controls/cutscenes/save not checked | EXPERIMENTAL / not a supported save-edit feature |

## Corpus acquisition and licensing

Do not copy a third-party database wholesale into this repository without checking its current license, attribution and data provenance. The hash database is MIT-licensed, but individual upstream datasets may retain separate terms. The app's streaming lookup already allows users to select a local downloaded TSV and search it without importing or copying the database. Keep attribution and source URL in any generated report.

The Kerosene handbook contains build-specific reverse-engineering details. STUMF should record the exact game build and evidence tag (run, image, log, code, archive, guess) rather than transplanting addresses or runtime hooks into a save editor. Runtime-memory hooks are not part of this local save-forensics feature.


### Archive-level inspection companion: SparkIV

[SparkIV](https://reditec.github.io/) released version 0.9.0 Alpha 13 on 13 December 2026 and describes GTA VI support as highly experimental and read-only for most file types. Its feature list includes nested RPF9 archive browsing, file names, textures, audio, models/OBJ export, shader databases, script decompilation, XML/text and hex export. The same release notes a preliminary save editor that can create saves at selected story missions and display story progress, flags and save blocks; the last missions are not yet selectable.

This is the closest public tool found in this review to a broad file-level scan of GTA VI assets. It may help identify source files for later STUMF analysis, but it is an external application and is not bundled, audited or endorsed by this project. Its GTA VI support is experimental, and its Windows installer is currently unsigned according to its own site. Verify the source, release and GPL-3.0 license before installing. Use only a legally owned local game copy and offline Story Mode data. Do not disable antivirus or run copied PowerShell commands to make it work.

The STUMF scanner should consume exported, accessible files from a user-selected folder. It does not invoke SparkIV internals or attempt to extract/decrypt Rockstar archives itself.
