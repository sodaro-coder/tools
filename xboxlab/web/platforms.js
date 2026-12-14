/* STUMF's Mods 1.9.0: Presets and Compare tabs, Put the originals back (Xbox cloud), PC ports (VIctory / Whiplash)
   and the opt-in update check (Settings). Uses the helpers in app.js. */
const platformUi = { diff: null, diffQ: "", diffAgainst: "original", diffName: "", presetChar: "lucia" };

/* ---------- presets ---------- */
const PRESET_ACCOUNTS = [["cash", "Wallet cash"], ["checking", "BuckMe checking"], ["savings", "Family Savings"], ["stash", "Safehouse stash"]];

async function tabPresets(body) {
  body.innerHTML = `<div class="panel empty">Loading presets</div>`;
  let list, arsenalData;
  try { [list, arsenalData] = await Promise.all([api("GET", "/api/presets"), api("GET", "/api/save/arsenal").catch(() => null)]); }
  catch (e) { body.innerHTML = `<div class="panel empty"><h3>Presets unavailable</h3><p>${esc(e.message)}</p></div>`; return; }
  const presets = list.presets;
  body.innerHTML = `
    <div class="grid-2">
      <div class="panel">
        <div class="panel-head"><h2>One-click presets</h2><span class="pill">${presets.length}</span></div>
        <div class="list" style="max-height:none">${presets.map((p) => `<div class="pick ${p.builtin ? "owned" : ""}" style="align-items:flex-start">
          <span style="flex:1"><span class="cell-name">${esc(p.name)}${p.builtin ? ' <span class="pill ok">Built in</span>' : ""}${p.experimental ? ' <span class="pill warn">Experimental guns</span>' : ""}</span>
            ${p.description ? `<span class="cell-sub" style="display:block">${esc(p.description)}</span>` : ""}
            ${p.summary.map((l) => `<span class="cell-sub" style="display:block">${esc(l)}</span>`).join("")}</span>
          <span class="row" style="gap:6px"><button class="btn primary small" data-apply="${esc(p.id)}">${icon("send")}Apply</button>
          ${p.builtin ? "" : `<button class="btn ghost small" data-del="${esc(p.id)}">Delete</button>`}</span></div>`).join("")}</div>
        <div class="note" style="margin-top:14px"><strong>Presets only add or top up.</strong> Money is raised to the preset's amount (never lowered) and capped at what your save can hold right now; ammo is topped up to a full load. Each preset runs through the same checked editors as the Money and Arsenal tabs, and the whole preset is one change: one undo takes it all back. A step your save can't take yet is skipped and listed.</div>
      </div>
      <div class="panel">
        <div class="panel-head"><h2>Make a preset</h2></div>
        <div class="row" style="margin-bottom:12px"><input class="input" id="p-name" placeholder="Preset name" maxlength="60" style="flex:1">
          <button class="btn small" id="p-capture" title="Save this save's guns, ammo types and money as a preset">Save this loadout</button></div>
        <div class="row" style="margin-bottom:10px">${["lucia", "jason"].map((c) => `<button class="btn small ${platformUi.presetChar === c ? "primary" : "ghost"}" data-pchar="${c}">${c === "lucia" ? "Lucia" : "Jason"}</button>`).join("")}</div>
        <div id="p-form"></div>
        <div class="row" style="margin-top:14px"><button class="btn primary small" id="p-save">Save preset</button><span class="small muted">Kept on this PC only.</span></div>
      </div>
    </div>`;
  const draft = platformUi.presetDraft || (platformUi.presetDraft = { lucia: { guns: [], ammo: [], refillAmmo: false }, jason: { guns: [], ammo: [], refillAmmo: false } });
  const drawForm = () => {
    const key = platformUi.presetChar;
    const d = draft[key];
    const ch = arsenalData?.characters.find((c) => c.name.toLowerCase() === key);
    $("#p-form").innerHTML = `${PRESET_ACCOUNTS.map(([k, label]) => `<label class="field">${label}
        <input class="input num-in" data-pmoney="${k}" placeholder="Leave empty, an amount, or max" value="${esc(d[k] ?? "")}"></label>`).join("")}
      <label class="row small" style="margin:8px 0"><input type="checkbox" id="p-refill" ${d.refillAmmo ? "checked" : ""}> Top up the ammo already carried to a full load</label>
      ${ch && !ch.error ? `<div class="tag" style="color:var(--ink-3);margin:12px 0 8px">Guns</div>
      <div class="list" style="max-height:200px">${ch.guns.map((g) => `<label class="pick"><input type="checkbox" data-pgun value="${esc(g.spec)}" ${d.guns.includes(g.spec) ? "checked" : ""}>
        <span class="cell-name">${esc(g.label)}</span>${g.experimental ? '<span class="pill warn">Experimental</span>' : ""}</label>`).join("")}</div>
      <div class="tag" style="color:var(--ink-3);margin:12px 0 8px">Ammo types</div>
      <div class="chips">${ch.ammo.map((a) => `<button class="chip" data-pammo="${esc(a.type)}" aria-pressed="${d.ammo.includes(a.type)}">${esc(a.label)}</button>`).join("")}</div>`
      : `<p class="small muted">Guns and ammo for ${key === "lucia" ? "Lucia" : "Jason"} can't be read from this save.</p>`}`;
    $$("[data-pmoney]", body).forEach((i) => i.oninput = () => { const v = i.value.trim().toLowerCase(); const n = v.replace(/\D/g, ""); d[i.dataset.pmoney] = v === "max" ? "max" : n ? Number(n) : null; });
    $("#p-refill").onchange = (e) => { d.refillAmmo = e.target.checked; };
    $$("[data-pgun]", body).forEach((x) => x.onchange = () => { d.guns = $$("[data-pgun]:checked", body).map((y) => y.value); });
    $$("[data-pammo]", body).forEach((b) => b.onclick = () => {
      const t = b.dataset.pammo;
      d.ammo = d.ammo.includes(t) ? d.ammo.filter((x) => x !== t) : [...d.ammo, t];
      b.setAttribute("aria-pressed", d.ammo.includes(t));
    });
  };
  drawForm();
  $$("[data-pchar]", body).forEach((b) => b.onclick = () => { platformUi.presetChar = b.dataset.pchar; tabPresets(body); });
  $$("[data-apply]", body).forEach((b) => b.onclick = async () => {
    const p = presets.find((x) => x.id === b.dataset.apply);
    if (!(await confirmBox(`Apply "${p.name}"?`, `<p>${p.summary.map(esc).join("<br>")}</p><p>It's one change in your history, so one undo takes it all back.</p>`, "Apply preset"))) return;
    try {
      const r = await api("POST", "/api/presets/apply", { id: p.id });
      afterEdit(r, r.changed ? `${p.name}: ${r.done.length} step${r.done.length === 1 ? "" : "s"} done${r.skipped.length ? `, ${r.skipped.length} skipped` : ""}.` : "Nothing to change: your save already has everything in this preset.");
      if (r.skipped.length) toast(`Skipped: ${r.skipped.join("; ")}`, "bad");
      tabPresets(body);
    } catch (e) { fail(e); }
  });
  $$("[data-del]", body).forEach((b) => b.onclick = async () => {
    if (!(await confirmBox("Delete this preset?", "It's removed from this PC. Saves you already changed with it keep their changes.", "Delete", { danger: true }))) return;
    try { await api("POST", "/api/presets/delete", { id: b.dataset.del }); toast("Preset deleted."); tabPresets(body); } catch (e) { fail(e); }
  });
  $("#p-capture").onclick = async () => {
    try { const r = await api("POST", "/api/presets/capture", { name: $("#p-name").value || "My loadout" }); toast(`Saved "${r.saved.name}".`); tabPresets(body); } catch (e) { fail(e); }
  };
  $("#p-save").onclick = async () => {
    const characters = {};
    for (const [key, d] of Object.entries(draft)) {
      const entry = { guns: d.guns, ammo: d.ammo, refillAmmo: d.refillAmmo };
      PRESET_ACCOUNTS.forEach(([k]) => { if (d[k] !== null && d[k] !== undefined && d[k] !== "") entry[k] = d[k]; });
      characters[key] = entry;
    }
    try {
      const r = await api("POST", "/api/presets/save", { preset: { name: $("#p-name").value, characters } });
      platformUi.presetDraft = null;
      toast(`Saved "${r.saved.name}".`);
      tabPresets(body);
    } catch (e) { fail(e); }
  };
}

