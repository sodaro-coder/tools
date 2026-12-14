/* STUMF's Mods for Xbox: app window logic (no frameworks, works offline). */
"use strict";

const TOKEN = document.querySelector('meta[name="stumf-token"]').content;
const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];
const view = $("#view");
const state = { status: null, save: null, stats: null, inventory: null, editorTab: "money", statFilter: { q: "", owner: "all", type: "all" }, invFilter: { q: "", cat: "ammo" }, tree: { section: null, path: [] }, xbox: { saves: null, busy: false }, sections: null };

/* ---------- icons (Lucide-style strokes) ---------- */
const ICON = {
  home: '<path d="M3 10.5 12 3l9 7.5"/><path d="M5 9.5V21h14V9.5"/>',
  edit: '<path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z"/>',
  cloud: '<path d="M17.5 19H8a5 5 0 1 1 .9-9.9A6 6 0 0 1 20 11a4 4 0 0 1-2.5 8Z"/>',
  vault: '<rect x="3" y="4" width="18" height="16" rx="2"/><circle cx="12" cy="12" r="3.5"/><path d="M12 8.5V7M12 17v-1.5M15.5 12H17M7 12h1.5"/>',
  file: '<path d="M14 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9Z"/><path d="M14 3v6h6"/>',
  research: '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/>',
  settings: '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1Z"/>',
  upload: '<path d="M12 15V3"/><path d="m7 8 5-5 5 5"/><path d="M5 21h14"/>',
  download: '<path d="M12 3v12"/><path d="m7 10 5 5 5-5"/><path d="M5 21h14"/>',
  undo: '<path d="M9 14 4 9l5-5"/><path d="M4 9h11a5 5 0 0 1 0 10h-3"/>',
  check: '<circle cx="12" cy="12" r="9"/><path d="m8 12 3 3 5-6"/>',
  alert: '<circle cx="12" cy="12" r="9"/><path d="M12 8v5M12 16.5v.5"/>',
  key: '<circle cx="7.5" cy="15.5" r="4.5"/><path d="m10.7 12.3 9.3-9.3M17 6l3 3M14.5 8.5l2 2"/>',
  send: '<path d="m22 2-7 20-4-9-9-4Z"/><path d="M22 2 11 13"/>',
  folder: '<path d="M3 6a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z"/>',
  x: '<path d="M18 6 6 18M6 6l12 12"/>',
};
const icon = (name) => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICON[name] || ""}</svg>`;
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const money = (n) => "$" + Number(n || 0).toLocaleString("en-US");
const bytes = (n) => n < 1024 ? `${n} B` : n < 1048576 ? `${(n / 1024).toFixed(1)} KB` : `${(n / 1048576).toFixed(2)} MB`;
const when = (iso) => { if (!iso) return "unknown"; const d = new Date(iso); return isNaN(d) ? iso : d.toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" }); };

/* ---------- api ---------- */
async function api(method, path, body, raw = false) {
  const headers = { "X-STUMF-Token": TOKEN };
  let payload;
  if (body instanceof Blob || body instanceof ArrayBuffer) { payload = body; headers["Content-Type"] = "application/octet-stream"; }
  else if (body !== undefined) { payload = JSON.stringify(body); headers["Content-Type"] = "application/json"; }
  const res = await fetch(path, { method, headers, body: payload });
  if (raw) return res;
  const data = await res.json().catch(() => ({ error: "bad_reply", message: "The app backend sent an unreadable reply." }));
  if (!res.ok) { const err = new Error(data.message || "Something went wrong."); err.code = data.error; throw err; }
  return data;
}
async function runJob(start, onStage) {
  let job = await start;
  while (!job.done) {
    onStage && onStage(job.stage);
    await new Promise((r) => setTimeout(r, 450));
    job = await api("GET", `/api/job?id=${job.id}`);
  }
  if (job.error) { const err = new Error(job.error.message); err.code = job.error.code; throw err; }
  return job.result;
}

/* ---------- toasts & modals ---------- */
function toast(message, kind = "ok") {
  const el = document.createElement("div");
  el.className = `toast ${kind}`;
  el.innerHTML = `${icon(kind === "bad" ? "alert" : "check")}<div>${esc(message)}</div>`;
  $("#toasts").append(el);
  setTimeout(() => el.remove(), kind === "bad" ? 7000 : 3800);
}
const fail = (err) => toast(err.message || String(err), "bad");

function modal(html, { onMount } = {}) {
  const scrim = document.createElement("div");
  scrim.className = "scrim";
  scrim.innerHTML = `<div class="modal" role="dialog" aria-modal="true">${html}</div>`;
  const close = () => { scrim.remove(); document.removeEventListener("keydown", onKey); };
  const onKey = (e) => { if (e.key === "Escape") close(); };
  scrim.addEventListener("click", (e) => { if (e.target === scrim) close(); });
  document.addEventListener("keydown", onKey);
  document.body.append(scrim);
  onMount && onMount(scrim.firstElementChild, close);
  const first = scrim.querySelector("input, button.primary, button");
  first && first.focus();
  return close;
}
function confirmBox(title, body, action, { danger = false } = {}) {
  return new Promise((resolve) => {
    modal(`<h2>${esc(title)}</h2><div class="muted">${body}</div>
      <div class="row end"><button class="btn ghost" data-no>Cancel</button><button class="btn ${danger ? "danger" : "primary"}" data-yes>${esc(action)}</button></div>`,
      { onMount: (m, close) => {
        $("[data-no]", m).onclick = () => { close(); resolve(false); };
        $("[data-yes]", m).onclick = () => { close(); resolve(true); };
      } });
  });
}
function busy(title, stage = "Working") {
  let setStage;
  const close = modal(`<h2>${esc(title)}</h2><div class="muted" data-stage>${esc(stage)}</div><div class="progress"><i></i></div>`,
    { onMount: (m) => { setStage = (s) => { $("[data-stage]", m).textContent = s; }; } });
  return { close, stage: (s) => setStage && setStage(s) };
}

/* ---------- navigation: four steps in order, a More menu, and the save strip ---------- */
const STEPS = [["start", "Get a save"], ["edit", "Edit"], ["review", "Review"], ["send", "Save & send"]];
const MORE = [
  ["xbox", "Xbox cloud", "cloud", "Pull saves and send them back"],
  ["vault", "Save vault", "vault", "Every original, backed up"],
  ["restore", "Put originals back", "undo", "Undo a send to Xbox"],
  ["ports", "PC ports", "folder", "VIctory and Whiplash saves"],
  ["files", "File lab", "file", "Look inside any file"],
  ["research", "Research", "research", "Save names and sections"],
  ["settings", "Settings & updates", "settings", "Keys, version, updates"],
];
const AREA_GROUPS = [
  ["Money & items", [
    ["money", "Money", "Cash, bank, savings and stash for Lucia and Jason.", "New bank tiers and $85,000 stacks."],
    ["arsenal", "Weapons", "Guns, legendaries, finishes, parts, ammo types and consumables.", "Parts and variants only seen in edited saves, camos on any gun, more variants than the game keeps."],
    ["inventory", "Ammo & items", "Ammo counts and every item in the inventory.", ""]]],
  ["Vehicles", [
    ["garage", "Garage & properties", "Cars in free spots, looks, plates, trunks, garages and share codes.", "Safehouse parking, models not seen in a game save, paint and the car editor."]]],
  ["Looks", [
    ["wardrobe", "Wardrobe", "Clothes, outfits, hair, makeup, tattoos and playing as someone else.", "Items not seen in a game save, going past the item limit, playing as someone else and taking off all clothes."]]],
  ["Progress", [
    ["completion", "Completion", "Stunts, collectibles, robberies, races, the 100% checklist and story fixes.", "Story fixes, custom teleport and categories not yet confirmed."],
    ["character", "Character", "Health, armour, strength, cardio, skills and named stats.", "Raising skills."],
    ["cheats", "World & cheats", "Story cheats and revealing the map.", ""]]],
  ["Shortcuts", [
    ["presets", "Presets", "Apply a saved set of edits in one go.", ""]]],
  ["Expert", [
    ["stats", "All stats", "Every stat the game tracks, by its raw name.", ""],
    ["advanced", "Save tree", "Browse and edit the raw save, field by field.", ""]]],
];
const AREAS = Object.fromEntries(AREA_GROUPS.flatMap(([group, list]) => list.map(([id, label, about, exp]) => [id, { id, label, about, exp, group }])));
const SOURCE = { xbox: "Xbox cloud", vault: "Save vault", file: "File", port: "PC port" };

/* One Experimental switch for the whole app. Each area file still reads its own `exp` flag, so those flags now
   point at this one switch. It starts off every time the app opens. */
const stumfExp = { on: sessionStorage.getItem("stumf-exp") === "1" };
for (const ui of [typeof bankUi === "object" && bankUi, typeof garageUi === "object" && garageUi, typeof wardrobeUi === "object" && wardrobeUi,
  typeof compUi === "object" && compUi, typeof charUi === "object" && charUi, typeof gearUi === "object" && gearUi].filter(Boolean)) {
  Object.defineProperty(ui, "exp", { get: () => stumfExp.on, set: (v) => setExperimental(v), enumerable: true, configurable: true });
}
function setExperimental(on) {
  stumfExp.on = !!on;
  sessionStorage.setItem("stumf-exp", stumfExp.on ? "1" : "0");
  document.body.classList.toggle("exp-on", stumfExp.on);
}

function hashParts() {
  let [page, sub] = (location.hash.replace(/^#\//, "") || "start").split("/");
  if (page === "editor" && (sub === "history" || sub === "diff")) page = "review";
  page = { home: "start", editor: "edit" }[page] || page;
  return [page, sub];
}
function renderTop(page) {
  const at = STEPS.findIndex(([id]) => id === page);
  const n = state.save?.changes.length || 0;
  $("#stepper").innerHTML = STEPS.map(([id, label], i) => {
    const locked = id !== "start" && !state.save;
    const cls = i === at ? "current" : (at > i || (at < 0 && state.save && i === 0)) ? "done" : "";
    const badge = id === "review" && n ? `<span class="pill hot">${n}</span>` : "";
    return `<li><button class="step ${cls} ${locked ? "locked" : ""}" data-step="${id}" ${i === at ? 'aria-current="step"' : ""}>
      <span class="step-n">${cls === "done" ? icon("check") : i + 1}</span><span class="step-label">${label}</span>${badge}</button></li>`;
  }).join("");
  $$("[data-step]").forEach((b) => b.onclick = () => {
    if (b.classList.contains("locked")) { toast("Get a save first. Step 1 shows the ways to open one.", "bad"); go("#/start"); return; }
    go(b.dataset.step === "edit" ? `#/edit/${state.editorTab}` : `#/${b.dataset.step}`);
  });
  const s = state.status || {};
  $("#chip-keys").innerHTML = `<span class="dot ${s.keys ? "ok" : "warn"}"></span>Keys ${s.keys ? "ready" : "needed"}`;
  $("#chip-xbox").innerHTML = `<span class="dot ${s.xbox?.connected ? "ok" : ""}"></span>${s.xbox?.connected ? esc(s.xbox.gamertag || "Xbox online") : "Xbox offline"}`;
  $("#more-btn").setAttribute("aria-current", MORE.some(([id]) => id === page) ? "page" : "false");
}
function toggleMore(force) {
  const menu = $("#more-menu"), open = force ?? menu.hidden;
  if (open) {
    menu.innerHTML = MORE.map(([id, label, ic, about]) => `<a class="menu-item" href="#/${id}" role="menuitem">${icon(ic)}<span><b>${label}</b><small>${about}</small></span></a>`).join("")
      + `<button class="menu-item" data-palette role="menuitem">${icon("research")}<span><b>Find a command</b><small>Ctrl K</small></span></button>`;
    $("[data-palette]", menu).onclick = () => { toggleMore(false); palette(); };
    $$("a", menu).forEach((a) => a.addEventListener("click", () => toggleMore(false)));
  }
  menu.hidden = !open;
  $("#more-btn").setAttribute("aria-expanded", String(open));
}
document.addEventListener("click", (e) => { if (!e.target.closest("#more-menu, #more-btn") && !$("#more-menu").hidden) toggleMore(false); });

