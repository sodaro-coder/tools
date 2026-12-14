/* STUMF's Mods: the Garage tab (cars, garages and properties). Uses the helpers in app.js. */
const garageUi = { exp: false, q: "", cls: "all" };

function lookOptions(c) {
  const out = [];
  if (c.looks.includes("stock")) out.push(["stock", "Factory spec"]);
  if (c.looks.includes("copy")) out.push(["copy", "Copy of one you own"]);
  c.standouts.forEach((s) => out.push([`standout:${s.key}`, `Standout: ${s.name}`]));
  c.police.forEach((p) => out.push([`police:${p.key}`, `Police look: ${p.name}`]));
  return out;
}

async function tabGarage(body) {
  body.innerHTML = `<div class="panel empty">Loading garage</div>`;
  let data;
  try { data = await api("GET", "/api/save/garage"); } catch (e) { body.innerHTML = `<div class="panel empty"><h3>Garage unavailable</h3><p>${esc(e.message)}</p></div>`; return; }
  const classes = ["all", ...new Set(data.catalogue.map((c) => c.class).filter(Boolean))].sort();
  const owned = data.properties.filter((p) => p.owned);
  body.innerHTML = `
    <div class="panel" style="margin-bottom:16px">
      <div class="panel-head"><h2>Your cars</h2><span class="pill ${data.count >= data.max ? "warn" : ""}">${data.count} of ${data.max} vehicles</span></div>
      <div class="row" style="margin-bottom:12px"><span class="pill">${data.freeSpots} free garage spot${data.freeSpots === 1 ? "" : "s"}</span><span class="pill">${owned.length} propert${owned.length === 1 ? "y" : "ies"}</span>
        <label class="row small muted" style="margin-left:auto"><input type="checkbox" id="g-exp" ${garageUi.exp ? "checked" : ""}> Experimental (safehouse parking, unseen models, paint, car editor)</label></div>
      ${data.cars.length ? `<div class="table-wrap"><table class="data"><thead><tr><th>Car</th><th>Where</th><th>Plate</th><th>Trunk</th><th class="right"></th></tr></thead><tbody>
      ${data.cars.map((c) => `<tr><td><div class="cell-name">${esc(c.label)}</div><div class="cell-sub">${esc(c.class || "")}${c.paint ? ` · ${esc(c.paint)}` : ""}${c.trackers.length ? ` · <span style="color:var(--warn)">${c.trackers.join(" + ")} tracker</span>` : ""}${c.noRecord ? " · not driven yet" : ""}</div></td>
        <td>${esc(c.where)}</td><td class="num">${esc(c.plate || "–")}</td><td class="num">${c.trunk ? `${c.trunk} slots` : "–"}</td>
        <td class="right"><button class="btn small" data-car="${esc(c.guid)}" ${c.editable || c.trunk || c.condition ? "" : "disabled"}>Edit</button> <button class="btn ghost small" data-share="${esc(c.guid)}" ${c.noRecord ? "disabled" : ""}>Share</button></td></tr>`).join("")}
      </tbody></table></div>` : `<p class="muted">No cars yet.</p>`}
    </div>
    <div class="grid-2">
      <div class="panel">
        <div class="panel-head"><h2>Add a car</h2></div>
        <div class="row" style="margin-bottom:10px"><div class="search" style="flex:1">${icon("research")}<input class="input" id="g-q" placeholder="Find a model" value="${esc(garageUi.q)}"></div>
          <select class="input" id="g-cls" style="max-width:180px">${classes.map((c) => `<option value="${esc(c)}" ${c === garageUi.cls ? "selected" : ""}>${c === "all" ? "Every class" : esc(c)}</option>`).join("")}</select></div>
        <div class="list" id="g-models" style="max-height:320px"></div>
        <div class="row" style="margin-top:12px"><select class="input" id="g-look" style="flex:1"></select><input class="input" id="g-plate" placeholder="Plate (optional)" maxlength="8" style="max-width:150px"></div>
        <div class="row" style="margin-top:10px"><button class="btn primary small" id="g-add" disabled>${icon("send")}Add to a free spot</button><span class="small muted" id="g-pick">Pick a model</span></div>
        <div class="tag" style="color:var(--ink-3);margin:22px 0 8px">Share code</div>
        <div class="row"><input class="input" id="g-code" placeholder="STUMF1-…" style="flex:1"><button class="btn small" id="g-import">Add from code</button></div>
      </div>
      <div class="panel">
        <div class="panel-head"><h2>Garages and properties</h2><span class="pill">${owned.length} of ${data.properties.length}</span></div>
        <div class="list" style="max-height:330px">${data.properties.map((p) => `<label class="pick ${p.owned ? "owned" : ""}">
          <input type="checkbox" value="${esc(p.id)}" data-prop ${p.owned ? "checked disabled" : ""} ${p.experimental && !garageUi.exp && !p.owned ? "disabled" : ""}>
          <span><span class="cell-name">${esc(p.label)}</span><span class="cell-sub" style="display:block">${esc(p.kind)}${p.owned ? ` · ${p.free} of ${p.spots} spots free` : ""}</span></span>
          <span class="pill ${p.owned ? "ok" : p.experimental ? "warn" : ""}">${p.owned ? "Owned" : p.experimental ? "Experimental" : "Get"}</span></label>`).join("")}</div>
        <div class="row" style="margin:12px 0 20px"><button class="btn primary small" id="g-props">Get selected</button><button class="btn ghost small" id="g-props-all">Select every garage</button></div>
        <div class="tag" style="color:var(--ink-3);margin-bottom:8px">Edition cars</div>
        <div class="list">${data.editions.map((e) => `<label class="pick ${e.owned ? "owned" : ""}"><input type="checkbox" value="${esc(e.key)}" data-ed ${e.owned ? "checked disabled" : ""}>
          <span><span class="cell-name">${esc(e.label)}</span><span class="cell-sub" style="display:block">${esc(e.edition)}</span></span>
          <span class="pill ${e.owned ? "ok" : e.experimental ? "warn" : ""}">${e.owned ? "Have" : e.experimental ? "Experimental" : "Add"}</span></label>`).join("")}</div>
        <div class="row" style="margin-top:12px"><button class="btn small" id="g-ed">Add selected edition cars</button></div>
      </div>
    </div>
    <div class="note" style="margin-top:16px"><strong>Every car STUMF adds is built the way the game parks one:</strong> its parts record, plate, wear and trunk, in a free garage spot, never with a tracker. Edition cars are written as the game writes them before delivery, so the game hands them over. Experimental items haven't been confirmed on a console yet.</div>`;

  const send = async (payload, message) => {
    try {
      const r = await api("POST", "/api/save/garage", { ...payload, experimental: garageUi.exp });
      afterEdit(r, r.done.length ? message(r.done) : "Nothing to change.");
      tabGarage(body);
      return r;
    } catch (e) { fail(e); }
  };
  $("#g-exp").onchange = (e) => { garageUi.exp = e.target.checked; tabGarage(body); };
  let picked = null;
  const drawModels = () => {
    const q = garageUi.q.toLowerCase();
    const list = data.catalogue.filter((c) => (garageUi.cls === "all" || c.class === garageUi.cls) && (!q || `${c.label} ${c.name}`.toLowerCase().includes(q))
      && (garageUi.exp || !c.experimental) && lookOptions(c).length).slice(0, 200);
    $("#g-models").innerHTML = list.map((c) => `<label class="pick"><input type="radio" name="g-model" value="${esc(c.model)}">
      <span><span class="cell-name">${esc(c.label)}</span><span class="cell-sub" style="display:block">${esc(c.class || "")}${c.standouts.length ? ` · ${c.standouts.length} standout` : ""}${c.police.length ? " · police look" : ""}</span></span>
      ${c.experimental ? '<span class="pill warn">Experimental</span>' : ""}</label>`).join("") || `<p class="small muted">No model matches.</p>`;
    $$('[name="g-model"]', body).forEach((r) => r.onchange = () => {
      picked = data.catalogue.find((c) => c.model === r.value);
      $("#g-look").innerHTML = lookOptions(picked).map(([v, l]) => `<option value="${esc(v)}">${esc(l)}</option>`).join("");
      $("#g-add").disabled = data.count >= data.max || !data.freeSpots;
      $("#g-pick").textContent = data.freeSpots ? picked.label : "No free spot: get a garage first";
    });
  };
  drawModels();
  $("#g-q").oninput = (e) => { garageUi.q = e.target.value; drawModels(); };
  $("#g-cls").onchange = (e) => { garageUi.cls = e.target.value; drawModels(); };
  $("#g-add").onclick = () => picked && send({ action: "add", cars: [{ model: picked.model, look: $("#g-look").value, plate: $("#g-plate").value.trim() || undefined }] }, (d) => `Added ${d.join(", ")}.`);
  $("#g-import").onclick = () => send({ action: "import", code: $("#g-code").value.trim(), plate: $("#g-plate").value.trim() || undefined }, (d) => `Added ${d.join(", ")} from the code.`);
  $("#g-props").onclick = () => {
    const ids = $$("[data-prop]:checked:not(:disabled)", body).map((x) => x.value);
    if (!ids.length) { toast("Tick a property first.", "bad"); return; }
    send({ action: "properties", ids }, (d) => `Got ${d.join(", ")}.`);
  };
  $("#g-props-all").onclick = () => $$("[data-prop]:not(:disabled)", body).forEach((x) => { x.checked = true; });
  $("#g-ed").onclick = () => send({ action: "edition", keys: $$("[data-ed]:checked:not(:disabled)", body).map((x) => x.value) }, (d) => `Added ${d.join(", ")}. Visit the garage to take delivery.`);
  $$("[data-share]", body).forEach((b) => b.onclick = async () => {
    try {
      const r = await api("POST", "/api/save/garage/share", { guid: b.dataset.share });
      modal(`<h2>Share code</h2><p class="muted">Anyone with STUMF's Mods can add this car to their own save. It holds the parts and plate, never a tracker.</p>
        <textarea class="input" rows="5" readonly style="width:100%;font-family:var(--mono)">${esc(r.code)}</textarea>
        <div class="row end"><button class="btn primary" data-copy>Copy</button></div>`,
      { onMount: (m, close) => { $("[data-copy]", m).onclick = async () => { await navigator.clipboard.writeText(r.code); toast("Copied."); close(); }; } });
    } catch (e) { fail(e); }
  });
  $$("[data-car]", body).forEach((b) => b.onclick = () => editCar(body, data, data.cars.find((c) => c.guid === b.dataset.car), send));
}

