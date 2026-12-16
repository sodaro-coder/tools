/* STUMF's Mods: the app shell. The sidebar, the top bar, the router, the four steps (get a save, edit, review,
   save & send), undo/redo, the command palette and start-up. Feature files register their areas and pages in ui.js. */
"use strict";

const view = $("#view");
const stage = $("#stage");
const SOURCE = { xbox: "Xbox cloud", vault: "Save Vault", file: "a file", port: "a PC port" };
const AREA_ICONS = { money: "money", arsenal: "gun", inventory: "box", garage: "car", wardrobe: "shirt", completion: "trophy", character: "user", world: "map", presets: "bolt", stats: "list", tree: "tree" };
const route = { page: "start", sub: "" };
let areaDraw = 0;
let stopHolo = null;
/* The spinning logo is decoration: if this browser can't draw it, carry on without it. */
function holoMount(canvas, opts) { try { return window.StumfHolo && canvas ? window.StumfHolo.mount(canvas, opts) : null; } catch (e) { return null; } }

/* ---------- small app helpers other files call through App ---------- */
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
  try { return (await api("POST", "/api/pick", { kind, title })).path || ""; }
  catch (e) {
    if (e.code === "no_dialog") toast("This PC can't show a folder picker here, so this option isn't available.", "bad");
    else fail(e);
    return "";
  }
}
async function refreshStatus() {
  Store.status = await api("GET", "/api/status");
  Store.setSave(Store.status.save);
  return Store.status;
}
/* Before anything replaces the open save, make sure unsaved edits aren't thrown away by surprise. */
async function confirmReplace(what = "Open this save") {
  const n = Store.save ? Store.save.changes.length : 0;
  if (!n || (Store.sent && Store.sent.count === n)) return true;
  return confirmBox("Replace the open save?", `<p>${esc(Store.save.info.slot || Store.save.name)} has ${plural(n, "change")} you haven't saved or sent. They'll be lost.</p><p>Its untouched original stays in the Save Vault either way.</p>`, what, { danger: true });
}
async function openBlob(file) {
  if (!file) return;
  if (!(await confirmReplace())) return;
  const b = busy("Opening save", `Reading ${file.name}`);
  try {
    const summary = await api("POST", `/api/save/open?name=${encodeURIComponent(file.name)}`, file);
    b.close();
    Store.setSave(summary);
    toast(`Opened ${summary.info.slot || file.name}. An untouched copy is in your Save Vault.`);
    go("#/edit");
  } catch (err) {
    b.close();
    handleOpenError(err);
  }
}
/* Ask for a file or folder path on this PC: typed, pasted, or chosen with the PC's own picker. */
function pathDialog(title, intro, { kind = "file", action = "Open" } = {}) {
  return dialog({ title, intro, body: `<label class="label" for="pd-path">Path on this PC</label>
      <div class="row nowrap"><input class="input mono" id="pd-path" autocomplete="off" spellcheck="false" placeholder="${kind === "folder" ? "C:\\Users\\you\\Saves" : "C:\\Users\\you\\Save Game Data"}">
      <button class="btn" type="button" id="pd-browse">${icon("search")}Browse…</button></div>
      <p class="help" id="pd-help">Paste a full path, or browse for it.</p>`,
    actions: [{ label: "Cancel", kind: "ghost", value: null }, { label: action, kind: "primary", run: (box, close) => {
      const v = $("#pd-path", box).value.trim().replace(/^"(.*)"$/, "$1");
      if (!v) { $("#pd-help", box).innerHTML = `<span class="bad-text">Enter a path first.</span>`; $("#pd-path", box).focus(); return false; }
      close(v);
      return false;
    } }],
    onMount: (box) => {
      const input = $("#pd-path", box);
      input.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); $(".dialog-foot .btn.primary", box).click(); } });
      onPress($("#pd-browse", box), async () => { const p = await pickPath(kind, title); if (p) { input.value = p; input.focus(); } });
    } });
}
async function openPath() {
  const path = await pathDialog("Open a save by its path", "Useful for big saves, or a save that's already in a folder on this PC.");
  if (!path || !(await confirmReplace())) return;
  const b = busy("Opening save", `Reading ${path.split(/[\\/]/).pop()}`);
  try {
    const summary = await api("POST", "/api/save/open-path", { path });
    b.close();
    Store.setSave(summary);
    toast(`Opened ${summary.info.slot || summary.name}. An untouched copy is in your Save Vault.`);
    go("#/edit");
  } catch (err) { b.close(); handleOpenError(err); }
}
function handleOpenError(err) {
  if (err.code === "keys_missing") {
    dialog({ title: "Add your save keys first", body: "<p>This save is encrypted. STUMF needs the GTA VI save keys once before it can open encrypted saves. They're checked against a fingerprint and kept on this PC.</p>",
      actions: [{ label: "Not now", kind: "ghost" }, { label: "Add keys", kind: "primary", icon: "key", run: () => { go("#/settings"); } }] });
  } else fail(err);
}

