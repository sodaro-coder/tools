# STUMF local API

The app window talks to a small HTTP server inside STUMF (`xboxlab/server.py`, plus the routes in
`xboxlab/server_extras.py`). This page lists every endpoint with what it takes and what it returns. It is written for
whoever builds the UI.

## Rules for every call

- The server binds to `127.0.0.1` on a random port. Nothing else on the network can reach it.
- The `Host` header must be `127.0.0.1` or `localhost` (any port). Any other host gets `403 Forbidden` (plain text).
  This stops other websites from reaching the server through DNS rebinding.
- Every `/api/...` call must send the header `X-STUMF-Token: <token>`. The token is new at each launch, and
  `index.html` gets it where it says `__STUMF_TOKEN__`. A missing or wrong token gets
  `403 {"error":"forbidden","message":"Missing app token."}`.
- Paths outside `/api/` are static files from `xboxlab/web/` (GET only, others get 405). An unknown path serves
  `index.html`, and nothing outside `xboxlab/web/` is ever served.
- Request bodies:
  - **JSON** (marked `JSON` below): the body must be a JSON object. An empty body means `{}`. Anything else (bad JSON, an
    array, a number) gets `400 bad_request`.
  - **raw** (marked `raw` below): the body is the bytes of the file itself, and the file name goes in `?name=`.
- `Content-Length` limits: up to 64 MiB. Over that is `413 too_big`. A missing value means an empty body. A value
  that is negative or not a number gets `400 bad_request`, and the connection is closed.
- Every reply is JSON unless it says *file*. Errors always look like `{"error": "<code>", "message": "<text for the
  player>"}`. The status codes are:
  - `400`: bad input or a refused edit. Common codes: `bad_request`, `no_save`, `no_row`, `section_missing`,
    `path_missing`, `verify_failed`, `experimental_off`, `bad_platform`, `tampered`.
  - `404`: an unknown endpoint (`not_found`) or an unknown job (`no_job`).
  - `409`: `exists`, when a file with that name is already there.
  - `413`: `too_big`.
  - `500`: `internal`, which means a bug. Please report it.
- Edits are atomic. When an edit is refused, the open save is exactly as it was and nothing is added to the undo
  history.
- Requests to `/api/save/*`, `/api/presets/apply`, `/api/presets/capture`, `/api/ports/open`, `/api/ports/export` and
  `/api/ports/current` run one at a time. A view never sees an edit half done.
- `character` is `0` (Lucia) or `1` (Jason). Any other value is `400 bad_request`.

### Shared shapes

**Summary** (`Summary` below) is the open save at a glance. Every edit route returns it as `summary`:

```json
{"name": "SARC0003", "source": "file|xbox|vault|port", "info": {...container info...}, "sha256": "<original>",
 "sections": 11, "jsavBytes": 123456, "balances": {...},
 "features": {"inventory": true, "stats": true, "export": true},
 "changes": [{"label": "Cash", "detail": "Lucia cash: $1 → $2", "at": 1765000000.0}],
 "redo": 0}
```

`changes` is the undo history, oldest first. `redo` counts how many undone changes **Redo** can bring back. Any new
edit clears redo.

**Status** (`Status` below):

```json
{"version": "1.11.0", "platform": "win32", "crypto": "<backend>", "keys": true, "keysSource": "<url>",
 "names": {...}, "save": Summary|null,
 "xbox": {"connected": false, "gamertag": "", "available": true},
 "dataDir": "<path>", "vault": "<path>"}
```

**Job**: slow work runs in the background. The route returns a Job right away, and the UI checks it with
`GET /api/job?id=`:

```json
{"id": "<hex>", "title": "Download from Xbox", "stage": "<progress text>", "done": false,
 "error": null | {"code": "...", "message": "..."}, "result": <route-specific>|null, "seconds": 1.2}
```

STUMF keeps the newest 100 jobs. Older finished jobs are dropped.

## App

