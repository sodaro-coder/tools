/* STUMF's Mods: the Wardrobe tab (clothing, cosmetics, barber, tattoos, saved outfits). Uses the helpers in app.js. */
const wardrobeUi = { who: "lucia", exp: false, kind: "clothing", q: "", tq: "" };

const BARBER_LABELS = { style: "Hairstyle", colour: "Hair colour", story: "Story hairstyle", beard: "Beard", beardColour: "Beard colour", storyBeard: "Story beard", brows: "Brows", lashes: "Lashes" };

async function tabWardrobe(body) {
  body.innerHTML = `<div class="panel empty">Loading wardrobe</div>`;
  let data;
  try { data = await api("GET", "/api/save/wardrobe"); } catch (e) { body.innerHTML = `<div class="panel empty"><h3>Wardrobe unavailable</h3><p>${esc(e.message)}</p></div>`; return; }
  const who = wardrobeUi.who;
  const ch = data.characters.find((c) => c.key === who);
  const name = who === "lucia" ? "Lucia" : "Jason";
  if (ch.error) { body.innerHTML = `<div class="panel empty"><h3>${name}'s wardrobe</h3><p>${esc(ch.error)}</p></div>`; return; }
  const kinds = Object.entries(data.kinds).filter(([k]) => ch.offered[k]);
  const used = ch.outfits.filter((o) => o.state === "used" || o.state === "unknown").length;
  const presets = data.presets.filter((p) => p.who === (who === "lucia" ? "L" : "J"));
  body.innerHTML = `
    <div class="row" style="margin-bottom:14px">
      ${data.characters.map((c) => `<button class="btn small ${c.key === who ? "primary" : "ghost"}" data-who="${c.key}">${c.key === "lucia" ? "Lucia" : "Jason"}</button>`).join("")}
      <span class="pill ${ch.items > ch.limit ? "warn" : ""}">${ch.items} of ${ch.limit} items</span>
      <span class="pill">${ch.owned.clothing || 0} garments</span><span class="pill">${ch.tattoos.length} tattoo${ch.tattoos.length === 1 ? "" : "s"}</span><span class="pill">${used} of 10 outfits</span>
      <label class="row small muted" style="margin-left:auto"><input type="checkbox" id="w-exp" ${wardrobeUi.exp ? "checked" : ""}> Experimental (items not seen in a game-written save, past ${ch.limit} items)</label>
    </div>
    <div class="grid-2">
      <div class="panel">
        <div class="panel-head"><h2>Clothing and cosmetics</h2><span class="pill">${Object.values(ch.owned).reduce((a, b) => a + b, 0)} owned</span></div>
        <div class="row" style="margin-bottom:10px"><select class="input" id="w-kind" style="max-width:170px">${kinds.map(([k, l]) => `<option value="${k}" ${k === wardrobeUi.kind ? "selected" : ""}>${esc(l)} (${ch.offered[k]})</option>`).join("")}</select>
          <div class="search" style="flex:1">${icon("research")}<input class="input" id="w-q" placeholder="Find by name, colour or id" value="${esc(wardrobeUi.q)}"></div></div>
        <div class="list" id="w-items" style="max-height:340px"><p class="small muted">Searching…</p></div>
        <div class="row" style="margin-top:12px"><button class="btn primary small" id="w-add">${icon("send")}Add ticked</button><button class="btn ghost small" id="w-remove">Remove ticked</button>
          <button class="btn small" id="w-unlock" style="margin-left:auto">Unlock all ${esc((data.kinds[wardrobeUi.kind] || "").toLowerCase())}</button></div>
        <p class="small muted" id="w-count" style="margin-top:8px"></p>
      </div>
      <div class="panel">
        <div class="panel-head"><h2>Barber</h2><button class="btn ghost small" id="w-repair">Repair looks</button></div>
        <div class="small muted" style="margin-bottom:10px">Now: ${["style", "colour", "beard"].filter((k) => ch.hair[k]).map((k) => `${BARBER_LABELS[k]} <strong>${esc(ch.hair[k].name)}</strong>`).join(" · ") || "no hair in the base look yet"}</div>
        ${Object.entries(ch.barberOptions).map(([k, opts]) => `<div class="field"><label>${BARBER_LABELS[k]}</label><div class="row">
          <select class="input" data-barber="${k}" style="flex:1"><option value="">Choose…</option>${opts.map((o) => `<option value="${esc(o.id)}">${esc(o.name)}</option>`).join("")}</select>
          <button class="btn small" data-barber-go="${k}">Apply</button></div></div>`).join("")}
        <p class="small muted">The barber keeps one row per slot: STUMF swaps it and changes the hair in every look that has hair. Story styles are worn as the game wears them, with no barber row.</p>
      </div>
    </div>
    <div class="grid-2" style="margin-top:16px">
      <div class="panel">
        <div class="panel-head"><h2>Tattoos</h2><span class="pill">${ch.tattoos.length} of ${ch.tattoosOffered}</span></div>
        <div class="list" style="max-height:150px;margin-bottom:10px">${ch.tattoos.map((t) => `<label class="pick owned"><input type="checkbox" data-tat-rm value="${esc(t.id)}"><span class="cell-name">${esc(t.name)}</span>${t.worn ? '<span class="pill ok">Last bought</span>' : ""}</label>`).join("") || `<p class="small muted">No tattoos yet.</p>`}</div>
        <div class="search" style="margin-bottom:8px">${icon("research")}<input class="input" id="w-tq" placeholder="Find a tattoo the parlours sell" value="${esc(wardrobeUi.tq)}"></div>
        <div class="list" id="w-tats" style="max-height:220px"></div>
        <div class="row" style="margin-top:12px"><button class="btn primary small" id="w-tat-add">Get ticked</button><button class="btn ghost small" id="w-tat-rm">Remove ticked</button></div>
        <p class="small muted">A tattoo is written as the game writes one: the row and the worn kit together, the newest one marked.</p>
      </div>
      <div class="panel">
        <div class="panel-head"><h2>Saved outfits</h2><span class="pill ${used >= 10 ? "warn" : ""}">${used} of 10</span></div>
        <div class="list" style="max-height:300px">${ch.outfits.map((o) => `<div class="pick ${o.state === "used" ? "owned" : ""}">
          <span style="flex:1"><span class="cell-name">Slot ${o.n}${o.name ? ` · ${esc(o.name)}` : ""}</span><span class="cell-sub" style="display:block">${o.hidden ? "the game never lists this slot" : o.worn ? "being worn" : o.state === "empty" ? "empty" : o.state === "leftover" ? "a name with no garments (free)" : `${o.kits.length} piece${o.kits.length === 1 ? "" : "s"}`}</span></span>
          ${o.kits.length ? `<button class="btn ghost small" data-o-share="${o.slot}">Share</button>` : ""}
          ${!o.hidden && !o.worn ? `<button class="btn ghost small" data-o-edit="${o.slot}">Edit</button>` : ""}
          ${(o.state !== "empty") && !o.worn ? `<button class="btn ghost small" data-o-clear="${o.slot}">Clear</button>` : ""}</div>`).join("")}</div>
        <div class="row" style="margin-top:12px"><select class="input" id="w-preset" style="flex:1">${presets.map((p) => `<option value="${p.i}">${esc(p.name)} (${p.kits} pieces)</option>`).join("")}</select><button class="btn small" id="w-preset-go">Add ready outfit</button></div>
        <div class="row" style="margin-top:8px"><input class="input" id="w-code" placeholder="STUMF-OUT1-…" style="flex:1"><button class="btn small" id="w-import">Add from code</button><button class="btn primary small" id="w-new">New outfit…</button></div>
      </div>
    </div>
    <div class="grid-2" id="w-extras" style="margin-top:16px"></div>
    <div class="note" style="margin-top:16px"><strong>Everything here is written the way the game writes it</strong> and checked after writing. Garments added for an outfit go into the wardrobe first. Items marked edited or itemdb were never seen in a game-written save and may be dropped by the game.</div>`;

  const send = async (payload, message) => {
    try {
      const r = await api("POST", "/api/save/wardrobe", { who, experimental: wardrobeUi.exp, ...payload });
      afterEdit(r, message(r));
      tabWardrobe(body);
      return r;
    } catch (e) { fail(e); }
  };
  $$("[data-who]", body).forEach((b) => b.onclick = () => { wardrobeUi.who = b.dataset.who; tabWardrobe(body); });
  $("#w-exp").onchange = (e) => { wardrobeUi.exp = e.target.checked; tabWardrobe(body); };
  wardrobeExtras($("#w-extras", body), who, wardrobeUi.exp, () => tabWardrobe(body));

  let timer = null;
  const drawItems = async () => {
    try {
      const r = await api("POST", "/api/save/wardrobe/catalogue", { who, kind: wardrobeUi.kind, q: wardrobeUi.q });
      $("#w-items").innerHTML = r.items.map((x) => `<label class="pick ${x.owned ? "owned" : ""}"><input type="checkbox" value="${esc(x.id)}" data-item ${x.barber ? "disabled" : ""}>
        <span style="flex:1"><span class="cell-name">${esc(x.name)}</span><span class="cell-sub" style="display:block">${esc(x.cat || "")} · ${esc(x.id)}${x.barber ? " · change it in the Barber" : ""}</span></span>
        ${x.owned ? '<span class="pill ok">Owned</span>' : x.tags.includes("game") ? "" : `<span class="pill warn">${esc(x.tags[0] || "untested")}</span>`}</label>`).join("") || `<p class="small muted">Nothing matches.</p>`;
      $("#w-count").textContent = r.total > r.items.length ? `Showing ${r.items.length} of ${r.total}. Search to narrow it down.` : `${r.total} item${r.total === 1 ? "" : "s"}.`;
    } catch (e) { fail(e); }
  };
  drawItems();
  $("#w-kind").onchange = (e) => { wardrobeUi.kind = e.target.value; tabWardrobe(body); };
  $("#w-q").oninput = (e) => { wardrobeUi.q = e.target.value; clearTimeout(timer); timer = setTimeout(drawItems, 200); };
  const ticked = (sel) => $$(`${sel}:checked`, body).map((x) => x.value);
  $("#w-add").onclick = () => { const ids = ticked("[data-item]"); if (!ids.length) { toast("Tick an item first.", "bad"); return; }
    send({ action: "add", ids }, (r) => `Added ${r.added.length}.${r.skipped.length ? ` Left out: ${r.skipped.join("; ")}` : ""}`); };
  $("#w-remove").onclick = () => { const ids = ticked("[data-item]"); if (!ids.length) { toast("Tick an item first.", "bad"); return; }
    send({ action: "remove", ids }, (r) => `Removed ${r.removed.length}.${r.kept.length ? ` Kept: ${r.kept.join("; ")}` : ""}`); };
  $("#w-unlock").onclick = () => send({ action: "unlock", kinds: [wardrobeUi.kind] }, (r) => `Added ${r.added}${r.leftOut ? `, ${r.leftOut} left out to stay within the item limit` : ""}.`);

  $$("[data-barber-go]", body).forEach((b) => b.onclick = () => {
    const kind = b.dataset.barberGo;
    const item = $(`[data-barber="${kind}"]`, body).value;
    if (!item) { toast("Choose one first.", "bad"); return; }
    send({ action: "barber", kind, item }, (r) => `${r.done} in ${r.looks} look${r.looks === 1 ? "" : "s"}.${r.notes.length ? " " + r.notes.join(" ") : ""}`);
  });
  $("#w-repair").onclick = () => send({ action: "repair" }, (r) => r.fixed.join(" "));

  const drawTats = async () => {
    try {
      const r = await api("POST", "/api/save/wardrobe/catalogue", { who, kind: "tattoo", q: wardrobeUi.tq });
      $("#w-tats").innerHTML = r.items.filter((x) => !x.owned).map((x) => `<label class="pick"><input type="checkbox" value="${esc(x.id)}" data-tat-add>
        <span style="flex:1" class="cell-name">${esc(x.name)}</span>${x.tags.length ? `<span class="pill warn">${esc(x.tags[0])}</span>` : ""}</label>`).join("") || `<p class="small muted">Nothing matches.</p>`;
    } catch (e) { fail(e); }
  };
  drawTats();
  $("#w-tq").oninput = (e) => { wardrobeUi.tq = e.target.value; clearTimeout(timer); timer = setTimeout(drawTats, 200); };
  $("#w-tat-add").onclick = () => { const add = ticked("[data-tat-add]"); if (!add.length) { toast("Tick a tattoo first.", "bad"); return; }
    send({ action: "tattoos", add }, (r) => `Tattoos: ${r.added.join(", ")}.`); };
  $("#w-tat-rm").onclick = () => { const remove = ticked("[data-tat-rm]"); if (!remove.length) { toast("Tick a tattoo you have.", "bad"); return; }
    send({ action: "tattoos", remove }, (r) => `Removed ${r.removed.join(", ")}.`); };

  const outfit = (payload) => send({ action: "outfit", ...payload }, (r) => r.done + (r.addedPieces ? ` ${r.addedPieces} garment(s) added to the wardrobe first.` : ""));
  $("#w-preset-go").onclick = () => presets.length && outfit({ do: "preset", preset: Number($("#w-preset").value) });
  $("#w-import").onclick = () => outfit({ do: "import", code: $("#w-code").value.trim() });
  $$("[data-o-clear]", body).forEach((b) => b.onclick = () => outfit({ do: "clear", slot: b.dataset.oClear }));
  $$("[data-o-share]", body).forEach((b) => b.onclick = async () => {
    try {
      const r = await api("POST", "/api/save/wardrobe", { who, action: "outfit", do: "share", slot: b.dataset.oShare });
      modal(`<h2>Outfit code</h2><p class="muted">Anyone with STUMF's Mods can add this outfit to ${name}'s saved outfits. Garments they lack go into the wardrobe first.</p>
        <textarea class="input" rows="4" readonly style="width:100%;font-family:var(--mono)">${esc(r.code)}</textarea>
        <div class="row end"><button class="btn primary" data-copy>Copy</button></div>`,
      { onMount: (m, close) => { $("[data-copy]", m).onclick = async () => { await navigator.clipboard.writeText(r.code); toast("Copied."); close(); }; } });
    } catch (e) { fail(e); }
  });
  $$("[data-o-edit]", body).forEach((b) => b.onclick = () => outfitEditor(ch.outfits.find((o) => o.slot === b.dataset.oEdit), who, outfit));
  $("#w-new").onclick = () => outfitEditor(null, who, outfit);
}

