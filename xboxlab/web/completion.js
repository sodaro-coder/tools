/* STUMF's Mods: Completion. The game's 100% checklist, each activity it counts, story fixes and missed events,
   gang hideout watches, and teleport. Everything goes through POST /api/save/completion {feature, options, experimental}. */
"use strict";
(function () {
  const ui = { tab: "checklist" };
  const TABS = [["checklist", "100% checklist"], ["activities", "Activities"], ["story", "Story fixes"], ["teleport", "Teleport"]];
  const pct = (v) => (v === null || v === undefined ? "–" : `${Number(v).toFixed(2)}%`);
  const num = (v) => (v === null || v === undefined ? "–" : String(v));
  const bar = (p) => `<div class="meter" style="min-width:80px"><i style="width:${Math.max(0, Math.min(100, Number(p) || 0))}%"></i></div>`;
  const table = (head, rows) => `<div class="table-wrap"><table class="data"><thead><tr>${head.map((h, i) => `<th class="${i ? "right" : ""}">${h}</th>`).join("")}</tr></thead><tbody>${rows.join("")}</tbody></table></div>`;
  const tr = (cells) => `<tr>${cells.map((c, i) => `<td class="${i ? "num right" : ""}">${c}</td>`).join("")}</tr>`;
  /* Checkbox row for choosing which parts a panel completes. items: [id, label, disabled, checked] */
  const checks = (name, items) => `<div class="chips" style="margin-top:12px">${items.map(([id, label, off, on]) => `<label class="check chip-check ${off ? "is-off" : ""}"><input type="checkbox" data-${name} value="${esc(id)}" ${on && !off ? "checked" : ""} ${off ? "disabled" : ""}> ${esc(label)}</label>`).join("")}</div>`;
  const picked = (root, name) => $$(`[data-${name}]:checked`, root).map((e) => e.value);
  const lbl = (id) => cap(String(id).replace(/[_-]+/g, " "));

  /* What each activity panel shows, and the options it sends. exp is whether Experimental is on. */
  const PANELS = {
    stunts: (f) => ({
      sub: `Unique stunts for the checklist: ${num(f.unique)} of ${f.forHundred}.`,
      body: table(["Kind", "In save", "Done"], f.kinds.map((k) => tr([esc(k.label), `${k.rows} of ${k.total}`, k.done]))) + checks("kinds", f.kinds.map((k) => [k.id, k.label, !k.rows, true])),
      opts: (root) => ({ kinds: picked(root, "kinds") }),
    }),
    hoops: (f) => ({
      sub: `Scored: ${num(f.scored)} (${f.forHundred} count for 100%).${f.eris ? " Eris's challenge done." : ""}`,
      body: table(["County", "In save", "Scored"], f.counties.map((c) => tr([esc(c.label), `${c.rows} of ${c.total}`, c.scored]))) + checks("counties", f.counties.map((c) => [c.id, c.label, !c.rows, true])),
      opts: (root) => ({ counties: picked(root, "counties") }),
    }),
    meditation: (f) => ({
      sub: `${f.done} of ${f.spots} spots meditated at (${f.rows} in this save). Counter ${num(f.counter)} of ${f.forHundred}.`,
      body: `<div class="field"><label for="c-med-who">Count the sessions for</label><select class="input auto" id="c-med-who"><option value="lucia">Lucia</option><option value="jason">Jason</option></select></div>`,
      opts: (root) => ({ character: $("#c-med-who", root).value }),
    }),
    arcade: (f) => ({ sub: `${f.games.filter((g) => g.started).length} of ${f.games.length} started. Starting them also unlocks their cheats.`,
      body: `<div class="chips">${f.games.map((g) => `<span class="chip">${g.started ? icon("tick") : ""}${esc(g.label)}</span>`).join("")}</div>` }),
    races: (f) => ({ sub: `${f.won} of ${f.races} races won (${f.rows} in this save). Counter ${num(f.counter)} of ${f.forHundred}.`,
      body: table(["Series", "Won"], f.groups.map((g) => tr([esc(g.label), `${num(g.won)} of ${g.size}`]))) }),
    racechallenges: (f) => ({ sub: `${f.challenges.filter((c) => c.medal >= 4).length} of ${f.challenges.length} at gold. Counter ${num(f.counter)} of ${f.forHundred}. Gold is taken to be medal 4.` }),
    ranges: (f) => ({ sub: `${f.gold} of ${f.courses} courses at gold (${f.rows} in this save). Gold medals ${num(f.counter)} of ${f.forHundred}.` }),
    pool: (f) => ({ sub: `${f.beaten} of ${f.venues} opponents beaten (${f.rows} in this save). Counter ${num(f.counter)} of ${f.forHundred}.` }),
    minigolf: (f) => ({ sub: f.courses.map((c) => `${esc(c.label)}: ${c.done ? "done" : c.row ? "not yet" : "not in this save"}`).join(" · ") }),
    drones: (f) => ({ sub: `${f.venues.filter((v) => v.found).length} of ${f.venues.length} venues found, routes ${num(f.counter)} of ${f.forHundred}. ${f.venues.filter((v) => !v.row).length} venues not in this save yet.` }),
    bret: (f) => ({ sub: `Target decks ${num(f.total)} of ${f.forHundred}.` }),
    challenges: (f, exp) => ({
      body: table(["Menu", "Done"], f.categories.map((c) => tr([esc(c.label), c.present ? `${c.done} of ${c.total}` : "not in this save"]))) + checks("cats", f.categories.map((c) => [c.id, c.label, !c.present, true])),
      opts: (root) => ({ categories: picked(root, "cats") }),
    }),
    compendium: (f, exp) => ({
      body: table(["Entries", "Listed", "To add"], f.types.map((t) => tr([`${esc(lbl(t.id))}${t.experimental ? " " + expBadge() : ""}`, t.listed, t.missing])))
        + checks("ctypes", f.types.map((t) => [t.id, lbl(t.id), t.experimental && !exp, !t.experimental])),
      opts: (root) => ({ types: picked(root, "ctypes") }),
    }),
    robberies: (f, exp) => ({
      body: table(["Line", "Fully robbed", "No map state"], f.lines.map((l) => tr([esc(lbl(l.id)), `${l.full} of ${l.locations}`, l.noEntry])))
        + checks("rlines", f.lines.map((l) => [l.id, lbl(l.id), false, true]))
        + `<div class="field mt-s"><label for="c-vaults">Vaults</label><select class="input auto" id="c-vaults"><option value="known">The five known vaults</option>${exp ? `<option value="likely">Every large bank (experimental)</option>` : ""}</select>
          <span class="help">Locations with no map state yet are left alone unless Experimental is on.</span></div>`,
      opts: (root) => ({ lines: picked(root, "rlines"), vaults: $("#c-vaults", root).value }),
    }),
    collectibles: (f, exp) => ({
      body: table(["Kind", "In table", "Found"], f.kinds.map((k) => tr([`${esc(lbl(k.id))}${k.experimental ? " " + expBadge() : ""}`, `${k.inTable} of ${k.total}`, k.found])))
        + checks("ckinds", f.kinds.map((k) => [k.id, lbl(k.id), k.experimental && !exp, !k.experimental]))
        + `<p class="small faint mt-s">The ${f.hideoutWatches} gang hideout watches are on the Story fixes tab. Card pickups stay on the map.</p>`,
      opts: (root) => ({ kinds: picked(root, "ckinds") }),
    }),
  };
  const STORY = {
    raul: { stuck: ["warn", "Stuck: Raul never calls Lucia after Heavy Lifting"], armed: ["ok", "Fixed: the call is waiting"], done: ["ok", "Raul's Plan is done"],
      not_reached: ["", "Not at this point of the story"], no_sign: ["", "No sign of the softlock"], unknown: ["", "Can't tell from this save"] },
    collab: { missed: ["warn", "Missed: chapter 3 ended before the post was read"], unopened: ["warn", "The post is waiting, unread"], opened: ["ok", "Read: the collab is offered"],
      done: ["ok", "Collab done"], not_reached: ["", "Not offered yet in this save"], unknown: ["", "Can't tell from this save"] },
  };
  const HIDE = { stuck: ["warn", "Stuck"], taken: ["ok", "Taken"], not_owned: ["", "Not in wardrobe"], worn: ["", "Worn"], no_watch_seen: ["", "Not seen yet"] };

  /* Send one completion edit; list anything the save doesn't hold yet. */
  async function complete(ctx, payload, label) {
    let gaps = [];
    const r = await ctx.edit("/api/save/completion", { ...payload, experimental: ctx.exp }, (res) => {
      gaps = [...(res.missing || []), ...(res.kept || [])];
      return res.done && res.done.length ? `${label}: ${res.done.join(", ")}` : "Nothing to change: that's already complete.";
    });
    if (r && gaps.length) {
      dialog({ title: "Done, with gaps", intro: "These aren't in this save yet, so they weren't changed. They fill in when you play that part.",
        body: `<ul class="plain-list">${gaps.map((m) => `<li>${esc(m)}</li>`).join("")}</ul>`, actions: [{ label: "OK", kind: "primary" }] });
    }
    return r;
  }

  defineArea({
    id: "completion", label: "Completion", group: "Progress", icon: "trophy",
    about: "The 100% checklist and every activity it counts, story softlock fixes, hideout watches and teleport.",
    exp: "story fixes, custom teleport positions and categories not yet confirmed on a console",
    async render(host, ctx) {
      const data = await ctx.get("/api/save/completion");
      const c = data.checklist, ch = data.chapter;
      host.innerHTML = `<div class="stats" style="margin-bottom:20px">
          <div class="stat"><span>Worked out</span><b>${c.available ? pct(c.computed) : "–"}</b></div>
          <div class="stat"><span>In the save</span><b>${c.available ? pct(c.stored) : "–"}</b></div>
          <div class="stat"><span>Story</span><b>${ch.known ? (ch.chapter ? `Chapter ${ch.chapter}` : "Not started") : "Unknown"}</b></div>
          <div class="stat"><span>Lines done</span><b>${c.available ? `${c.lines.filter((l) => Number(l.pct) >= 100).length} of ${c.lines.length}` : "–"}</b></div></div>
        <div class="tabs" role="tablist">${TABS.map(([id, l]) => `<button role="tab" data-tab="${id}" aria-selected="${ui.tab === id}">${l}</button>`).join("")}</div><div id="c-body"></div>
        <div class="mt"></div>${note("<b>Only what the save already holds is changed.</b> A stat, list entry or record the game hasn't written yet is never made up: STUMF lists it after the edit, and it fills in when you play that part. The save list's completion figure updates the next time the game saves.")}`;
      $$("[data-tab]", host).forEach((b) => b.onclick = () => { ui.tab = b.dataset.tab; ctx.reload(); });
      const body = $("#c-body", host);
      ({ checklist: drawChecklist, activities: drawActivities, story: drawStory, teleport: drawTeleport })[ui.tab](body, ctx, data);
    },
  });

  function drawChecklist(body, ctx, data) {
    const c = data.checklist, F = data.features;
    if (!c.available) { body.innerHTML = card({ body: emptyState({ ic: "trophy", title: "No checklist in this save yet", text: esc(c.reason || "Play on a little and save again in game. The activities and story tabs may still work.") }) }); return; }
    body.innerHTML = card({ title: "100% checklist", sub: "Worked out the way the game does: each line's share of its total, weighted and added up.",
      badges: badge(c.inStep ? "Save agrees" : "Save differs", c.inStep ? "ok" : "warn"),
      body: `<div class="table-wrap"><table class="data"><thead><tr><th>Line</th><th class="right">Weight</th><th class="right">Count</th><th>Done</th><th class="right">Adds</th><th></th></tr></thead><tbody>
        ${c.lines.map((l) => `<tr><td><div class="cell-name">${esc(cap(l.label.toLowerCase()))}</div><div class="cell-sub">${esc(l.page)}${l.hasRow ? "" : " · not in this save yet"}</div></td>
          <td class="num right">${l.weight}%</td><td class="num right">${l.total ? `${num(l.shown)} / ${l.total}${l.derived ? "*" : ""}` : "–"}</td>
          <td><div class="row tight nowrap">${bar(l.pct)}<span class="num small">${pct(l.pct)}</span></div></td>
          <td class="num right">${Number(l.contribution).toFixed(2)}</td>
          <td class="right">${l.feature && F[l.feature] ? `<button class="btn sm ghost" data-goto="${esc(l.feature)}">Open</button>` : ""}</td></tr>`).join("")}</tbody></table></div>
        <p class="small faint mt-s">* counted from the line's percentage. Lines with no editor here (story, gangs, sales and the like) change only by playing.</p>`,
      foot: `<button class="btn primary" id="c-all">${icon("bolt")}Complete every safe activity</button>
        <button class="btn ghost" id="c-overall" ${c.inStep ? "disabled" : ""}>Write the worked-out figure to the save</button>` });
    onPress($("#c-all", body), async () => {
      if (!await confirmBox("Complete every safe activity?", "Every activity on the Activities tab that's confirmed safe is completed as far as this save allows. Experimental ones are left alone unless Experimental is on.", "Complete them")) return;
      await complete(ctx, { feature: "all" }, "Completed");
    });
    onPress($("#c-overall", body), () => complete(ctx, { feature: "overall" }, "Overall figure"));
    $$("[data-goto]", body).forEach((b) => b.onclick = () => { ui.tab = "activities"; ui.focus = b.dataset.goto; ctx.reload(); });
  }

  function drawActivities(body, ctx, data) {
    const F = data.features, exp = ctx.exp;
    const keys = Object.keys(PANELS).filter((k) => F[k]);
    body.innerHTML = `<div class="grid-2">${keys.map((k) => {
      const f = F[k], off = f.available === false, locked = f.experimental && !exp;
      const p = off ? { sub: esc(f.reason || "Not in this save yet.") } : PANELS[k](f, exp);
      return card({ title: f.label, sub: p.sub || "", badges: f.experimental ? expBadge() : "", id: `c-panel-${k}`, attrs: `data-panel="${k}"`,
        body: p.body || "", foot: `<button class="btn" data-do="${k}" ${off || locked ? "disabled" : ""}>${icon("tick")}Complete ${esc(f.label.toLowerCase())}</button>${locked ? `<span class="hint">Turn on Experimental to use this.</span>` : ""}` });
    }).join("")}</div>`;
    $$("[data-do]", body).forEach((b) => onPress(b, async () => {
      const k = b.dataset.do, root = b.closest("[data-panel]"), p = PANELS[k](F[k], exp);
      await complete(ctx, { feature: k, options: p.opts ? p.opts(root) : {} }, F[k].label);
    }));
    if (ui.focus) {
      const el = $(`#c-panel-${ui.focus}`, body);
      ui.focus = null;
      if (el) { el.scrollIntoView({ block: "center" }); el.classList.add("flash"); }
    }
  }

  function drawStory(body, ctx, data) {
    const F = data.features, exp = ctx.exp;
    const pill = (k, f) => { const [tone, text] = (STORY[k] || {})[f.state] || ["", f.state]; return badge(text, tone); };
    const raul = F.raul, collab = F.collab, enc = F.encounters, hide = F.hideouts;
    const lockHint = `<span class="hint">Turn on Experimental to use this.</span>`;
    body.innerHTML = `<div class="grid-2">
      ${raul ? card({ title: raul.label, badges: `${raul.experimental ? expBadge() : ""}${pill("raul", raul)}`,
        sub: `When Raul never calls Lucia after Heavy Lifting, this gives her the call again.${raul.photoShoot === false ? " Photo/Shoot isn't done yet: guides say the call comes after it." : ""} After loading, play as Lucia and walk around for 2 to 3 minutes.`,
        foot: `<button class="btn" data-story="raul" ${raul.state === "stuck" && (exp || !raul.experimental) ? "" : "disabled"}>Give Lucia the call again</button>${raul.experimental && !exp ? lockHint : ""}` }) : ""}
      ${collab ? card({ title: collab.label, badges: `${collab.experimental ? expBadge() : ""}${pill("collab", collab)}`, sub: "Offers the collab post again when chapter 3 ended before it was read.",
        body: `<div class="field"><label for="c-collab-mode">How to offer it</label><select class="input auto" id="c-collab-mode"><option value="read">Mark the post read</option><option value="delivered">Mark it delivered and read</option></select></div>`,
        foot: `<button class="btn" data-story="collab" ${collab.canReoffer && (exp || !collab.experimental) ? "" : "disabled"}>Offer it again</button>` }) : ""}
      ${enc ? card({ title: enc.label, badges: `${enc.experimental ? expBadge() : ""}${enc.available ? badge(enc.blocked ? `${plural(enc.blocked, "record")} never expire` : "Nothing blocked", enc.blocked ? "warn" : "ok") : badge("Not in this save")}`,
        sub: "Lets a random encounter that's stuck as never-expiring come back.",
        foot: `<button class="btn" data-story="encounters" ${enc.blocked && (exp || !enc.experimental) ? "" : "disabled"}>Let him come back</button>${enc.experimental && !exp ? lockHint : ""}` }) : ""}
      ${hide ? card({ title: hide.label, badges: hide.experimental ? expBadge() : "", sub: "When a hideout's watch pickup won't let you take it, the watch is usually already in the wardrobe. Taking it out lets the pickup give it again.",
        body: `<div class="picklist">${(hide.hideouts || []).map((h) => { const [tone, text] = HIDE[h.state] || ["", h.state];
          return pickRow({ value: h.id, label: h.watch, sub: `${esc(cap(h.who))} · ${esc(lbl(h.id.replace(/^compound/, "")))}`, attrs: "data-hide", off: !(h.state === "stuck" && (exp || !hide.experimental)), tag: badge(text, tone) }); }).join("") || emptyState({ title: "No hideouts in this save" })}</div>`,
        foot: `<button class="btn" id="c-hide" ${(hide.hideouts || []).some((h) => h.state === "stuck") && (exp || !hide.experimental) ? "" : "disabled"}>Take the ticked watches out</button>${hide.experimental && !exp ? lockHint : ""}` }) : ""}
      </div>`;
    $$("[data-story]", body).forEach((b) => onPress(b, () => {
      const k = b.dataset.story;
      return complete(ctx, { feature: k, options: k === "collab" ? { mode: $("#c-collab-mode", body).value } : {} }, F[k].label);
    }));
    onPress($("#c-hide", body), async () => {
      const ids = ticked(body, "[data-hide]");
      if (!ids.length) { toast("Tick a stuck hideout first.", "info"); return; }
      await complete(ctx, { feature: "hideouts", options: { hideouts: ids } }, "Hideout watches");
    });
  }

  function drawTeleport(body, ctx, data) {
    const t = data.features.teleport, exp = ctx.exp;
    if (!t || !t.available) { body.innerHTML = card({ body: emptyState({ ic: "map", title: "Teleport isn't available", text: esc((t && t.reason) || "This save has no player position STUMF can read.") }) }); return; }
    const p = t.position;
    body.innerHTML = `<div class="grid-2">${card({ title: "Go to a save spot", sub: "Safe places the game itself saves at. The game puts you where the save says when it loads.",
      badges: t.character ? badge(cap(t.character), "accent") : "",
      body: `<dl class="kv"><dt>Now at</dt><dd class="mono">x ${p.x.toFixed(1)}, y ${p.y.toFixed(1)}, z ${p.z.toFixed(1)}</dd></dl>
        <div class="field mt-s"><label for="c-spot">Spot</label><select class="input" id="c-spot">${t.spots.map((s) => `<option value="${esc(s.id)}">${esc(s.label)}</option>`).join("")}</select></div>`,
      foot: `<button class="btn primary" id="c-tp">${icon("map")}Go there</button>` })}
      ${card({ title: "Custom position", badges: expBadge(), sub: "A spot in the air or under the map may leave you falling or stuck.",
        body: `<div class="grid-3">${["x", "y", "z"].map((a) => `<div class="field"><label for="c-${a}">${a.toUpperCase()}</label><input class="input num" id="c-${a}" inputmode="decimal" placeholder="${t.bounds[a][0]} to ${t.bounds[a][1]}" ${exp ? "" : "disabled"}></div>`).join("")}</div>`,
        foot: `<button class="btn" id="c-tp-custom" ${exp ? "" : "disabled"}>${icon("map")}Go to position</button>${exp ? "" : `<span class="hint">Turn on Experimental to use this.</span>`}` })}</div>`;
    onPress($("#c-tp", body), () => complete(ctx, { feature: "teleport", options: { spot: $("#c-spot", body).value } }, "Teleport"));
    onPress($("#c-tp-custom", body), async () => {
      const custom = {};
      for (const a of ["x", "y", "z"]) {
        const v = Number($(`#c-${a}`, body).value.trim().replace(",", "."));
        const [lo, hi] = t.bounds[a];
        if ($(`#c-${a}`, body).value.trim() === "" || !Number.isFinite(v) || v < lo || v > hi) { toast(`${a.toUpperCase()} must be a number from ${lo} to ${hi}.`, "bad"); $(`#c-${a}`, body).focus(); return; }
        custom[a] = v;
      }
      await complete(ctx, { feature: "teleport", options: { custom } }, "Teleport");
    });
  }
})();