function renderStrip(page) {
  const strip = $("#savestrip");
  const s = state.save;
  if (!s) {
    strip.className = "savestrip empty";
    strip.innerHTML = `<span>${icon("alert")}No save open.</span>${page === "start" ? "" : `<a href="#/start">Get a save</a>`}
      <span class="strip-safe">Backups are always here: <a href="#/vault">${icon("vault")}Save vault</a><a href="#/restore">${icon("undo")}Put originals back</a></span>`;
    return;
  }
  const info = s.info, n = s.changes.length;
  const pct = info.kind === "asav" && info.completion !== undefined ? ` · ${Number(info.completion).toFixed(1)}% complete` : "";
  const next = { start: ["Edit this save", `#/edit/${state.editorTab}`], edit: [n ? `Review ${n} ${n === 1 ? "change" : "changes"}` : "Review changes", "#/review"], review: ["Save & send", "#/send"] }[page]
    || (page === "send" ? null : ["Back to editing", `#/edit/${state.editorTab}`]);
  strip.className = "savestrip";
  strip.innerHTML = `
    <div class="strip-id"><b class="strip-slot">${esc(info.slot || s.name)}</b>
      <span class="small muted">${esc(info.title || (info.kind === "jsav" ? "Decrypted save" : "Story save"))} · from ${esc(SOURCE[s.source] || s.source)}${pct}</span></div>
    <div class="strip-safe"><span class="pill ok">${icon("check")}Original backed up</span><a href="#/vault">Vault</a><a href="#/restore">Put originals back</a></div>
    <div class="strip-count ${n ? "hot" : ""}"><b class="num">${n}</b><span>${n === 1 ? "change" : "changes"}<br>not saved yet</span></div>
    <div class="strip-actions">
      <button class="btn ghost small" data-strip="undo" ${n ? "" : "disabled"} title="Ctrl Z">${icon("undo")}Undo</button>
      <button class="btn ghost small" data-strip="discard" ${n ? "" : "disabled"}>Discard all</button>
      <button class="btn ghost small" data-strip="close">${icon("x")}Close</button>
      ${next ? `<a class="btn primary small" href="${next[1]}">${esc(next[0])} →</a>` : ""}
    </div>`;
  $('[data-strip="undo"]', strip).onclick = undo;
  $('[data-strip="discard"]', strip).onclick = discardAll;
  $('[data-strip="close"]', strip).onclick = closeSave;
}
function route() {
  let [page, sub] = hashParts();
  if (page === "edit" && sub && AREAS[sub]) state.editorTab = sub;
  if (!AREAS[state.editorTab]) state.editorTab = "money";
  if (["edit", "review", "send"].includes(page) && !state.save) page = "start";
  state.page = page;
  renderTop(page);
  renderStrip(page);
  const render = { start: renderStart, edit: renderEditor, review: renderReview, send: renderSend, xbox: renderXbox, restore: renderRestore, vault: renderVault, files: renderFiles, research: renderResearch, settings: renderSettings, ports: renderPorts }[page] || renderStart;
  if (homeHolo && page !== "start") { homeHolo(); homeHolo = null; }
  view.innerHTML = "";
  render();
  view.focus({ preventScroll: true });
  $("#stage").scrollTop = 0;
}
window.addEventListener("hashchange", route);
const go = (hash) => { if (location.hash === hash) route(); else location.hash = hash; };

/* ---------- shared actions ---------- */
async function refreshStatus() {
  state.status = await api("GET", "/api/status");
  state.save = state.status.save;
  if (state.page) renderTop(state.page);
}
function setSave(summary) {
  state.save = summary;
  state.stats = null;
  state.inventory = null;
  state.sections = null;
  if (state.page) { renderTop(state.page); renderStrip(state.page); }
}
async function openFromBlob(file) {
  const b = busy("Opening save", `Reading ${file.name}`);
  try {
    const summary = await api("POST", `/api/save/open?name=${encodeURIComponent(file.name)}`, file);
    setSave(summary);
    b.close();
    toast(`Opened ${file.name}. An untouched backup is in your vault.`);
    go(`#/edit/${state.editorTab}`);
  } catch (err) {
    b.close();
    if (err.code === "keys_missing") {
      const ok = await confirmBox("Save keys needed", "This save is encrypted. STUMF needs your GTA VI save keys once before it can open encrypted saves. They stay on this PC.", "Add keys");
      if (ok) go("#/start");
    } else fail(err);
  }
}
function pickFile(accept = "") {
  return new Promise((resolve) => {
    const input = $("#file-picker");
    input.accept = accept;
    input.value = "";
    input.onchange = () => resolve(input.files[0] || null);
    input.click();
  });
}
async function pickPath(kind, title) {
  try { return (await api("POST", "/api/pick", { kind, title })).path; } catch (err) { fail(err); return ""; }
}
async function openSaveDialog() { const f = await pickFile(); if (f) openFromBlob(f); }

/* ---------- undo, discard and close (used by the save strip and the review step) ---------- */
function afterUndo(message) {
  if (state.page === "edit") refreshEditor(); else if (state.page === "review") route();
  toast(message);
}
async function undo() {
  try { setSave(await api("POST", "/api/save/undo")); afterUndo("Undid the last change."); } catch (e) { fail(e); }
}
async function discardAll() {
  if (!(await confirmBox("Discard every change?", "The save goes back exactly to how it was when you opened it. The original in your vault isn't touched.", "Discard all", { danger: true }))) return;
  try { setSave(await api("POST", "/api/save/revert")); afterUndo("All changes discarded."); } catch (e) { fail(e); }
}
async function closeSave() {
  const n = state.save?.changes.length;
  if (n && !(await confirmBox("Close this save?", `Your ${n} unsaved ${n === 1 ? "change" : "changes"} will be lost. The original stays in the vault.`, "Close without saving", { danger: true }))) return;
  try { await api("POST", "/api/save/close"); setSave(null); go("#/start"); } catch (e) { fail(e); }
}
function exportDialog() {
  if (!state.save) return;
  const platform = state.save.info.kind === "asav" ? (state.save.info.version === 1 ? "ps5" : "xbox") : "jsav";
  modal(`<h2>Export edited save</h2>
    <p class="muted">STUMF rebuilds the save, checks it decrypts back to exactly your edits, and downloads a zip. Your original stays in the vault.</p>
    <label class="field">Format
      <select class="input" data-fmt>
        <option value="xbox" ${platform === "xbox" ? "selected" : ""}>Xbox Series X|S (Save Game Data + Save Game Header)</option>
        <option value="ps5" ${platform === "ps5" ? "selected" : ""}>PS5 container</option>
        <option value="jsav" ${platform === "jsav" ? "selected" : ""}>Decrypted JSAV (for research)</option>
      </select></label>
    <div class="row end"><button class="btn ghost" data-no>Cancel</button><button class="btn primary" data-yes>${icon("download")}Download zip</button></div>`,
    { onMount: (m, close) => {
      $("[data-no]", m).onclick = close;
      $("[data-yes]", m).onclick = async () => {
        const fmt = $("[data-fmt]", m).value;
        $("[data-yes]", m).disabled = true;
        try {
          const res = await api("GET", `/api/save/export?platform=${fmt}`, undefined, true);
          if (!res.ok) throw new Error((await res.json()).message);
          const blob = await res.blob();
          const name = (res.headers.get("Content-Disposition") || "").match(/filename="(.+)"/)?.[1] || "stumf-save.zip";
          const a = Object.assign(document.createElement("a"), { href: URL.createObjectURL(blob), download: name });
          a.click();
          setTimeout(() => URL.revokeObjectURL(a.href), 5000);
          close();
          toast(`Exported ${name}.`);
        } catch (err) { $("[data-yes]", m).disabled = false; fail(err); }
      };
    } });
}

/* ---------- step 1: get a save ---------- */
let homeHolo = null;
const KEY_BUTTONS = (s) => `<button class="btn primary" data-k="fetch">${icon("download")}Get keys from the public source</button>
  <button class="btn" data-k="file">${icon("key")}Use a key file</button>${s.keys ? `<button class="btn danger" data-k="forget">Remove keys</button>` : ""}`;
