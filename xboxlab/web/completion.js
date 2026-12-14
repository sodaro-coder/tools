/* STUMF's Mods: the Completion tab (the 100% checklist, its categories, story fixes and teleport). Uses the helpers in app.js. */
const compUi = { exp: false, open: {} };

const pctText = (v) => (v === null || v === undefined ? "–" : `${Number(v).toFixed(2)}%`);
const countText = (v) => (v === null || v === undefined ? "–" : String(v));
const plural = (n, one, many) => `${n} ${n === 1 ? one : many || `${one}s`}`;

function compBar(pct) {
  const w = Math.max(0, Math.min(100, Number(pct) || 0));
  return `<div class="bar" style="min-width:80px"><i style="width:${w}%"></i></div>`;
}

function compChecks(name, items, checked = () => true) {
  return `<div class="row" style="flex-wrap:wrap;gap:6px 14px;margin:8px 0">${items.map(([id, label, disabled]) => `<label class="row small"><input type="checkbox" data-${name} value="${esc(id)}" ${checked(id) ? "checked" : ""} ${disabled ? "disabled" : ""}> ${esc(label)}</label>`).join("")}</div>`;
}

/* What each category panel shows, and the options it sends. */
const COMP_PANELS = {
  stunts: (f) => ({
    body: `<p class="small muted">Unique stunts for the checklist: ${countText(f.unique)} of ${f.forHundred}.</p>
      <table class="data"><thead><tr><th>Kind</th><th class="right">In save</th><th class="right">Done</th></tr></thead><tbody>
      ${f.kinds.map((k) => `<tr><td>${esc(k.label)}</td><td class="num right">${k.rows} of ${k.total}</td><td class="num right">${k.done}</td></tr>`).join("")}</tbody></table>
      ${compChecks("kinds", f.kinds.map((k) => [k.id, k.label, !k.rows]), (id) => f.kinds.find((k) => k.id === id).rows)}`,
    opts: () => ({ kinds: $$("[data-kinds]:checked").map((e) => e.value) }),
  }),
  hoops: (f) => ({
    body: `<p class="small muted">Scored: ${countText(f.scored)} (${f.forHundred} count for 100%).${f.eris ? " Eris's challenge done." : ""}</p>
      <table class="data"><thead><tr><th>County</th><th class="right">In save</th><th class="right">Scored</th></tr></thead><tbody>
      ${f.counties.map((c) => `<tr><td>${esc(c.label)}</td><td class="num right">${c.rows} of ${c.total}</td><td class="num right">${c.scored}</td></tr>`).join("")}</tbody></table>
      ${compChecks("counties", f.counties.map((c) => [c.id, c.label, !c.rows]), (id) => f.counties.find((c) => c.id === id).rows)}`,
    opts: () => ({ counties: $$("[data-counties]:checked").map((e) => e.value) }),
  }),
  meditation: (f) => ({ body: `<p class="small muted">${f.done} of ${f.spots} spots meditated at (${f.rows} in this save). Counter ${countText(f.counter)} of ${f.forHundred}.</p>
      <div class="row small"><span>Count the sessions for</span><select class="input" id="c-med-who" style="max-width:140px"><option value="lucia">Lucia</option><option value="jason">Jason</option></select></div>`,
    opts: () => ({ character: $("#c-med-who").value }) }),
  arcade: (f) => ({ body: `<p class="small muted">${f.games.filter((g) => g.started).length} of ${f.games.length} started: ${f.games.map((g) => esc(g.label)).join(", ")}. Starting them also unlocks their cheats.</p>` }),
  races: (f) => ({ body: `<p class="small muted">${f.won} of ${f.races} races won (${f.rows} in this save). Counter ${countText(f.counter)} of ${f.forHundred}.</p>
      <div class="small muted">${f.groups.map((g) => `${esc(g.label)}: ${countText(g.won)} of ${g.size}`).join(" · ")}</div>` }),
  racechallenges: (f) => ({ body: `<p class="small muted">${f.challenges.filter((c) => c.medal >= 4).length} of ${f.challenges.length} at gold. Counter ${countText(f.counter)} of ${f.forHundred}. Gold is taken to be medal 4.</p>` }),
  ranges: (f) => ({ body: `<p class="small muted">${f.gold} of ${f.courses} courses at gold (${f.rows} in this save). Gold medals ${countText(f.counter)} of ${f.forHundred}.</p>` }),
  pool: (f) => ({ body: `<p class="small muted">${f.beaten} of ${f.venues} opponents beaten (${f.rows} in this save). Counter ${countText(f.counter)} of ${f.forHundred}.</p>` }),
  minigolf: (f) => ({ body: `<p class="small muted">${f.courses.map((c) => `${esc(c.label)}: ${c.done ? "done" : c.row ? "not yet" : "not in this save"}`).join(" · ")}</p>` }),
  drones: (f) => ({ body: `<p class="small muted">${f.venues.filter((v) => v.found).length} of ${f.venues.length} venues found, routes ${countText(f.counter)} of ${f.forHundred}. ${f.venues.filter((v) => !v.row).length} venues not in this save yet.</p>` }),
  bret: (f) => ({ body: `<p class="small muted">Target decks ${countText(f.total)} of ${f.forHundred}.</p>` }),
  challenges: (f) => ({
    body: f.available === false ? `<p class="small muted">${esc(f.reason)}</p>` : `<table class="data"><thead><tr><th>Menu</th><th class="right">Done</th></tr></thead><tbody>
      ${f.categories.map((c) => `<tr><td>${esc(c.label)}</td><td class="num right">${c.present ? `${c.done} of ${c.total}` : "not in this save"}</td></tr>`).join("")}</tbody></table>
      ${compChecks("cats", f.categories.map((c) => [c.id, c.label, !c.present]), (id) => f.categories.find((c) => c.id === id).present)}`,
    opts: () => ({ categories: $$("[data-cats]:checked").map((e) => e.value) }),
  }),
  compendium: (f) => ({
    body: f.available === false ? `<p class="small muted">${esc(f.reason)}</p>` : `<table class="data"><thead><tr><th>Entries</th><th class="right">Listed</th><th class="right">To add</th></tr></thead><tbody>
      ${f.types.map((t) => `<tr><td>${esc(t.id)}${t.experimental ? ' <span class="pill warn">Experimental</span>' : ""}</td><td class="num right">${t.listed}</td><td class="num right">${t.missing}</td></tr>`).join("")}</tbody></table>
      ${compChecks("ctypes", f.types.map((t) => [t.id, t.id, t.experimental && !compUi.exp]), (id) => id !== "vehicles")}`,
    opts: () => ({ types: $$("[data-ctypes]:checked").map((e) => e.value) }),
  }),
  robberies: (f) => ({
    body: f.available === false ? `<p class="small muted">${esc(f.reason)}</p>` : `<table class="data"><thead><tr><th>Line</th><th class="right">Fully robbed</th><th class="right">No map state</th></tr></thead><tbody>
      ${f.lines.map((l) => `<tr><td>${esc(l.id)}</td><td class="num right">${l.full} of ${l.locations}</td><td class="num right">${l.noEntry}</td></tr>`).join("")}</tbody></table>
      ${compChecks("rlines", f.lines.map((l) => [l.id, l.id]))}
      <div class="row small"><span>Vaults</span><select class="input" id="c-vaults" style="max-width:260px"><option value="known">The five known vaults</option><option value="likely" ${compUi.exp ? "" : "disabled"}>Every large bank (experimental)</option></select></div>
      <p class="small muted">Locations with no map state yet are left alone unless Experimental is on.</p>`,
    opts: () => ({ lines: $$("[data-rlines]:checked").map((e) => e.value), vaults: $("#c-vaults").value }),
  }),
  collectibles: (f) => ({
    body: f.available === false ? `<p class="small muted">${esc(f.reason)}</p>` : `<table class="data"><thead><tr><th>Kind</th><th class="right">In table</th><th class="right">Found</th></tr></thead><tbody>
      ${f.kinds.map((k) => `<tr><td>${esc(k.id)}${k.experimental ? ' <span class="pill warn">Experimental</span>' : ""}</td><td class="num right">${k.inTable} of ${k.total}</td><td class="num right">${k.found}</td></tr>`).join("")}</tbody></table>
      ${compChecks("ckinds", f.kinds.map((k) => [k.id, k.id, k.experimental && !compUi.exp]), (id) => !f.kinds.find((k) => k.id === id).experimental)}
      <p class="small muted">The ${f.hideoutWatches} gang hideout watches are left for the hideout panel below. Card pickups stay on the map.</p>`,
    opts: () => ({ kinds: $$("[data-ckinds]:checked").map((e) => e.value) }),
  }),
};