/* ---------- undo, redo, discard, close ---------- */
async function afterHistory(summary, message) {
  Store.setSave(summary);
  toast(message, "info");
  redraw();
}
async function undo() {
  if (!Store.save || !Store.save.changes.length) return;
  try { const s = await api("POST", "/api/save/undo"); afterHistory(s, "Undid the last change."); } catch (e) { fail(e); }
}
async function redo() {
  if (!Store.save || !Store.save.redo) return;
  try { const s = await api("POST", "/api/save/redo"); afterHistory(s, "Brought the change back."); } catch (e) { fail(e); }
}
async function discardAll() {
  if (!Store.save || !Store.save.changes.length) return;
  if (!(await confirmBox("Discard every change?", "<p>The save goes back to exactly how it was when you opened it. Redo can't bring these back. The original in your Save Vault isn't touched.</p>", "Discard all changes", { danger: true }))) return;
  try { const s = await api("POST", "/api/save/revert"); afterHistory(s, "All changes discarded."); } catch (e) { fail(e); }
}
async function closeSave() {
  if (!Store.save) return;
  const n = Store.save.changes.length;
  const sent = Store.sent && Store.sent.count === n;
  if (n && !sent && !(await confirmBox("Close this save?", `<p>Your ${plural(n, "unsaved change")} will be lost. The original stays in the Save Vault.</p>`, "Close without saving", { danger: true }))) return;
  try { await api("POST", "/api/save/close"); Store.setSave(null); toast("Save closed.", "info"); go("#/start"); } catch (e) { fail(e); }
}
async function exportDialog() {
  const s = Store.save;
  if (!s) return;
  const guess = s.info.kind === "asav" ? (s.info.version === 1 ? "ps5" : "xbox") : "jsav";
  const options = [["xbox", "Xbox Series X|S", "Save Game Data + Save Game Header, ready for an Xbox"], ["jsav", "Decrypted JSAV", "Readable by research tools. The game can't load this one."], ["ps5", "PS5 container", "The same save in the PS5's container"]];
  const fmt = await dialog({ title: "Download the edited save", intro: "STUMF rebuilds the save, checks it reads back to exactly your edits, and downloads a zip. Your original stays in the Save Vault.",
    body: `<div class="picklist free" role="radiogroup" aria-label="Format">${options.map(([v, l, sub]) => pickRow({ type: "radio", name: "fmt", value: v, label: l, sub, checked: v === guess })).join("")}</div>`,
    actions: [{ label: "Cancel", kind: "ghost", value: null }, { label: "Download zip", kind: "primary", icon: "download", run: async (box, close) => {
      const v = ($('input[name="fmt"]:checked', box) || {}).value;
      const btn = $(".dialog-foot .btn.primary", box);
      await press(btn, async () => {
        const res = await api("GET", `/api/save/export?platform=${v}`, undefined, true);
        const name = await saveDownload(res, "stumf-save.zip");
        toast(`Downloaded ${name}. Check your Downloads folder.`);
        close(v);
      });
      return false;
    } }] });
  return fmt;
}