function wireKeys(root, after) {
  const done = () => { toast("Save keys verified and stored on this PC."); refreshStatus().then(after || route); };
  $$("[data-k]", root).forEach((b) => b.onclick = async () => {
    if (b.dataset.k === "fetch") {
      const m = busy("Getting save keys", "Downloading and checking the fingerprint");
      try { state.status = await api("POST", "/api/keys/fetch"); m.close(); done(); } catch (e) { m.close(); fail(e); }
    } else if (b.dataset.k === "file") {
      const f = await pickFile(".py,.json,.txt");
      if (!f) return;
      try { state.status = await api("POST", "/api/keys", f); done(); } catch (e) { fail(e); }
    } else if (await confirmBox("Remove save keys?", "Encrypted saves won't open until you add them again.", "Remove", { danger: true })) {
      state.status = await api("DELETE", "/api/keys");
      route();
    }
  });
}
function renderStart() {
  const s = state.status || {}, x = s.xbox || {}, open = state.save;
  view.innerHTML = `
    <div class="page-head start-head">
      <div><span class="tag">Step 1 of 4</span><h1>Get a save</h1>
        <p class="lede">Choose where your GTA VI Story Mode save is. Before anything else, STUMF keeps an untouched copy in your vault, so you can always go back.</p></div>
      <div class="start-holo"><canvas class="holo" id="home-holo" aria-hidden="true"></canvas></div>
    </div>
    ${open ? `<div class="panel callout"><div><h3>${esc(open.info.slot || open.name)} is open${open.changes.length ? ` with ${open.changes.length} unsaved ${open.changes.length === 1 ? "change" : "changes"}` : ""}.</h3>
      <p class="muted small">Opening another save replaces it. Its original stays in the vault either way.</p></div>
      <a class="btn primary" href="#/edit/${state.editorTab}">Keep editing →</a></div>` : ""}
    ${s.keys ? "" : `<div class="panel callout warn"><div><span class="tag">Do this once</span><h3>Add your GTA VI save keys</h3>
      <p class="muted small">Saves from Xbox and the PS5 are encrypted. STUMF doesn't ship the keys: you add them once, they're checked against a fingerprint, and they stay on this PC. A decrypted JSAV opens without them.</p></div>
      <div class="row" id="start-keys">${KEY_BUTTONS(s)}</div></div>`}
    <div class="sources">
      <div class="panel source">
        <div class="source-n">A</div>${icon("cloud")}<h3>From Xbox cloud</h3>
        <p class="muted small">Pull a save through the Xbox app on this PC, edit it, then send it back. STUMF never sees your password.</p>
        ${!x.available ? `<p class="small" style="color:var(--warn)">Needs Windows with the Xbox app signed in.</p>`
          : x.connected ? `<p class="small"><span class="pill ok"><span class="dot"></span>${esc(x.gamertag)}</span> Your saves are listed below.</p>`
          : `<button class="btn primary" id="s-conn">${icon("cloud")}Connect the Xbox app</button>`}
      </div>
      <div class="panel source drop" id="bay">
        <div class="source-n">B</div>${icon("upload")}<h3>Open a file</h3>
        <p class="muted small">Drop it anywhere in this window, or choose it: a "Save Game Data" file, a PS5 container or a decrypted JSAV.</p>
        <button class="btn primary" id="s-open">${icon("upload")}Choose a save file</button>
      </div>
      <div class="panel source">
        <div class="source-n">C</div>${icon("vault")}<h3>Reopen a backup</h3>
        <p class="muted small">Every save you've opened or pulled, checked by its SHA-256 fingerprint before it can be used.</p>
        <a class="btn" href="#/vault">${icon("vault")}Open the vault</a>
      </div>
    </div>
    <p class="small muted" style="margin:12px 2px 0">Playing on PC with VIctory or Whiplash? <a href="#/ports">Open a PC port save</a>.</p>
    <div id="saves" style="margin-top:18px"></div>
    <div class="panel" style="margin-top:18px"><div class="panel-head"><h2>How it works</h2></div>
      <ol class="flow">
        <li><b>Get a save</b><span>Quit GTA VI fully first (Quick Resume too) and let it sync.</span></li>
        <li><b>Edit</b><span>Pick an area on the left and change what you want. Start small.</span></li>
        <li><b>Review</b><span>See every change in order. Undo any of them.</span></li>
        <li><b>Save & send</b><span>Send it back to Xbox or download it. STUMF checks every byte.</span></li>
      </ol>
      <p class="small muted" style="margin:14px 0 0">If something looks wrong in game, <a href="#/restore">put the originals back</a> or reopen the copy in your <a href="#/vault">vault</a>.</p></div>`;
  if (!s.keys) wireKeys($("#start-keys"));
  if (homeHolo) homeHolo();
  homeHolo = window.StumfHolo ? window.StumfHolo.mount($("#home-holo"), { scale: 0.2 }) : null;
  const bay = $("#bay");
  bay.addEventListener("dragover", (e) => { e.preventDefault(); bay.classList.add("drag"); });
  bay.addEventListener("dragleave", () => bay.classList.remove("drag"));
  bay.addEventListener("drop", (e) => { e.preventDefault(); e.stopPropagation(); bay.classList.remove("drag"); const f = e.dataTransfer.files[0]; if (f) openFromBlob(f); });
  $("#s-open").onclick = openSaveDialog;
  const conn = $("#s-conn");
  if (conn) conn.onclick = connectXbox;
  drawSaves();
}

/* ---------- step 2: edit, one area at a time ---------- */
function renderEditor() {
  const a = AREAS[state.editorTab];
  view.innerHTML = `
    <div class="edit-layout">
      <nav class="areas" aria-label="Areas to edit">${AREA_GROUPS.map(([group, list]) => `<div class="area-group"><span class="tag">${group}</span>
        ${list.map(([id, label, about]) => `<a class="area" href="#/edit/${id}" ${id === a.id ? 'aria-current="page"' : ""}><b>${label}</b><span>${about}</span></a>`).join("")}</div>`).join("")}</nav>
      <section class="area-main">
        <div class="area-head">
          <div><span class="tag">Step 2 of 4 · ${a.group}</span><h1>${a.label}</h1><p class="lede">${a.about}</p></div>
          ${a.exp ? `<label class="exp-switch" title="Experimental items haven't been confirmed on a console yet.">
            <input type="checkbox" id="exp-on" ${stumfExp.on ? "checked" : ""}><span class="exp-track" aria-hidden="true"></span>
            <span><b>Experimental ${stumfExp.on ? "on" : "off"}</b><small>${esc(a.exp)}</small></span></label>` : ""}
        </div>
        ${a.exp && stumfExp.on ? `<div class="note warn-note"><strong>Experimental is on.</strong> Items marked <span class="pill warn">Experimental</span> haven't been confirmed on a console yet. Your original is in the vault if anything goes wrong.</div>` : ""}
        <div id="tab-body"></div>
      </section>
    </div>`;
  const sw = $("#exp-on");
  if (sw) sw.onchange = () => { setExperimental(sw.checked); renderEditor(); };
  refreshEditor();
}
async function refreshEditor() {
  const body = $("#tab-body");
  if (!body || !state.save) return;
  try {
    ({ money: tabMoney, arsenal: tabArsenal, garage: tabGarage, wardrobe: tabWardrobe, character: tabCharacter, inventory: tabInventory, completion: tabCompletion, cheats: tabCheats, stats: tabStats, presets: tabPresets, advanced: tabAdvanced }[state.editorTab] || tabMoney)(body);
  } catch (e) { fail(e); }
}
function afterEdit(result, message) {
  setSave(result.summary || result);
  state.stats = null;
  state.inventory = null;
  toast(message);
}

/* ---------- step 3: review ---------- */
function renderReview() {
  view.innerHTML = `<div class="page-head"><div><span class="tag">Step 3 of 4</span><h1>Review your changes</h1>
      <p class="lede">Everything you changed, newest first. Undo one at a time or discard them all. Nothing is written anywhere until step 4.</p></div></div>
    <div id="rev-list"></div>
    <div id="rev-diff" style="margin-top:16px"></div>
    <div class="row spread step-foot"><a class="btn ghost" href="#/edit/${state.editorTab}">← Back to editing</a>
      <a class="btn primary" href="#/send">Save & send →</a></div>`;
  tabHistory($("#rev-list"));
  tabDiff($("#rev-diff"));
}

/* ---------- step 4: save and send ---------- */
function renderSend() {
  const s = state.save, n = s.changes.length, fromXbox = s.source === "xbox", fromPort = s.source === "port";
  view.innerHTML = `<div class="page-head"><div><span class="tag">Step 4 of 4</span><h1>Save & send</h1>
      <p class="lede">STUMF rebuilds the save, checks it reads back to exactly your edits, then sends or downloads it. The original stays in your vault.</p></div></div>
    ${n ? "" : `<div class="panel callout"><div><h3>No changes yet</h3><p class="muted small">There's nothing new to send. Make an edit first.</p></div><a class="btn" href="#/edit/${state.editorTab}">← Back to editing</a></div>`}
    <div class="sources">
      <div class="panel source ${fromXbox ? "best" : "off"}">${icon("send")}<h3>Send back to Xbox</h3>
        <p class="muted small">${fromXbox ? "Writes your changes to the cloud save you pulled, then reads it back to confirm every byte. Quit GTA VI on the console first." : "Only for saves pulled from Xbox cloud. To change a cloud save, pull it in step 1."}</p>
        <button class="btn ${fromXbox ? "primary" : ""}" id="sd-xbox" ${fromXbox && n && state.status?.xbox.connected ? "" : "disabled"}>${icon("send")}Send to Xbox</button>
        ${fromXbox && !state.status?.xbox.connected ? `<p class="small" style="color:var(--warn)">Connect the Xbox app on the <a href="#/xbox">Xbox cloud</a> page first.</p>` : ""}
      </div>
      <div class="panel source ${fromXbox || fromPort ? "" : "best"}">${icon("download")}<h3>Download the edited save</h3>
        <p class="muted small">A zip with the rebuilt save, ready to put back yourself. Pick Xbox or a decrypted JSAV.</p>
        <button class="btn ${fromXbox || fromPort ? "" : "primary"}" id="sd-export" ${s.features?.export === false && s.info.kind !== "jsav" ? "disabled" : ""}>${icon("download")}Download zip</button>
      </div>
      ${fromPort ? `<div class="panel source best">${icon("folder")}<h3>Put it back in the PC port</h3>
        <p class="muted small">Download a VIctory import zip or the slot folder, with every other save kept.</p>
        <a class="btn primary" href="#/ports">${icon("download")}Download for the PC port</a></div>` : ""}
    </div>
    <div class="note" style="margin-top:18px"><strong>After you load it in game, save again in game.</strong> If anything is wrong, <a href="#/restore">put the originals back</a> (for Xbox) or reopen the untouched copy from the <a href="#/vault">vault</a>.</div>
    <div class="row step-foot"><a class="btn ghost" href="#/review">← Back to review</a></div>`;
  $("#sd-xbox").onclick = sendToXbox;
  $("#sd-export").onclick = exportDialog;
}

/* ---------- put originals back ---------- */
function renderRestore() {
  view.innerHTML = `<div class="page-head"><div><span class="tag">Safety</span><h1>Put originals back</h1>
      <p class="lede">Every pull from Xbox keeps the cloud copy. If a send didn't work out in game, put the copy from before it back. For saves from a file or a PC port, reopen the untouched copy from the <a href="#/vault">vault</a>.</p></div>
      <div class="row">${state.status?.xbox.connected ? "" : `<a class="btn" href="#/xbox">${icon("cloud")}Connect Xbox</a>`}</div></div>
    <div id="restore"></div>`;
  drawRestorePoints($("#restore"));
}

const ACCOUNTS = [["checking", "BuckMe checking"], ["savings", "Family Savings"], ["stash", "Safehouse stash"]];
function tabMoney(body) {
  const balances = state.save.balances || {};
  const people = Object.keys(balances);
  if (!people.length) { body.innerHTML = `<div class="panel empty"><h3>Money isn't readable in this save</h3><p>Its inventory isn't laid out the way STUMF expects, so money editing is off to keep the save safe.</p></div>`; return; }
  body.innerHTML = `<div class="grid-2">${people.map((who) => {
    const b = balances[who], i = b.index, okCash = b.cashRows === 1;
    return `<div class="panel money-card">
      <div class="panel-head" style="margin:0"><h2>${who}</h2><span class="pill ${okCash ? "ok" : ""}">${okCash ? "Wallet found" : "No wallet"}</span></div>
      <div><div class="tag" style="color:var(--ink-3)">Cash on hand</div><div class="money-big" data-live="${i}" style="margin-top:8px">${money(b.cash)}</div></div>
      <input type="range" min="0" max="${b.cashLimit}" step="100" value="${b.cash}" data-range="${i}" aria-label="${who} cash" ${okCash ? "" : "disabled"}>
      <div class="row"><input class="input num-in" style="max-width:170px" inputmode="numeric" value="${b.cash}" data-cash="${i}" aria-label="${who} cash amount" ${okCash ? "" : "disabled"}>
        <button class="btn primary" data-set="${i}" ${okCash ? "" : "disabled"}>Set cash</button>
        <button class="btn ghost small" data-max="${i}" ${okCash ? "" : "disabled"}>Fill wallet</button></div>
      ${ACCOUNTS.map(([kind, label]) => acctBlock(i, kind, label, b[kind])).join("")}
    </div>`;
  }).join("")}</div>
  <div class="note" style="margin-top:16px"><strong>Limits come from your save.</strong> Cash holds up to $20,000, the wallet's capacity. Bank, savings and stash fill the money slots the game has already given you, in the game's own order, so the maximum grows as you progress. Balance stats and the bank's ledger are updated with every change.</div>`;
  people.forEach((who) => {
    const i = balances[who].index;
    const range = $(`[data-range="${i}"]`, body), input = $(`[data-cash="${i}"]`, body), live = $(`[data-live="${i}"]`, body);
    range.oninput = () => { input.value = range.value; live.textContent = money(range.value); input.classList.add("changed"); };
    input.oninput = () => { live.textContent = money(input.value.replace(/\D/g, "")); input.classList.add("changed"); };
    $(`[data-max="${i}"]`, body).onclick = () => { input.value = balances[who].cashLimit; range.value = input.value; live.textContent = money(input.value); };
    $(`[data-set="${i}"]`, body).onclick = async () => {
      try {
        const amount = Number(String(input.value).replace(/\D/g, ""));
        const r = await api("POST", "/api/save/cash", { character: i, amount });
        if (!r.changed) { toast("Cash is already that amount."); return; }
        afterEdit(r, `${who}'s cash set to ${money(amount)}.`);
        refreshEditor();
      } catch (e) { fail(e); }
    };
  });
  $$("[data-acct-set]", body).forEach((btn) => {
    btn.onclick = async () => {
      const [i, kind] = btn.dataset.acctSet.split(":");
      const input = $(`[data-acct="${i}:${kind}"]`, body);
      const amount = Number(String(input.value).replace(/\D/g, ""));
      try {
        const r = await api("POST", "/api/save/account", { character: Number(i), kind, amount });
        if (!r.changed) { toast("It's already that amount."); return; }
        afterEdit(r, `${ACCOUNTS.find((a) => a[0] === kind)[1]} set to ${money(amount)}.`);
        refreshEditor();
      } catch (e) { fail(e); }
    };
  });
  $$("[data-acct-max]", body).forEach((btn) => btn.onclick = () => { const input = $(`[data-acct="${btn.dataset.acctMax}"]`, body); input.value = btn.dataset.max; input.classList.add("changed"); });
  if (typeof bankPanel === "function") bankPanel(body);
}
function acctBlock(i, kind, label, a) {
  if (!a) return `<div class="acct"><div class="acct-head"><span class="muted">${label}</span><span class="small muted">Not in this save yet</span></div></div>`;
  const usable = a.editableBoxes > 0 && !a.stuck;
  return `<div class="acct">
    <div class="acct-head"><span>${label}${a.tier ? ` <span class="pill">${esc(a.tier)}</span>` : ""}</span><b>${money(a.value)}</b></div>
    ${usable ? `<div class="row"><input class="input num-in" inputmode="numeric" value="${a.spendable}" data-acct="${i}:${kind}" aria-label="${label} amount">
      <button class="btn small" data-acct-set="${i}:${kind}">Set</button><button class="btn ghost small" data-acct-max="${i}:${kind}" data-max="${a.max}">Max ${money(a.max)}</button></div>`
      : `<div class="small muted">${a.stuck ? "Holds money the game can't spend (from another editor), so it's read-only." : "No money slots yet. Deposit a little in game first."}</div>`}
  </div>`;
}

