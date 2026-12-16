/* STUMF's Mods: Garage & properties. Your cars (plate, trunk, tracker, condition, paint, parts and bulletproofing),
   one plate on many cars, adding cars, share codes, garages and properties, and edition cars. */
"use strict";
(function () {
  const ui = { tab: "cars", q: "", cls: "all", model: "" };
  const TABS = [["cars", "Your cars"], ["add", "Add a car"], ["places", "Garages & properties"], ["editions", "Edition cars"]];

  function lookOptions(c) {
    const out = [];
    if (c.looks.includes("stock")) out.push(["stock", "Factory spec"]);
    if (c.looks.includes("copy")) out.push(["copy", "A copy of one you own"]);
    c.standouts.forEach((s) => out.push([`standout:${s.key}`, `Standout: ${s.name}`]));
    c.police.forEach((p) => out.push([`police:${p.key}`, `Police look: ${p.name}`]));
    return out;
  }
  /* Free spots including safehouse parking, which only Experimental may use. */
  const parkingSpots = (data) => Math.max(0, data.properties.filter((p) => p.owned).reduce((t, p) => t + (p.free || 0), 0) - data.freeSpots);
  const anySpot = (data, exp) => data.freeSpots > 0 || (exp && parkingSpots(data) > 0);
  const PROTECT = [["glass", "glass"], ["tyres", "tyres"], ["body", "body"]];
  /* The bulletproof badge for a car: every part, some parts (named), or nothing. */
  function protectBadge(bp) {
    if (!bp) return "";
    if (bp.full) return badge("Bulletproof", "ok");
    const parts = PROTECT.filter(([k]) => bp[k]).map(([, l]) => l);
    return parts.length ? badge(`Bulletproof ${parts.join(" + ")}`, "accent") : "";
  }
  const PLATE_OK = /^[A-Z0-9 ]{1,8}$/;
  const garageEdit = (ctx, payload, msg) => ctx.edit("/api/save/garage", { ...payload, experimental: ctx.exp }, (r) => r.done && r.done.length ? msg(r.done) : "Nothing to change.");

  defineArea({
    id: "garage", label: "Garage & properties", group: "Vehicles", icon: "car",
    about: "Your cars, their plates, trunks and parts, new cars in free spots, share codes, garages and edition cars.",
    exp: "models not seen in a game save, safehouse parking, paint finishes, repair/refuel/clean, Make Bulletproof and the car part editor",
    async render(host, ctx) {
      const data = await ctx.get("/api/save/garage");
      const owned = data.properties.filter((p) => p.owned);
      host.innerHTML = `<div class="stats" style="margin-bottom:20px">
          <div class="stat"><span>Vehicles</span><b>${data.count} of ${data.max}</b></div>
          <div class="stat"><span>Free garage spots</span><b>${data.freeSpots}</b></div>
          <div class="stat"><span>Garages & properties</span><b>${owned.length} of ${data.properties.length}</b></div>
          <div class="stat"><span>Edition cars</span><b>${data.editions.filter((e) => e.owned).length} of ${data.editions.length}</b></div></div>
        <div class="tabs" role="tablist">${TABS.map(([id, l]) => `<button role="tab" data-tab="${id}" aria-selected="${ui.tab === id}">${l}</button>`).join("")}</div>
        <div id="gr-body"></div>
        <div class="mt"></div>${note("<b>Every car STUMF adds is built the way the game parks one:</b> its parts record, plate, wear and trunk, in a free garage spot, never with a tracker. Edition cars are written as the game writes them before delivery, so the game hands them over.")}`;
      $$("[data-tab]", host).forEach((b) => b.onclick = () => { ui.tab = b.dataset.tab; ctx.reload(); });
      const body = $("#gr-body", host);
      ({ cars: drawCars, add: drawAdd, places: drawPlaces, editions: drawEditions })[ui.tab](body, ctx, data);
    },
  });

  function drawCars(body, ctx, data) {
    body.innerHTML = `<div class="grid-wide">
      ${card({ title: "Your cars", sub: `Edit a car's plate, trunk and tracker, or share it as a code.${ctx.exp ? " Make Bulletproof fits bulletproof glass, run-flat tyres and the strongest body armour; taking it off puts a factory body grade back." : ""}`,
        body: data.cars.length ? `<div class="table-wrap"><table class="data"><thead><tr><th>Car</th><th>Plate</th><th>Trunk</th>${ctx.exp ? `<th>Bulletproof ${expBadge()}</th>` : ""}<th class="right"></th></tr></thead><tbody>
          ${data.cars.map((c) => `<tr><td><div class="cell-name">${esc(c.label)}</div><div class="cell-sub">${esc(c.where)}${c.class ? ` · ${esc(c.class)}` : ""}${c.paint ? ` · ${esc(c.paint)}` : ""}${c.noRecord ? " · not driven yet" : ""}</div>
              ${c.trackers.length || protectBadge(c.bulletproof) ? `<div class="row tight" style="margin-top:4px">${c.trackers.length ? `<span class="badge warn">${esc(c.trackers.join(" + "))} tracker</span>` : ""}${protectBadge(c.bulletproof)}</div>` : ""}</td>
            <td class="num">${esc(c.plate || "–")}</td><td class="num">${c.trunk ? `${c.trunk} slots` : "–"}</td>
            ${ctx.exp ? `<td>${bulletproofButton(c)}</td>` : ""}
            <td class="right"><div class="row tight end"><button class="btn sm" data-car="${esc(c.guid)}" ${c.editable || c.trunk || c.condition ? "" : "disabled"}>${icon("edit")}Edit</button>
              <button class="btn sm ghost" data-share="${esc(c.guid)}" ${c.noRecord ? "disabled title=\"Drive it once in game first\"" : ""}>${icon("share")}Share</button></div></td></tr>`).join("")}
          </tbody></table></div>` : emptyState({ ic: "car", title: "No cars yet", text: "Add one from the Add a car tab, or from a share code." }) })}
      <div>${card({ title: "Add from a share code", sub: "Paste a code someone made with STUMF's Mods. It holds the car's parts and plate, never a tracker.",
        body: `<div class="field"><label for="g-code">Share code</label><textarea class="input code" id="g-code" rows="3" placeholder="STUMF1-…"></textarea></div>
          <div class="field"><label for="g-cplate">Plate (optional)</label><input class="input" id="g-cplate" maxlength="8" placeholder="Keep the code's plate"></div>`,
        foot: `<button class="btn primary" id="g-import" ${anySpot(data, ctx.exp) ? "" : "disabled"}>${icon("plus")}Add car</button>${anySpot(data, ctx.exp) ? "" : `<span class="hint">No free spot: get a garage first.</span>`}` })}
      ${platesCard(data)}</div></div>`;
    wirePlates(body, ctx, data);
    $$("[data-bp]", body).forEach((b) => onPress(b, () => {
      const on = b.dataset.on === "1";
      return garageEdit(ctx, { action: "edit", edits: [{ guid: b.dataset.bp, bulletproof: on }] }, (d) => d.join("; "));
    }));
    onPress($("#g-import", body), async () => {
      const code = $("#g-code", body).value.trim();
      if (!code) { toast("Paste a share code first.", "info"); $("#g-code", body).focus(); return; }
      await garageEdit(ctx, { action: "import", code, plate: $("#g-cplate", body).value.trim() || undefined }, (d) => `Added ${d.join(", ")} from the code.`);
    });
    $$("[data-share]", body).forEach((b) => onPress(b, async () => {
      const r = await api("POST", "/api/save/garage/share", { guid: b.dataset.share });
      codeDialog("Share this car", "Anyone with STUMF's Mods can add this car to their own save. It holds the parts and plate, never a tracker.", r.code);
    }));
    $$("[data-car]", body).forEach((b) => b.onclick = () => editCar(ctx, data, data.cars.find((c) => c.guid === b.dataset.car)));
  }

  function bulletproofButton(c) {
    if (!c.bulletproof || !c.editable) return `<span class="small faint">${c.noRecord ? "Drive it once first" : "Can't be changed"}</span>`;
    return c.bulletproof.full
      ? `<button class="btn sm ghost" data-bp="${esc(c.guid)}" data-on="0">${icon("x")}Take it off</button>`
      : `<button class="btn sm" data-bp="${esc(c.guid)}" data-on="1">${icon("bolt")}Make Bulletproof</button>`;
  }

  /* One plate on many cars: POST {action:"plates", plate, guids}. Cars that can't take it come back as skipped. */
  function platesCard(data) {
    if (!data.cars.length) return "";
    const editable = data.cars.filter((c) => c.editable).length;
    return '<div class="mt"></div>' + card({ title: "Change plates on many cars", sub: "One plate on every car you tick, as one change. Cars that can't take a plate are left as they are and listed with why.",
      body: `<div class="field"><label for="g-mplate">Plate</label><input class="input mono" id="g-mplate" maxlength="8" placeholder="ABC 123" autocomplete="off" spellcheck="false">
          <span class="help">Up to 3 letters or numbers each side of the state emblem, or one block of 7 or 8.</span></div>
        <div class="list-tools"><span class="small muted" style="flex:1">${plural(editable, "car")} can take a plate</span><button class="btn sm ghost" id="g-mall" type="button">Tick every car</button><button class="btn sm ghost" id="g-mnone" type="button">Clear</button></div>
        <div class="picklist short">${data.cars.map((c) => pickRow({ value: c.guid, label: c.label, checked: c.editable, attrs: "data-mplate",
          sub: `${esc(c.plate || "No plate")}${c.editable ? "" : c.noRecord ? " · not driven yet" : " · its record can't be changed"}` })).join("")}</div>`,
      foot: `<button class="btn primary" id="g-mgo">Set plates</button><span class="hint" id="g-mcount"></span>` });
  }
  function wirePlates(body, ctx, data) {
    const go = $("#g-mgo", body);
    if (!go) return;
    const input = $("#g-mplate", body);
    const count = () => { const n = ticked(body, "[data-mplate]").length; $("#g-mcount", body).textContent = n ? `${plural(n, "car")} ticked` : "Tick a car"; };
    $$("[data-mplate]", body).forEach((x) => x.onchange = count);
    $("#g-mall", body).onclick = () => { tickAll(body, "[data-mplate]"); count(); };
    $("#g-mnone", body).onclick = () => { tickAll(body, "[data-mplate]", false); count(); };
    input.oninput = () => { const pos = input.selectionStart; input.value = input.value.toUpperCase(); try { input.setSelectionRange(pos, pos); } catch (e) { /* not a text box */ } };
    input.onkeydown = (e) => { if (e.key === "Enter") go.click(); };
    count();
    onPress(go, async () => {
      const plate = input.value.trim().replace(/\s+/g, " ").toUpperCase();
      if (!PLATE_OK.test(plate)) { toast("Plates use the letters A to Z, numbers and a space.", "bad"); input.focus(); return; }
      const guids = ticked(body, "[data-mplate]");
      if (!guids.length) { toast("Tick a car first.", "info"); return; }
      const r = await garageEdit(ctx, { action: "plates", plate, guids }, (d) => `Plate ${plate} on ${plural(d.length, "car")}.`);
      if (r && r.skipped && r.skipped.length) {
        dialog({ title: `${plural(r.skipped.length, "car")} kept ${r.skipped.length === 1 ? "its" : "their"} plate`, intro: `${plural((r.done || []).length, "car")} got ${esc(plate)}. These were left as they were:`,
          body: `<ul class="plain-list">${r.skipped.map((x) => `<li><b>${esc(x.label)}</b>: ${esc(x.why)}</li>`).join("")}</ul>`,
          actions: [{ label: "OK", kind: "primary" }] });
      }
    });
  }

  function drawAdd(body, ctx, data) {
    const classes = ["all", ...new Set(data.catalogue.map((c) => c.class).filter(Boolean))].sort((a, b) => a === "all" ? -1 : b === "all" ? 1 : a.localeCompare(b));
    const full = data.count >= data.max, noSpot = !anySpot(data, ctx.exp), itemsFull = data.items >= data.itemLimit;
    body.innerHTML = card({ title: "Add a car", sub: "Pick a model, how it should look and an optional plate. It's parked in a free garage spot.",
      badges: noSpot ? badge("No free spot", "warn") : badge(data.freeSpots ? plural(data.freeSpots, "free spot") : `${plural(parkingSpots(data), "safehouse spot")} only`, data.freeSpots ? "ok" : "warn"),
      body: `${noSpot ? note("Every garage spot is taken. Get another garage on the Garages & properties tab, or sell a car in game.", "warn") + '<div class="mt-s"></div>' : ""}
        <div class="list-tools">${searchBox("g-q", "Find a model", ui.q)}<select class="input auto" id="g-cls" aria-label="Class">${classes.map((c) => `<option value="${esc(c)}" ${c === ui.cls ? "selected" : ""}>${c === "all" ? "Every class" : esc(c)}</option>`).join("")}</select></div>
        <div class="picklist" id="g-models" role="radiogroup" aria-label="Model"></div><div class="list-meta" id="g-meta"></div><p class="list-meta">The save holds ${data.items.toLocaleString()} of ${data.itemLimit.toLocaleString()} items; each car adds a few.</p>
        <div class="grid-2 mt-s"><div class="field"><label for="g-look">Look</label><select class="input" id="g-look" disabled><option>Pick a model first</option></select></div>
          <div class="field"><label for="g-plate">Plate (optional)</label><input class="input" id="g-plate" maxlength="8" placeholder="Random if empty"><span class="help">Up to 3 letters or numbers each side of the emblem, or one block of 7 or 8.</span></div></div>`,
      foot: `<button class="btn primary" id="g-add" disabled>${icon("plus")}Add to a free spot</button><span class="hint" id="g-pick">Pick a model.</span>` });
    let picked = data.catalogue.find((c) => c.model === ui.model) || null;
    const look = $("#g-look", body), add = $("#g-add", body);
    const choose = () => {
      if (!picked) return;
      look.disabled = false;
      look.innerHTML = lookOptions(picked).map(([v, l]) => `<option value="${esc(v)}">${esc(l)}</option>`).join("");
      add.disabled = full || noSpot || itemsFull;
      $("#g-pick", body).textContent = full ? "You have the most vehicles the game allows." : itemsFull ? "The save holds the most items the game allows." : noSpot ? "No free spot: get a garage first." : `Ready to add ${picked.label}.`;
    };
    const draw = () => {
      const q = ui.q.toLowerCase();
      const all = data.catalogue.filter((c) => lookOptions(c).length && (ui.cls === "all" || c.class === ui.cls) && (!q || `${c.label} ${c.name}`.toLowerCase().includes(q)));
      const list = all.filter((c) => ctx.exp || !c.experimental);
      const hidden = all.length - list.length;
      $("#g-models", body).innerHTML = list.slice(0, 250).map((c) => pickRow({ type: "radio", name: "g-model", value: c.model, label: c.label, checked: picked && picked.model === c.model,
        sub: `${esc(c.class || "")}${c.standouts.length ? ` · ${plural(c.standouts.length, "standout")}` : ""}${c.police.length ? " · police look" : ""}`, tag: c.experimental ? expBadge() : "" })).join("")
        || emptyState({ ic: "search", title: "No model matches" });
      $("#g-meta", body).textContent = `${Math.min(list.length, 250)} of ${list.length} shown${hidden ? ` · ${hidden} experimental models hidden while Experimental is off` : ""}`;
      $$('[name="g-model"]', body).forEach((r) => r.onchange = () => { picked = data.catalogue.find((c) => c.model === r.value); ui.model = picked.model; choose(); });
    };
    draw();
    choose();
    $("#g-q", body).oninput = debounce((e) => { ui.q = e.target.value; draw(); }, 120);
    $("#g-cls", body).onchange = (e) => { ui.cls = e.target.value; draw(); };
    onPress(add, () => garageEdit(ctx, { action: "add", cars: [{ model: picked.model, look: look.value, plate: $("#g-plate", body).value.trim() || undefined }] }, (d) => `Added ${d.join(", ")}.`));
  }

  function drawPlaces(body, ctx, data) {
    const rows = data.properties.filter((p) => p.owned || !p.experimental || ctx.exp);
    body.innerHTML = card({ title: "Garages & properties", sub: "Each garage you own adds parking spots for your cars.",
      body: `<div class="list-tools"><button class="btn sm ghost" id="gp-all">Select every one</button></div>
        <div class="picklist tall">${rows.map((p) => pickRow({ value: p.id, label: p.label, owned: p.owned, attrs: "data-prop",
          sub: `${esc(cap(p.kind))}${p.owned ? ` · ${p.free} of ${p.spots} spots free` : ""}`, tag: p.owned ? badge("Owned", "ok") : p.experimental ? expBadge() : "" })).join("")}</div>
        ${rows.length < data.properties.length ? `<p class="list-meta">${data.properties.length - rows.length} experimental places hidden while Experimental is off.</p>` : ""}`,
      foot: `<button class="btn primary" id="gp-go">${icon("plus")}Get ticked places</button>` });
    $("#gp-all", body).onclick = () => tickAll(body, "[data-prop]");
    onPress($("#gp-go", body), async () => {
      const ids = ticked(body, "[data-prop]");
      if (!ids.length) { toast("Tick a place first.", "info"); return; }
      await garageEdit(ctx, { action: "properties", ids }, (d) => `Got ${d.join(", ")}.`);
    });
  }

  function drawEditions(body, ctx, data) {
    const rows = data.editions.filter((e) => e.owned || !e.experimental || ctx.exp);
    body.innerHTML = card({ title: "Edition cars", sub: "Cars that come with a game edition. They're written as waiting for delivery: visit a garage in game to take them.",
      body: `<div class="picklist">${rows.map((e) => pickRow({ value: e.key, label: e.label, sub: esc(e.edition), owned: e.owned, attrs: "data-ed", tag: e.owned ? badge("Have", "ok") : e.experimental ? expBadge() : "" })).join("")
        || emptyState({ ic: "car", title: "No edition cars to show" })}</div>
        ${rows.length < data.editions.length ? `<p class="list-meta">${data.editions.length - rows.length} experimental cars hidden while Experimental is off.</p>` : ""}`,
      foot: `<button class="btn primary" id="ge-go">${icon("plus")}Add ticked cars</button>` });
    onPress($("#ge-go", body), async () => {
      const keys = ticked(body, "[data-ed]");
      if (!keys.length) { toast("Tick a car first.", "info"); return; }
      await garageEdit(ctx, { action: "edition", keys }, (d) => `Added ${d.join(", ")}. Visit a garage in game to take delivery.`);
    });
  }

  async function editCar(ctx, data, car) {
    const exp = ctx.exp;
    const cond = car.condition;
    await dialog({ title: car.label, intro: esc(car.where), body: `
      <div class="field"><label for="ec-plate">Plate</label><input class="input" id="ec-plate" maxlength="8" value="${esc(car.plate)}" ${car.editable ? "" : "disabled"}>
        <span class="help">${car.editable ? "Up to 3 letters or numbers each side of the state emblem, or one block of 7 or 8." : "This car's record can't be changed, so its plate stays."}</span></div>
      <div class="field"><label for="ec-trunk">Trunk</label><select class="input" id="ec-trunk"><option value="">${car.trunk ? `Keep ${car.trunk} slots` : "Keep as is (no trunk row)"}</option>
        ${data.trunkSizes.filter((n) => n !== car.trunk).map((n) => `<option value="${n}">${n} slots</option>`).join("")}</select></div>
      ${car.trackers.length ? `<label class="check" style="margin-bottom:14px"><input type="checkbox" id="ec-untrack" ${car.editable ? "checked" : "disabled"}> Take out the ${esc(car.trackers.join(" and "))} tracker so mod shops take the car</label>` : ""}
      ${exp ? `<div class="divider"></div><div class="row" style="margin-bottom:12px">${expBadge()}<span class="small faint">Not yet confirmed on a console</span></div>
        ${cond ? `<div class="field"><span class="label">Condition</span><span class="help">Fuel ${cond.fuel == null ? "unknown" : Math.round(cond.fuel * 100) + "%"} · dirt ${cond.dirt == null ? "unknown" : esc(cond.dirt)} · ${cond.damaged ? "damaged" : "no damage"}${car.repairCost ? ` · repair bill ${money(car.repairCost)}` : ""}</span>
          <div class="row">${["repair", "refuel", "clean"].map((k) => `<label class="check"><input type="checkbox" data-cond="${k}"> ${cap(k)}</label>`).join("")}</div></div>` : ""}
        <div class="field"><label for="ec-paint">Paint finish</label><select class="input" id="ec-paint" ${car.editable ? "" : "disabled"}><option value="">Keep ${esc(car.paint || "the factory paint")}</option>
          ${data.paintFinishes.map((f) => `<option value="${esc(f.item)}">${esc(f.name)}</option>`).join("")}</select></div>`
        : `<p class="small faint">Paint finishes, repair/refuel/clean and the car part editor are experimental. Turn on Experimental to use them.</p>`}`,
      actions: [
        ...(exp && car.editable ? [{ label: "Change parts…", kind: "ghost", icon: "settings", run: async (box, close) => { close(); carEditor(ctx, car); return false; } }] : []),
        { label: "Cancel", kind: "ghost", value: null },
        { label: "Save changes", kind: "primary", run: async (box, close) => {
          const edit = { guid: car.guid };
          const plate = $("#ec-plate", box).value.trim();
          if (car.editable && plate && plate.replace(/\s+/g, " ") !== (car.plate || "").replace(/\s+/g, " ")) edit.plate = plate;
          const trunk = $("#ec-trunk", box).value;
          if (trunk) edit.trunk = Number(trunk);
          const un = $("#ec-untrack", box);
          if (un && un.checked && !un.disabled) edit.untrack = true;
          const paint = $("#ec-paint", box);
          if (paint && paint.value) edit.paint = paint.value;
          const c = Object.fromEntries($$("[data-cond]:checked", box).map((x) => [x.dataset.cond, true]));
          if (Object.keys(c).length) edit.condition = c;
          if (Object.keys(edit).length === 1) { toast("Nothing changed.", "info"); return true; }
          const btn = $(".dialog-foot .btn.primary", box);
          const r = await press(btn, () => garageEdit(ctx, { action: "edit", edits: [edit] }, (d) => d.join("; ")));
          if (r) close(true);
          return false;
        } }] });
  }

  async function carEditor(ctx, car) {
    let parts;
    try { parts = await api("POST", "/api/save/garage/parts", { guid: car.guid }); } catch (e) { fail(e); return; }
    if (!parts.slots.length) { toast(parts.why || "STUMF has no part list for this model yet.", "info"); return; }
    await dialog({ title: `Parts · ${car.label}`, intro: "Each slot holds one part. Parts the shop sells are registered as bought.", wide: true,
      body: `<div class="grid-2">${parts.slots.map((s) => `<div class="field"><label>${esc(s.label)}</label><select class="input" data-slot="${esc(s.slot)}">
        ${s.nullable || !s.current ? `<option value="" ${s.current ? "" : "selected"}>${s.current ? "Stock (remove)" : "Stock"}</option>` : ""}
        ${s.options.map((o) => `<option value="${esc(o.part)}" ${o.part === s.current ? "selected" : ""}>${esc(o.label)}</option>`).join("")}</select></div>`).join("")}</div>`,
      actions: [{ label: "Cancel", kind: "ghost" }, { label: "Fit parts", kind: "primary", run: async (box, close) => {
        const mods = {};
        $$("[data-slot]", box).forEach((sel) => { const was = parts.slots.find((s) => s.slot === sel.dataset.slot).current || ""; if (sel.value !== was) mods[sel.dataset.slot] = sel.value || null; });
        if (!Object.keys(mods).length) { toast("No part changed.", "info"); return true; }
        const r = await press($(".dialog-foot .btn.primary", box), () => garageEdit(ctx, { action: "edit", edits: [{ guid: car.guid, mods }] }, (d) => d.length > 3 ? `Fitted ${d.length} parts.` : d.join("; ")));
        if (r) close(true);
        return false;
      } }] });
  }
})();
