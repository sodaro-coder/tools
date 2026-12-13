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

The **GTA VI Forensics** tab performs a bounded, read-only scan of an explicitly selected folder. It:

1. Enumerates accessible regular files.
2. Records relative path, size, extension and SHA-256.
3. Extracts printable ASCII and UTF-16LE strings.
4. Tags candidate strings against research categories.
5. Records file path, byte offset, encoding and the matching text.
6. Exports a JSON report without overwriting an existing file.

Default safety limits: 20,000 files, 128 MiB per file, 512 MiB total input. The scan does not modify source files.

## Important limitations

This is a triage scanner, not a complete reverse-engineering suite. It does not decrypt or unpack protected Rockstar archives, bypass DRM, defeat console security, patch game executables or edit saves. It only scans data already accessible in ordinary files and folders.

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