async function tabArsenal(body) {
  body.innerHTML = `<div class="panel empty">Loading arsenal</div>`;
  let data;
  try { data = await api("GET", "/api/save/arsenal"); } catch (e) { body.innerHTML = `<div class="panel empty"><h3>Arsenal unavailable</h3><p>${esc(e.message)}</p></div>`; return; }
  body.innerHTML = `<div class="grid-2">${data.characters.map((c) => c.error ? `<div class="panel"><h2>${esc(c.name)}</h2><p class="muted">${esc(c.error)}</p></div>` : `
    <div class="panel" data-char="${c.index}">
      <div class="panel-head"><h2>${esc(c.name)}</h2><span class="pill">${c.items.toLocaleString()} items</span></div>
      <div class="tag" style="color:var(--ink-3);margin-bottom:8px">Guns</div>
      <div class="list" style="max-height:420px">${c.guns.map((g) => `<label class="pick ${g.owned ? "owned" : ""}">
        <input type="checkbox" value="${esc(g.spec)}" data-gun ${g.owned ? "checked disabled" : ""} ${c.hasContainer ? "" : "disabled"}>
        <span><span class="cell-name">${esc(g.label)}</span><span class="cell-sub" style="display:block">${g.thrown ? "Thrown, comes with its ammo" : g.parts ? `${g.parts} default parts` : "Melee"}</span></span>
        <span class="pill ${g.owned ? "ok" : g.experimental ? "warn" : ""}">${g.owned ? "Owned" : g.experimental ? "Experimental" : "Add"}</span></label>`).join("")}</div>
      <div class="row" style="margin:12px 0 20px"><button class="btn primary small" data-add-guns ${c.hasContainer ? "" : "disabled"}>${icon("send")}Add selected guns</button><button class="btn ghost small" data-all-guns>Select all</button></div>
      <div class="tag" style="color:var(--warn);margin-bottom:8px">Legendary weapons</div>
      <div class="list" style="max-height:340px">${c.legendary.map((l) => `<label class="pick ${l.held ? "owned" : ""}">
        <input type="checkbox" value="${esc(l.kit)}" data-legend ${l.held ? "checked disabled" : ""} ${l.addable || l.held ? "" : "disabled"}>
        <span><span class="cell-name" style="color:${l.held ? "inherit" : "#ffd27a"}">${esc(l.label)}</span><span class="cell-sub" style="display:block">${esc(l.gun)}${l.gunOwned ? "" : l.addable ? ", gun added too" : ", get the gun in game first"}${l.edition ? ", edition" : ""}</span></span>
        <span class="pill ${l.held ? "ok" : l.experimental ? "warn" : ""}">${l.held ? "Have" : l.experimental ? "Experimental" : "Add"}</span></label>`).join("")}</div>
      <div class="row" style="margin:12px 0 20px"><button class="btn primary small" data-add-legend>${icon("send")}Add selected legendaries</button><button class="btn ghost small" data-all-legend>Select every one</button></div>
      <div class="tag" style="color:var(--ink-3);margin-bottom:8px">Finishes for guns you own</div>
      ${c.finishes.length ? `<div class="list" style="max-height:300px">${c.finishes.map((f) => `<label class="pick ${f.held ? "owned" : ""}">
        <input type="checkbox" value="${esc(f.kit)}" data-finish ${f.held ? "checked disabled" : ""}>
        <span><span class="cell-name">${esc(f.label)}</span><span class="cell-sub" style="display:block">${esc(f.gun)}</span></span>
        <span class="pill ${f.held ? "ok" : f.gameWritten ? "" : "warn"}">${f.held ? "Have" : f.gameWritten ? "Add" : "Experimental"}</span></label>`).join("")}</div>
      <div class="row" style="margin:12px 0 20px"><button class="btn primary small" data-add-finish>${icon("send")}Add selected finishes</button><button class="btn ghost small" data-all-finish>Select all</button></div>`
      : `<p class="small muted" style="margin:0 0 20px">Add guns first; their finishes show up here.</p>`}
      <div class="tag" style="color:var(--ink-3);margin-bottom:8px">Ammo types</div>
      <div class="list" style="max-height:none">${c.ammo.map((a) => `<label class="pick ${a.owned ? "owned" : ""}">
        <input type="checkbox" value="${esc(a.type)}" data-ammo ${a.owned ? "checked disabled" : ""}>
        <span><span class="cell-name">${esc(a.label)}</span><span class="cell-sub" style="display:block">Full load ${a.full}${a.tier !== "standard" ? `, ${a.tier}` : ""}</span></span>
        <span class="pill ${a.owned ? "ok" : ""}">${a.owned ? "Have" : "Add"}</span></label>`).join("")}</div>
      <div class="row" style="margin-top:12px"><button class="btn primary small" data-add-ammo>${icon("send")}Add selected ammo</button></div>
    </div>`).join("")}</div>
    <div class="grid-2" style="margin-top:16px">${(data.consumables || []).map((c) => c.error ? "" : `
      <div class="panel" data-cons="${c.index}">
        <div class="panel-head"><h2>${esc(c.name)} · consumables</h2><button class="btn small" data-cons-max>Max all</button></div>
        <table class="data"><tbody>${c.items.map((i) => `<tr><td><div class="cell-name">${esc(i.label)}</div>${i.experimental ? '<div class="cell-sub">experimental</div>' : ""}</td>
          <td class="right"><input class="input num-in" style="max-width:90px" inputmode="numeric" value="${i.count}" data-key="${esc(i.key)}" data-max="${i.max}" data-exp="${i.experimental ? 1 : 0}" aria-label="${esc(i.label)}"><div class="cell-sub">max ${i.max}</div></td></tr>`).join("")}</tbody></table>
      </div>`).join("")}</div>
    <div class="note" style="margin-top:16px"><strong>Added guns go where the game keeps owned guns you aren't carrying</strong> (your car's trunk or the weapon locker), with their default parts. Legendary weapons are added as the finish in use on their gun, with the gun added first when needed. Items marked experimental haven't been confirmed on a console yet. Add ammo for a gun separately if you don't have it.</div>`;
  $$("[data-cons]", body).forEach((panel) => {
    const who = Number(panel.dataset.cons);
    const send = async (items) => {
      try {
        const r = await api("POST", "/api/save/arsenal", { character: who, kind: "consumables", items });
        afterEdit(r, r.changed.length ? `Consumables: ${r.changed.join(", ")}.` : "Nothing to change.");
        tabArsenal(body);
      } catch (e) { fail(e); }
    };
    $$("input[data-key]", panel).forEach((input) => input.onchange = () => send({ [input.dataset.key]: Number(input.value) }));
    $("[data-cons-max]", panel).onclick = () => send(Object.fromEntries($$("input[data-key]", panel).filter((i) => i.dataset.exp === "0").map((i) => [i.dataset.key, "max"])));
  });
  $$("[data-char]", body).forEach((panel) => {
    const who = Number(panel.dataset.char);
    $("[data-all-guns]", panel).onclick = () => $$("[data-gun]:not(:disabled)", panel).forEach((x) => { x.checked = true; });
    const add = async (kind, sel) => {
      const items = $$(`${sel}:checked:not(:disabled)`, panel).map((x) => x.value);
      if (!items.length) { toast("Tick what you want to add first.", "bad"); return; }
      try {
        const r = await api("POST", "/api/save/arsenal", { character: who, kind, items });
        afterEdit(r, !r.added.length ? "Nothing new to add." : r.added.length > 3 ? `Added ${r.added.length} items: ${r.added.slice(0, 3).join(", ")} and more.` : `Added ${r.added.join(", ")}.`);
        tabArsenal(body);
      } catch (e) { fail(e); }
    };
    $("[data-add-guns]", panel).onclick = () => add("guns", "[data-gun]");
    $("[data-add-ammo]", panel).onclick = () => add("ammo", "[data-ammo]");
    $("[data-add-legend]", panel).onclick = () => add("legendary", "[data-legend]");
    const af = $("[data-add-finish]", panel);
    if (af) { af.onclick = () => add("finishes", "[data-finish]"); $("[data-all-finish]", panel).onclick = () => $$("[data-finish]:not(:disabled)", panel).forEach((x) => { x.checked = true; }); }
    $("[data-all-legend]", panel).onclick = () => $$("[data-legend]:not(:disabled)", panel).forEach((x) => { x.checked = true; });
  });
  if (typeof gearPanel === "function") gearPanel(body);
}