/* ---------- navigation ---------- */
const go = (hash) => { if (location.hash === hash) render(); else location.hash = hash; };
function parseHash() {
  const [page, sub = ""] = (location.hash.replace(/^#\/?/, "") || "start").split("/");
  const legacy = { home: "start", editor: "edit", restore: "restore" };
  return { page: legacy[page] || page, sub: decodeURIComponent(sub) };
}
const STEPS = [["start", "Get a save", "upload"], ["edit", "Edit", "edit"], ["review", "Review changes", "review"], ["send", "Save & send", "send"]];
const TOOLS = [["xbox", "Xbox cloud", "cloud"], ["vault", "Save Vault", "vault"], ["restore", "Put originals back", "restore"], ["ports", "PC ports", "pc"], ["files", "File lab", "file"], ["research", "Research", "flask"], ["settings", "Settings", "settings"]];

function renderNav() {
  const s = Store.save, n = s ? s.changes.length : 0;
  const at = route.page;
  const stepItem = ([id, label, ic], i) => {
    const locked = id !== "start" && !s;
    const current = at === id && !(id === "edit" && route.sub);
    const doneStep = id === "start" && s && at !== "start";
    const count = id === "review" && n ? badge(String(n), "solid") : "";
    return `<a class="nav-item" href="#/${id}" ${current || (id === "edit" && at === "edit") ? 'aria-current="page"' : ""} ${locked ? 'aria-disabled="true" title="Open a save first"' : ""} data-step="${id}">
      <span class="step-num ${doneStep ? "done" : ""}">${doneStep ? icon("tick") : i + 1}</span><span>${label}</span><span class="count">${count}</span></a>
      ${id === "edit" && s ? `<div class="sub-nav">${AREA_GROUPS.map((g) => {
        const list = Areas.filter((a) => a.group === g);
        return list.length ? `<div class="sub-group">${esc(g)}</div>${list.map((a) => `<a class="nav-item" href="#/edit/${a.id}" ${at === "edit" && route.sub === a.id ? 'aria-current="page"' : ""}>${esc(a.label)}</a>`).join("")}` : "";
      }).join("")}</div>` : ""}`;
  };
  $("#nav").innerHTML = `<div class="nav-label">Edit a save</div>${STEPS.map(stepItem).join("")}
    <div class="nav-label">Tools</div>${TOOLS.map(([id, label, ic]) => `<a class="nav-item" href="#/${id}" ${at === id ? 'aria-current="page"' : ""}>${icon(ic)}<span>${label}</span></a>`).join("")}`;
  $$('[aria-disabled="true"]', $("#nav")).forEach((a) => a.onclick = (e) => { e.preventDefault(); toast("Open a save first. Step 1 shows the ways to get one.", "info"); go("#/start"); });
  const st = Store.status || {};
  $("#st-keys").innerHTML = `<span class="dot ${st.keys ? "ok" : "warn"}"></span>Save keys ${st.keys ? "ready" : "needed"}`;
  $("#st-xbox").innerHTML = `<span class="dot ${st.xbox && st.xbox.connected ? "ok" : ""}"></span>${st.xbox && st.xbox.connected ? `Xbox: ${esc(st.xbox.gamertag || "connected")}` : st.xbox && !st.xbox.available ? "Xbox cloud: Windows only" : "Xbox: not connected"}`;
  $("#exp-switch").checked = Store.exp;
  $("#exp-label").textContent = `Experimental: ${Store.exp ? "on" : "off"}`;
}

function renderTop() {
  const s = Store.save, n = s ? s.changes.length : 0;
  const page = route.page;
  const area = page === "edit" && route.sub ? areaById(route.sub) : null;
  const title = area ? area.label : page === "edit" ? "Edit" : (STEPS.find(([id]) => id === page) || TOOLS.find(([id]) => id === page) || [0, "Get a save"])[1];
  $("#crumbs").innerHTML = `${s ? `<a class="save-chip" href="#/review" title="Open save"><span class="slot-badge">${esc(s.info.slot || s.name)}</span><span>${esc(s.info.title || "Story save")}</span></a>` : ""}<b>${esc(title)}</b>`;
  let next = null;
  if (s) {
    const sent = Store.sent && Store.sent.count === n && n > 0;
    if (page === "start") next = ["Edit this save", "#/edit", "edit"];
    else if (page === "edit") next = n ? [`Review ${plural(n, "change")}`, "#/review", "arrow"] : null;
    else if (page === "review") next = ["Save & send", "#/send", "send"];
    else if (page !== "send") next = ["Back to editing", "#/edit", "edit"];
    if (sent && page !== "send") next = null;
  } else if (page !== "start") next = ["Get a save", "#/start", "upload"];
  $("#top-actions").innerHTML = `${s ? `
      <button class="btn ghost sm" id="t-undo" ${n ? "" : "disabled"} title="Undo (Ctrl+Z)">${icon("undo")}<span class="label">Undo</span></button>
      <button class="btn ghost sm" id="t-redo" ${s.redo ? "" : "disabled"} title="Redo (Ctrl+Y)">${icon("redo")}<span class="label">Redo</span></button>
      <a class="changes-pill ${n ? "hot" : ""}" href="#/review"><b>${n}</b><span>${Store.sent && Store.sent.count === n && n ? "sent" : n === 1 ? "change" : "changes"}</span></a>` : ""}
    ${next ? `<a class="btn primary sm" href="${next[1]}">${icon(next[2])}<span class="label">${esc(next[0])}</span></a>` : ""}`;
  const u = $("#t-undo"), r = $("#t-redo");
  if (u) onPress(u, undo);
  if (r) onPress(r, redo);
}

function render() {
  Object.assign(route, parseHash());
  if (["edit", "review", "send"].includes(route.page) && !Store.save) {
    if (location.hash !== "#/start") { history.replaceState(null, "", "#/start"); }
    route.page = "start"; route.sub = "";
  }
  if (route.page === "edit" && route.sub && !areaById(route.sub)) route.sub = "";
  document.body.classList.remove("nav-open");
  $("#menu-btn").setAttribute("aria-expanded", "false");
  if (stopHolo) { stopHolo(); stopHolo = null; }
  renderNav();
  renderTop();
  view.innerHTML = "";
  stage.scrollTop = 0;
  const page = route.page;
  if (page === "start") renderStart();
  else if (page === "edit") route.sub ? renderArea(areaById(route.sub)) : renderEditHome();
  else if (page === "send") renderSend();
  else if (Pages[page]) Pages[page].render(view);
  else { history.replaceState(null, "", "#/start"); route.page = "start"; renderNav(); renderTop(); renderStart(); }
  const name = $("#crumbs b") ? $("#crumbs b").textContent : "";
  document.title = name ? `${name} · STUMF's Mods` : "STUMF's Mods";
  view.focus({ preventScroll: true });
}
/* Draw the current page again in place, keeping the scroll position (after undo, redo, Experimental). */
function redraw() {
  const top = stage.scrollTop;
  renderNav();
  renderTop();
  if (route.page === "edit" && route.sub && areaById(route.sub)) { drawArea(areaById(route.sub)); return; }
  if (route.page === "edit" || route.page === "send" || route.page === "start") { render(); stage.scrollTop = top; return; }
  if (Pages[route.page] && Pages[route.page].redraw) Pages[route.page].redraw(view);
  else if (route.page === "review" && Pages.review) { Pages.review.render(view); }
  stage.scrollTop = top;
}
window.addEventListener("hashchange", render);
Store.on((what) => { if (what === "save") { renderNav(); renderTop(); } });

/* ---------- step 1: get a save ---------- */
function renderStart() {
  const st = Store.status || {}, x = st.xbox || {}, s = Store.save;
  view.innerHTML = `
    <div class="hero">
      <div><span class="eyebrow">Step 1 of 4</span>
        <h1>Edit your GTA VI story save, <em>safely</em>.</h1>
        <p class="lede">Pick where your save is. Before anything changes, STUMF keeps an untouched copy in your Save Vault, so you can always go back.</p></div>
      <canvas id="home-holo" aria-hidden="true"></canvas>
    </div>
    ${s ? card({ cls: "accent", body: `<div class="row spread"><div class="grow"><h2>${esc(s.info.slot || s.name)} is open</h2>
        <p class="muted small mt-s">${esc(s.info.title || "Story save")} · from ${esc(SOURCE[s.source] || s.source)}${s.changes.length ? ` · ${plural(s.changes.length, "change")} not saved yet` : ""}. Opening another save replaces it.</p></div>
        <div class="row"><button class="btn ghost" id="s-close">${icon("x")}Close it</button><a class="btn primary" href="#/edit">${icon("edit")}Keep editing</a></div></div>` }) + '<div class="mt"></div>' : ""}
    ${st.keys ? "" : `<div id="start-keys"></div><div class="mt"></div>`}
    <div class="grid-2">
      <div class="choice ${x.connected ? "best" : ""}">
        <div class="ico">${icon("cloud")}</div><h3>From Xbox cloud</h3>
        <p>Pull a save straight from your Xbox cloud storage through the Xbox app on this PC, then send it back when you're done. STUMF never sees your password.</p>
        ${!x.available ? `<span class="badge">Needs Windows with the Xbox app</span><a class="btn" href="#/xbox">Learn more</a>`
          : x.connected ? `<span class="badge ok">Connected as ${esc(x.gamertag)}</span><a class="btn" href="#xbox-saves" id="s-jump">See your cloud saves below</a>`
          : `<button class="btn primary" id="s-conn">${icon("cloud")}Connect the Xbox app</button>`}
      </div>
      <div class="choice ${x.connected ? "" : "best"}" id="drop">
        <div class="ico">${icon("upload")}</div><h3>Open a save file</h3>
        <p>A "Save Game Data" file from an Xbox, or a decrypted JSAV. You can also drop it anywhere in this window.</p>
        <div class="row"><button class="btn ${x.connected ? "" : "primary"}" id="s-open">${icon("upload")}Choose a file</button><button class="btn ghost" id="s-path" type="button">Type a path</button><span class="kbd">Ctrl O</span></div>
      </div>
      <div class="choice violet">
        <div class="ico">${icon("vault")}</div><h3>Reopen a backup</h3>
        <p>Every save you've opened or pulled is kept here, checked against its fingerprint before it can be used again.</p>
        <a class="btn" href="#/vault">${icon("vault")}Open the Save Vault</a>
      </div>
      <div class="choice violet">
        <div class="ico">${icon("pc")}</div><h3>PC port save</h3>
        <p>Playing the Xbox build on PC with VIctory or Whiplash? Open its export zip, its save folder or one save file.</p>
        <a class="btn" href="#/ports">${icon("pc")}Open a PC port save</a>
      </div>
    </div>
    <div id="xbox-saves"></div>
    ${sectionTitle("How it works")}
    ${card({ body: `<ol class="steps">
        <li><b>Get a save</b><span>Quit GTA VI fully first (Quick Resume too) and let it sync.</span></li>
        <li><b>Edit</b><span>Pick an area and change what you want. Every edit is checked.</span></li>
        <li><b>Review</b><span>See each change in order. Undo or redo any of them.</span></li>
        <li><b>Save & send</b><span>Send it back to Xbox or download it. Then load it and save again in game.</span></li></ol>`,
      foot: `<span class="hint">Something wrong in game? <a href="#/restore">Put the originals back</a> or reopen the copy in your <a href="#/vault">Save Vault</a>.</span>` })}`;
  if (!st.keys && window.SettingsUI) SettingsUI.keysCard($("#start-keys"), { compact: true });
  stopHolo = holoMount($("#home-holo"), { scale: 0.22 });
  const drop = $("#drop");
  drop.addEventListener("dragover", (e) => { e.preventDefault(); drop.classList.add("drag"); });
  drop.addEventListener("dragleave", () => drop.classList.remove("drag"));
  drop.addEventListener("drop", (e) => { e.preventDefault(); e.stopPropagation(); drop.classList.remove("drag"); openBlob(e.dataTransfer.files[0]); });
  $("#s-open").onclick = async () => openBlob(await pickFile());
  $("#s-path").onclick = () => openPath();
  onPress($("#s-conn"), () => XboxUI.connect());
  onPress($("#s-close"), closeSave);
  const jump = $("#s-jump");
  if (jump) jump.onclick = (e) => { e.preventDefault(); $("#xbox-saves").scrollIntoView({ behavior: "smooth" }); };
  if (x.connected && window.XboxUI) XboxUI.savesList($("#xbox-saves"), { heading: true });
}

/* ---------- step 2: edit ---------- */
function renderEditHome() {
  const s = Store.save, n = s.changes.length;
  view.innerHTML = `<div class="page-head"><div><span class="eyebrow">Step 2 of 4</span><h1>What do you want to change?</h1>
      <p class="lede">Pick an area. Every edit is checked before it's kept and goes into your list of changes, where you can undo it.</p></div>
      <div class="actions">${n ? `<a class="btn primary" href="#/review">${icon("arrow")}Review ${plural(n, "change")}</a>` : ""}</div></div>
    ${AREA_GROUPS.map((g) => {
      const list = Areas.filter((a) => a.group === g);
      if (!list.length) return "";
      return `${sectionTitle(g)}<div class="grid-3">${list.map((a) => {
        const off = a.needs && s.features && s.features[a.needs] === false;
        return `<a class="choice ${off ? "off" : ""}" href="#/edit/${a.id}" style="text-decoration:none;color:inherit">
          <div class="ico">${icon(a.icon || AREA_ICONS[a.id] || "edit")}</div><h3>${esc(a.label)}</h3><p>${esc(a.about)}</p>
          ${off ? badge("Not readable in this save") : a.exp ? `<span class="small faint">Experimental adds: ${esc(a.exp)}</span>` : ""}</a>`;
      }).join("")}</div>`;
    }).join("")}`;
}
function renderArea(area) {
  view.innerHTML = `<div class="area-head"><div><span class="eyebrow">${esc(area.group)}</span><h1>${esc(area.label)}</h1><p class="lede">${esc(area.about)}</p></div></div>
    ${area.exp ? `<div class="exp-banner">${icon("flask")}<div class="grow"><b>Experimental is ${Store.exp ? "on" : "off"}.</b> ${Store.exp ? "Items marked Experimental are shown and can be used" : "Turn it on to also get"}: ${esc(area.exp)}. ${Store.exp ? "They haven't been confirmed on a console yet; your original is in the Save Vault." : ""}</div>
      <button class="btn sm ${Store.exp ? "ghost" : "warn"}" id="exp-area">${Store.exp ? "Turn off" : "Turn on Experimental"}</button></div>` : ""}
    <div id="area-body"></div>`;
  const b = $("#exp-area");
  if (b) b.onclick = () => Store.setExp(!Store.exp);
  drawArea(area);
}
class Stale extends Error {}
async function drawArea(area) {
  const host = $("#area-body");
  if (!host) return;
  const mine = ++areaDraw;
  const top = stage.scrollTop;
  const ctx = {
    host, area,
    get exp() { return Store.exp; },
    stale: () => mine !== areaDraw || !host.isConnected,
    get: async (path) => { const r = await api("GET", path); if (mine !== areaDraw || !host.isConnected) throw new Stale(); return r; },
    post: async (path, body) => { const r = await api("POST", path, body); if (mine !== areaDraw || !host.isConnected) throw new Stale(); return r; },
    reload: () => drawArea(area),
    edit: (path, body, message) => saveEdit(path, body, message, { reload: () => drawArea(area) }),
  };
  if (!host.children.length) host.innerHTML = loading(`Loading ${area.label.toLowerCase()}…`);
  if (area.needs && Store.save.features && Store.save.features[area.needs] === false) {
    host.innerHTML = card({ body: emptyState({ ic: "alert", title: `${area.label} isn't readable in this save`, text: "Its data isn't laid out the way STUMF expects, so editing it is off to keep the save safe." }) });
    return;
  }
  try {
    await area.render(host, ctx);
    if (mine === areaDraw) stage.scrollTop = top;
  } catch (e) {
    if (e instanceof Stale || mine !== areaDraw) return;
    console.error(e);
    host.innerHTML = card({ body: errorState(e) });
    const r = $("[data-retry]", host);
    if (r) r.onclick = () => drawArea(area);
  }
}

/* ---------- step 4: save & send ---------- */
function renderSend() {
  const s = Store.save, n = s.changes.length, fromXbox = s.source === "xbox", fromPort = s.source === "port";
  const st = Store.status || {}, connected = st.xbox && st.xbox.connected;
  const sent = Store.sent && Store.sent.count === n && n > 0;
  view.innerHTML = `<div class="page-head"><div><span class="eyebrow">Step 4 of 4</span><h1>Save & send</h1>
      <p class="lede">STUMF rebuilds the save, checks it reads back to exactly your edits, then sends or downloads it. The original stays in your Save Vault.</p></div></div>
    ${sent ? `${note(`<b>Sent to Xbox ${esc(when(Store.sent.at / 1000))}.</b> Load the save on your console, then save again in game. If it isn't right, <a href="#/restore">put the originals back</a>.`, "ok", "check")}<div class="mt"></div>`
      : n ? "" : `${note(`<b>No changes yet.</b> There's nothing new to save. <a href="#/edit">Go back to editing</a>.`, "warn")}<div class="mt"></div>`}
    <div class="grid-2">
      ${fromXbox ? `<div class="choice best">
        <div class="ico">${icon("send")}</div><h3>Send back to Xbox</h3>
        <p>Writes your changes to the cloud save you pulled, then reads it back to confirm every byte. Quit GTA VI on the console first (Quick Resume too).</p>
        ${connected ? "" : `<span class="badge warn">Connect the Xbox app on the Xbox cloud page first</span>`}
        <button class="btn primary lg" id="sd-xbox" ${connected && n ? "" : "disabled"}>${icon("send")}${sent ? "Send again" : `Send ${plural(n, "change")} to Xbox`}</button>
      </div>` : ""}
      ${fromPort ? `<div class="choice best" id="sd-port"><div class="ico">${icon("pc")}</div><h3>Put it back in the PC port</h3><p>${loading("Checking the PC port save…")}</p></div>` : ""}
      <div class="choice ${fromXbox || fromPort ? "" : "best"}">
        <div class="ico">${icon("download")}</div><h3>Download the edited save</h3>
        <p>A zip with the rebuilt save, ready to put back yourself. Choose Xbox or a decrypted JSAV.</p>
        <button class="btn ${fromXbox || fromPort ? "" : "primary lg"}" id="sd-export" ${s.features && s.features.export === false && s.info.kind !== "jsav" ? "disabled" : ""}>${icon("download")}Download zip</button>
      </div>
      ${!fromXbox ? `<div class="choice off"><div class="ico">${icon("cloud")}</div><h3>Send to Xbox</h3><p>Only for saves pulled from Xbox cloud. To change a cloud save, pull it from the <a href="#/xbox">Xbox cloud</a> page and edit that.</p></div>` : ""}
    </div>
    <div class="mt"></div>
    ${note(`<b>After you load it in game, save again in game.</b> If anything is wrong, <a href="#/restore">put the originals back</a> (Xbox) or reopen the untouched copy from the <a href="#/vault">Save Vault</a>.`)}
    <div class="row spread mt"><a class="btn ghost" href="#/review">${icon("back")}Back to review</a><button class="btn ghost" id="sd-close">${icon("x")}Close this save</button></div>`;
  onPress($("#sd-xbox"), () => XboxUI.send());
  onPress($("#sd-export"), exportDialog);
  onPress($("#sd-close"), closeSave);
  if (fromPort && window.PortsUI) PortsUI.sendPanel($("#sd-port"));
}

/* ---------- command palette ---------- */
function palette() {
  if ($(".palette")) return;
  const s = Store.save;
  const commands = [
    ["Get a save", () => go("#/start"), "Step 1"], ["Open a save file", async () => openBlob(await pickFile()), "Ctrl O"], ["Open a save by its path", () => openPath(), "Get a save"],
    ["Pull a save from Xbox cloud", () => go("#/xbox")], ["Reopen a backup from the Save Vault", () => go("#/vault")], ["Open a PC port save", () => go("#/ports")],
    ...(s ? [["Edit: choose an area", () => go("#/edit"), "Step 2"], ...Areas.map((a) => [`Edit: ${a.label}`, () => go(`#/edit/${a.id}`)]),
      ["Review changes", () => go("#/review"), "Step 3"], ["Compare with the original", () => go("#/review/compare")], ["Undo the last change", undo, "Ctrl Z"], ["Redo", redo, "Ctrl Y"],
      ["Discard all changes", discardAll], ["Save & send", () => go("#/send"), "Step 4"], ["Download the edited save", exportDialog, "Ctrl E"], ["Close this save", closeSave]] : []),
    [`Turn Experimental ${Store.exp ? "off" : "on"}`, () => Store.setExp(!Store.exp)],
    ["Put the originals back", () => go("#/restore")], ["File lab", () => go("#/files")], ["Research", () => go("#/research")],
    ["Settings and save keys", () => go("#/settings")], ["Check for updates", () => go("#/settings")],
  ];
  dialog({ cls: "palette", body: `<div class="search">${icon("search")}<input class="input" placeholder="Type a command" aria-label="Command" autofocus></div><div class="palette-list" role="listbox"></div>`,
    onMount: (box, close) => {
      $(".dialog-body", box).style.padding = "0";
      const input = $("input", box), list = $(".palette-list", box);
      let sel = 0, shown = commands;
      const pick = (i) => { const c = shown[i]; if (c) { close(); c[1](); } };
      const draw = () => {
        list.innerHTML = shown.length ? shown.map(([label, , hint], i) => `<button role="option" aria-selected="${i === sel}" data-i="${i}" tabindex="-1"><span>${esc(label)}</span>${hint ? `<small>${esc(hint)}</small>` : ""}</button>`).join("") : `<p class="faint small" style="padding:12px">No command matches.</p>`;
        $$("[data-i]", list).forEach((b) => b.onclick = () => pick(Number(b.dataset.i)));
        const cur = $('[aria-selected="true"]', list);
        if (cur) cur.scrollIntoView({ block: "nearest" });
      };
      input.oninput = () => { const q = input.value.toLowerCase(); shown = commands.filter(([l]) => l.toLowerCase().includes(q)); sel = 0; draw(); };
      input.onkeydown = (e) => {
        if (e.key === "ArrowDown") { sel = Math.min(sel + 1, shown.length - 1); draw(); e.preventDefault(); }
        if (e.key === "ArrowUp") { sel = Math.max(sel - 1, 0); draw(); e.preventDefault(); }
        if (e.key === "Enter") { e.preventDefault(); pick(sel); }
      };
      draw();
    } });
}

/* ---------- keys, drag and drop, menu ---------- */
document.addEventListener("keydown", (e) => {
  const mod = e.ctrlKey || e.metaKey;
  const typing = /INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName);
  const inDialog = !!$(".scrim");
  if (mod && e.key.toLowerCase() === "k") { e.preventDefault(); palette(); return; }
  if (inDialog) return;
  if (mod && e.key.toLowerCase() === "o") { e.preventDefault(); pickFile().then(openBlob); }
  if (mod && !typing && e.key.toLowerCase() === "z" && !e.shiftKey) { e.preventDefault(); undo(); }
  if (mod && !typing && (e.key.toLowerCase() === "y" || (e.key.toLowerCase() === "z" && e.shiftKey))) { e.preventDefault(); redo(); }
  if (mod && e.key.toLowerCase() === "e" && Store.save) { e.preventDefault(); exportDialog(); }
  if (e.key === "Escape" && document.body.classList.contains("nav-open")) { document.body.classList.remove("nav-open"); $("#menu-btn").focus(); }
});
document.addEventListener("dragover", (e) => { if (e.dataTransfer && [...e.dataTransfer.types].includes("Files")) e.preventDefault(); });
document.addEventListener("drop", (e) => { if (!e.dataTransfer || !e.dataTransfer.files.length) return; e.preventDefault(); openBlob(e.dataTransfer.files[0]); });

/* Coming back to this window: if the open save changed behind our back (another STUMF tab, say), catch up. */
let syncing = false;
document.addEventListener("visibilitychange", async () => {
  if (document.hidden || !Store.save || syncing || $(".scrim")) return;
  syncing = true;
  try {
    const s = await api("GET", "/api/save/summary");
    const was = Store.save;
    if (!was || s.sha256 !== was.sha256 || s.changes.length !== was.changes.length || s.redo !== was.redo) {
      Store.setSave(s);
      toast("Caught up with changes made in another window.", "info");
      redraw();
    }
  } catch (e) {
    if (e.code === "no_save") { await refreshStatus().catch(() => {}); toast("The save was closed in another window.", "info"); go("#/start"); }
  } finally { syncing = false; }
});

/* ---------- start-up ---------- */
Object.assign(App, { undo, redo, go, openBlob, openPath, pathDialog, refreshStatus, pickFile, pickPath, confirmReplace, discardAll, closeSave, exportDialog, handleOpenError, redraw });
(async function boot() {
  $("#menu-btn").innerHTML = icon("menu");
  $("#menu-btn").onclick = () => { const open = document.body.classList.toggle("nav-open"); $("#menu-btn").setAttribute("aria-expanded", String(open)); if (open) { const a = $("#nav a"); if (a) a.focus(); } };
  $("#side-scrim").onclick = () => document.body.classList.remove("nav-open");
  $("#st-keys").onclick = () => go("#/settings");
  $("#st-xbox").onclick = () => go("#/xbox");
  $("#exp-switch").onchange = (e) => Store.setExp(e.target.checked);
  Store.on((what) => { if (what === "exp") { renderNav(); if (route.page === "edit" && route.sub) renderArea(areaById(route.sub)); toast(`Experimental is ${Store.exp ? "on: items not yet confirmed on a console are shown" : "off"}.`, "info"); } });
  document.body.classList.toggle("exp-on", Store.exp);
  const holo = sessionStorage.getItem("stumf-booted") ? null : holoMount($("#boot-holo"), { scale: 0.28 });
  for (;;) {
    try { await refreshStatus(); break; }
    catch (e) {
      $("#boot-sub").textContent = `${e.message} Retrying…`;
      await new Promise((r) => setTimeout(r, 1500));
    }
  }
  sessionStorage.setItem("stumf-booted", "1");
  render();
  $("#boot").classList.add("done");
  setTimeout(() => { if (holo) holo(); $("#boot").remove(); }, 400);
  setInterval(() => api("POST", "/api/ping").catch(() => {}), 10000);
  api("POST", "/api/ping").catch(() => {});
  setTimeout(async () => {
    try {
      const r = await api("POST", "/api/update/check", { manual: false });
      if (r && r.newer) toast(`STUMF ${r.latest} is out.`, "info", { action: { label: "See update", run: () => go("#/settings") }, sticky: true });
    } catch (e) { /* a background check stays quiet */ }
  }, 4000);
})();