/* ---------- compare (save diff) ---------- */
function diffValue(v, name) {
  if (v === null || v === undefined) return '<span class="muted">–</span>';
  return `<span class="num">${esc(typeof v === "string" ? v : JSON.stringify(v))}</span>${name ? `<div class="cell-sub">${esc(name)}</div>` : ""}`;
}

async function tabDiff(body) {
  const d = platformUi.diff;
  body.innerHTML = `
    <div class="panel" style="margin-bottom:16px">
      <div class="panel-head"><h2>Compare saves</h2>${d ? `<span class="pill ${d.total ? "hot" : "ok"}">${d.total.toLocaleString()} difference${d.total === 1 ? "" : "s"}</span>` : ""}</div>
      <p class="muted small" style="margin-top:0">Value by value, with names. Nothing is changed in either save.</p>
      <div class="row">
        <button class="btn ${platformUi.diffAgainst === "original" ? "primary" : ""} small" id="d-orig">What I changed</button>
        <button class="btn small" id="d-file">${icon("upload")}Against another save file…</button>
        <button class="btn small" id="d-vault">${icon("vault")}Against a vault backup…</button>
        <div class="search" style="flex:1;min-width:220px">${icon("research")}<input class="input" id="d-q" placeholder="Filter: a name, stat, item or value" value="${esc(platformUi.diffQ)}"></div>
      </div>
    </div>
    <div id="d-out">${d ? "" : `<div class="panel empty"><h3>Pick what to compare</h3><p>"What I changed" compares this save with how it was when you opened it. Or compare it with another save, such as an older backup.</p></div>`}</div>`;
  const run = async (payload, query = "") => {
    const out = $("#d-out");
    out.innerHTML = `<div class="panel empty">Comparing</div>`;
    try {
      const q = `q=${encodeURIComponent(platformUi.diffQ)}`;
      platformUi.diff = payload instanceof Blob
        ? await api("POST", `/api/save/diff?name=${encodeURIComponent(platformUi.diffName)}&${q}`, payload)
        : await api("POST", `/api/save/diff?${q}`, payload);
      platformUi.lastPayload = payload;
      tabDiff(body);
    } catch (e) { out.innerHTML = ""; fail(e); }
  };
  $("#d-orig").onclick = () => { platformUi.diffAgainst = "original"; run({ against: "original" }); };
  $("#d-file").onclick = async () => { const f = await pickFile(); if (f) { platformUi.diffAgainst = "file"; platformUi.diffName = f.name; run(f); } };
  $("#d-vault").onclick = async () => {
    let backups;
    try { backups = (await api("GET", "/api/vault")).backups.filter((b) => b.valid); } catch (e) { fail(e); return; }
    if (!backups.length) { toast("Nothing in the vault yet.", "bad"); return; }
    modal(`<h2>Compare with a backup</h2><div class="list" style="max-height:50vh">${backups.slice(0, 200).map((b, i) => `<button data-b="${i}"><span><span class="cell-name">${esc(b.original_name)}</span><span class="cell-sub" style="display:block">${esc(when(b.created_utc))}</span></span><span class="muted small">${bytes(b.size_bytes)}</span></button>`).join("")}</div>`,
      { onMount: (m, close) => $$("[data-b]", m).forEach((x) => x.onclick = () => { close(); platformUi.diffAgainst = "vault"; run({ against: "vault", path: backups[Number(x.dataset.b)].path }); }) });
  };
  let timer;
  $("#d-q").oninput = (e) => { platformUi.diffQ = e.target.value; clearTimeout(timer); timer = setTimeout(() => platformUi.lastPayload && run(platformUi.lastPayload), 400); };
  if (!d) return;
  const changedMoney = (d.money || []).filter((m) => !m.same);
  $("#d-out").innerHTML = `
    ${d.money && d.money.length ? `<div class="panel" style="margin-bottom:16px"><div class="panel-head"><h2>Money</h2><span class="pill">${changedMoney.length} changed</span></div>
      <div class="table-wrap"><table class="data"><thead><tr><th>Who</th><th>Account</th><th class="right">${esc(d.against)}</th><th class="right">This save</th></tr></thead><tbody>
      ${d.money.map((m) => `<tr><td>${esc(m.who)}</td><td>${esc(m.what)}</td><td class="right num">${m.left === null ? "–" : money(m.left)}</td><td class="right num" style="${m.same ? "" : "color:var(--cyan)"}">${m.right === null ? "–" : money(m.right)}</td></tr>`).join("")}</tbody></table></div></div>` : ""}
    <div class="grid-2" style="margin-bottom:16px">
      <div class="panel"><div class="panel-head"><h2>By section</h2></div>
        ${d.sections.length ? `<table class="data"><thead><tr><th>Section</th><th class="right">Changed</th><th class="right">Added</th><th class="right">Removed</th></tr></thead><tbody>${d.sections.map((s) => `<tr><td class="cell-name">${esc(s.name)}</td><td class="right num">${s.changed}</td><td class="right num">${s.added}</td><td class="right num">${s.removed}</td></tr>`).join("")}</tbody></table>` : `<p class="muted">The saves hold the same values.</p>`}
        <p class="small muted">${d.identicalSections} section${d.identicalSections === 1 ? "" : "s"} identical.</p></div>
      <div class="panel"><div class="panel-head"><h2>Totals</h2></div><dl class="kv"><dt>Changed values</dt><dd>${d.counts.changed.toLocaleString()}</dd><dt>Added</dt><dd>${d.counts.added.toLocaleString()}</dd><dt>Removed</dt><dd>${d.counts.removed.toLocaleString()}</dd><dt>Compared with</dt><dd>${esc(d.against)}</dd></dl></div>
    </div>
    ${d.rows.length ? `<div class="panel"><div class="table-wrap" style="max-height:60vh"><table class="data"><thead><tr><th>What</th><th>Where</th><th class="right">Before</th><th class="right">After</th><th></th></tr></thead><tbody>
      ${d.rows.map((r, i) => `<tr><td><span class="pill ${r.kind === "changed" ? "" : r.kind === "added" ? "ok" : "bad"}">${r.kind}</span> <span class="cell-name">${esc(r.what || r.names[r.names.length - 1] || r.sectionName)}</span></td>
        <td class="cell-sub">${esc(r.sectionName)} / ${esc(r.names.slice(2).join(" / "))}</td>
        <td class="right">${diffValue(r.old, r.oldName)}</td><td class="right">${diffValue(r.new, r.newName)}</td>
        <td class="right">${r.path.length && r.kind !== "removed" ? `<button class="btn ghost small" data-goto="${i}">Open</button>` : ""}</td></tr>`).join("")}
      </tbody></table></div>${d.truncated ? `<p class="small muted">Showing ${d.shown.toLocaleString()} of ${d.total.toLocaleString()}. Filter to narrow it down.</p>` : ""}</div>` : d.total ? `<div class="panel empty"><h3>No difference matches the filter</h3></div>` : ""}`;
  $$("[data-goto]", body).forEach((b) => b.onclick = () => {
    const r = d.rows[Number(b.dataset.goto)];
    state.tree = { section: r.section, path: r.path.slice(0, -1) };
    location.hash = "#/edit/advanced";
  });
}