const ARROW = { UP: "↑", DOWN: "↓", LEFT: "←", RIGHT: "→" };
async function tabCheats(body) {
  body.innerHTML = `<div class="panel empty">Loading cheats</div>`;
  let data;
  try { data = await api("GET", "/api/save/cheats"); } catch (e) { body.innerHTML = `<div class="panel empty"><h3>Cheats unavailable</h3><p>${esc(e.message)}</p></div>`; return; }
  const open = data.cheats.filter((c) => c.present && !c.unlocked).length;
  const m = data.map || {};
  body.innerHTML = `<div class="panel" style="margin-bottom:16px">
      <div class="panel-head"><h2>Map</h2>${m.available ? `<span class="pill ${m.revealed === m.total ? "ok" : ""}">${m.revealed} of ${m.total} regions</span>` : ""}</div>
      ${m.available ? `<div class="bar" style="margin-bottom:14px"><i style="width:${(100 * m.revealed / m.total).toFixed(1)}%"></i></div>
        <div class="row"><button class="btn primary" id="map-all" ${m.revealed === m.total && m.visited === m.visitedRows ? "disabled" : ""}>Reveal the whole map</button>
        <span class="small muted">Clears the fog from all ${m.total} regions and marks every named region visited, which is what the map trophy checks.</span></div>`
        : `<p class="muted">${esc(m.reason || "No map data in this save yet.")}</p>`}
    </div>
    ${data.gyms && data.gyms.available ? `<div class="panel" style="margin-bottom:16px">
      <div class="panel-head"><h2>Gym memberships</h2><span class="pill">${data.gyms.gyms.filter((g) => g.owned).length} of ${data.gyms.gyms.length}</span></div>
      <div class="chips" style="margin-bottom:12px">${data.gyms.gyms.map((g) => `<span class="pill ${g.owned ? "ok" : g.confirmed ? "" : "warn"}">${esc(g.label)}${g.owned ? "" : g.confirmed ? "" : " · experimental"}</span>`).join("")}</div>
      <button class="btn primary" id="gym-all" ${data.gyms.gyms.every((g) => g.owned) ? "disabled" : ""}>Get every membership</button>
    </div>` : ""}
    <div class="panel">
      <div class="panel-head"><h2>Story cheats</h2><span class="pill">${data.cheats.filter((c) => c.unlocked).length} of ${data.cheats.length} unlocked</span></div>
      <div class="row" style="margin-bottom:14px">
        <button class="btn primary" id="ch-all" ${open || data.storyMarker === false ? "" : "disabled"}>${icon("key")}Unlock every cheat</button>
        <label class="row small muted"><input type="checkbox" id="ch-story" ${data.storyMarker ? "checked disabled" : ""}> Let me use them before the story ends</label>
      </div>
      <div class="table-wrap"><table class="data"><thead><tr><th>Cheat</th><th>Buttons (hold LB + RB with the phone out)</th><th class="right">State</th></tr></thead><tbody>
      ${data.cheats.map((c) => `<tr><td class="cell-name">${esc(c.name)}</td><td class="num">${c.buttons.map((b) => ARROW[b] || b).join(" ")}</td>
        <td class="right">${!c.present ? '<span class="pill">Not in this save yet</span>' : c.unlocked ? '<span class="pill ok">Unlocked</span>' : `<button class="btn small" data-cheat="${esc(c.unlock)}">Unlock</button>`}</td></tr>`).join("")}
      </tbody></table></div></div>
    <div class="note" style="margin-top:16px"><strong>Using a cheat turns off trophies and saving for that session</strong>, as the game warns. A cheat shows "not in this save yet" until the game has listed it, usually after the first chapters.</div>`;
  const run = async (ids) => {
    try {
      const r = await api("POST", "/api/save/cheats", { ids, storyFlag: $("#ch-story").checked && !$("#ch-story").disabled });
      afterEdit(r, r.unlocked.length ? `Unlocked ${r.unlocked.length} cheat${r.unlocked.length === 1 ? "" : "s"}.` : "Nothing new to unlock.");
      tabCheats(body);
    } catch (e) { fail(e); }
  };
  const gymBtn = $("#gym-all");
  if (gymBtn) gymBtn.onclick = async () => {
    try { const r = await api("POST", "/api/save/gyms", { ids: data.gyms.gyms.filter((g) => !g.owned).map((g) => g.id) }); afterEdit(r, `Added ${r.added.length} gym memberships.`); tabCheats(body); } catch (e) { fail(e); }
  };
  const mapBtn = $("#map-all");
  if (mapBtn) mapBtn.onclick = async () => {
    try { const r = await api("POST", "/api/save/map"); afterEdit(r, `Map revealed: ${r.added} regions added, ${r.visited} marked visited.`); tabCheats(body); } catch (e) { fail(e); }
  };
  $("#ch-all").onclick = () => run(data.cheats.filter((c) => c.present && !c.unlocked).map((c) => c.unlock));
  $$("[data-cheat]", body).forEach((b) => b.onclick = () => run([b.dataset.cheat]));
}

async function tabInventory(body) {
  if (!state.save.features.inventory) { body.innerHTML = `<div class="panel empty"><h3>Inventory isn't readable in this save</h3></div>`; return; }
  if (!state.inventory) { body.innerHTML = `<div class="panel empty">Loading items</div>`; state.inventory = (await api("GET", "/api/save/inventory")).rows; }
  const cats = ["all", ...new Set(state.inventory.map((r) => r.category))];
  if (!cats.includes(state.invFilter.cat)) state.invFilter.cat = "all";
  body.innerHTML = `<div class="row spread" style="margin-bottom:14px">
      <div class="chips">${cats.map((c) => `<button class="chip" aria-pressed="${state.invFilter.cat === c}" data-cat="${c}">${c === "all" ? "Everything" : c[0].toUpperCase() + c.slice(1)}</button>`).join("")}</div>
      <div class="search" style="min-width:260px">${icon("research")}<input class="input" placeholder="Find an item" value="${esc(state.invFilter.q)}" id="inv-q"></div>
    </div><div id="inv-table"></div>`;
  $$("[data-cat]", body).forEach((c) => c.onclick = () => { state.invFilter.cat = c.dataset.cat; tabInventory(body); });
  $("#inv-q").oninput = (e) => { state.invFilter.q = e.target.value; drawInv(); };
  drawInv();
  function drawInv() {
    const q = state.invFilter.q.toLowerCase();
    const rows = state.inventory.filter((r) => (state.invFilter.cat === "all" || r.category === state.invFilter.cat) && (!q || `${r.label} ${r.item} ${r.slot}`.toLowerCase().includes(q)));
    $("#inv-table").innerHTML = rows.length ? `<div class="table-wrap"><table class="data"><thead><tr><th>Item</th><th>Who</th><th>Kind</th><th>Inside</th><th class="right">Quantity</th></tr></thead><tbody>
      ${rows.slice(0, 400).map((r) => `<tr><td><div class="cell-name">${esc(r.label)}</div><div class="cell-sub">${esc(r.item)}</div></td><td>${esc(r.character)}</td><td>${esc(r.category)}</td><td class="cell-sub">${esc(r.parent)}</td>
        <td class="right">${r.category === "money" ? `<a href="#/edit/money" class="small">Edit in Money</a>` : !r.editable ? `<span class="num">${r.quantity.toLocaleString()}</span>` : `<input class="input num-in" inputmode="numeric" value="${r.quantity}" data-id="${r.id}" aria-label="${esc(r.label)} quantity"><div class="cell-sub">max ${r.max.toLocaleString()}</div>`}</td></tr>`).join("")}
      </tbody></table></div>${rows.length > 400 ? `<p class="muted small">Showing 400 of ${rows.length}. Narrow the search to see more.</p>` : ""}` : `<div class="panel empty"><h3>No matching items</h3></div>`;
    $$("#inv-table input[data-id]").forEach((input) => {
      input.onchange = async () => {
        const r = state.inventory.find((x) => x.id === input.dataset.id);
        try {
          const res = await api("POST", "/api/save/quantity", { character: r.characterIndex, row: r.row, quantity: Number(input.value), expect: r.quantity });
          afterEdit(res, `${r.label}: ${r.quantity} → ${res.new}`);
          r.quantity = res.new;
          state.inventory = state.inventory;
        } catch (e) { input.value = r.quantity; fail(e); }
      };
    });
  }
}

async function tabStats(body) {
  if (!state.save.features.stats) { body.innerHTML = `<div class="panel empty"><h3>Stats aren't readable in this save</h3></div>`; return; }
  if (!state.stats) { body.innerHTML = `<div class="panel empty">Loading stats</div>`; state.stats = (await api("GET", "/api/save/stats")).rows; }
  const owners = ["all", ...new Set(state.stats.map((r) => r.owner))];
  const types = ["all", ...new Set(state.stats.map((r) => r.type))];
  const f = state.statFilter;
  body.innerHTML = `<div class="row spread" style="margin-bottom:14px">
      <div class="search" style="flex:1;min-width:240px">${icon("research")}<input class="input" placeholder="Search ${state.stats.length.toLocaleString()} stats, e.g. accuracy or kills" value="${esc(f.q)}" id="stat-q"></div>
      <select class="input" style="width:auto" id="stat-owner">${owners.map((o) => `<option ${f.owner === o ? "selected" : ""} value="${esc(o)}">${o === "all" ? "Everyone" : esc(o)}</option>`).join("")}</select>
      <select class="input" style="width:auto" id="stat-type">${types.map((t) => `<option ${f.type === t ? "selected" : ""} value="${t}">${t === "all" ? "All types" : t}</option>`).join("")}</select>
    </div><div id="stat-table"></div>
    <p class="muted small">Names come from public research and may be partial. Edit one stat at a time and test in game.</p>`;
  $("#stat-q").oninput = (e) => { f.q = e.target.value; draw(); };
  $("#stat-owner").onchange = (e) => { f.owner = e.target.value; draw(); };
  $("#stat-type").onchange = (e) => { f.type = e.target.value; draw(); };
  draw();
  function draw() {
    const q = f.q.toLowerCase();
    const rows = state.stats.filter((r) => (f.owner === "all" || r.owner === f.owner) && (f.type === "all" || r.type === f.type) && (!q || `${r.name} ${r.qualifier}`.toLowerCase().includes(q)));
    $("#stat-table").innerHTML = rows.length ? `<div class="table-wrap"><table class="data"><thead><tr><th>Stat</th><th>Who</th><th>Type</th><th class="right">Value</th></tr></thead><tbody>
      ${rows.slice(0, 300).map((r) => `<tr><td><div class="cell-name">${esc(r.name.replace(/_/g, " "))}</div>${r.qualifier ? `<div class="cell-sub">${esc(r.qualifier)}</div>` : ""}</td><td>${esc(r.owner)}</td><td class="cell-sub">${r.type}</td>
        <td class="right">${r.protected ? `<span class="num">${Number(r.value).toLocaleString()}</span><div class="cell-sub">Synced by Money</div>` : r.type === "bool"
          ? `<select class="input" data-id="${r.id}" style="max-width:110px"><option value="true" ${r.value ? "selected" : ""}>On</option><option value="false" ${!r.value ? "selected" : ""}>Off</option></select>`
          : `<input class="input num-in" inputmode="decimal" value="${r.value}" data-id="${r.id}" aria-label="${esc(r.name)}">`}</td></tr>`).join("")}
      </tbody></table></div>${rows.length > 300 ? `<p class="muted small">Showing 300 of ${rows.length.toLocaleString()}. Search to narrow it down.</p>` : ""}` : `<div class="panel empty"><h3>No stats match</h3></div>`;
    $$("#stat-table [data-id]").forEach((input) => {
      input.onchange = async () => {
        const r = state.stats.find((x) => x.id === input.dataset.id);
        const value = r.type === "bool" ? input.value === "true" : Number(input.value);
        try {
          const res = await api("POST", "/api/save/stat", { group: r.group, row: r.row, value, expect: r.value });
          afterEdit(res, `${r.name.replace(/_/g, " ")}: ${r.value} → ${res.new}`);
          r.value = res.new;
        } catch (e) { input.value = r.value; fail(e); }
      };
    });
  }
}

