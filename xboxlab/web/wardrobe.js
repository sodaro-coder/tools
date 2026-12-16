/* STUMF's Mods: Wardrobe. Clothing and cosmetics, the barber, tattoos, saved outfits, and (from playas.js) playing as
   another character. */
"use strict";
(function () {
  const ui = { who: "lucia", tab: "items", kind: "clothing", q: "", tq: "" };
  const NAME = { lucia: "Lucia", jason: "Jason" };
  const BARBER = { style: "Hairstyle", colour: "Hair colour", story: "Story hairstyle", beard: "Beard", beardColour: "Beard colour", storyBeard: "Story beard", brows: "Brows", lashes: "Lashes" };
  const TABS = [["items", "Clothing & cosmetics"], ["barber", "Barber"], ["tattoos", "Tattoos"], ["outfits", "Saved outfits"], ["more", "Play as & more"]];

  const wardEdit = (ctx, payload, msg) => ctx.edit("/api/save/wardrobe", { who: ui.who, experimental: ctx.exp, ...payload }, msg);

  defineArea({
    id: "wardrobe", label: "Wardrobe", group: "Looks", icon: "shirt",
    about: "Clothes, make-up and phone looks, the barber, tattoos, saved outfits, and playing as another character.",
    exp: "items not seen in a game-written save, going past the game's item limit, playing as another character and taking off all clothes",
    async render(host, ctx) {
      const data = await ctx.get("/api/save/wardrobe");
      const ch = data.characters.find((c) => c.key === ui.who) || data.characters[0];
      ui.who = ch.key;
      const used = ch.error ? 0 : ch.outfits.filter((o) => o.state === "used" || o.state === "unknown").length;
      host.innerHTML = `<div class="row between" style="margin-bottom:18px">${seg("who", data.characters.map((c) => [c.key, NAME[c.key] || cap(c.key)]), ui.who, "Character")}
          ${ch.error ? "" : `<div class="chips"><span class="chip ${ch.items > ch.limit ? "warn" : ""}">${ch.items.toLocaleString()} of ${(ctx.exp ? ch.max : ch.limit).toLocaleString()} items</span>
            <span class="chip">${plural(ch.owned.clothing || 0, "garment")}</span><span class="chip">${plural(ch.tattoos.length, "tattoo")}</span><span class="chip">${used} of 10 outfits</span></div>`}</div>
        ${ch.error ? card({ body: emptyState({ ic: "alert", title: `${NAME[ch.key]}'s wardrobe can't be edited`, text: esc(ch.error) }) })
          : `<div class="tabs" role="tablist">${TABS.map(([id, l]) => `<button role="tab" data-tab="${id}" aria-selected="${ui.tab === id}">${l}</button>`).join("")}</div><div id="w-body"></div>`}`;
      bindSeg(host, "who", (v) => { ui.who = v; ui.q = ""; ui.tq = ""; ctx.reload(); });
      $$("[data-tab]", host).forEach((b) => b.onclick = () => { ui.tab = b.dataset.tab; ctx.reload(); });
      if (ch.error) return;
      const body = $("#w-body", host);
      if (ui.tab === "items") drawItems(body, ctx, data, ch);
      else if (ui.tab === "barber") drawBarber(body, ctx, ch);
      else if (ui.tab === "tattoos") drawTattoos(body, ctx, ch);
      else if (ui.tab === "outfits") drawOutfits(body, ctx, data, ch, used);
      else await drawMore(body, ctx);
    },
  });

  /* ---- clothing and cosmetics ---- */
  function drawItems(body, ctx, data, ch) {
    const kinds = Object.entries(data.kinds).filter(([k]) => ch.offered[k]);
    if (!kinds.some(([k]) => k === ui.kind)) ui.kind = kinds.length ? kinds[0][0] : "clothing";
    const kindName = (data.kinds[ui.kind] || "").toLowerCase();
    body.innerHTML = card({ title: "Clothing & cosmetics", sub: `Tick items to add to ${NAME[ui.who]}'s wardrobe, or tick owned ones to take them out.`,
      badges: badge(`${Object.values(ch.owned).reduce((a, b) => a + b, 0)} owned`),
      body: `<div class="list-tools"><select class="input auto" id="w-kind" aria-label="Kind of item">${kinds.map(([k, l]) => `<option value="${k}" ${k === ui.kind ? "selected" : ""}>${esc(l)} (${ch.offered[k]})</option>`).join("")}</select>
          ${searchBox("w-q", "Find by name, colour or id", ui.q)}</div>
        <div class="picklist tall" id="w-items">${loading("Searching…")}</div><div class="list-meta" id="w-count"></div>`,
      foot: `<button class="btn primary" id="w-add">${icon("plus")}Add ticked</button><button class="btn ghost" id="w-remove">${icon("trash")}Remove ticked</button>
        <span class="spacer"></span><button class="btn" id="w-unlock">${icon("bolt")}Add every ${esc(kindName)} item</button>` });
    let seq = 0;
    const draw = async () => {
      const mine = ++seq;
      let r;
      try { r = await ctx.post("/api/save/wardrobe/catalogue", { who: ui.who, kind: ui.kind, q: ui.q }); }
      catch (e) { if (mine === seq && !ctx.stale()) $("#w-items", body).innerHTML = errorState(e, false); return; }
      if (mine !== seq) return;
      const shown = r.items.filter((x) => x.owned || ctx.exp || x.tags.includes("game"));
      const hidden = r.items.length - shown.length;
      $("#w-items", body).innerHTML = shown.map((x) => {
        return `<label class="pick ${x.owned ? "is-owned" : ""} ${x.barber ? "is-off" : ""}"><input type="checkbox" value="${esc(x.id)}" data-item data-owned="${x.owned ? 1 : 0}" ${x.barber ? "disabled" : ""}>
          <span class="pick-main"><span class="pick-name">${esc(x.name || x.id)}</span><span class="pick-sub">${esc(x.cat || "")}${x.cat ? " · " : ""}<span class="mono">${esc(x.id)}</span>${x.barber ? " · change it in the Barber tab" : ""}</span></span>
          ${x.owned ? badge("Owned", "ok") : x.tags.includes("game") ? "" : badge(x.tags[0] || "untested", "warn")}</label>`;
      }).join("") || emptyState({ ic: "search", title: "Nothing matches", text: "Try another word or kind." });
      $("#w-count", body).textContent = `${r.total > r.items.length ? `Showing ${r.items.length} of ${r.total}: search to narrow it down.` : plural(r.total, "item") + "."}${hidden ? ` ${hidden} not seen in a game save hidden while Experimental is off.` : ""}`;
    };
    draw();
    $("#w-kind", body).onchange = (e) => { ui.kind = e.target.value; ctx.reload(); };
    $("#w-q", body).oninput = debounce((e) => { ui.q = e.target.value; draw(); }, 200);
    const pickedIds = (owned) => $$("[data-item]:checked:not(:disabled)", body).filter((x) => x.dataset.owned === (owned ? "1" : "0")).map((x) => x.value);
    onPress($("#w-add", body), async () => {
      const ids = pickedIds(false);
      if (!ids.length) { toast("Tick an item you don't own yet.", "info"); return; }
      await wardEdit(ctx, { action: "add", ids }, (r) => `Added ${r.added.length}.${r.skipped && r.skipped.length ? ` Left out: ${r.skipped.join("; ")}` : ""}`);
    });
    onPress($("#w-remove", body), async () => {
      const ids = pickedIds(true);
      if (!ids.length) { toast("Tick an item marked Owned to take it out.", "info"); return; }
      if (!await confirmBox(`Take ${plural(ids.length, "item")} out?`, `The ticked owned ${ids.length === 1 ? "item leaves" : "items leave"} ${NAME[ui.who]}'s wardrobe. Anything being worn is kept.`, "Remove", { danger: true })) return;
      await wardEdit(ctx, { action: "remove", ids }, (r) => `Removed ${r.removed.length}.${r.kept && r.kept.length ? ` Kept: ${r.kept.join("; ")}` : ""}`);
    });
    onPress($("#w-unlock", body), async () => {
      if (!await confirmBox(`Add every ${kindName} item?`, `Every ${esc(kindName)} item ${ctx.exp ? "STUMF knows" : "seen in a game-written save"} goes into ${NAME[ui.who]}'s wardrobe, up to the ${ctx.exp ? "experimental" : "game's"} item limit.`, "Add them all")) return;
      await wardEdit(ctx, { action: "unlock", kinds: [ui.kind] }, (r) => `Added ${r.added}${r.leftOut ? `, ${r.leftOut} left out to stay within the item limit` : ""}.`);
    });
  }

  /* ---- barber ---- */
  function drawBarber(body, ctx, ch) {
    const now = ["style", "colour", "beard"].filter((k) => ch.hair[k]).map((k) => `${BARBER[k]}: <b>${esc(ch.hair[k].name)}</b>`).join(" · ");
    body.innerHTML = `<div class="grid-wide">${card({ title: "Barber", sub: now || "No hair in the base look yet.",
      body: `<div class="grid-2">${Object.entries(ch.barberOptions).map(([k, opts]) => `<div class="field"><label for="wb-${k}">${BARBER[k] || cap(k)}</label><div class="row tight nowrap">
          <select class="input" id="wb-${k}" data-barber="${k}"><option value="">Choose…</option>${opts.map((o) => `<option value="${esc(o.id)}">${esc(o.name)}</option>`).join("")}</select>
          <button class="btn" data-barber-go="${k}">Apply</button></div></div>`).join("")}</div>`,
      foot: `<span class="hint">The barber keeps one row per slot: STUMF swaps it and changes the hair in every look that has hair. Story styles are worn as the game wears them.</span>` })}
      ${card({ title: "Repair looks", sub: "Fixes looks the game would refuse to draw: missing hair, a broken worn outfit pointer, or leftover rows.", body: "", foot: `<button class="btn" id="w-repair">${icon("restore")}Repair ${NAME[ui.who]}'s looks</button>` })}</div>`;
    $$("[data-barber-go]", body).forEach((b) => onPress(b, async () => {
      const kind = b.dataset.barberGo, item = $(`[data-barber="${kind}"]`, body).value;
      if (!item) { toast("Choose one first.", "info"); $(`[data-barber="${kind}"]`, body).focus(); return; }
      await wardEdit(ctx, { action: "barber", kind, item }, (r) => `${r.done} in ${plural(r.looks, "look")}.${r.notes && r.notes.length ? " " + r.notes.join(" ") : ""}`);
    }));
    onPress($("#w-repair", body), () => wardEdit(ctx, { action: "repair" }, (r) => (r.fixed && r.fixed.length ? r.fixed.join(" ") : "Nothing to change: the looks are fine.")));
  }

  /* ---- tattoos ---- */
  function drawTattoos(body, ctx, ch) {
    body.innerHTML = `<div class="grid-2">${card({ title: "Tattoos you have", sub: "Tick tattoos to remove.", badges: badge(`${ch.tattoos.length} of ${ch.tattoosOffered}`),
      body: `<div class="picklist">${ch.tattoos.map((t) => pickRow({ value: t.id, label: t.name, attrs: "data-tat-rm", tag: t.worn ? badge("Newest", "accent") : "" })).join("") || emptyState({ ic: "info", title: "No tattoos yet" })}</div>`,
      foot: `<button class="btn ghost" id="w-tat-rm" ${ch.tattoos.length ? "" : "disabled"}>${icon("trash")}Remove ticked</button>` })}
      ${card({ title: "Get a tattoo", sub: "Every tattoo the parlours sell. A tattoo is written as the game writes one, the newest one marked.",
        body: `<div class="list-tools">${searchBox("w-tq", "Find a tattoo", ui.tq)}</div><div class="picklist" id="w-tats">${loading()}</div><div class="list-meta" id="w-tcount"></div>`,
        foot: `<button class="btn primary" id="w-tat-add">${icon("plus")}Get ticked</button>` })}</div>`;
    let seq = 0;
    const draw = async () => {
      const mine = ++seq;
      let r;
      try { r = await ctx.post("/api/save/wardrobe/catalogue", { who: ui.who, kind: "tattoo", q: ui.tq }); }
      catch (e) { if (mine === seq && !ctx.stale()) $("#w-tats", body).innerHTML = errorState(e, false); return; }
      if (mine !== seq) return;
      const list = r.items.filter((x) => !x.owned && (ctx.exp || !x.tags.length || x.tags.includes("game")));
      $("#w-tats", body).innerHTML = list.map((x) => pickRow({ value: x.id, label: x.name || x.id, attrs: "data-tat-add", tag: x.tags.length && !x.tags.includes("game") ? badge(x.tags[0], "warn") : "" })).join("")
        || emptyState({ ic: "search", title: "Nothing matches" });
      $("#w-tcount", body).textContent = r.total > r.items.length ? `Showing ${r.items.length} of ${r.total}.` : "";
    };
    draw();
    $("#w-tq", body).oninput = debounce((e) => { ui.tq = e.target.value; draw(); }, 200);
    onPress($("#w-tat-add", body), async () => {
      const add = ticked(body, "[data-tat-add]");
      if (!add.length) { toast("Tick a tattoo first.", "info"); return; }
      await wardEdit(ctx, { action: "tattoos", add }, (r) => `Tattoos added: ${r.added.join(", ")}.`);
    });
    onPress($("#w-tat-rm", body), async () => {
      const remove = ticked(body, "[data-tat-rm]");
      if (!remove.length) { toast("Tick a tattoo you have.", "info"); return; }
      await wardEdit(ctx, { action: "tattoos", remove }, (r) => `Removed ${r.removed.join(", ")}.`);
    });
  }

  /* ---- saved outfits ---- */
  function drawOutfits(body, ctx, data, ch, used) {
    const presets = data.presets.filter((p) => p.who === (ui.who === "lucia" ? "L" : "J"));
    const desc = (o) => o.hidden ? "The game never lists this slot" : o.worn ? "Being worn now" : o.state === "empty" ? "Empty" : o.state === "leftover" ? "A name with no garments (free to use)" : plural(o.kits.length, "piece");
    body.innerHTML = `<div class="grid-wide r32">${card({ title: "Saved outfits", sub: "The 10 outfit slots in the game's wardrobe menu.", badges: badge(`${used} of 10 used`, used >= 10 ? "warn" : ""),
      body: `<div class="table-wrap"><table class="data"><tbody>${ch.outfits.map((o) => `<tr><td style="width:44px" class="num faint">${o.n}</td>
          <td><div class="cell-name">${esc(o.name || (o.state === "empty" ? "Empty slot" : "Outfit"))}</div><div class="cell-sub">${esc(desc(o))}</div></td>
          <td class="right"><div class="row tight end">${!o.hidden && !o.worn ? `<button class="btn sm" data-o-edit="${esc(o.slot)}">${icon("edit")}${o.state === "empty" || o.state === "leftover" ? "Fill" : "Edit"}</button>` : ""}
            ${o.kits.length ? `<button class="btn sm ghost" data-o-share="${esc(o.slot)}">${icon("share")}Share</button>` : ""}
            ${o.state !== "empty" && !o.worn ? `<button class="btn sm ghost" data-o-clear="${esc(o.slot)}" aria-label="Clear slot ${o.n}">${icon("trash")}</button>` : ""}</div></td></tr>`).join("")}</tbody></table></div>`,
      foot: `<button class="btn primary" id="w-new" ${used >= 10 ? "disabled" : ""}>${icon("plus")}New outfit…</button>${used >= 10 ? `<span class="hint">Every slot is used: clear one first.</span>` : ""}` })}
      <div class="stack">${card({ title: "Ready-made outfits", sub: "Outfits put together from garments the game has. Missing garments go into the wardrobe first.",
        body: presets.length ? `<div class="field"><label for="w-preset">Outfit</label><select class="input" id="w-preset">${presets.map((p) => `<option value="${p.i}">${esc(p.name)} (${p.kits} pieces)</option>`).join("")}</select></div>` : `<p class="small faint">None for ${NAME[ui.who]} yet.</p>`,
        foot: `<button class="btn" id="w-preset-go" ${presets.length ? "" : "disabled"}>${icon("plus")}Add outfit</button>` })}
      ${card({ title: "Add from a code", sub: "Paste an outfit code someone shared from STUMF's Mods.",
        body: `<div class="field"><label for="w-code">Outfit code</label><textarea class="input code" id="w-code" rows="2" placeholder="STUMF-OUT1-…"></textarea></div>`,
        foot: `<button class="btn" id="w-import">${icon("plus")}Add outfit</button>` })}</div></div>`;
    const outfit = (payload) => wardEdit(ctx, { action: "outfit", ...payload }, (r) => r.done + (r.addedPieces ? ` ${plural(r.addedPieces, "garment")} added to the wardrobe first.` : ""));
    onPress($("#w-preset-go", body), () => outfit({ do: "preset", preset: Number($("#w-preset", body).value) }));
    onPress($("#w-import", body), async () => {
      const code = $("#w-code", body).value.trim();
      if (!code) { toast("Paste an outfit code first.", "info"); $("#w-code", body).focus(); return; }
      await outfit({ do: "import", code });
    });
    $$("[data-o-clear]", body).forEach((b) => onPress(b, async () => {
      const o = ch.outfits.find((x) => x.slot === b.dataset.oClear);
      if (!await confirmBox(`Clear outfit slot ${o.n}?`, `${esc(o.name || "This outfit")} is taken off the outfit list. The garments stay in the wardrobe.`, "Clear slot", { danger: true })) return;
      await outfit({ do: "clear", slot: o.slot });
    }));
    $$("[data-o-share]", body).forEach((b) => onPress(b, async () => {
      const r = await api("POST", "/api/save/wardrobe", { who: ui.who, action: "outfit", do: "share", slot: b.dataset.oShare });
      codeDialog("Share this outfit", `Anyone with STUMF's Mods can add this outfit to ${NAME[ui.who]}'s saved outfits. Garments they lack go into the wardrobe first.`, r.code);
    }));
    $$("[data-o-edit]", body).forEach((b) => b.onclick = () => outfitEditor(ch.outfits.find((o) => o.slot === b.dataset.oEdit), outfit));
    const nw = $("#w-new", body);
    if (nw) nw.onclick = () => outfitEditor(null, outfit);
  }

  async function outfitEditor(slot, outfit) {
    let owned;
    try { owned = (await api("POST", "/api/save/wardrobe/wearable", { who: ui.who })).items; } catch (e) { fail(e); return; }
    const picked = new Map((slot ? slot.kits : []).map((k) => [k.id, k]));
    const pieces = [...owned, ...[...picked.values()].filter((k) => !owned.some((o) => o.id === k.id)).map((k) => ({ id: k.id, name: k.name, cat: "outfit piece" }))];
    await dialog({ title: slot && slot.kits.length ? `Outfit ${slot.n}` : "New outfit", wide: true,
      intro: "Tick the garments to wear together (up to 60). It's saved as “Outfit”, as the game names one you save.",
      body: `<div class="list-tools">${searchBox("oe-q", "Filter garments")}<span class="badge accent" id="oe-n"></span></div><div class="picklist tall" id="oe-list"></div>`,
      onMount: (box) => {
        const draw = () => {
          const q = $("#oe-q", box).value.toLowerCase();
          $("#oe-list", box).innerHTML = pieces.filter((p) => !q || `${p.name} ${p.cat}`.toLowerCase().includes(q))
            .map((p) => pickRow({ value: p.id, label: p.name || p.id, sub: esc(p.cat || ""), checked: picked.has(p.id) })).join("") || emptyState({ ic: "search", title: "No garment matches" });
          $$("#oe-list input", box).forEach((x) => x.onchange = () => { if (x.checked) picked.set(x.value, picked.get(x.value) || { id: x.value }); else picked.delete(x.value); count(); });
          count();
        };
        const count = () => { $("#oe-n", box).textContent = `${plural(picked.size, "piece")} ticked`; };
        draw();
        $("#oe-q", box).oninput = debounce(draw, 100);
      },
      actions: [{ label: "Cancel", kind: "ghost" }, { label: "Save outfit", kind: "primary", run: async (box, close) => {
        if (!picked.size) { toast("Tick at least one garment.", "info"); return false; }
        if (picked.size > 60) { toast("An outfit holds up to 60 pieces.", "info"); return false; }
        const r = await press($(".dialog-foot .btn.primary", box), () => outfit({ do: "save", slot: slot ? slot.slot : undefined, kits: [...picked.values()].map((k) => ({ id: k.id, state: k.state })) }));
        if (r) close(true);
        return false;
      } }] });
  }

  /* ---- play as, take everything off ---- */
  async function drawMore(body, ctx) {
    body.innerHTML = `<div class="grid-2"><div id="w-playas"></div><div id="w-undress"></div></div>`;
    await window.PlayAs.render($("#w-playas", body), $("#w-undress", body), ctx, ui.who);
  }
})();