const STORY_TEXT = {
  raul: { stuck: ["warn", "Stuck: Raul never calls Lucia after Heavy Lifting"], armed: ["ok", "Fixed: the call is waiting"], done: ["ok", "Raul's Plan is done"],
    not_reached: ["", "Not at this point of the story"], no_sign: ["", "No sign of the softlock"], unknown: ["", "Can't tell from this save"] },
  collab: { missed: ["warn", "Missed: chapter 3 ended before the post was read"], unopened: ["warn", "The post is waiting, unread"], opened: ["ok", "Read, the collab is offered"],
    done: ["ok", "Collab done"], not_reached: ["", "Not offered yet in this save"], unknown: ["", "Can't tell from this save"] },
};

async function tabCompletion(body) {
  body.innerHTML = `<div class="panel empty">Loading completion</div>`;
  let data;
  try { data = await api("GET", "/api/save/completion"); } catch (e) { body.innerHTML = `<div class="panel empty"><h3>Completion unavailable</h3><p>${esc(e.message)}</p></div>`; return; }
  const c = data.checklist;
  const F = data.features;
  const panels = Object.keys(COMP_PANELS).filter((k) => F[k]);
  const story = ["raul", "collab", "encounters"];
  const tele = F.teleport;
  const ch = data.chapter;

  body.innerHTML = `
    <div class="panel">
      <div class="panel-head"><h2>100% checklist</h2>
        ${c.available ? `<span class="pill ${c.inStep ? "ok" : "warn"}">Worked out ${pctText(c.computed)} · in the save ${pctText(c.stored)}</span>` : ""}</div>
      ${c.available ? `<div class="row" style="margin-bottom:12px;flex-wrap:wrap">
          <button class="btn primary small" id="c-all">${icon("send")}Complete every safe category</button>
          <button class="btn ghost small" id="c-overall" ${c.inStep ? "disabled" : ""}>Write the worked-out figure</button>
          ${ch.known ? `<span class="pill">${ch.chapter ? `Chapter ${ch.chapter}` : "Story not started"}</span>` : ""}
          <label class="row small muted" style="margin-left:auto"><input type="checkbox" id="c-exp" ${compUi.exp ? "checked" : ""}> Experimental (story fixes, custom teleport, unconfirmed categories)</label></div>
        <div class="table-wrap"><table class="data"><thead><tr><th>Line</th><th>Page</th><th class="right">Weight</th><th class="right">Count</th><th>Done</th><th class="right">Adds</th><th class="right"></th></tr></thead><tbody>
        ${c.lines.map((l) => `<tr><td><div class="cell-name">${esc(l.label)}</div>${l.hasRow ? "" : '<div class="cell-sub">not in this save yet</div>'}</td><td class="small muted">${esc(l.page)}</td>
          <td class="num right">${l.weight}%</td><td class="num right">${l.total ? `${countText(l.shown)} / ${l.total}${l.derived ? "*" : ""}` : "–"}</td>
          <td><div class="row" style="gap:8px">${compBar(l.pct)}<span class="num small">${pctText(l.pct)}</span></div></td>
          <td class="num right">${Number(l.contribution).toFixed(2)}</td>
          <td class="right">${l.feature && F[l.feature] ? `<button class="btn ghost small" data-goto="${esc(l.feature)}">Edit</button>` : ""}</td></tr>`).join("")}
        </tbody></table></div>
        <p class="small muted" style="margin-top:8px">The figure is worked out the way the game does: each line's share of its total, weighted and added up in single precision. * counted from the line's percentage. Lines with no editor here (story, gangs, sales, Kenton, Waink, underwater) change only by playing.</p>`
      : `<p class="muted">${esc(c.reason || "This save has no checklist yet.")}</p>`}
    </div>
    <div class="grid-2" style="margin-top:16px">
      ${panels.map((k) => {
        const f = F[k];
        const p = COMP_PANELS[k](f);
        const locked = f.experimental && !compUi.exp;
        return `<div class="panel" id="c-panel-${k}">
          <div class="panel-head"><h2>${esc(f.label)}</h2>${f.experimental ? '<span class="pill warn">Experimental</span>' : ""}</div>
          ${p.body}
          <div class="row" style="margin-top:10px"><button class="btn small" data-do="${k}" ${locked || f.available === false ? "disabled" : ""}>Complete</button>${locked ? '<span class="small muted">Tick Experimental to use</span>' : ""}</div>
        </div>`;
      }).join("")}
    </div>
    <div class="grid-2" style="margin-top:16px">
      <div class="panel">
        <div class="panel-head"><h2>Story fixes and missed events</h2></div>
        ${story.map((k) => {
          const f = F[k];
          let line = "", action = "";
          if (k === "raul" || k === "collab") {
            const [tone, text] = STORY_TEXT[k][f.state] || ["", f.state];
            line = `<span class="pill ${tone}">${esc(text)}</span>`;
            if (k === "raul") action = `<button class="btn small" data-story="raul" ${f.state === "stuck" && compUi.exp ? "" : "disabled"}>Give Lucia the call again</button>
              <span class="small muted">${f.photoShoot === false ? "Photo/Shoot isn't done yet: guides say the call comes after it. " : ""}After loading, play as Lucia and walk around for 2 to 3 minutes.</span>`;
            else action = `<select class="input" id="c-collab-mode" style="max-width:220px"><option value="read">Mark the post read</option><option value="delivered">Mark it delivered and read</option></select>
              <button class="btn small" data-story="collab" ${f.canReoffer ? "" : "disabled"}>Offer it again</button>`;
          } else {
            line = f.available ? `<span class="pill ${f.blocked ? "warn" : "ok"}">${f.blocked ? `${plural(f.blocked, "record")} never expire` : "Nothing blocked"}</span>` : '<span class="pill">Not in this save</span>';
            action = `<button class="btn small" data-story="encounters" ${f.blocked && compUi.exp ? "" : "disabled"}>Let him come back</button>`;
          }
          return `<div style="margin-bottom:14px"><div class="row" style="margin-bottom:6px"><span class="cell-name">${esc(f.label)}</span>${f.experimental ? '<span class="pill warn">Experimental</span>' : ""}${line}</div><div class="row">${action}</div></div>`;
        }).join("")}
        <div class="tag" style="color:var(--ink-3);margin:18px 0 8px">Gang hideout watches <span class="pill warn">Experimental</span></div>
        <p class="small muted">When a hideout's watch pickup won't let you take it, the watch is usually already in the wardrobe. Taking it out lets the pickup give it again.</p>
        <div class="list">${(F.hideouts.hideouts || []).map((h) => `<label class="pick"><input type="checkbox" data-hide value="${esc(h.id)}" ${h.state === "stuck" && compUi.exp ? "" : "disabled"}>
          <span><span class="cell-name">${esc(h.watch)}</span><span class="cell-sub" style="display:block">${esc(h.who)} · ${esc(h.id.replace(/^compound/, ""))}</span></span>
          <span class="pill ${h.state === "stuck" ? "warn" : h.state === "taken" ? "ok" : ""}">${esc({ stuck: "Stuck", taken: "Taken", not_owned: "Not in wardrobe", worn: "Worn", no_watch_seen: "Not seen yet" }[h.state] || h.state)}</span></label>`).join("")}</div>
        <div class="row" style="margin-top:10px"><button class="btn small" id="c-hide">Take the selected watches out</button></div>
      </div>
      <div class="panel">
        <div class="panel-head"><h2>Teleport</h2>${tele.character ? `<span class="pill">${esc(tele.character)}</span>` : ""}</div>
        ${tele.available ? `<p class="small muted">Now at x ${tele.position.x.toFixed(1)}, y ${tele.position.y.toFixed(1)}, z ${tele.position.z.toFixed(1)}. The game puts you where the save says when it loads.</p>
          <div class="row"><select class="input" id="c-spot" style="flex:1">${tele.spots.map((s) => `<option value="${esc(s.id)}">${esc(s.label)}</option>`).join("")}</select><button class="btn small" id="c-tp">Go to save spot</button></div>
          <div class="tag" style="color:var(--ink-3);margin:18px 0 8px">Custom position <span class="pill warn">Experimental</span></div>
          <div class="row">${["x", "y", "z"].map((a) => `<input class="input" id="c-${a}" placeholder="${a} (${tele.bounds[a][0]} to ${tele.bounds[a][1]})" style="flex:1" inputmode="decimal">`).join("")}
            <button class="btn small" id="c-tp-custom" ${compUi.exp ? "" : "disabled"}>Go</button></div>
          <p class="small muted" style="margin-top:8px">A spot in the air or under the map may leave you falling or stuck. Save spots are safe places the game itself saves at.</p>`
        : `<p class="muted">${esc(tele.reason)}</p>`}
      </div>
    </div>
    <div class="note" style="margin-top:16px"><strong>Only what the save already holds is changed.</strong> A stat, list entry or record the game hasn't written yet is never made up: STUMF lists it after the edit, and it fills in when you play that part. Race, range and drone result records the game keeps per event are left alone. Experimental items haven't been confirmed on a console save yet. The save list's completion figure updates the next time the game saves.</div>`;

  const send = async (payload, label) => {
    try {
      const r = await api("POST", "/api/save/completion", { ...payload, experimental: compUi.exp });
      const missing = r.missing || [];
      afterEdit(r, r.done && r.done.length ? `${label}: ${r.done.join(", ")}` : "Nothing to change.");
      if (missing.length || (r.kept && r.kept.length)) {
        modal(`<h2>Done, with gaps</h2><p class="small muted">These aren't in this save yet, so they weren't changed. They fill in when you play that part.</p>
          <div class="list" style="max-height:300px">${[...missing, ...(r.kept || [])].map((m) => `<div class="small">${esc(m)}</div>`).join("")}</div>
          <div class="row" style="margin-top:14px;justify-content:flex-end"><button class="btn small" data-close>OK</button></div>`,
        { onMount: (m, close) => { $("[data-close]", m).onclick = close; } });
      }
      tabCompletion(body);
      return r;
    } catch (e) { fail(e); }
  };

  if (!c.available) return;
  $("#c-exp").onchange = (e) => { compUi.exp = e.target.checked; tabCompletion(body); };
  $("#c-all").onclick = () => send({ feature: "all" }, "Completed");
  $("#c-overall").onclick = () => send({ feature: "overall" }, "Overall figure");
  $$("[data-goto]", body).forEach((b) => b.onclick = () => { const el = $(`#c-panel-${b.dataset.goto}`); if (el) el.scrollIntoView({ behavior: "smooth", block: "center" }); });
  $$("[data-do]", body).forEach((b) => b.onclick = () => {
    const k = b.dataset.do;
    const p = COMP_PANELS[k](F[k]);
    send({ feature: k, options: p.opts ? p.opts() : {} }, F[k].label);
  });
  $$("[data-story]", body).forEach((b) => b.onclick = () => {
    const k = b.dataset.story;
    send({ feature: k, options: k === "collab" ? { mode: $("#c-collab-mode").value } : {} }, F[k].label);
  });
  $("#c-hide").onclick = () => {
    const ids = $$("[data-hide]:checked").map((e) => e.value);
    if (!ids.length) return toast("Pick a stuck hideout first.", "bad");
    send({ feature: "hideouts", options: { hideouts: ids } }, "Hideout watches");
  };
  if (tele.available) {
    $("#c-tp").onclick = () => send({ feature: "teleport", options: { spot: $("#c-spot").value } }, "Teleport");
    $("#c-tp-custom").onclick = () => send({ feature: "teleport", options: { custom: { x: $("#c-x").value, y: $("#c-y").value, z: $("#c-z").value } } }, "Teleport");
  }
}
