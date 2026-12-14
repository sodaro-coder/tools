/* STUMF's Mods: weapon gear in the Arsenal tab (parts, camos and finishes; every weapon variant; the weapons
   compendium). Uses the helpers in app.js. */
const gearUi = { who: 0, exp: false, gun: "", q: "" };

async function gearPanel(body) {
  const host = document.createElement("div");
  host.className = "gear-extras";
  host.style.marginTop = "16px";
  host.innerHTML = `<div class="panel empty">Loading weapon gear</div>`;
  body.appendChild(host);
  let data;
  try { data = await api("GET", "/api/save/gear"); } catch (e) { host.innerHTML = `<div class="panel empty"><h3>Weapon gear unavailable</h3><p>${esc(e.message)}</p></div>`; return; }
  gearDraw(host, data);
}

function gearDraw(host, data) {
  const c = data.characters[gearUi.who];
  const comp = data.compendium || {};
  if (c.error) { host.innerHTML = `<div class="panel"><h2>Weapon gear</h2><p class="muted">${esc(c.error)}</p></div>`; return; }
  if (!c.guns.some((g) => g.gun === gearUi.gun)) gearUi.gun = (c.guns.find((g) => g.catalogue) || c.guns[0] || {}).gun || "";
  const q = gearUi.q.toLowerCase();
  const variants = c.variants.filter((v) => !q || v.label.toLowerCase().includes(q) || v.gun.toLowerCase().includes(q));
  host.innerHTML = `
    <div class="row" style="margin-bottom:12px">
      ${data.characters.map((x) => `<button class="btn small ${x.index === gearUi.who ? "primary" : "ghost"}" data-gw="${x.index}">${esc(x.name)}</button>`).join("")}
      <label class="row small muted" style="margin-left:auto"><input type="checkbox" id="g-exp" ${gearUi.exp ? "checked" : ""}> Experimental (parts and variants only seen in edited saves, any-gun camos, more variants than the game keeps)</label>
    </div>
    <div class="grid-2">
      <div class="panel">
        <div class="panel-head"><h2>Weapon parts</h2><span class="pill">${c.guns.length} guns</span></div>
        ${c.guns.length ? `<select class="input" id="g-gun" style="margin-bottom:10px">${c.guns.map((g) => `<option value="${g.gun}" ${g.gun === gearUi.gun ? "selected" : ""}>${esc(g.label)} · ${g.parts} parts, ${g.kits} variant${g.kits === 1 ? "" : "s"}${g.hasBase ? "" : " · no standard kit"}</option>`).join("")}</select>
        <div id="g-detail"><p class="small muted">Loading…</p></div>` : `<p class="small muted">No guns yet. Add some above.</p>`}
      </div>
      <div class="panel">
        <div class="panel-head"><h2>Weapon variants</h2><span class="pill">${c.variants.filter((v) => v.held).length} of ${c.variants.length}</span></div>
        <div class="search" style="margin-bottom:8px">${icon("research")}<input class="input" id="g-q" placeholder="Find a variant or gun" value="${esc(gearUi.q)}"></div>
        <div class="list" style="max-height:380px">${variants.map((v) => `<label class="pick ${v.held ? "owned" : ""}">
          <input type="checkbox" value="${v.id}" data-var ${v.held ? "checked disabled" : v.gunOwned ? "" : "disabled"}>
          <span style="flex:1"><span class="cell-name" style="${v.standout && !v.held ? "color:#ffd27a" : ""}">${esc(v.label)}</span>
            <span class="cell-sub" style="display:block">${esc(v.gun)}${v.gunOwned ? "" : " · get the gun first"}${v.standout ? " · standout" : ""}${v.edition ? " · edition" : ""}${v.story ? " · story" : ""}</span></span>
          <span class="pill ${v.held ? "ok" : v.experimental ? "warn" : ""}">${v.held ? "Have" : v.experimental ? "Experimental" : "Add"}</span></label>`).join("") || `<p class="small muted">Nothing matches.</p>`}</div>
        <div class="row" style="margin-top:12px"><button class="btn primary small" id="g-var-add">${icon("send")}Add ticked variants</button></div>
        <p class="small muted">A variant goes in the gun's case, not in use: pick it in the weapon locker. Standout weapons get their award recorded, as when the game hands them out.</p>
      </div>
    </div>
    <div class="panel" style="margin-top:16px">
      <div class="panel-head"><h2>Weapons compendium</h2>${comp.present ? `<span class="pill">${comp.listed} listed</span>` : `<span class="pill">Not in this save</span>`}</div>
      ${comp.present ? `<p class="small muted">Guns and variants you add are listed as discovered automatically, with the studied-weapons counters moved by the same amount. ${comp.missingSeen} entries the game lists elsewhere aren't in this save's compendium yet.</p>
        <div class="row"><button class="btn small" id="g-disc">Discover every weapon you own</button></div>` : `<p class="small muted">This save has no compendium section yet.</p>`}
    </div>`;

  const reload = async (r, message) => { afterEdit(r, message); refreshEditor(); };
  const send = async (payload, message) => {
    try {
      const r = await api("POST", "/api/save/gear", { character: gearUi.who, experimental: gearUi.exp, ...payload });
      if (!r.done.length) { toast("Nothing new to add."); gearDraw(host, r.gear); return; }
      await reload(r, message(r));
    } catch (e) { fail(e); }
  };
  $$("[data-gw]", host).forEach((b) => b.onclick = () => { gearUi.who = Number(b.dataset.gw); gearUi.gun = ""; gearDraw(host, data); });
  $("#g-exp", host).onchange = (e) => { gearUi.exp = e.target.checked; gearDraw(host, data); };
  let timer = null;
  $("#g-q", host).oninput = (e) => { gearUi.q = e.target.value; clearTimeout(timer); timer = setTimeout(() => { gearDraw(host, data); const i = $("#g-q", host); i.focus(); i.setSelectionRange(i.value.length, i.value.length); }, 250); };
  $("#g-var-add", host).onclick = () => {
    const ids = $$("[data-var]:checked:not(:disabled)", host).map((x) => x.value);
    if (!ids.length) { toast("Tick a variant first.", "bad"); return; }
    send({ action: "variants", ids }, (r) => `Added ${r.done.join(", ")}${r.compendium && r.compendium.added ? `; ${r.compendium.added} new in the compendium` : ""}.`);
  };
  const disc = $("#g-disc", host);
  if (disc) disc.onclick = () => send({ action: "discover" }, (r) => `${r.compendium.added} weapon${r.compendium.added === 1 ? "" : "s"} discovered${r.compendium.skipped ? `; ${r.compendium.skipped} left out (no game-written compendium lists them; turn on experimental to add them)` : ""}.`);
  const gunSel = $("#g-gun", host);
  if (gunSel) {
    gunSel.onchange = () => { gearUi.gun = gunSel.value; gearGun(host, send); };
    gearGun(host, send);
  }
}

