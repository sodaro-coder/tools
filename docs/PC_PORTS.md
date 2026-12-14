# VIctory and Whiplash saves (experimental)

**Status: synthetic-tested only. STUMF hasn't been run against VIctory or Whiplash saves yet.**

VIctory and Whiplash are PC ports of the GTA VI Xbox Series build. They keep the Xbox build's own story saves, so a
story save is the same ASAV container (version 2) STUMF already reads and writes, encrypted with the same keys. The
difference is where the files live. Public notes on these ports (facts only; no code was copied) describe an
XGameSave-style tree:

```
<data>/7952987A/saves/<user>/<scid>/<container>~<fnv>/v<N>/<blobs>
```

| Part | Meaning |
|---|---|
| `<data>` | VIctory: `%LOCALAPPDATA%\victory\data` by default. Whiplash builds keep the same layout under their own folder. |
| `<container>` | `SARC0000`–`SARC0014` manual saves, `SARC0015` the Autosave (also `Player` and settings containers, which STUMF ignores). |
| `<fnv>` | 64-bit FNV-1a of the container's exact name, 16 lower-case hex digits. STUMF checks it and shows a mismatch. |
| `v<N>` | A version. The highest one whose manifest reads is the live one. |
| `0` | Save Game Data (the ASAV container). |
| `1` | Save Game Header (296 bytes derived from blob 0). |
| `manifest` | u32-length-prefixed strings: the container name, its display name, then the blob names. |

## What STUMF does

- **Finds saves** in a VIctory export zip (F1, EXPORT SAVE: a zip of `saves/` and `storage/`), a folder (the game's
  `7952987A` folder, a backup of it, or one slot folder) or a single blob `0`. For each slot it uses the highest version
  whose manifest names the container; if no manifest reads, it falls back to the newest version with a blob `0` and says
  so.
- **Opens** the chosen slot in the normal editor (backed up to the vault first, like every save).
- **Writes back as new files only**, never into the game's folders:
  - *VIctory import zip*: the export zip with only that slot changed. Its old versions are left out and a new
    `v<N+1>` holds the edited `0`, a rebuilt `1` and the same `manifest`. Every other save, the profile and `storage/`
    are copied unchanged, because VIctory's import replaces `saves/` whole. Put it in VIctory's Saves folder, then F1,
    IMPORT SAVE.
  - *Slot folder zip*: `<container>~<fnv>/v<N+1>/…`, to put in place of the slot's folder with the game closed (the way
    for Whiplash, which has no published import).

## What isn't known yet

- Whether either port accepts a manifest copied unchanged into a new version (it holds no sizes or hashes as far as the
  public notes say, so it should).
- Whether the length prefix in `manifest` ever counts UTF-16 characters rather than bytes. STUMF reads it as UTF-8 bytes
  and falls back to the blob alone when it can't.
- VIctory and Whiplash can't be told apart from a save alone; STUMF names the port from the file or folder name when it
  can.