function editCar(body, data, car, send) {
  modal(`<h2>${esc(car.label)}</h2><p class="muted">${esc(car.where)}</p>
    <div class="field"><label>Plate</label><input class="input" id="ec-plate" maxlength="8" value="${esc(car.plate)}" ${car.editable ? "" : "disabled"}><div class="small muted">Up to 3 letters or numbers each side of the state emblem, or one block of 7 or 8.</div></div>
    <div class="field"><label>Trunk</label><select class="input" id="ec-trunk">${data.trunkSizes.map((n) => `<option value="${n}" ${n === car.trunk ? "selected" : ""}>${n} slots</option>`).join("")}</select></div>
    ${car.trackers.length ? `<label class="row small"><input type="checkbox" id="ec-untrack" checked ${car.editable ? "" : "disabled"}> Take out the ${car.trackers.join(" and ")} tracker so mod shops take the car</label>` : ""}
    ${car.condition ? `<div class="field"><label>Condition${garageUi.exp ? "" : " (experimental)"}</label>
      <div class="small muted">Fuel ${car.condition.fuel == null ? "unknown" : Math.round(car.condition.fuel * 100) + "%"} · dirt ${car.condition.dirt == null ? "unknown" : car.condition.dirt} · ${car.condition.damaged ? "damaged" : "no damage"}${car.repairCost ? ` · repair bill ${money(car.repairCost)}` : ""}</div>
      <div class="row small">${["repair", "refuel", "clean"].map((k) => `<label class="row"><input type="checkbox" data-cond="${k}" ${garageUi.exp ? "" : "disabled"}> ${k[0].toUpperCase() + k.slice(1)}</label>`).join("")}</div></div>` : ""}
    <div class="field"><label>Paint finish${garageUi.exp ? "" : " (experimental)"}</label><select class="input" id="ec-paint" ${garageUi.exp && car.editable ? "" : "disabled"}><option value="">Keep ${esc(car.paint || "factory paint")}</option>
      ${data.paintFinishes.map((f) => `<option value="${esc(f.item)}">${esc(f.name)}</option>`).join("")}</select></div>
    <div class="row end"><button class="btn ghost" data-mods ${garageUi.exp && car.editable ? "" : "disabled"}>Car editor…</button><button class="btn primary" data-save>Save</button></div>`,
  { onMount: (m, close) => {
    $("[data-save]", m).onclick = async () => {
      const edit = { guid: car.guid };
      const plate = $("#ec-plate", m).value.trim();
      if (car.editable && plate && plate.replace(/\s+/g, " ") !== car.plate.replace(/\s+/g, " ")) edit.plate = plate;
      if (Number($("#ec-trunk", m).value) !== car.trunk) edit.trunk = Number($("#ec-trunk", m).value);
      const un = $("#ec-untrack", m); if (un && un.checked && !un.disabled) edit.untrack = true;
      const paint = $("#ec-paint", m).value; if (paint) edit.paint = paint;
      const cond = Object.fromEntries($$("[data-cond]:checked", m).map((x) => [x.dataset.cond, true]));
      if (Object.keys(cond).length) edit.condition = cond;
      if (Object.keys(edit).length === 1) { close(); toast("Nothing changed."); return; }
      close();
      await send({ action: "edit", edits: [edit] }, (d) => d.join("; "));
    };
    $("[data-mods]", m).onclick = () => { close(); carEditor(car, send); };
  } });
}