async function tabAdvanced(body) {
  if (!state.sections) state.sections = (await api("GET", "/api/save/sections")).sections;
  body.innerHTML = `<div class="note" style="margin-bottom:16px"><strong>Advanced editing changes raw values.</strong> Only numbers and on/off switches can be changed, each edit is checked and undoable, but the game may not expect every value. Change one thing, then test it.</div>
    <div class="search" style="margin-bottom:14px">${icon("research")}<input class="input" id="adv-q" placeholder="Search keys, names or values across the whole save"></div>
    <div class="split"><div class="list" id="sec-list">${state.sections.map((s) => `<button data-sec="${s.index}" aria-current="${state.tree.section === s.index}"><span>${esc(s.name)}</span><span class="muted small">${bytes(s.bytes)}</span></button>`).join("")}</div>
    <div id="tree" class="panel" style="min-height:300px"><div class="empty">Pick a section on the left, or search.</div></div></div>`;
  $$("[data-sec]", body).forEach((b) => b.onclick = () => { state.tree = { section: Number(b.dataset.sec), path: [] }; $$("[data-sec]").forEach((x) => x.setAttribute("aria-current", x === b)); drawTree(); });
  let timer;
  $("#adv-q").oninput = (e) => { clearTimeout(timer); timer = setTimeout(() => searchTree(e.target.value), 350); };
  if (state.tree.section !== null) drawTree();
}
async function drawTree() {
  const box = $("#tree");
  if (!box) return;
  const { section, path } = state.tree;
  try {
    const node = await api("POST", "/api/save/tree", { section, path });
    const sec = state.sections.find((s) => s.index === section);
    const crumbs = [`<button data-depth="0">${esc(sec?.name || "section")}</button>`, ...path.map((p, i) => `<span>/</span><button data-depth="${i + 1}">${esc(typeof p === "number" ? `[${p}]` : p)}</button>`)].join("");
    box.innerHTML = `<div class="tree-crumbs">${crumbs}</div>${node.kind === "scalar" ? `<pre class="code">${esc(JSON.stringify(node.value))}</pre>` :
      `<div class="table-wrap" style="max-height:52vh"><table class="data"><thead><tr><th>Key</th><th>Contents</th></tr></thead><tbody>${node.children.map((c, i) => `<tr>
        <td><div class="cell-name">${esc(c.name)}</div>${c.name !== String(c.key) ? `<div class="cell-sub">${esc(c.key)}</div>` : ""}</td>
        <td>${c.kind === "scalar" ? (c.editable ? (typeof c.value === "boolean" ? `<select class="input" data-raw="${i}" style="max-width:120px"><option value="true" ${c.value ? "selected" : ""}>true</option><option value="false" ${!c.value ? "selected" : ""}>false</option></select>` : `<input class="input num-in" data-raw="${i}" value="${c.value}">`) : `<span class="muted">${esc(JSON.stringify(c.value)).slice(0, 120)}</span>`)
          : `<button class="btn small ghost" data-open="${i}">${c.kind === "object" ? "Object" : "List"} of ${c.size}</button>`}</td></tr>`).join("")}</tbody></table></div>${node.truncated ? `<p class="muted small">Showing the first 400 of ${node.size}.</p>` : ""}`}`;
    $$("[data-depth]", box).forEach((b) => b.onclick = () => { state.tree.path = path.slice(0, Number(b.dataset.depth)); drawTree(); });
    $$("[data-open]", box).forEach((b) => b.onclick = () => { state.tree.path = [...path, node.children[Number(b.dataset.open)].key]; drawTree(); });
    $$("[data-raw]", box).forEach((input) => input.onchange = async () => {
      const c = node.children[Number(input.dataset.raw)];
      const value = typeof c.value === "boolean" ? input.value === "true" : Number(input.value);
      try { const r = await api("POST", "/api/save/raw", { section, path: [...path, c.key], value, expect: c.value }); afterEdit(r, `${c.name}: ${c.value} → ${r.new}`); c.value = r.new; }
      catch (e) { input.value = c.value; fail(e); }
    });
  } catch (e) { box.innerHTML = `<div class="empty">${esc(e.message)}</div>`; }
}
async function searchTree(q) {
  const box = $("#tree");
  if (!q.trim()) { box.innerHTML = `<div class="empty">Pick a section on the left, or search.</div>`; return; }
  try {
    const { hits } = await api("GET", `/api/save/search?q=${encodeURIComponent(q)}`);
    box.innerHTML = hits.length ? `<h3 style="margin-bottom:10px">${hits.length} matches</h3><div class="list">${hits.map((h, i) => `<button data-hit="${i}"><span><span class="cell-name">${esc(h.name)}</span><span class="cell-sub" style="display:block">${esc(state.sections[h.section]?.name)} / ${esc(h.path.slice(-3).join(" / "))}</span></span><span class="muted small">${esc(h.preview)}</span></button>`).join("")}</div>` : `<div class="empty"><h3>Nothing found</h3><p>Try an item name like "ammo_pistol" or a stat like "accuracy".</p></div>`;
    $$("[data-hit]", box).forEach((b) => b.onclick = () => { const h = hits[Number(b.dataset.hit)]; const leafIsScalar = !h.preview.startsWith("object") && !h.preview.startsWith("array"); state.tree = { section: h.section, path: leafIsScalar ? h.path.slice(0, -1) : h.path }; drawTree(); });
  } catch (e) { fail(e); }
}

function tabHistory(body) {
  const changes = state.save.changes;
  body.innerHTML = changes.length ? `<div class="panel"><div class="panel-head"><h2>${changes.length} unsaved ${changes.length === 1 ? "change" : "changes"}</h2>
      <div class="row"><button class="btn small" id="undo1">${icon("undo")}Undo the last one</button><button class="btn danger small" id="revert">Discard all</button></div></div>
      <div class="table-wrap"><table class="data"><thead><tr><th>Area</th><th>Change</th><th>When</th></tr></thead><tbody>${changes.slice().reverse().map((c, i) => `<tr${i === 0 ? ' class="latest"' : ""}><td>${esc(c.label)}</td><td>${esc(c.detail)}</td><td class="cell-sub">${when(c.at)}</td></tr>`).join("")}</tbody></table></div></div>`
    : `<div class="panel empty"><h3>No changes yet</h3><p>Edits you make show up here, in order, and each one can be undone.</p><div class="row" style="justify-content:center;margin-top:14px"><a class="btn primary" href="#/edit/${state.editorTab}">← Back to editing</a></div></div>`;
  if (!changes.length) return;
  $("#undo1").onclick = undo;
  $("#revert").onclick = discardAll;
}

/* ---------- xbox ---------- */
function renderXbox() {
  const x = state.status?.xbox || {};
  view.innerHTML = `<div class="page-head"><div><span class="tag">Connected storage · experimental</span><h1>Xbox cloud</h1><p class="lede">Pull a GTA VI Story Mode save from your Xbox cloud storage, edit it here, and send it back. Sign-in happens through the Xbox app on this PC; STUMF never sees your password.</p></div>
      <div class="row">${x.connected ? `<span class="pill ok"><span class="dot"></span>${esc(x.gamertag)}</span><button class="btn ghost small" id="disc">Disconnect</button>` : `<button class="btn primary" id="conn" ${x.available ? "" : "disabled"}>${icon("cloud")}Connect Xbox app</button>`}</div></div>
    ${x.available ? "" : `<div class="note">Xbox cloud sync runs on Windows with the Xbox app installed and signed in to the same account as your console.</div>`}
    <div id="saves" style="margin-top:18px"></div>
    <div id="restore" style="margin-top:18px"></div>
    <div class="note" style="margin-top:22px"><strong>Experimental.</strong> Story Mode only, never GTA Online. Before pulling a save, quit GTA VI on the console (including Quick Resume) and let it sync. Every download is backed up to your vault before anything else happens.</div>`;
  const conn = $("#conn");
  if (conn) conn.onclick = connectXbox;
  const disc = $("#disc");
  if (disc) disc.onclick = async () => { await api("POST", "/api/xbox/disconnect"); state.xbox.saves = null; await refreshStatus(); route(); };
  drawSaves();
  drawRestorePoints($("#restore"));
}
async function connectXbox() {
  const b = busy("Connecting to the Xbox app", "Starting");
  try {
    const r = await runJob(api("POST", "/api/xbox/connect"), b.stage);
    state.xbox.saves = r.saves;
    await refreshStatus();
    b.close();
    toast(`Connected as ${r.gamertag}.`);
    route();
  } catch (e) { b.close(); fail(e); }
}
async function drawSaves() {
  const box = $("#saves");
  if (!state.status?.xbox.connected) { box.innerHTML = ""; return; }
  if (!state.xbox.saves) {
    try { state.xbox.saves = (await api("GET", "/api/xbox/saves")).saves; } catch (e) { fail(e); return; }
  }
  const saves = state.xbox.saves;
  box.innerHTML = saves.length ? `<div class="saves">${saves.map((s, i) => `<div class="panel save-tile">
      <div class="slot">${esc(s.slot)}</div><div class="muted small">${s.autosave ? "Autosave" : "Manual save"}, ${bytes(s.size)}</div>
      <div class="small">Last synced ${esc(when(s.modified))}</div>
      <button class="btn primary small" data-dl="${i}">${icon("download")}Pull and edit</button></div>`).join("")}</div>`
    : `<div class="panel empty"><h3>No Story Mode saves in the cloud</h3><p>Save in game on your Xbox, quit fully, wait for sync, then refresh.</p></div>`;
  $$("[data-dl]", box).forEach((b) => b.onclick = async () => {
    const s = saves[Number(b.dataset.dl)];
    if (state.save?.changes.length && !(await confirmBox("Replace the open save?", "Your unsaved changes to the current save will be discarded.", "Pull anyway", { danger: true }))) return;
    const m = busy(`Pulling ${s.slot}`, "Starting");
    try { const summary = await runJob(api("POST", "/api/xbox/download", { name: s.name }), m.stage); setSave(summary); m.close(); toast(`${s.slot} downloaded and backed up.`); go(`#/edit/${state.editorTab}`); }
    catch (e) { m.close(); e.code === "keys_missing" ? (toast("Add your save keys first.", "bad"), go("#/start")) : fail(e); }
  });
}
async function sendToXbox() {
  const s = state.save;
  const ok = await confirmBox(`Send ${esc(s.info.slot)} back to Xbox?`,
    `<p>${s.changes.length} ${s.changes.length === 1 ? "change" : "changes"} will be written to your cloud save. STUMF checks the cloud copy hasn't changed since you pulled it, uploads, then reads it back to confirm every byte.</p><p>Make sure GTA VI is fully closed on the console. The original is in your vault if you need it.</p>`, "Send to Xbox");
  if (!ok) return;
  const b = busy("Sending to Xbox", "Starting");
  try {
    await runJob(api("POST", "/api/xbox/upload"), b.stage);
    b.close();
    toast("Sent and verified. Load the save on your Xbox, then save again in game. If it isn't right, Put originals back is on the save strip at the top.");
    setSave(await api("POST", "/api/save/revert"));
    route();
  } catch (e) { b.close(); fail(e); }
}