/* ---------- Xbox cloud: put the originals back ---------- */
async function drawRestorePoints(box) {
  if (!box) return;
  let points;
  try { points = (await api("GET", "/api/xbox/originals")).points; } catch (e) { box.innerHTML = ""; return; }
  const connected = state.status?.xbox.connected;
  const replaced = points.filter((p) => p.sentOver);
  box.innerHTML = `<div class="panel">
    <div class="panel-head"><h2>Put the originals back</h2><span class="pill ${replaced.length ? "warn" : ""}">${replaced.length} sent over</span></div>
    <p class="muted small" style="margin-top:0">Every pull keeps the cloud copy in your vault. If a send didn't work out in game, put the copy from before it back. It goes through the same checks as a send (account lock, unchanged check, read-back), and what's in the cloud now is backed up first, so a restore can be undone too. Experimental: not yet run on a real Xbox.</p>
    ${points.length ? `<div class="table-wrap"><table class="data"><thead><tr><th>Slot</th><th>Copy</th><th>Pulled</th><th>Vault</th><th></th></tr></thead><tbody>
      ${points.slice(0, 60).map((p) => `<tr><td class="cell-name">${esc(p.slot)}${p.display && p.display !== p.slot ? `<div class="cell-sub">${esc(p.display)}</div>` : ""}</td>
        <td>${p.kind === "before" ? "From before a restore" : p.stumfEdit ? "STUMF's edited copy" : "Original pull"}${p.sentOver ? `<div class="cell-sub">Replaced by a send ${esc(when(p.lastSend))}</div>` : ""}</td>
        <td>${esc(when(p.pulledUtc))}</td><td>${p.verified ? '<span class="pill ok">Verified</span>' : '<span class="pill bad">Damaged</span>'}${p.thisAccount === false ? ' <span class="pill">Other account</span>' : ""}</td>
        <td class="right"><button class="btn ${p.sentOver && !p.stumfEdit ? "primary" : "ghost"} small" data-restore="${esc(p.id)}" ${connected && p.verified && p.thisAccount !== false ? "" : "disabled"}>${icon("undo")}Put back</button></td></tr>`).join("")}
      </tbody></table></div>${connected ? "" : `<p class="small muted">Connect the Xbox app to put a copy back.</p>`}`
      : `<p class="muted">Nothing pulled yet. Pull a save and its cloud copy is kept here.</p>`}</div>`;
  $$("[data-restore]", box).forEach((b) => b.onclick = async () => {
    const p = points.find((x) => x.id === b.dataset.restore);
    const ok = await confirmBox(`Put ${p.slot} back?`, `<p>Your cloud ${esc(p.slot)} will be replaced with the copy pulled ${esc(when(p.pulledUtc))}. What's in the cloud now is backed up to the vault first.</p><p>Quit GTA VI fully on the console (Quick Resume too) before you continue.</p>`, "Put the originals back", { danger: true });
    if (!ok) return;
    const m = busy(`Restoring ${p.slot}`, "Starting");
    try {
      const r = await runJob(api("POST", "/api/xbox/restore", { id: p.id }), m.stage);
      m.close();
      toast(r.already ? `${p.slot} already matches that copy. Nothing was sent.` : `${p.slot} is back to the copy from ${when(p.pulledUtc)}, verified.`);
      state.xbox.saves = null;
      drawRestorePoints(box);
    } catch (e) { m.close(); fail(e); }
  });
}