| Method | Path | Request | Response |
|---|---|---|---|
| GET | `/api/status` | – | Status |
| POST | `/api/ping` | – | `{"ok": true}` (keep-alive) |
| POST | `/api/pick` | JSON `{"kind": "file\|folder\|save", "title"?}` | `{"path": "<chosen or empty>"}`. Without Tk: `400 no_dialog` |
| POST | `/api/keys` | raw key file | Status |
| POST | `/api/keys/fetch` | – | Status (downloads the keys from `keysSource`) |
| DELETE | `/api/keys` | – | Status |

## Opening, closing, exporting

| Method | Path | Request | Response |
|---|---|---|---|
| POST | `/api/save/open?name=` | raw save file | Summary plus `backup` (the path of the automatic Save Vault backup) |
| POST | `/api/save/open-path` | JSON `{"path"}` | the same as open. Not a file, or over 64 MiB: `400 bad_file` |
| POST | `/api/save/close` | – | Status |
| GET | `/api/save/export?platform=xbox\|ps5\|jsav` | – | *file* (zip): `<slot>/<files>`, `STUMF-changes.json`, `README.txt`. An unknown platform gets `400 bad_platform` |
| GET | `/api/save/summary` | – | Summary |

## Edits and views of the open save

Every edit replies with its own result fields plus `summary`. Where the table says so, it also sends a fresh view of
that page, so the UI doesn't need a second request.

