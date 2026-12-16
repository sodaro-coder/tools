/* STUMF's Mods: Body shape. The body sliders players set for Lucia and Jason (chest, hips and butt, muscle, weight
   and more), grouped by body area, plus body codes to copy and paste and taking every slider out.
   GET /api/save/body; POST /api/save/body {action:"set", who, shape:{layer: amount|null}, experimental:true},
   {action:"code", who, code, experimental:true} or {action:"clear", who}. */
"use strict";
(function () {
  /* pend[who][layer] is a move not applied yet: an amount, or null for the build's own. */
  const ui = { who: "lucia", pend: { lucia: {}, jason: {} } };
  const fmt = (v) => v === null || v === undefined ? "Build's own" : `${v > 0 ? "+" : ""}${Number(v).toFixed(1)}`;
  const near = (steps, v) => steps.reduce((best, s, i) => Math.abs(s - v) < Math.abs(steps[best] - v) ? i : best, 0);
  const same = (a, b) => (a === null || a === undefined) ? (b === null || b === undefined) : (b !== null && b !== undefined && Math.abs(a - b) < 1e-6);

  defineArea({
    id: "body", label: "Body shape", group: "Looks", icon: "user",
    about: "Lucia's and Jason's body sliders, grouped by body area: chest, hips and butt, muscle, weight and more. Copy a body as a code or paste one in.",
    exp: "every body slider and body codes",
    async render(host, ctx) {
      const data = await ctx.get("/api/save/body");
      draw(host, ctx, data);
    },
  });

  function draw(host, ctx, data) {
    const exp = ctx.exp;
    const ch = data.characters.find((c) => c.key === ui.who) || data.characters[0];
    ui.who = ch.key;
    const pend = ui.pend[ch.key] || (ui.pend[ch.key] = {});
    const byLayer = Object.fromEntries(ch.controls.map((c) => [c.layer, c]));
    for (const layer of Object.keys(pend)) if (!byLayer[layer] || same(pend[layer], byLayer[layer].value)) delete pend[layer];
    const now = (c) => (c.layer in pend ? pend[c.layer] : c.value);
    const dis = exp && ch.available ? "" : "disabled";
    const groups = data.groups.filter((g) => ch.controls.some((c) => c.group === g.key));

    const row = (c) => {
      const v = now(c), own = v === null || v === undefined;
      const i = near(c.steps, own ? 0 : v);
      return `<div class="sl-row ${c.layer in pend ? "changed" : ""} ${own ? "own" : ""}" data-row="${c.layer}">
        <div class="sl-top"><span class="sl-name">${esc(c.label)}</span><span class="sl-val num" data-val>${esc(fmt(v))}</span></div>
        <div class="sl-ctl"><input type="range" min="0" max="${c.steps.length - 1}" step="1" value="${i}" data-sl="${c.layer}" aria-label="${esc(c.label)}" aria-valuetext="${esc(fmt(v))}" ${dis}>
          <label class="check small"><input type="checkbox" data-own="${c.layer}" ${own ? "checked" : ""} ${dis}> Build's own</label>
          <button class="link-btn" type="button" data-reset="${c.layer}" ${c.layer in pend ? "" : "hidden"}>Reset</button></div>
        <div class="sl-ends"><span>${esc(fmt(c.steps[0]))}</span><span>${c.value === null || c.value === undefined ? "Saved: build's own" : `Saved: ${esc(fmt(c.value))}`}</span><span>${esc(fmt(c.steps[c.steps.length - 1]))}</span></div></div>`;
    };

    host.innerHTML = `<div class="row between" style="margin-bottom:18px">${seg("who", data.characters.map((c) => [c.key, c.name]), ui.who, "Character")}
        ${ch.available ? `<div class="chips"><span class="chip">${ch.set} of ${ch.controls.length} sliders set</span><span class="chip">${plural(ch.records, "look")} hold the body</span></div>` : ""}</div>
      ${note("<b>Experimental.</b> Written the way players' tested body-slider saves hold it; not tested by STUMF on an Xbox. Load the save as the other character, then switch back, if the body doesn't change.", "warn", "flask")}
      <div class="mt"></div>
      ${!ch.available ? card({ body: emptyState({ ic: "user", title: `${ch.name}'s body can't be shaped in this save`, text: esc(ch.reason || "None of this character's looks holds a body yet.") }) })
        : `<div class="grid-wide r32">
        <div class="sl-groups">${groups.map((g) => {
          const list = ch.controls.filter((c) => c.group === g.key);
          const set = list.filter((c) => c.value !== null && c.value !== undefined).length;
          return card({ title: g.label, badges: badge(set ? `${set} of ${list.length} set` : `${list.length} sliders`, set ? "accent" : ""), body: `<div class="sl-list">${list.map(row).join("")}</div>` });
        }).join('<div class="mt"></div>')}</div>
        <div class="sticky">
          ${card({ title: "Your changes", cls: "accent", attrs: 'id="b-pending"', body: `<div id="b-plist"></div>`,
            foot: `<button class="btn primary" id="b-apply" ${dis}>${icon("tick")}Apply body shape</button><button class="btn ghost" id="b-discard">Discard</button>${exp ? "" : `<span class="hint">Turn on Experimental to change sliders.</span>`}` })}
          <div class="mt"></div>
          ${card({ title: "Body code", sub: `A code holds every slider ${esc(ch.name)} has set, so you can keep a body or share it. Pasting a code makes the body exactly the code's sliders.`,
            body: ch.code ? `<textarea class="input code" rows="3" readonly aria-label="${esc(ch.name)}'s body code" id="b-code">${esc(ch.code)}</textarea>` : `<p class="small faint">No sliders are set, so there's no code to copy yet.</p>`,
            foot: `<button class="btn" id="b-copy" ${ch.code ? "" : "disabled"}>${icon("copy")}Copy body code</button><button class="btn ghost" id="b-paste" ${dis}>${icon("upload")}Paste a body code</button>` })}
          <div class="mt"></div>
          ${card({ title: "Take every slider out", sub: `Puts ${esc(ch.name)} back to the build's own body in every look. You can undo it.`,
            foot: `<button class="btn danger" id="b-clear" ${ch.set ? "" : "disabled"}>${icon("trash")}Take every slider out</button>` })}
        </div></div>`}`;

    bindSeg(host, "who", (v) => { ui.who = v; draw(host, ctx, data); });
    if (!ch.available) return;

    const syncRow = (layer) => {
      const c = byLayer[layer], el = $(`[data-row="${layer}"]`, host), v = now(c), own = v === null || v === undefined;
      el.classList.toggle("changed", layer in pend);
      el.classList.toggle("own", own);
      $("[data-val]", el).textContent = fmt(v);
      const sl = $("[data-sl]", el);
      sl.setAttribute("aria-valuetext", fmt(v));
      if (!own) sl.value = near(c.steps, v);
      $("[data-own]", el).checked = own;
      $("[data-reset]", el).hidden = !(layer in pend);
    };
    const set = (layer, v) => {
      if (same(v, byLayer[layer].value)) delete pend[layer]; else pend[layer] = v;
      syncRow(layer);
      syncPending();
    };
    const syncPending = () => {
      const keys = Object.keys(pend);
      $("#b-plist", host).innerHTML = keys.length
        ? `<ul class="plain-list">${keys.map((k) => `<li><b>${esc(byLayer[k].label)}</b>: ${esc(fmt(byLayer[k].value))} → ${esc(fmt(pend[k]))}</li>`).join("")}</ul>`
        : `<p class="small faint">Move a slider to change ${esc(ch.name)}'s body. Nothing is written until you apply.</p>`;
      $("#b-apply", host).disabled = !exp || !keys.length;
      $("#b-discard", host).disabled = !keys.length;
      $("#b-apply", host).lastChild.textContent = keys.length ? `Apply ${plural(keys.length, "change")}` : "Apply body shape";
    };
    $$("[data-sl]", host).forEach((sl) => sl.oninput = () => { const c = byLayer[sl.dataset.sl]; set(c.layer, c.steps[Number(sl.value)]); });
    $$("[data-own]", host).forEach((box) => box.onchange = () => {
      const c = byLayer[box.dataset.own];
      set(c.layer, box.checked ? null : c.steps[Number($(`[data-sl="${c.layer}"]`, host).value)]);
    });
    $$("[data-reset]", host).forEach((b) => b.onclick = () => { delete pend[b.dataset.reset]; syncRow(b.dataset.reset); syncPending(); });
    syncPending();

    const edit = (body, msg) => ctx.edit("/api/save/body", { who: ch.key, ...body }, (r) => { ui.pend[ch.key] = {}; return msg(r); });
    onPress($("#b-apply", host), () => {
      const shape = { ...pend };
      if (!Object.keys(shape).length) { toast("Move a slider first.", "info"); return null; }
      return edit({ action: "set", shape, experimental: true }, () => `${ch.name}'s body: ${plural(Object.keys(shape).length, "slider")} changed.`);
    });
    $("#b-discard", host).onclick = () => { ui.pend[ch.key] = {}; draw(host, ctx, data); };
    onPress($("#b-copy", host), () => codeDialog(`${ch.name}'s body code`, "Paste it into STUMF's Mods on any save to give that character the same body sliders.", ch.code));
    onPress($("#b-paste", host), async () => {
      const code = await dialog({ title: `Paste a body code for ${ch.name}`, intro: "The body becomes exactly the code's sliders; every slider the code doesn't hold comes out.",
        body: `<textarea class="input code" id="b-in" rows="4" placeholder="STUMF-BODY1-…" aria-label="Body code" spellcheck="false"></textarea><p class="help" id="b-in-help">Codes start with STUMF-BODY1-.</p>`,
        actions: [{ label: "Cancel", kind: "ghost", value: null }, { label: "Apply code", kind: "primary", run: (box, close) => {
          const v = $("#b-in", box).value.trim();
          if (!/^STUMF-BODY1-\S+$/.test(v)) { $("#b-in-help", box).innerHTML = `<span class="bad-text">That isn't a body code. Body codes start with STUMF-BODY1-.</span>`; $("#b-in", box).focus(); return false; }
          close(v);
          return false;
        } }] });
      if (!code) return null;
      return edit({ action: "code", code, experimental: true }, () => `${ch.name}'s body now matches the code.`);
    });
    onPress($("#b-clear", host), async () => {
      if (!(await confirmBox(`Take every slider out of ${ch.name}'s body?`, `<p>${esc(ch.name)} goes back to the build's own body in every look that holds one. You can undo this.</p>`, "Take every slider out", { danger: true }))) return null;
      return edit({ action: "clear" }, () => `Every body slider taken out of ${ch.name}.`);
    });
  }
})();