/* ---------- vault ---------- */
async function renderVault() {
  view.innerHTML = `<div class="page-head"><div><span class="tag">Backups · SHA-256</span><h1>Save vault</h1><p class="lede">Untouched copies of every save you have opened or pulled, each checked against its SHA-256 fingerprint before it can be used again.</p></div>
    <div class="row"><button class="btn" id="vroot">${icon("folder")}Change folder</button></div></div><div id="vlist" class="panel empty">Loading backups</div>`;
  $("#vroot").onclick = async () => { const p = await pickPath("folder", "Choose a backup folder"); if (p) { await api("POST", "/api/vault/root", { root: p }); renderVault(); } };
  try {
    const { root, backups } = await api("GET", "/api/vault");
    const box = $("#vlist");
    box.className = "";
    box.innerHTML = `<p class="muted small" style="margin:0 0 10px">Folder: ${esc(root)}</p>` + (backups.length ? `<div class="table-wrap"><table class="data"><thead><tr><th>Save</th><th>Backed up</th><th class="right">Size</th><th>Integrity</th><th></th></tr></thead><tbody>
      ${backups.map((b, i) => `<tr><td class="cell-name">${esc(b.original_name)}</td><td>${when(b.created_utc)}</td><td class="right num">${bytes(b.size_bytes)}</td>
      <td>${b.valid ? '<span class="pill ok">Verified</span>' : '<span class="pill bad">Failed, do not use</span>'}</td>
      <td class="right"><div class="row" style="justify-content:flex-end"><button class="btn small" data-open="${i}" ${b.valid ? "" : "disabled"}>Open</button><button class="btn ghost small" data-export="${i}" ${b.valid ? "" : "disabled"}>Export copy</button></div></td></tr>`).join("")}
      </tbody></table></div>` : `<div class="panel empty"><h3>Nothing backed up yet</h3><p>Open or pull a save and its original lands here automatically.</p></div>`);
    $$("[data-open]", box).forEach((b) => b.onclick = async () => { try { setSave(await api("POST", "/api/vault/open", { path: backups[Number(b.dataset.open)].path })); toast("Backup opened."); go(`#/edit/${state.editorTab}`); } catch (e) { fail(e); } });
    $$("[data-export]", box).forEach((b) => b.onclick = async () => {
      const dest = await pickPath("save", "Export a verified copy");
      if (!dest) return;
      try { const r = await api("POST", "/api/vault/export", { path: backups[Number(b.dataset.export)].path, destination: dest }); toast(`Exported to ${r.path}`); } catch (e) { fail(e); }
    });
  } catch (e) { fail(e); }
}

/* ---------- file lab ---------- */
function renderFiles() {
  view.innerHTML = `<div class="page-head"><div><span class="tag">Read-only tools</span><h1>File lab</h1><p class="lede">Look inside any file without changing it: identify GTA VI saves, compare two versions byte by byte, or check a JSON file.</p></div></div>
    <div class="grid-3">
      <button class="route panel" id="f-inspect">${icon("file")}<strong>Inspect a file</strong><span>Size, SHA-256, first bytes, and whether it's a GTA VI save.</span></button>
      <button class="route panel" id="f-compare">${icon("research")}<strong>Compare two files</strong><span>Count and locate every differing byte.</span></button>
      <button class="route panel" id="f-json">${icon("check")}<strong>Check a JSON file</strong><span>Validate and pretty-print up to 64 MB.</span></button>
    </div><div id="f-out" style="margin-top:18px"></div>`;
  const out = $("#f-out");
  $("#f-inspect").onclick = async () => {
    const f = await pickFile();
    if (!f) return;
    try {
      const r = await api("POST", `/api/tools/inspect?name=${encodeURIComponent(f.name)}`, f);
      const s = r.save || {};
      out.innerHTML = `<div class="panel"><h2>${esc(r.name)}</h2><dl class="kv" style="margin-top:14px"><dt>Size</dt><dd>${bytes(r.size)}</dd><dt>SHA-256</dt><dd>${r.sha256}</dd>
        <dt>Identified as</dt><dd>${s.kind === "asav" ? `GTA VI ${esc(s.platform)} save, slot ${esc(s.slot)}, "${esc(s.title)}", ${s.completion}% complete${s.headerOk ? "" : ` <span class="pill bad">${esc(s.problem)}</span>`}` : s.kind === "jsav" ? "Decrypted GTA VI save (JSAV)" : "Not a GTA VI save"}</dd></dl>
        ${s.kind === "asav" || s.kind === "jsav" ? `<div class="row" style="margin-top:14px"><button class="btn primary" id="f-edit">${icon("edit")}Open in editor</button></div>` : ""}
        <h3 style="margin:18px 0 8px">First 256 bytes</h3><pre class="code">${esc(r.head)}</pre></div>`;
      const ed = $("#f-edit");
      if (ed) ed.onclick = () => openFromBlob(f);
    } catch (e) { fail(e); }
  };
  $("#f-compare").onclick = async () => {
    const a = await pickPath("file", "First file"); if (!a) return;
    const b = await pickPath("file", "Second file"); if (!b) return;
    try {
      const r = await api("POST", "/api/tools/compare", { a, b });
      out.innerHTML = `<div class="panel"><h2>${r.same ? "Identical files" : `${r.different_byte_count_in_overlap.toLocaleString()} bytes differ`}</h2><dl class="kv" style="margin-top:14px">
        <dt>First file</dt><dd>${esc(r.left)} (${bytes(r.left_size)})</dd><dt>Second file</dt><dd>${esc(r.right)} (${bytes(r.right_size)})</dd>
        <dt>Size difference</dt><dd>${r.length_difference} bytes</dd><dt>First differences</dt><dd>${r.first_different_offsets.slice(0, 40).map((o) => "0x" + o.toString(16)).join(", ") || "none"}</dd></dl></div>`;
    } catch (e) { fail(e); }
  };
  $("#f-json").onclick = async () => {
    const p = await pickPath("file", "Choose a JSON file"); if (!p) return;
    try { const r = await api("POST", "/api/tools/json", { path: p }); out.innerHTML = `<div class="panel"><h2>Valid JSON</h2><pre class="code" style="margin-top:12px">${esc(r.preview)}</pre></div>`; } catch (e) { fail(e); }
  };
}

/* ---------- research ---------- */
async function renderResearch() {
  view.innerHTML = `<div class="page-head"><div><span class="tag">Names · scans · ledger</span><h1>Research</h1><p class="lede">Look up save names and hashes, scan files you own for leads, and keep a ledger of what you've actually tested.</p></div></div>
    <div class="panel"><div class="panel-head"><h2>Name and hash lookup</h2></div>
      <div class="row"><div class="search" style="flex:1">${icon("research")}<input class="input" id="lk-q" placeholder="A hash like 7c407083, or a name like currency_cash"></div>
      <select class="input" id="lk-file" style="width:auto"><option value="">Built-in names only</option></select><button class="btn primary" id="lk-go">Look up</button></div>
      <div id="lk-out" style="margin-top:12px"></div></div>
    <div class="panel"><div class="panel-head"><h2>Research datasets</h2><button class="btn small" id="ds-all">${icon("download")}Download all</button></div><div id="ds"></div></div>
    <div class="panel"><div class="panel-head"><h2>File scan</h2><div class="row"><button class="btn" id="sc-go">${icon("folder")}Scan a folder</button><button class="btn ghost small" id="sc-export">Export report</button></div></div>
      <p class="muted small" style="margin-top:0">Read-only. Finds readable strings about markets, phone apps, abilities, economy and unlocks. A match is a lead, not proof a feature exists.</p><div id="sc-out"></div></div>
    <div class="panel"><div class="panel-head"><h2>What works on Xbox</h2></div><div id="cap"></div></div>
    <div class="panel"><div class="panel-head"><h2>Experiment ledger</h2><button class="btn small" id="ex-new">New record</button></div><div id="ex"></div></div>`;
  const ds = await api("GET", "/api/research/datasets").catch(() => ({ datasets: [] }));
  $("#lk-file").innerHTML += ds.datasets.filter((d) => d.downloaded).map((d) => `<option value="${esc(d.file)}">${esc(d.label)}</option>`).join("");
  $("#ds").innerHTML = `<div class="chips">${ds.datasets.map((d) => `<button class="chip" data-ds="${esc(d.label)}" aria-pressed="${d.downloaded}" title="${d.downloaded ? bytes(d.size) : "Not downloaded"}">${esc(d.label)}</button>`).join("")}</div><p class="muted small">Filled chips are on this PC. Click one to download or refresh it from the public MIT-licensed database.</p>`;
  const dl = async (label) => { const b = busy("Downloading research data", label); try { await runJob(api("POST", "/api/research/download", { label }), b.stage); b.close(); toast("Download finished."); renderResearch(); } catch (e) { b.close(); fail(e); } };
  $$("[data-ds]").forEach((c) => c.onclick = () => dl(c.dataset.ds));
  $("#ds-all").onclick = () => dl("*");
  const lookup = async () => {
    try {
      const { hits } = await api("GET", `/api/research/lookup?q=${encodeURIComponent($("#lk-q").value)}&file=${encodeURIComponent($("#lk-file").value)}`);
      $("#lk-out").innerHTML = hits.length ? `<div class="table-wrap" style="max-height:40vh"><table class="data"><tbody>${hits.map((h) => `<tr><td class="cell-sub">${esc(h.source)}</td>${h.fields.map((f) => `<td>${esc(f)}</td>`).join("")}</tr>`).join("")}</tbody></table></div>` : `<p class="muted">No matches.</p>`;
    } catch (e) { fail(e); }
  };
  $("#lk-go").onclick = lookup;
  $("#lk-q").onkeydown = (e) => { if (e.key === "Enter") lookup(); };
  $("#sc-go").onclick = async () => {
    const root = await pickPath("folder", "Choose a folder to scan");
    if (!root) return;
    const b = busy("Scanning files", "Starting");
    try {
      const r = await runJob(api("POST", "/api/research/scan", { root }), b.stage);
      b.close();
      $("#sc-out").innerHTML = `<p><strong>${r.files_scanned}</strong> files, <strong>${r.findings_count.toLocaleString()}</strong> leads, ${r.skipped_count} skipped.</p>
        <div class="table-wrap" style="max-height:45vh"><table class="data"><thead><tr><th>Lead</th><th>File</th><th class="right">Offset</th><th>Text</th></tr></thead><tbody>${r.findings.slice(0, 1000).map((f) => `<tr><td>${esc(f.category.replace(/_/g, " "))}</td><td class="cell-sub">${esc(f.file)}</td><td class="right num">0x${f.offset.toString(16)}</td><td>${esc(f.evidence)}</td></tr>`).join("")}</tbody></table></div>`;
    } catch (e) { b.close(); fail(e); }
  };
  $("#sc-export").onclick = async () => { const p = await pickPath("save", "Save scan report"); if (p) try { toast(`Saved ${(await api("POST", "/api/research/export", { path: p })).path}`); } catch (e) { fail(e); } };
  const cap = await api("GET", "/api/research/capabilities").catch(() => ({ games: [] }));
  const tone = { VERIFIED: "ok", DOCUMENTED: "ok", EXPERIMENTAL: "warn", UNKNOWN: "", DISPROVED: "bad" };
  $("#cap").innerHTML = `<div class="table-wrap"><table class="data"><thead><tr><th>Game</th><th>Status</th><th>How</th></tr></thead><tbody>${cap.games.map((g) => `<tr><td class="cell-name">${esc(g.name)}<div class="cell-sub">${esc(g.platform)}</div></td><td><span class="pill ${tone[g.status] || ""}">${esc(g.status.toLowerCase())}</span></td><td>${esc(g.method)}<div class="cell-sub">${esc(g.write_support)}</div></td></tr>`).join("")}</tbody></table></div>`;
  const drawLedger = async () => {
    const { experiments } = await api("GET", "/api/research/experiments").catch(() => ({ experiments: [] }));
    $("#ex").innerHTML = experiments.length ? `<div class="table-wrap" style="max-height:40vh"><table class="data"><thead><tr><th>Experiment</th><th>Status</th><th>Observed</th></tr></thead><tbody>${experiments.map((x) => `<tr><td class="cell-name">${esc(x.title)}<div class="cell-sub">${esc(x.hypothesis)}</div></td><td><span class="pill ${tone[x.status] || ""}">${esc(x.status.toLowerCase())}</span></td><td>${esc(x.observed)}</td></tr>`).join("")}</tbody></table></div>` : `<p class="muted">No records yet. Write down what you test so results can be repeated.</p>`;
  };
  drawLedger();
  $("#ex-new").onclick = () => modal(`<h2>New experiment record</h2>
      <label class="field">Title<input class="input" data-f="title"></label>
      <label class="field">What you expect to happen<input class="input" data-f="hypothesis"></label>
      <label class="field">Setup (console, game version, STUMF version)<input class="input" data-f="environment"></label>
      <label class="field">Steps, one per line<textarea class="input" data-f="steps"></textarea></label>
      <div class="grid-2"><label class="field">Success looks like<input class="input" data-f="expected"></label><label class="field">What happened<input class="input" data-f="observed" value="Not run yet"></label></div>
      <label class="field">Evidence status<select class="input" data-f="status">${["EXPERIMENTAL", "VERIFIED", "DOCUMENTED", "DISPROVED", "UNKNOWN"].map((s) => `<option>${s}</option>`).join("")}</select></label>
      <div class="row end"><button class="btn ghost" data-no>Cancel</button><button class="btn primary" data-yes>Save record</button></div>`,
    { onMount: (m, close) => {
      $("[data-no]", m).onclick = close;
      $("[data-yes]", m).onclick = async () => {
        const rec = Object.fromEntries($$("[data-f]", m).map((i) => [i.dataset.f, i.value.trim()]));
        if (Object.values(rec).some((v) => !v)) { toast("Fill in every field.", "bad"); return; }
        try { await api("POST", "/api/research/experiment", rec); close(); toast("Record saved."); drawLedger(); } catch (e) { fail(e); }
      };
    } });
}