async function outfitEditor(slot, who, outfit) {
  let owned;
  try { owned = (await api("POST", "/api/save/wardrobe/wearable", { who })).items; } catch (e) { fail(e); return; }
  const picked = new Map((slot ? slot.kits : []).map((k) => [k.id, k]));
  owned.forEach((o) => { if (picked.has(o.id)) picked.get(o.id).cat = o.cat; });
  modal(`<h2>${slot ? `Outfit slot ${slot.n}` : "New outfit"}</h2><p class="muted">Tick the garments to wear together (up to 60). Saved as "Outfit", as the game names one you save.</p>
    <div class="search" style="margin-bottom:8px">${icon("research")}<input class="input" id="oe-q" placeholder="Filter garments"></div>
    <div class="list" id="oe-list" style="max-height:48vh"></div>
    <div class="row end"><span class="small muted" id="oe-n" style="margin-right:auto"></span><button class="btn primary" data-save>Save outfit</button></div>`,
  { onMount: (m, close) => {
    const pieces = [...owned, ...[...picked.values()].filter((k) => !owned.some((o) => o.id === k.id)).map((k) => ({ id: k.id, name: k.name, cat: "outfit piece" }))];
    const draw = () => {
      const q = $("#oe-q", m).value.toLowerCase();
      $("#oe-list", m).innerHTML = pieces.filter((p) => !q || `${p.name} ${p.cat}`.toLowerCase().includes(q)).map((p) => `<label class="pick"><input type="checkbox" value="${esc(p.id)}" ${picked.has(p.id) ? "checked" : ""}>
        <span style="flex:1"><span class="cell-name">${esc(p.name)}</span><span class="cell-sub" style="display:block">${esc(p.cat)}</span></span></label>`).join("");
      $$("#oe-list input", m).forEach((x) => x.onchange = () => { if (x.checked) picked.set(x.value, { id: x.value }); else picked.delete(x.value); $("#oe-n", m).textContent = `${picked.size} piece(s)`; });
      $("#oe-n", m).textContent = `${picked.size} piece(s)`;
    };
    draw();
    $("#oe-q", m).oninput = draw;
    $("[data-save]", m).onclick = async () => {
      if (!picked.size) { toast("Tick at least one garment.", "bad"); return; }
      close();
      await outfit({ do: "save", slot: slot ? slot.slot : undefined, kits: [...picked.values()].map((k) => ({ id: k.id, state: k.state })) });
    };
  } });
}