| Method | Path | Request | Response |
|---|---|---|---|
| GET | `/api/save/stats` | – | `{"rows": [{group,id,name,type,value,min,max,owner,ownerIndex,protected,qualifier,row}]}` |
| POST | `/api/save/stat` | JSON `{"group", "row": int, "value", "expect"?}` | `{"old","new","summary"}` |
| GET | `/api/save/inventory` | – | `{"rows": [{character,characterIndex,row,item,itemHash,id,label,category,quantity,max,editable,equipped,parent,slot}]}` |
| POST | `/api/save/quantity` | JSON `{"character", "row": int, "quantity": int, "expect"?}` | `{"old","new","summary"}`. A row that isn't there: `400 no_row` |
| POST | `/api/save/cash` | JSON `{"character", "amount": int}` | `{"changed","from","to",...,"summary"}` |
| POST | `/api/save/account` | JSON `{"character", "kind": "checking\|savings\|stash", "amount": int}` | `{"changed","from","to",...,"summary"}` |
| GET | `/api/save/arsenal` | – | `{"characters": [...], "consumables": {...}}` |
| POST | `/api/save/arsenal` | JSON `{"character", "kind": "guns\|ammo\|finishes\|legendary\|consumables", "items"}`. `items` is a list of id strings, except for consumables, where it is an object `{id: count}` | `{"added"\|"changed", "compendium"?, "summary", "arsenal"}` |
| GET | `/api/save/garage` | – | `{cars, catalogue, count, editions, freeSpots, itemLimit, items, max, paintFinishes, properties, trunkSizes}` |
| POST | `/api/save/garage` | JSON `{"action", "experimental"?, ...}`. The actions are: `add` with `cars: [{model, look?, spot?, plate?}]`; `edition` with `keys: [str]`; `properties` with `ids: [str]`; `edit` with `edits: [{guid, trunk?, condition?: {repair?, clean?, refuel?}, bulletproof?: bool}]` (`bulletproof` needs `experimental`; each car's `bulletproof` in the GET says `{glass, tyres, body, full}`); `import` with `code`, `plate?`, `spot?`; `plates` with `plate` and `guids?` (default every car) → `{"done": [str], "skipped": [{guid, label, why}]}` | `{"done": [str], "summary", "garage"}` |
| POST | `/api/save/garage/parts` | JSON `{"guid"}` | the parts of that car |
| POST | `/api/save/garage/share` | JSON `{"guid"}` | `{"code"}` |
| GET | `/api/save/completion` | – | `{chapter, checklist, features}` |
| POST | `/api/save/completion` | JSON `{"feature", "options"?: {}, "experimental"?}`. `feature` is one of the keys of `completion.FEATURES`, or `all`, `overall` or `hideouts` | `{"done"?, ..., "summary", "completion"}` |
| GET | `/api/save/wardrobe` | – | `{characters, kinds, looksError, presets, tags}` |
| POST | `/api/save/wardrobe` | JSON `{"action", "who": "lucia\|jason", "experimental"?, ...}`. The actions are: `add` with `ids`; `unlock` with `kinds?`; `remove` with `ids`; `barber` with `kind` and `item`; `repair`; `tattoos` with `add` and `remove`; `undress`; `outfit` with `do: preset\|save\|import\|clear\|share`, `slot?`, `preset?`, `kits?`, `code?` | the action's result plus `summary` and `wardrobe` |
| POST | `/api/save/wardrobe/catalogue` | JSON `{"who", "kind", "q"}` | catalogue page |
| POST | `/api/save/wardrobe/wearable` | JSON `{"who"}` | `{"items": [...]}` |
| GET | `/api/save/playas` | – | `{looks: [{id,name,model,realPerson}], who, kept, available, reason, wearing, wearingName, wearingRealPerson, pointers}` |
| POST | `/api/save/playas` | JSON `{"action": "wear", "look", "keepClothes"?, "experimental": true}` or `{"action": "putback"}` | `{done, look?, name?, "summary", "playas", "wardrobe"}` |
| GET | `/api/save/body` | – | `{characters: [{key, name, available, reason, records, set, code, controls: [{layer, group, label, steps, value}]}], groups: [{key, label}], experimental}`. `value` is the amount the character wears now, or `null` for the build's own; `code` is a `STUMF-BODY1-` body code of what is set (empty when nothing is) |
| POST | `/api/save/body` | JSON `{"action": "set", "who": "lucia\|jason", "shape": {"<layer>": amount\|null}, "experimental": true}`, `{"action": "code", "who", "code", "experimental": true}` (the body becomes exactly the code's controls) or `{"action": "clear", "who"}` (every slider out) | `{who, records, shape, code, "summary", "body"}`. Refusals: `experimental_only`, `bad_request` (unknown control or empty pick), `out_of_range` (an amount the control doesn't offer), `bad_code`, `no_body` (no look of the character holds a body yet) |
| GET | `/api/save/world` | – | `{clock, health, characters, news, radio, profiles, profileMin, profileMax, errors, experimental}`. `clock`: `{hour, minute, second, day, month (from 1), year, inStep}`; `health`: `{value, max (250), maxHealth}`; `characters[]`: `{key, name, profile, profileLevel, vest: {rows, armour, worn, canRemove}}`; `news`: `{articles, unread}`; `radio`: `{tracks, lockedMusic, lockedTalk, vault: {unlocked, canUnlock, problem}}`; `profiles[]`: `{key, name, value, tested}`. A part the save can't show is `null` with its reason in `errors[part]` |
| POST | `/api/save/world` | JSON with any of `"time": {"hour", "minute", "second"?}` (the date stays), `"health": 1..250`, `"lucia"`/`"jason": {"profile": "<preset key>"\|number -100..4, "profileLevel"?: 0..3, "removeVest"?: true}`, `"news": "read"`, `"radio": "music"\|"all"\|"vault"`, and `"experimental": true` (needed for everything but time and health). One change, one undo | `{done: [str], "summary", "world"}`. Refusals: `bad_request`, `out_of_range`, `experimental_only`, `time_layout`, `health_layout`, `profile_layout`, `armour_layout`, `vest_layout`, `news_missing`, `news_layout`, `radio_missing`, `radio_layout`, `verify_failed` |
| GET | `/api/save/bank` | – | `{characters, ledger, pendingQueue}` |
| POST | `/api/save/bank` | JSON `{"action": "checking\|savings\|stash\|pending\|repair", "character", "amount"?, "tier"?, "stacks"?}` | `{changed, from, to, ..., "summary", "bank"}` |
| GET | `/api/save/gear` | – | `{characters, compendium, limits}` |
| POST | `/api/save/gear` | JSON `{"action": "parts\|fit\|variants\|discover", "character", "gun"?, "ids"?, "id"?, "fit"?, "experimental"?}` | `{done, compendium?, gear, "summary"}` |
| POST | `/api/save/gear/gun` | JSON `{"character", "gun"}` | the details of one gun |
| GET | `/api/save/character` | – | `{categories, people, stats, statsMissing}`. Each person may carry `bodyCheck`: `{value, strength, weight, top, weightMax, pick, expected, problems, needsRepair}` (problems: `above_top`, `weight_range`, `top_weight`, `body_value`, `copies`, `slots`) |
| POST | `/api/save/character` | JSON `{"action": "stat\|bar\|level\|skills\|meter\|armour\|repairBody\|maxStats", ...}`. `repairBody`: `{"who", "strength"?}` (default `bodyCheck.pick`) writes every body copy from that strength, keeping the weight (0 at the top strength). `maxStats`: `{"experimental": true, "includeTrophies"?}` raises every capped count, time, money and distance stat to its cap, never lowering one | the action's result plus `summary` and `character` (`repairBody`: `strength, weight, body`; `maxStats`: `raised`) |
| GET | `/api/save/cheats` | – | `{cheats, gyms, map, storyMarker}` |
| POST | `/api/save/cheats` | JSON `{"ids": [str], "storyFlag"?: bool}` | `{"unlocked", "summary", "cheats"}` |
| POST | `/api/save/map` | – | `{"added", "visited", "summary", "cheats"}` |
| POST | `/api/save/gyms` | JSON `{"ids": [str]}` | `{"added", "summary", "cheats"}` |
| POST | `/api/save/raw` | JSON `{"section": int, "path": [str\|int], "value", "expect"?}` | `{"old","new","summary"}` |
| POST | `/api/save/undo` | – | Summary |
| POST | `/api/save/redo` | – | Summary |
| POST | `/api/save/revert` | – | Summary (all edits undone; redo cleared) |
| GET | `/api/save/sections` | – | `{"sections": [{index,hash,name,kind,bytes}]}` |
| POST | `/api/save/tree` | JSON `{"section": int, "path"?: [...]}` | `{path, kind, size, children, truncated}` |
| GET | `/api/save/search?q=` | – | `{"hits": [{section,path,name,preview}]}` |
| POST | `/api/save/diff` | JSON `{"against": "original"}` or `{"against": "vault", "path"}`. Or, to compare with a file, send the raw file with `?name=`. Optional query: `limit` (at most 20000), `q`, `swap=1` | the diff, plus `money` and `against` |

An edit that changes nothing (for example, setting a value to what it already is) is not added to the undo history.

## Presets

| Method | Path | Request | Response |
|---|---|---|---|
| GET | `/api/presets` | – | `{"presets": [...]}` |
| POST | `/api/presets/apply` | JSON `{"id"}` or `{"preset": {...}}` | `{changed, name, done, "summary"}` (one undo step) |
| POST | `/api/presets/save` | JSON `{"preset": {...}}` | `{"saved", "presets"}` |
| POST | `/api/presets/capture` | JSON `{"name"?}` | `{"saved", "presets"}` |
| POST | `/api/presets/delete` | JSON `{"id"}` | `{"presets"}`. Unknown id: `400 not_found` |

## Xbox cloud (Windows only)

| Method | Path | Request | Response |
|---|---|---|---|
| POST | `/api/xbox/connect` | – | Job; result `{"gamertag", "saves": [...]}` |
| GET | `/api/xbox/saves` | – | `{"saves": [...]}`. Not connected: `400 xbox_offline` |
| POST | `/api/xbox/download` | JSON `{"name"}` | Job; result is a Summary (the save is opened, and a Save Vault backup and an originals point are recorded) |
| POST | `/api/xbox/upload` | – | Job; result is the upload report. `not_from_xbox` and `no_changes` come back as job errors |
| POST | `/api/xbox/disconnect` | – | Status |
| GET | `/api/xbox/originals?slot=` | – | `{"points": [...]}` |
| POST | `/api/xbox/restore` | JSON `{"id"}` | Job; result is the restore report |
| GET | `/api/job?id=` | – | Job. Unknown id: `404 no_job` |

## Save Vault

| Method | Path | Request | Response |
|---|---|---|---|
| GET | `/api/vault?root=` | – | `{"root", "backups": [...]}` (folders whose manifest can't be read are skipped) |
| POST | `/api/vault/root` | JSON `{"root"}` | `{"root", "backups"}` |
| POST | `/api/vault/verify` | JSON `{"path"}` | `{"valid", ...}` |
| POST | `/api/vault/export` | JSON `{"path", "destination"}` | `{"path"}`. The file is already there: `409 exists` |
| POST | `/api/vault/open` | JSON `{"path"}` | the same as open. A backup that fails its check: `400 tampered` |

## VIctory / Whiplash PC saves

| Method | Path | Request | Response |
|---|---|---|---|
| POST | `/api/ports/scan?name=` | raw zip or file | `{source, name, platform, victoryExport, saves: [{index, slot, display, version, autosave, manifestOk, hashOk, hasHeader, where, info}]}`. Nothing found: `400 no_saves` |
| POST | `/api/ports/scan-path` | JSON `{"path"}` (file or folder) | the same as scan |
| POST | `/api/ports/open` | JSON `{"index"}` | Summary. No scan, or the index is out of range: `400 no_scan` |
| GET | `/api/ports/export?form=slot\|import` | – | *file* (zip) |
| GET | `/api/ports/current` | – | `{"open": false, "scan"}` or `{"open": true, scan, slot, version, victoryExport, platform}` |

## Tools and research

| Method | Path | Request | Response |
|---|---|---|---|
| POST | `/api/tools/inspect?name=` | raw file | `{name, size, sha256, head, save}` |
| POST | `/api/tools/inspect-path` | JSON `{"path"}` | the inspection report |
| POST | `/api/tools/compare` | JSON `{"a", "b"}` | the comparison |
| POST | `/api/tools/json` | JSON `{"path"}` | `{"ok", "preview", "truncated"}` |
| POST | `/api/research/scan` | JSON `{"root"}` | Job; result is the scan report (at most 3000 findings) |
| POST | `/api/research/export` | JSON `{"path"}` | `{"path"}`. No scan yet: `400 no_report` |
| GET | `/api/research/datasets` | – | `{"cache", "datasets": [{label, file, downloaded, size}]}` |
| POST | `/api/research/download` | JSON `{"label"}` (`"*"` for all) | Job |
| GET | `/api/research/lookup?q=&file=` | – | `{"hits": [{source, fields}]}` |
| GET | `/api/research/capabilities` | – | `capabilities.json` |
| GET | `/api/research/findings` | – | `gta6_public_findings.json` |
| POST | `/api/research/experiment` | JSON `{title, steps (lines), ...}` | `{"path"}` |
| GET | `/api/research/experiments` | – | `{"experiments": [...]}` (newest 200) |

## Updates

| Method | Path | Request | Response |
|---|---|---|---|
| GET | `/api/update/settings` | – | `{"enabled"}` |
| POST | `/api/update/settings` | JSON `{"enabled": bool}` | `{"enabled"}` |
| POST | `/api/update/check` | JSON `{"manual"?: bool}` | `{"skipped": true}` (off and not manual), or `{current, latest, newer, url, name, published, notes, selfUpdate}` |
| POST | `/api/update/download` | – | Job; result `{staged, version, sha256, size, canApply}` |
| POST | `/api/update/apply` | – | `{"restarting": true, "version"}`. STUMF then closes and restarts. A staged build that isn't newer than the running one is refused with `400 not_newer` and deleted |