/* ---------- PC ports (VIctory / Whiplash) ---------- */
function renderPorts() {
  view.innerHTML = `<div class="page-head"><div><span class="tag">VIctory · Whiplash · experimental</span><h1>PC ports</h1><p class="lede">VIctory and Whiplash run the Xbox Series build on PC, so their story saves are the same container STUMF already edits. Open one here, edit it, then download a copy to put back in place yourself. STUMF never writes into the game's folders.</p></div></div>
    <div class="grid-3">
      <button class="route panel" id="pt-zip">${icon("upload")}<strong>VIctory export zip</strong><span>From F1, then EXPORT SAVE. The download keeps every other save, so it's safe to import.</span></button>
      <button class="route panel" id="pt-folder">${icon("folder")}<strong>A save folder</strong><span>The game's 7952987A folder, a backup of it, or one slot's folder.</span></button>
      <button class="route panel" id="pt-file">${icon("file")}<strong>One save file</strong><span>A slot's blob "0" (its Save Game Data).</span></button>
    </div>
    <div id="pt-out" style="margin-top:18px"></div>
    <div class="note" style="margin-top:18px"><strong>Experimental: not tested on VIctory or Whiplash yet.</strong> Close the game before you put a save in place and keep the vault copy until the edited save has loaded. For VIctory, put the import zip in its Saves folder, then F1, IMPORT SAVE. Whiplash has no published import: put the slot folder in place of the old one with the game closed.</div>`;
  const out = $("#pt-out");
  const show = (scan) => {
    out.innerHTML = `<div class="panel"><div class="panel-head"><h2>${esc(scan.name)}</h2><span class="pill">${esc(scan.platform)}</span></div>
      <div class="saves">${scan.saves.map((s) => `<div class="panel save-tile"><div class="slot">${esc(s.slot)}</div>
        <div class="muted small">${s.autosave ? "Autosave" : esc(s.display || "Manual save")}${s.version ? `, version ${s.version}` : ""}</div>
        <div class="small">${s.info.title ? esc(s.info.title) : ""}${s.info.completion !== undefined ? ` · ${Number(s.info.completion).toFixed(1)}%` : ""}</div>
        ${s.version && !s.manifestOk ? '<div class="small" style="color:var(--warn)">Manifest unreadable: newest blob used</div>' : ""}
        <button class="btn primary small" data-pt="${s.index}">${icon("edit")}Open and edit</button></div>`).join("")}</div></div>`;
    $$("[data-pt]", out).forEach((b) => b.onclick = async () => {
      if (state.save?.changes.length && !(await confirmBox("Replace the open save?", "Your unsaved changes to the current save will be discarded.", "Open anyway", { danger: true }))) return;
      try { setSave(await api("POST", "/api/ports/open", { index: Number(b.dataset.pt) })); toast("Opened. An untouched backup is in your vault."); go(`#/edit/${state.editorTab}`); }
      catch (e) { e.code === "keys_missing" ? (toast("Add your save keys first.", "bad"), go("#/settings")) : fail(e); }
    });
  };
  const scanBlob = async (accept) => {
    const f = await pickFile(accept);
    if (!f) return;
    try { show(await api("POST", `/api/ports/scan?name=${encodeURIComponent(f.name)}`, f)); } catch (e) { fail(e); }
  };
  $("#pt-zip").onclick = () => scanBlob(".zip");
  $("#pt-file").onclick = () => scanBlob("");
  $("#pt-folder").onclick = async () => {
    const p = await pickPath("folder", "Choose the save folder");
    if (!p) return;
    try { show(await api("POST", "/api/ports/scan-path", { path: p })); } catch (e) { fail(e); }
  };
  drawPortExport(out);
}
async function drawPortExport(out) {
  let cur;
  try { cur = await api("GET", "/api/ports/current"); } catch (e) { return; }
  if (!cur.open) return;
  const panel = document.createElement("div");
  panel.className = "panel";
  panel.style.marginBottom = "16px";
  panel.innerHTML = `<div class="panel-head"><h2>Download ${esc(cur.slot)} for ${esc(cur.platform)}</h2><span class="pill">${state.save?.changes.length || 0} changes</span></div>
    <p class="muted small" style="margin-top:0">The edited save is rebuilt and checked like any export, then written as version ${cur.version + 1} of the slot.</p>
    <div class="row">${cur.victoryExport ? `<button class="btn primary small" data-pexp="import">${icon("download")}VIctory import zip</button>` : ""}
      <button class="btn ${cur.victoryExport ? "" : "primary"} small" data-pexp="slot">${icon("download")}Slot folder zip</button></div>`;
  out.before(panel);
  $$("[data-pexp]", panel).forEach((b) => b.onclick = async () => {
    try {
      const res = await api("GET", `/api/ports/export?form=${b.dataset.pexp}`, undefined, true);
      if (!res.ok) throw new Error((await res.json()).message);
      const blob = await res.blob();
      const name = (res.headers.get("Content-Disposition") || "").match(/filename="(.+)"/)?.[1] || "stumf-port.zip";
      const a = Object.assign(document.createElement("a"), { href: URL.createObjectURL(blob), download: name });
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 5000);
      toast(`Downloaded ${name}.`);
    } catch (e) { fail(e); }
  });
}

