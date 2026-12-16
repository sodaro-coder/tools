/* STUMF's Mods: Weapons. Guns, legendary weapons, finishes, ammo types, consumables, weapon parts and variants and
   the weapons compendium, for Lucia and Jason. Experimental items only show while Experimental is on. */
"use strict";
(function () {
  const ui = { who: 0, tab: "guns", q: "", gun: "" };
  const TABS = [["guns", "Guns"], ["legendary", "Legendary"], ["finishes", "Finishes"], ["ammo", "Ammo types"], ["consumables", "Consumables"], ["parts", "Parts"], ["variants", "Variants"]];

  defineArea({
    id: "arsenal", label: "Weapons", group: "Money & items", icon: "gun",
    about: "Guns, legendary weapons, finishes, ammo types, consumables, parts and variants.",
    exp: "guns and variants only seen in edited saves, parts and camos on any gun, and more variants than the game keeps",
    async render(host, ctx) {
      const needGear = ui.tab === "parts" || ui.tab === "variants";
      const [data, gear] = await Promise.all([ctx.get("/api/save/arsenal"), needGear ? ctx.get("/api/save/gear") : Promise.resolve(null)]);
      const people = data.characters;
      if (!people.some((c) => c.index === ui.who)) ui.who = people[0] ? people[0].index : 0;
      const c = people.find((x) => x.index === ui.who) || {};
      host.innerHTML = `
        <div class="row spread" style="margin-bottom:16px">${seg("who", people.map((p) => [p.index, p.name]), ui.who, "Character")}
          ${c.error ? "" : `<span class="small faint">${esc(c.name)} carries ${plural(c.items, "item")}</span>`}</div>
        <div class="tabs" role="tablist">${TABS.map(([id, l]) => `<button role="tab" data-tab="${id}" aria-selected="${ui.tab === id}">${l}</button>`).join("")}</div>
        <div id="ar-body"></div>`;
      bindSeg(host, "who", (v) => { ui.who = Number(v); ui.gun = ""; ctx.reload(); });
      $$("[data-tab]", host).forEach((b) => b.onclick = () => { ui.tab = b.dataset.tab; ui.q = ""; ctx.reload(); });
      const body = $("#ar-body", host);
      if (c.error && !needGear && ui.tab !== "consumables") { body.innerHTML = card({ body: emptyState({ ic: "alert", title: `${c.name}'s weapons can't be read`, text: esc(c.error) }) }); return; }
      const draw = { guns: drawGuns, legendary: drawLegendary, finishes: drawFinishes, ammo: drawAmmo, consumables: drawConsumables, parts: drawParts, variants: drawVariants }[ui.tab];
      await draw(body, ctx, c, data, gear);
    },
  });

  /* A searchable list of tick boxes with "select all" and one action. rows: [{value, label, sub, owned, off, exp, gold, tag}] */
  function pickCard(body, ctx, { title, sub, rows, action, empty, foot = "", tagFor, run, search = true }) {
    const visible = rows.filter((r) => !r.exp || ctx.exp);
    const hidden = rows.length - visible.length;
    body.innerHTML = card({ title, sub, badges: badge(`${visible.filter((r) => r.owned).length} of ${visible.length} owned`),
      body: `${search ? `<div class="list-tools">${searchBox("pk-q", "Filter this list", ui.q)}<button class="btn sm ghost" id="pk-all">Select all</button><button class="btn sm ghost" id="pk-none">Clear</button></div>` : ""}
        <div class="picklist tall" id="pk-list"></div><div class="list-meta" id="pk-meta"></div>`,
      foot: `<button class="btn primary" id="pk-go" disabled>${icon("plus")}${esc(action)}</button><span class="hint" id="pk-n">Tick what you want to add.</span>${foot}` });
    const list = $("#pk-list", body), go = $("#pk-go", body), n = $("#pk-n", body);
    const picked = new Set();
    const count = () => { go.disabled = !picked.size; n.textContent = picked.size ? `${plural(picked.size, "item")} ticked.` : "Tick what you want to add."; };
    const drawList = () => {
      const q = ui.q.toLowerCase();
      const shown = visible.filter((r) => !q || `${r.label} ${r.sub || ""}`.toLowerCase().includes(q));
      list.innerHTML = shown.length ? shown.map((r) => pickRow({ value: r.value, label: r.label, sub: r.sub, owned: r.owned, off: r.off, gold: r.gold, checked: picked.has(r.value), attrs: "data-pk",
        tag: r.owned ? badge("Owned", "ok") : r.exp ? expBadge() : r.tag || "" })).join("")
        : emptyState({ ic: "search", title: q ? "Nothing matches" : empty || "Nothing to show" });
      $$("[data-pk]", list).forEach((x) => x.onchange = () => { x.checked ? picked.add(x.value) : picked.delete(x.value); count(); });
      $("#pk-meta", body).textContent = `${shown.length} shown${hidden ? ` · ${hidden} experimental ${hidden === 1 ? "item is" : "items are"} hidden while Experimental is off` : ""}`;
    };
    drawList();
    if (search) {
      $("#pk-q", body).oninput = debounce((e) => { ui.q = e.target.value; drawList(); }, 120);
      $("#pk-all", body).onclick = () => { $$("[data-pk]:not(:disabled)", list).forEach((x) => { x.checked = true; picked.add(x.value); }); count(); };
      $("#pk-none", body).onclick = () => { picked.clear(); $$("[data-pk]", list).forEach((x) => { if (!x.disabled) x.checked = false; }); count(); };
    }
    onPress(go, () => run([...picked]));
    count();
  }
  const added = (r) => !r.added || !r.added.length ? "Nothing new to add." : r.added.length > 3 ? `Added ${r.added.length} items: ${r.added.slice(0, 3).join(", ")} and more.` : `Added ${r.added.join(", ")}.`;
  const arsenalEdit = (ctx, kind, items) => ctx.edit("/api/save/arsenal", { character: ui.who, kind, items }, added);

  function drawGuns(body, ctx, c) {
    pickCard(body, ctx, { title: "Guns", sub: "Added guns go where the game keeps owned guns you aren't carrying (your car's trunk or the weapon locker), with their default parts. Add their ammo type too.",
      action: "Add ticked guns", rows: c.guns.map((g) => ({ value: g.spec, label: g.label, owned: g.owned, off: !c.hasContainer, exp: g.experimental && !g.owned,
        sub: g.thrown ? "Thrown, comes with its ammo" : g.parts ? `${g.parts} default parts` : "Melee" })),
      run: (items) => arsenalEdit(ctx, "guns", items) });
    if (!c.hasContainer) body.insertAdjacentHTML("afterbegin", note("This save has no place for owned guns yet, so guns can't be added. Play a little further first.", "warn") + '<div class="mt-s"></div>');
  }
  function drawLegendary(body, ctx, c) {
    pickCard(body, ctx, { title: "Legendary weapons", sub: "Added as the finish in use on their gun. The gun is added first when you don't have it.", action: "Add ticked legendaries",
      rows: c.legendary.map((l) => ({ value: l.kit, label: l.label, gold: !l.held, owned: l.held, off: !l.addable && !l.held, exp: l.experimental && !l.held,
        sub: `${esc(l.gun)}${l.gunOwned ? "" : l.addable ? ", gun added too" : ", get the gun in game first"}${l.edition ? ", edition" : ""}` })),
      run: (items) => arsenalEdit(ctx, "legendary", items) });
  }
  function drawFinishes(body, ctx, c) {
    if (!c.finishes.length) { body.innerHTML = card({ title: "Finishes", body: emptyState({ ic: "gun", title: "No finishes to add yet", text: "Finishes are offered for guns you own. Add guns first, then come back." , action: `<button class="btn" id="to-guns">Go to Guns</button>` }) }); $("#to-guns", body).onclick = () => { ui.tab = "guns"; ctx.reload(); }; return; }
    pickCard(body, ctx, { title: "Finishes for guns you own", action: "Add ticked finishes",
      rows: c.finishes.map((f) => ({ value: f.kit, label: f.label, sub: esc(f.gun), owned: f.held, exp: !f.gameWritten && !f.held })),
      run: (items) => arsenalEdit(ctx, "finishes", items) });
  }
  function drawAmmo(body, ctx, c) {
    pickCard(body, ctx, { title: "Ammo types", sub: "Adds the ammo type with a full load. To change how much ammo you carry, use Ammo & items.", action: "Add ticked ammo", search: false,
      rows: c.ammo.map((a) => ({ value: a.type, label: a.label, owned: a.owned, sub: `Full load ${a.full}${a.tier !== "standard" ? `, ${esc(a.tier)}` : ""}` })),
      run: (items) => arsenalEdit(ctx, "ammo", items) });
  }
  function drawConsumables(body, ctx, c, data) {
    const cons = (data.consumables || []).find((x) => x.index === ui.who);
    if (!cons || cons.error) { body.innerHTML = card({ title: "Consumables", body: emptyState({ ic: "alert", title: "Consumables can't be read", text: esc(cons ? cons.error : "") }) }); return; }
    const rows = cons.items.filter((i) => !i.experimental || ctx.exp);
    body.innerHTML = card({ title: "Consumables", sub: "Set how many of each item you carry, up to the game's own maximum.",
      body: `<div class="table-wrap"><table class="data"><thead><tr><th>Item</th><th class="right">Carried</th><th class="right">Most</th></tr></thead><tbody>
        ${rows.map((i) => `<tr><td><span class="cell-name">${esc(i.label)}</span> ${i.experimental ? expBadge() : ""}</td>
          <td class="right"><input class="input num w-s" inputmode="numeric" value="${i.count}" data-key="${esc(i.key)}" data-was="${i.count}" aria-label="${esc(i.label)} count"></td>
          <td class="right num faint">${i.max}</td></tr>`).join("")}</tbody></table></div>`,
      foot: `<button class="btn primary" id="cs-save" disabled>Save counts</button><button class="btn" id="cs-max">Fill every item</button><span class="hint" id="cs-n"></span>` });
    const inputs = $$("[data-key]", body), saveBtn = $("#cs-save", body);
    const dirty = () => inputs.filter((i) => i.value.trim() !== i.dataset.was);
    inputs.forEach((i) => i.oninput = () => { i.classList.toggle("changed", i.value.trim() !== i.dataset.was); saveBtn.disabled = !dirty().length; $("#cs-n", body).textContent = dirty().length ? `${plural(dirty().length, "count")} changed` : ""; });
    const send = (items, msg) => ctx.edit("/api/save/arsenal", { character: ui.who, kind: "consumables", items }, (r) => r.changed && r.changed.length ? `${msg}: ${r.changed.join(", ")}.` : "Nothing to change.");
    onPress(saveBtn, async () => {
      const items = {};
      for (const i of dirty()) { const v = wholeNumber(i.value); if (isNaN(v)) { toast("Counts are whole numbers.", "bad"); i.focus(); return; } items[i.dataset.key] = v; }
      await send(items, "Consumables");
    });
    onPress($("#cs-max", body), () => send(Object.fromEntries(rows.filter((i) => !i.experimental || ctx.exp).map((i) => [i.key, "max"])), "Filled"));
  }

  /* ---------- gear: parts, variants, compendium ---------- */
  const gearEdit = (ctx, payload, msg) => ctx.edit("/api/save/gear", { character: ui.who, experimental: ctx.exp, ...payload }, (r) => r.done && r.done.length ? msg(r) : "Nothing new to add.");
  function gearChar(body, gear) {
    const g = gear && gear.characters.find((x) => x.index === ui.who);
    if (!g || g.error) { body.innerHTML = card({ body: emptyState({ ic: "alert", title: "Weapon gear can't be read", text: esc(g ? g.error : "") }) }); return null; }
    return g;
  }
  async function drawParts(body, ctx, c, data, gear) {
    const g = gearChar(body, gear);
    if (!g) return;
    if (!g.guns.length) { body.innerHTML = card({ title: "Parts", body: emptyState({ ic: "gun", title: "No guns yet", text: "Add guns first, then fit parts to them here." }) }); return; }
    if (!g.guns.some((x) => x.gun === ui.gun)) ui.gun = (g.guns.find((x) => x.catalogue) || g.guns[0]).gun;
    body.innerHTML = card({ title: "Weapon parts", sub: "Parts go under the gun's standard kit, in their own slot. A slot keeps one fitted part, as the game does; the others stay owned. A camo replaces the gun's camo.",
      body: `<div class="field"><label for="gp-gun">Gun</label><select class="input" id="gp-gun">${g.guns.map((x) => `<option value="${x.gun}" ${x.gun === ui.gun ? "selected" : ""}>${esc(x.label)} · ${x.parts} parts, ${plural(x.kits, "variant")}${x.hasBase ? "" : " · no standard kit"}</option>`).join("")}</select></div>
        <div id="gp-detail">${loading("Loading parts…")}</div>` });
    $("#gp-gun", body).onchange = (e) => { ui.gun = e.target.value; drawParts(body, ctx, c, data, gear); };
    const box = $("#gp-detail", body);
    let d;
    try { d = await ctx.post("/api/save/gear/gun", { character: ui.who, gun: ui.gun }); }
    catch (e) { if (ctx.stale()) throw e; box.innerHTML = errorState(e, false); return; }
    if (!d.hasBase) { box.innerHTML = note("This gun has no standard kit in the save, so parts have nowhere to go.", "warn"); return; }
    const offers = (s) => s.offer.filter((o) => !o.experimental || ctx.exp);
    box.innerHTML = `<p class="small faint" style="margin-bottom:10px">Variants: ${d.kits.map((k) => `${esc(k.label)}${k.inUse ? " (in use)" : ""}`).join(", ")} · ${d.parts} of ${d.limits.partsPerKit} parts on the standard kit</p>
      <div class="picklist tall">${d.slots.map((s) => `<div class="pick-group">${esc(s.label)}${s.label === "Other" ? ` · slot ${esc(s.slot)}` : ""}</div>
        ${s.held.map((h) => `<div class="pick is-owned"><span class="pick-main"><span class="pick-name">${esc(h.label)}</span></span>${h.fitted ? badge("Fitted", "ok") : `<button class="btn sm" data-fit="${h.id}">Fit</button>`}</div>`).join("")}
        ${offers(s).map((o) => pickRow({ value: o.id, label: o.label, attrs: "data-part", tag: o.experimental ? expBadge() : "" })).join("")}
        ${!s.held.length && !offers(s).length ? `<div class="pick"><span class="pick-sub">Nothing to add here${s.offer.length ? " while Experimental is off" : ""}.</span></div>` : ""}`).join("")}</div>
      <div class="card-foot"><button class="btn primary" id="gp-add">${icon("plus")}Add ticked parts</button><label class="check"><input type="checkbox" id="gp-fit"> Fit them now</label></div>`;
    $$("[data-fit]", box).forEach((b) => onPress(b, () => gearEdit(ctx, { action: "fit", gun: ui.gun, id: b.dataset.fit }, (r) => `Fitted ${r.done.join(", ")}.`)));
    onPress($("#gp-add", box), async () => {
      const ids = ticked(box, "[data-part]");
      if (!ids.length) { toast("Tick a part first.", "info"); return; }
      await gearEdit(ctx, { action: "parts", gun: ui.gun, ids, fit: $("#gp-fit", box).checked }, (r) => `Added ${r.done.join(", ")}.`);
    });
  }
  function drawVariants(body, ctx, c, data, gear) {
    const g = gearChar(body, gear);
    if (!g) return;
    const comp = gear.compendium || {};
    pickCard(body, ctx, { title: "Weapon variants", sub: "A variant goes in the gun's case, not in use: pick it at the weapon locker. Standout weapons get their award recorded, as when the game hands them out.",
      action: "Add ticked variants",
      rows: g.variants.map((v) => ({ value: v.id, label: v.label, owned: v.held, off: !v.gunOwned, gold: v.standout && !v.held, exp: v.experimental && !v.held,
        sub: `${esc(v.gun)}${v.gunOwned ? "" : " · get the gun first"}${v.standout ? " · standout" : ""}${v.edition ? " · edition" : ""}${v.story ? " · story" : ""}` })),
      run: (ids) => gearEdit(ctx, { action: "variants", ids }, (r) => `Added ${r.done.join(", ")}${r.compendium && r.compendium.added ? `; ${r.compendium.added} new in the compendium` : ""}.`) });
    body.insertAdjacentHTML("beforeend", `<div class="mt"></div>${card({ title: "Weapons compendium", badges: comp.present ? badge(`${comp.listed} listed`) : badge("Not in this save"),
      sub: comp.present ? `Guns and variants you add are listed as discovered automatically. ${comp.missingSeen} entries the game lists elsewhere aren't in this save's compendium yet.` : "This save has no compendium section yet.",
      foot: comp.present ? `<button class="btn" id="gv-disc">Discover every weapon you own</button>` : "" })}`);
    const disc = $("#gv-disc", body);
    if (disc) onPress(disc, () => gearEdit(ctx, { action: "discover" }, (r) => `${plural(r.compendium.added, "weapon")} discovered${r.compendium.skipped ? `; ${r.compendium.skipped} left out (turn on Experimental to add them)` : ""}.`));
  }
})();