/* ---------- settings ---------- */
function renderSettings() {
  const s = state.status || {};
  view.innerHTML = `<div class="page-head"><div><span class="tag">Config</span><h1>Settings</h1></div></div>
    <div class="panel"><div class="panel-head"><h2>GTA VI save keys</h2>${s.keys ? '<span class="pill ok">Ready</span>' : '<span class="pill warn">Not set</span>'}</div>
      <p class="lede" style="margin-top:0">GTA VI encrypts every save with the same four values. STUMF doesn't ship them: you add them once, they're checked against a one-way fingerprint, and they're kept only on this PC.</p>
      <div class="row" style="margin-top:14px" id="set-keys">${KEY_BUTTONS(s)}</div>
      <p class="muted small">Public source: ${esc(s.keysSource || "")}. A key file can be that script or a STUMF keys.json.</p></div>
    <div class="panel"><div class="panel-head"><h2>This PC</h2></div><dl class="kv">
      <dt>Version</dt><dd>${esc(s.version)}</dd><dt>Encryption engine</dt><dd>${esc(s.crypto)}</dd>
      <dt>Data folder</dt><dd>${esc(s.dataDir)}</dd><dt>Vault folder</dt><dd>${esc(s.vault)}</dd><dt>Known names</dt><dd>${(s.names || 0).toLocaleString()}</dd></dl></div>
    <div id="upd"></div>
    <div class="panel"><div class="panel-head"><h2>Credits</h2></div><p class="muted" style="margin:0">STUMF's save engine and app are original code. The save format and Xbox storage behaviour were learned from public research: gta6-ps5-to-victory (format notes, MIT), the gta6-hash-database (names, MIT), xbox-cloud-save-downloader (MIT) and Save Garage's documentation. Not affiliated with Rockstar Games, Take-Two or Microsoft.</p></div>`;
  drawUpdatePanel($("#upd"));
  wireKeys($("#set-keys"));
}

/* ---------- command palette ---------- */
function palette() {
  const commands = [
    ["Step 1: get a save", () => go("#/start")], ["Open a save file", openSaveDialog], ["Pull a save from Xbox cloud", () => go("#/xbox")], ["Reopen a backup from the vault", () => go("#/vault")],
    ...AREA_GROUPS.flatMap(([, list]) => list.map(([id, label]) => [`Edit: ${label}`, () => go(`#/edit/${id}`)])),
    ["Unlock story cheats", () => go("#/edit/cheats")], ["Reveal the map", () => go("#/edit/cheats")],
    ["Step 3: review changes", () => go("#/review")], ["Compare saves", () => go("#/review")], ["Undo last change", undo], ["Discard all changes", discardAll],
    ["Step 4: save and send", () => go("#/send")], ["Export edited save", exportDialog], ["Send to Xbox", sendToXbox],
    ["Put the originals back", () => go("#/restore")], ["Turn Experimental on or off", () => { setExperimental(!stumfExp.on); route(); toast(`Experimental is ${stumfExp.on ? "on" : "off"}.`); }],
    ["PC ports (VIctory, Whiplash)", () => go("#/ports")], ["File lab", () => go("#/files")], ["Research", () => go("#/research")],
    ["Settings and keys", () => go("#/settings")], ["Check for updates", () => go("#/settings")], ["Close this save", closeSave],
  ].filter(([label]) => state.save || !/^(Step [34]|Edit:|Undo|Discard|Export|Send to|Compare|Close this|Unlock|Reveal)/.test(label));
  modal(`<input class="input" placeholder="Type a command" aria-label="Command"><div class="palette-list" role="listbox"></div>`, {
    onMount: (m, close) => {
      m.classList.add("palette");
      const input = $("input", m), list = $(".palette-list", m);
      let sel = 0, shown = commands;
      const draw = () => { list.innerHTML = shown.map(([label], i) => `<button role="option" aria-selected="${i === sel}" data-i="${i}">${esc(label)}</button>`).join(""); $$("[data-i]", list).forEach((b) => b.onclick = () => { close(); shown[Number(b.dataset.i)][1](); }); };
      input.oninput = () => { const q = input.value.toLowerCase(); shown = commands.filter(([l]) => l.toLowerCase().includes(q)); sel = 0; draw(); };
      input.onkeydown = (e) => {
        if (e.key === "ArrowDown") { sel = Math.min(sel + 1, shown.length - 1); draw(); e.preventDefault(); }
        if (e.key === "ArrowUp") { sel = Math.max(sel - 1, 0); draw(); e.preventDefault(); }
        if (e.key === "Enter" && shown[sel]) { close(); shown[sel][1](); }
      };
      draw();
    },
  });
}
document.addEventListener("keydown", (e) => {
  const mod = e.ctrlKey || e.metaKey;
  if (mod && e.key.toLowerCase() === "k") { e.preventDefault(); palette(); }
  if (e.key === "Escape" && !$("#more-menu").hidden) toggleMore(false);
  if (mod && e.key.toLowerCase() === "o") { e.preventDefault(); openSaveDialog(); }
  if (mod && e.key.toLowerCase() === "z" && !/INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName) && state.save?.changes.length) { e.preventDefault(); undo(); }
  if (mod && e.key.toLowerCase() === "e" && state.save) { e.preventDefault(); exportDialog(); }
});
document.addEventListener("dragover", (e) => e.preventDefault());
document.addEventListener("drop", (e) => { e.preventDefault(); const f = e.dataTransfer.files[0]; if (f) openFromBlob(f); });

/* ---------- boot ---------- */
const clock = () => { const b = $("#boot-clock"); if (b) b.textContent = new Date().toLocaleTimeString("en-GB"); };
async function bootSequence() {
  const bootEl = $("#boot"), log = $("#boot-log"), bar = $("#boot-bar"), pct = $("#boot-pct");
  const quick = window.matchMedia("(prefers-reduced-motion: reduce)").matches || sessionStorage.getItem("stumf-booted");
  const stopHolo = window.StumfHolo && !quick ? window.StumfHolo.mount($("#boot-holo"), { scale: 0.28 }) : null;
  const wait = (ms) => new Promise((r) => setTimeout(r, quick ? 0 : ms));
  const line = (html, cls = "") => { const li = document.createElement("li"); li.className = cls; li.innerHTML = html; log.append(li); };
  const step = (n) => { bar.style.width = `${n}%`; pct.textContent = `SYSTEMS ${n}%`; };
  let ok = true;
  line("Linking save engine…"); step(18); await wait(260);
  try { await refreshStatus(); line(`Engine online <b>v${esc(state.status.version)}</b>`); } catch (e) { ok = false; line("Engine unreachable", "bad"); }
  step(42); await wait(240);
  if (state.status) {
    line(state.status.crypto !== "unavailable" ? `Crypto core <b>${esc(state.status.crypto)}</b>` : "No crypto core on this PC", state.status.crypto !== "unavailable" ? "" : "bad"); step(60); await wait(220);
    line(state.status.keys ? "Save keys <b>verified</b>" : "Save keys not set: add them in step 1", state.status.keys ? "" : "warn"); step(78); await wait(220);
    line(`Name library <b>${state.status.names.toLocaleString()}</b> entries`); step(90); await wait(200);
    line(state.status.xbox.available ? "Xbox bridge <b>standing by</b>" : "Xbox bridge: Windows only", state.status.xbox.available ? "" : "warn");
  }
  step(100);
  $("#boot-state").textContent = ok ? "Online" : "Degraded";
  await wait(ok ? 420 : 1600);
  bootEl.classList.add("done");
  sessionStorage.setItem("stumf-booted", "1");
  setTimeout(() => { stopHolo && stopHolo(); bootEl.remove(); }, 600);
}
(async function boot() {
  clock();
  setInterval(clock, 1000);
  $("#boot").addEventListener("click", () => $("#boot").classList.add("done"));
  setExperimental(stumfExp.on);
  $("#more-btn").onclick = () => toggleMore();
  $("#chip-keys").onclick = () => go(state.status?.keys ? "#/settings" : "#/start");
  $("#chip-xbox").onclick = () => go("#/xbox");
  await bootSequence();
  route();
  setInterval(() => api("POST", "/api/ping").catch(() => {}), 10000);
  api("POST", "/api/ping").catch(() => {});
})();