async function carEditor(car, send) {
  let parts;
  try { parts = await api("POST", "/api/save/garage/parts", { guid: car.guid }); } catch (e) { fail(e); return; }
  if (!parts.slots.length) { toast(parts.why || "STUMF has no part list for this model yet.", "bad"); return; }
  modal(`<h2>Car editor · ${esc(car.label)}</h2><p class="muted">Each slot holds one part. Parts the shop sells are registered as bought.</p>
    <div style="max-height:56vh;overflow:auto">${parts.slots.map((s) => `<div class="field"><label>${esc(s.label)}</label><select class="input" data-slot="${esc(s.slot)}">
      ${s.nullable || !s.current ? `<option value="" ${s.current ? "" : "selected"}>${s.current ? "Stock (remove)" : "Stock"}</option>` : ""}
      ${s.options.map((o) => `<option value="${esc(o.part)}" ${o.part === s.current ? "selected" : ""}>${esc(o.label)}</option>`).join("")}</select></div>`).join("")}</div>
    <div class="row end"><button class="btn ghost" data-no>Cancel</button><button class="btn primary" data-yes>Fit parts</button></div>`,
  { onMount: (m, close) => {
    $("[data-no]", m).onclick = close;
    $("[data-yes]", m).onclick = async () => {
      const mods = {};
      $$("[data-slot]", m).forEach((sel) => {
        const was = parts.slots.find((s) => s.slot === sel.dataset.slot).current || "";
        if (sel.value !== was) mods[sel.dataset.slot] = sel.value || null;
      });
      close();
      if (!Object.keys(mods).length) { toast("No part changed."); return; }
      await send({ action: "edit", edits: [{ guid: car.guid, mods }] }, (d) => d.length > 3 ? `Fitted ${d.length} parts.` : d.join("; "));
    };
  } });
}