/* ---------- update check and one-click update (Settings) ---------- */
const UPDATE_ERRORS = {
  no_release: "No release is published yet, so there's nothing to update to.",
  not_newer: "You already have the newest version.",
  no_asset: "The newest release has no Windows app file to download.",
  no_checksum: "The newest release has no checksum file, so STUMF won't install it.",
  bad_checksum_file: "The release's checksum file couldn't be read, so STUMF won't install it.",
  bad_checksum: "The download didn't match the release's checksum, so STUMF deleted it. Try again later.",
  bad_host: "The update file isn't hosted on GitHub, so STUMF won't download it.",
  not_frozen: "This copy runs from source, so it can't replace itself. Run git pull in the repository folder, then start STUMF again.",
  offline: "Couldn't reach GitHub. Check your connection and try again.",
};
const updateFail = (e) => toast(UPDATE_ERRORS[e.code] || e.message || String(e), "bad");
function updateResult(r) {
  if (r.skipped) return "";
  const action = !r.newer ? ""
    : r.selfUpdate === false ? `<a class="btn small" href="${esc(r.url)}" target="_blank" rel="noopener noreferrer">Open release page</a>`
    : `<button class="btn primary small" id="u-go">${icon("download")}Update now</button><a class="btn small" href="${esc(r.url)}" target="_blank" rel="noopener noreferrer">Release page</a>`;
  return `<div class="check ${r.newer ? "todo" : "ok"}" style="margin-top:12px">${icon(r.newer ? "alert" : "check")}<div style="flex:1"><strong>${esc(r.message)}</strong>
    <div class="muted small">This version ${esc(r.current)}${r.latest ? `, newest ${esc(r.latest)}` : ""}${r.published ? `, published ${esc(when(r.published))}` : ""}.</div>
    ${r.newer && r.selfUpdate === false ? `<div class="muted small">You're running STUMF from source: run <code>git pull</code> in the repository folder to update.</div>` : ""}</div>
    <div class="row">${action}</div></div>`;
}
async function runUpdate(r) {
  const ok = await confirmBox(`Update to ${r.latest}?`,
    `STUMF downloads the Windows app from this release on GitHub, checks it against the release's SHA-256 checksum, then closes and starts the new version. Your old copy is kept next to it as <code>.old</code>. Save your edits first.`,
    "Update now");
  if (!ok) return;
  const b = busy("Updating STUMF", "Asking GitHub");
  try {
    await runJob(api("POST", "/api/update/download"), (stage) => b.stage(stage));
    b.stage("Restarting STUMF");
    const done = await api("POST", "/api/update/apply");
    b.close();
    modal(`<h2>Restarting STUMF</h2><div class="muted">The download checked out. STUMF closes now, swaps in version ${esc(done.version)} and opens again in a new window; you can close this one.</div>`);
    setTimeout(() => window.close(), 4000);
  } catch (e) { b.close(); updateFail(e); }
}
async function drawUpdatePanel(box) {
  if (!box) return;
  let s = { enabled: false };
  try { s = await api("GET", "/api/update/settings"); } catch (e) { /* keep the default: off */ }
  box.innerHTML = `<div class="panel"><div class="panel-head"><h2>Updates</h2><span class="pill ${s.enabled ? "ok" : ""}">${s.enabled ? "Checks at start" : "Off"}</span></div>
    <p class="muted small" style="margin-top:0">Off unless you turn it on. A check is one anonymous, read-only request to GitHub's public releases list for sodaro-coder/tools. Nothing is downloaded until you press Update now: then STUMF fetches the release's Windows app from GitHub only, checks its SHA-256 checksum and restarts into it.</p>
    <div class="row"><label class="row small"><input type="checkbox" id="u-on" ${s.enabled ? "checked" : ""}> Check for a new version when STUMF starts</label>
      <button class="btn small" id="u-now" style="margin-left:auto">Check now</button></div><div id="u-out"></div>
    <p class="small muted">Releases aren't code-signed yet, so Windows SmartScreen may warn on first run. Get STUMF only from the repository's own Releases or Actions pages.</p></div>`;
  $("#u-on").onchange = async (e) => { try { await api("POST", "/api/update/settings", { enabled: e.target.checked }); drawUpdatePanel(box); } catch (err) { fail(err); } };
  $("#u-now").onclick = async () => {
    $("#u-out").innerHTML = `<p class="small muted">Asking GitHub…</p>`;
    try {
      const r = await api("POST", "/api/update/check", { manual: true });
      $("#u-out").innerHTML = updateResult(r);
      const go = $("#u-go");
      if (go) go.onclick = async () => { go.disabled = true; try { await runUpdate(r); } finally { go.disabled = false; } };
    } catch (e) { $("#u-out").innerHTML = ""; updateFail(e); }
  };
}
window.addEventListener("load", () => {
  // Only when the player turned it on; the server refuses an automatic check otherwise.
  setTimeout(async () => {
    try {
      const r = await api("POST", "/api/update/check", { manual: false });
      if (r.newer) toast(`${r.message} Update from Settings.`);
    } catch (e) { /* a failed background check stays quiet */ }
  }, 5000);
});