async function gearGun(host, send) {
  const box = $("#g-detail", host);
  let g;
  try { g = await api("POST", "/api/save/gear/gun", { character: gearUi.who, gun: gearUi.gun }); } catch (e) { box.innerHTML = `<p class="small muted">${esc(e.message)}</p>`; return; }
  if (!g.hasBase) { box.innerHTML = `<p class="small muted">This gun has no standard kit in the save, so parts have nowhere to go.</p>`; return; }
  box.innerHTML = `
    <div class="small muted" style="margin-bottom:8px">Variants: ${g.kits.map((k) => `${esc(k.label)}${k.inUse ? " (in use)" : ""}`).join(", ")} · ${g.parts} of ${g.limits.partsPerKit} parts on the standard kit</div>
    <div class="list" style="max-height:420px">${g.slots.map((s) => `
      <div class="tag" style="color:var(--ink-3);margin:8px 0 4px">${esc(s.label)}${s.label === "Other" ? ` · slot ${esc(s.slot)}` : ""}</div>
      ${s.held.map((h) => `<div class="pick owned"><span style="flex:1" class="cell-name">${esc(h.label)}</span>${h.fitted ? '<span class="pill ok">Fitted</span>' : `<button class="btn ghost small" data-fit="${h.id}">Fit</button>`}</div>`).join("")}
      ${s.offer.map((o) => `<label class="pick"><input type="checkbox" value="${o.id}" data-part ${o.experimental && !gearUi.exp ? "disabled" : ""}>
        <span style="flex:1" class="cell-name">${esc(o.label)}</span><span class="pill ${o.experimental ? "warn" : ""}">${o.experimental ? "Experimental" : "Add"}</span></label>`).join("")}`).join("")}</div>
    <div class="row" style="margin-top:12px"><button class="btn primary small" id="g-parts">${icon("send")}Add ticked parts</button>
      <label class="small muted"><input type="checkbox" id="g-fit"> Fit them now</label></div>
    <p class="small muted">Parts go under the gun's standard kit, in their own slot. A slot keeps one fitted part, as the game keeps it; the others stay owned. A camo replaces the gun's camo.</p>`;
  $$("[data-fit]", box).forEach((b) => b.onclick = () => send({ action: "fit", gun: gearUi.gun, id: b.dataset.fit }, (r) => `Fitted ${r.done.join(", ")}.`));
  $("#g-parts", box).onclick = () => {
    const ids = $$("[data-part]:checked:not(:disabled)", box).map((x) => x.value);
    if (!ids.length) { toast("Tick a part first.", "bad"); return; }
    send({ action: "parts", gun: gearUi.gun, ids, fit: $("#g-fit", box).checked }, (r) => `Added ${r.done.join(", ")}.`);
  };
}
