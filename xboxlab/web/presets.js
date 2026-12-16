/* STUMF's Mods: Presets. One-click loadouts (money, guns, ammo) and making your own.
   GET /api/presets; POST /api/presets/apply {id}, /save {preset}, /capture {name}, /delete {id}. */
"use strict";
(function () {
  const ACCOUNTS = [["cash", "Wallet cash"], ["checking", "BuckMe checking"], ["savings", "Family Savings"], ["stash", "Safehouse stash"]];
  const ui = { who: "lucia", draft: null, name: "" };
  const blank = () => ({ lucia: { guns: [], ammo: [], refillAmmo: false }, jason: { guns: [], ammo: [], refillAmmo: false } });

  defineArea({
    id: "presets", label: "Presets", group: "Shortcuts", icon: "bolt",
    about: "One-click loadouts of money, guns and ammo. Make your own or save the loadout you have now.",
    exp: "presets that include guns not yet seen in a game-written save",
    async render(host, ctx) {
      const [list, arsenal] = await Promise.all([ctx.get("/api/presets"), ctx.get("/api/save/arsenal").catch((e) => { if (e instanceof Stale) throw e; return null; })]);
      const exp = ctx.exp;
      const presets = list.presets;
      const draft = ui.draft || (ui.draft = blank());
      host.innerHTML = `<div class="grid-wide r32">
        <div>${sectionTitle("Presets", "Each preset is one change: one undo takes it all back.", badge(`${presets.length}`))}
          <div class="stack">${presets.map((p) => card({ title: p.name, sub: p.description ? esc(p.description) : "",
            badges: `${p.builtin ? badge("Built in", "accent") : badge("Yours")}${p.experimental ? expBadge() : ""}`,
            body: `<ul class="plain-list">${p.summary.map((l) => `<li>${esc(l)}</li>`).join("")}</ul>`,
            foot: `<button class="btn primary" data-apply="${esc(p.id)}" ${p.experimental && !exp ? "disabled" : ""}>${icon("bolt")}Apply</button>
              ${p.builtin ? "" : `<button class="btn ghost" data-del="${esc(p.id)}">${icon("trash")}Delete</button>`}
              ${p.experimental && !exp ? `<span class="hint">Has experimental guns: turn on Experimental to apply it.</span>` : ""}` })).join("")}</div>
          <div class="mt"></div>${note("<b>Presets only add or top up.</b> Money is raised to the preset's amount (never lowered) and capped at what your save can hold; ammo is topped up to a full load. A step your save can't take yet is skipped and listed.")}</div>
        <div>${sectionTitle("Make a preset", "Kept on this PC only.")}
          ${card({ title: "Save what this save has", sub: "Captures this save's guns, ammo types and money for both characters.",
            body: `<div class="field"><label for="p-name">Preset name</label><input class="input" id="p-name" maxlength="60" placeholder="My loadout" value="${esc(ui.name)}"></div>`,
            foot: `<button class="btn" id="p-capture">${icon("download")}Save this loadout</button>` })}
          <div class="mt-s"></div>
          ${card({ title: "Build one by hand", sub: "Uses the name above. Leave a money box empty to leave that account alone.",
            body: `${seg("pw", [["lucia", "Lucia"], ["jason", "Jason"]], ui.who, "Character")}<div id="p-form" class="mt-s"></div>`,
            foot: `<button class="btn primary" id="p-save">${icon("plus")}Save preset</button><button class="btn ghost" id="p-reset">Start over</button>` })}</div></div>`;

      const drawForm = () => {
        const d = draft[ui.who];
        const ch = arsenal && arsenal.characters.find((c) => c.name.toLowerCase() === ui.who);
        const guns = ch && !ch.error ? ch.guns.filter((g) => exp || !g.experimental) : [];
        $("#p-form", host).innerHTML = `<div class="grid-2">${ACCOUNTS.map(([k, label]) => `<div class="field"><label for="pm-${k}">${label}</label>
            <input class="input num" id="pm-${k}" data-pmoney="${k}" placeholder="Empty, an amount or max" value="${esc(d[k] ?? "")}"></div>`).join("")}</div>
          <label class="check" style="margin:4px 0 12px"><input type="checkbox" id="p-refill" ${d.refillAmmo ? "checked" : ""}> Top up the ammo already carried to a full load</label>
          ${ch && !ch.error ? `<div class="field"><span class="label">Guns</span><div class="list-tools"><button class="btn sm ghost" id="p-allg">Tick every gun</button><button class="btn sm ghost" id="p-nog">Clear</button></div>
              <div class="picklist">${guns.map((g) => pickRow({ value: g.spec, label: g.label, attrs: "data-pgun", checked: d.guns.includes(g.spec), tag: g.experimental ? expBadge() : "" })).join("")}</div></div>
            <div class="field"><span class="label">Ammo types</span><div class="chips">${ch.ammo.map((a) => `<button type="button" class="chip" data-pammo="${esc(a.type)}" aria-pressed="${d.ammo.includes(a.type)}">${esc(a.label)}</button>`).join("")}</div></div>`
            : `<p class="small faint">Guns and ammo for ${cap(ui.who)} can't be read from this save, so only money goes in.</p>`}`;
        $$("[data-pmoney]", host).forEach((i) => i.oninput = () => {
          const v = i.value.trim().toLowerCase(), n = v.replace(/[^\d]/g, "");
          d[i.dataset.pmoney] = v === "max" ? "max" : n ? Number(n) : null;
        });
        $("#p-refill", host).onchange = (e) => { d.refillAmmo = e.target.checked; };
        const syncGuns = () => { d.guns = ticked(host, "[data-pgun]"); };
        $$("[data-pgun]", host).forEach((x) => x.onchange = syncGuns);
        const all = $("#p-allg", host);
        if (all) { all.onclick = () => { tickAll(host, "[data-pgun]"); syncGuns(); }; $("#p-nog", host).onclick = () => { tickAll(host, "[data-pgun]", false); syncGuns(); }; }
        $$("[data-pammo]", host).forEach((b) => b.onclick = () => {
          const t = b.dataset.pammo;
          d.ammo = d.ammo.includes(t) ? d.ammo.filter((x) => x !== t) : [...d.ammo, t];
          b.setAttribute("aria-pressed", d.ammo.includes(t));
        });
      };
      drawForm();
      bindSeg(host, "pw", (v) => { ui.who = v; $$("[data-seg-pw]", host).forEach((b) => b.setAttribute("aria-pressed", b.dataset.segPw === v)); drawForm(); });
      $("#p-name", host).oninput = (e) => { ui.name = e.target.value; };
      $("#p-reset", host).onclick = () => { ui.draft = blank(); ctx.reload(); };

      $$("[data-apply]", host).forEach((b) => onPress(b, async () => {
        const p = presets.find((x) => x.id === b.dataset.apply);
        if (!await confirmBox(`Apply “${p.name}”?`, `<ul class="plain-list">${p.summary.map((l) => `<li>${esc(l)}</li>`).join("")}</ul><p class="small faint mt-s">It's one change in your history, so one undo takes it all back.</p>`, "Apply preset")) return;
        let skipped = [];
        await ctx.edit("/api/presets/apply", { id: p.id }, (r) => {
          skipped = r.skipped || [];
          return r.changed ? `${p.name}: ${plural(r.done.length, "step")} done${skipped.length ? `, ${skipped.length} skipped` : ""}.` : "Nothing to change: your save already has everything in this preset.";
        });
        if (skipped.length) toast(`Skipped: ${skipped.join("; ")}`, "info", { sticky: true });
      }));
      $$("[data-del]", host).forEach((b) => onPress(b, async () => {
        const p = presets.find((x) => x.id === b.dataset.del);
        if (!await confirmBox(`Delete “${p.name}”?`, "It's removed from this PC. Saves you already changed with it keep their changes.", "Delete", { danger: true })) return;
        await api("POST", "/api/presets/delete", { id: p.id });
        toast("Preset deleted.");
        ctx.reload();
      }));
      onPress($("#p-capture", host), async () => {
        const r = await api("POST", "/api/presets/capture", { name: ui.name.trim() || "My loadout" });
        toast(`Saved “${r.saved.name}”.`);
        ctx.reload();
      });
      onPress($("#p-save", host), async () => {
        const name = ui.name.trim();
        if (!name) { toast("Give the preset a name first.", "info"); $("#p-name", host).focus(); return; }
        const characters = {};
        let any = false;
        for (const [key, d] of Object.entries(draft)) {
          const entry = { guns: d.guns, ammo: d.ammo, refillAmmo: d.refillAmmo };
          ACCOUNTS.forEach(([k]) => { if (d[k] !== null && d[k] !== undefined && d[k] !== "") entry[k] = d[k]; });
          if (entry.guns.length || entry.ammo.length || entry.refillAmmo || ACCOUNTS.some(([k]) => k in entry)) any = true;
          characters[key] = entry;
        }
        if (!any) { toast("Add some money, a gun or an ammo type first.", "info"); return; }
        const r = await api("POST", "/api/presets/save", { preset: { name, characters } });
        ui.draft = null;
        toast(`Saved “${r.saved.name}”.`);
        ctx.reload();
      });
    },
  });
})();
