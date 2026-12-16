/* STUMF's Mods: World & cheats. Revealing the map, gym memberships, the story cheats, and the world state: time of
   day, health, criminal profile, body armour vests, news and radio.
   GET /api/save/cheats, /api/save/world; POST /api/save/map, /api/save/gyms {ids}, /api/save/cheats {ids, storyFlag},
   /api/save/world {time?, health?, lucia?/jason? {profile?, profileLevel?, removeVest?}, news?, radio?, experimental}. */
"use strict";
(function () {
  const ARROW = { UP: "↑", DOWN: "↓", LEFT: "←", RIGHT: "→" };
  const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
  const two = (n) => String(n).padStart(2, "0");
  const ui = { custom: {} };

  defineArea({
    id: "world", label: "World & cheats", group: "Shortcuts", icon: "map",
    about: "Reveal the whole map, get gym memberships, unlock the story cheats, and set the time, health, criminal profile, news and radio.",
    exp: "gym memberships not yet seen in a game-written save, criminal profile, removing body armour vests, marking news read and unlocking radio",
    async render(host, ctx) {
      const [data, world] = await Promise.all([ctx.get("/api/save/cheats"), ctx.get("/api/save/world").catch((e) => {
        if (e instanceof Stale) throw e;
        return { failed: e.message };
      })]);
      const exp = ctx.exp;
      const m = data.map || {};
      const g = data.gyms || {};
      const gyms = (g.gyms || []).filter((x) => x.owned || x.confirmed || exp);
      const hiddenGyms = (g.gyms || []).length - gyms.length;
      const getGyms = gyms.filter((x) => !x.owned);
      const open = data.cheats.filter((c) => c.present && !c.unlocked);
      const mapDone = m.available && m.revealed === m.total && m.visited === m.visitedRows;
      host.innerHTML = `<div class="grid-2">
        ${card({ title: "Map", badges: m.available ? badge(`${m.revealed} of ${m.total} regions`, m.revealed === m.total ? "ok" : "") : "",
          sub: "Clears the fog from every region and marks every named region visited, which is what the map trophy checks.",
          body: m.available ? `<div class="meter"><i style="width:${(100 * m.revealed / (m.total || 1)).toFixed(1)}%"></i></div>` : note(esc(m.reason || "No map data in this save yet."), "warn"),
          foot: m.available ? `<button class="btn primary" id="map-all" ${mapDone ? "disabled" : ""}>${icon("map")}${mapDone ? "Map already revealed" : "Reveal the whole map"}</button>` : "" })}
        ${card({ title: "Gym memberships", badges: g.available ? badge(`${(g.gyms || []).filter((x) => x.owned).length} of ${(g.gyms || []).length}`) : "",
          sub: "A membership lets you train at that gym.",
          body: g.available ? `<div class="chips">${gyms.map((x) => `<span class="chip">${x.owned ? icon("tick") : ""}${esc(x.label)}${!x.owned && !x.confirmed ? " · experimental" : ""}</span>`).join("")}</div>
              ${hiddenGyms ? `<p class="list-meta">${hiddenGyms} gyms not yet seen in a game save are hidden while Experimental is off.</p>` : ""}`
            : note(esc(g.reason || "No gym records in this save yet."), "warn"),
          foot: g.available ? `<button class="btn" id="gym-all" ${getGyms.length ? "" : "disabled"}>${icon("plus")}${getGyms.length ? `Get ${plural(getGyms.length, "membership")}` : "You have every membership"}</button>` : "" })}
      </div><div class="mt"></div>
      ${card({ title: "Story cheats", badges: badge(`${data.cheats.filter((c) => c.unlocked).length} of ${data.cheats.length} unlocked`),
        sub: "Enter a cheat on the phone: hold LB + RB with the phone out, then press the buttons.",
        body: `<label class="check" style="margin-bottom:12px"><input type="checkbox" id="ch-story" ${data.storyMarker ? "checked disabled" : ""}> Let me use cheats before the story ends${data.storyMarker ? " (already on)" : ""}</label>
          <div class="table-wrap"><table class="data"><thead><tr><th>Cheat</th><th>Buttons</th><th class="right"></th></tr></thead><tbody>
          ${data.cheats.map((c) => `<tr><td class="cell-name">${esc(c.name)}</td><td class="num" aria-label="${esc(c.buttons.join(" "))}">${c.buttons.map((b) => ARROW[b] || esc(b)).join(" ")}</td>
            <td class="right">${!c.present ? badge("Not in this save yet") : c.unlocked ? badge("Unlocked", "ok") : `<button class="btn sm" data-cheat="${esc(c.unlock)}">Unlock</button>`}</td></tr>`).join("")}
          </tbody></table></div>`,
        foot: `<button class="btn primary" id="ch-all" ${open.length || data.storyMarker === false ? "" : "disabled"}>${icon("key")}${open.length ? `Unlock ${plural(open.length, "cheat")}` : "Turn on early cheats"}</button>` })}
      <div class="mt"></div>${note("<b>Using a cheat turns off trophies and saving for that session</b>, as the game warns. A cheat shows “not in this save yet” until the game has listed it, usually after the first chapters.")}
      ${sectionTitle("Time, health and the world", "Each change is checked by reading the save back, and goes into your list of changes as one step you can undo.")}
      <div id="world-state"></div>`;

      const story = () => { const s = $("#ch-story", host); return s.checked && !s.disabled; };
      const run = (ids) => ctx.edit("/api/save/cheats", { ids, storyFlag: story() }, (r) => r.unlocked && r.unlocked.length ? `Unlocked ${plural(r.unlocked.length, "cheat")}.` : story() ? "Cheats can now be used before the story ends." : "Nothing new to unlock.");
      onPress($("#map-all", host), () => ctx.edit("/api/save/map", {}, (r) => `Map revealed: ${r.added} regions added, ${r.visited} marked visited.`));
      onPress($("#gym-all", host), () => ctx.edit("/api/save/gyms", { ids: getGyms.map((x) => x.id) }, (r) => `Added ${plural(r.added.length, "gym membership")}.`));
      onPress($("#ch-all", host), () => {
        if (!open.length && !story()) { toast("Tick “Let me use cheats before the story ends” first.", "info"); return null; }
        return run(open.map((c) => c.unlock));
      });
      $$("[data-cheat]", host).forEach((b) => onPress(b, () => run([b.dataset.cheat])));
      drawWorld($("#world-state", host), ctx, world);
    },
  });

  /* ---------- the world state: GET/POST /api/save/world ---------- */
  function drawWorld(box, ctx, w) {
    if (w.failed) { box.innerHTML = card({ body: errorState(w.failed) }); const r = $("[data-retry]", box); if (r) r.onclick = () => ctx.reload(); return; }
    const exp = ctx.exp, errors = w.errors || {};
    const missing = (part, what) => note(esc(errors[part] || `STUMF couldn't find ${what} in this save.`), "warn");
    const expHint = exp ? "" : `<span class="hint">Turn on Experimental to use this.</span>`;
    const dis = exp ? "" : "disabled";
    const c = w.clock, h = w.health, n = w.news, r = w.radio;
    const pmin = Number(w.profileMin ?? -100), pmax = Number(w.profileMax ?? 4);
    const profiles = w.profiles || [];
    const profileName = (v) => { const p = profiles.find((x) => Number(x.value) === Number(v)); return p ? p.name : null; };

    const people = (w.characters || []).map((ch) => {
      const now = ch.profile;
      const known = now === null || now === undefined ? null : profiles.find((x) => Number(x.value) === Number(now));
      const custom = ui.custom[ch.key] ?? (now !== null && now !== undefined && !known);
      const vest = ch.vest || {};
      return card({ title: ch.name, badges: now === null || now === undefined ? "" : badge(profileName(now) || `Score ${Number(now)}`, "accent"),
        body: `<div class="field"><span class="label">Criminal profile ${expBadge()}</span>
            ${now === null || now === undefined ? missing("profile", `${ch.name}'s criminal profile`) : `
            <div class="row tight"><select class="input auto" data-prof="${ch.key}" aria-label="${esc(ch.name)}'s criminal profile" ${dis}>
              ${profiles.map((p) => `<option value="${esc(p.key)}" ${!custom && known && known.key === p.key ? "selected" : ""}>${esc(p.name)} (${Number(p.value)})${p.tested ? "" : " · untested"}</option>`).join("")}
              <option value="custom" ${custom ? "selected" : ""}>A score of my own…</option></select>
              <input class="input num w-s" data-prof-num="${ch.key}" inputmode="decimal" value="${esc(Number(now))}" aria-label="${esc(ch.name)}'s profile score (${pmin} to ${pmax})" ${custom ? "" : "hidden"} ${dis}></div>
            <span class="help">Score now ${esc(Number(now))}. A score of your own goes from ${pmin} to ${pmax}.${ch.key === "lucia" ? " Lucia's may stay where the story holds it." : ""}</span>
            ${ch.profileLevel === null || ch.profileLevel === undefined ? "" : `<label class="check"><input type="checkbox" data-prof-clear="${ch.key}" ${ch.profileLevel === 0 ? "disabled" : ""} ${dis}> Clear the breaking points${ch.profileLevel === 0 ? " (already clear)" : ` (level ${esc(ch.profileLevel)} now)`}</label>`}
            <div class="row mt-s"><button class="btn" data-prof-go="${ch.key}" ${dis}>Set profile</button>${expHint}</div>`}</div>
          <div class="divider"></div>
          <div class="field"><span class="label">Body armour vest ${expBadge()}</span>
            ${vest.rows || vest.canRemove ? `<p class="small muted">${vest.rows ? plural(vest.rows, "vest") + " owned" : "No vest owned, but some vest armour is left"}${vest.worn ? ", worn now" : ""}${vest.armour ? `, ${Math.round(vest.armour)} armour` : ""}. For the vest colour bug: take the vests out here, then buy a new vest in game.</p>
              <div class="row"><button class="btn warn" data-vest="${ch.key}" ${exp && vest.canRemove ? "" : "disabled"}>${icon("trash")}Remove vests</button>${expHint}</div>`
              : `<p class="small faint">${ch.name} has no body armour vest.</p>`}</div>` });
    });

    box.innerHTML = `<div class="grid-2">
      ${card({ title: "Time of day", badges: c ? badge(`${two(c.hour)}:${two(c.minute)}`, "accent") : "",
        sub: c ? `${c.day} ${MONTHS[(c.month || 1) - 1] || ""} ${c.year}. The date stays the same.` : "",
        body: c ? `${c.inStep ? "" : note("The save's copies of the clock disagree. Setting the time writes them all alike.", "warn") + '<div class="mt-s"></div>'}
            <div class="row tight"><input class="input num w-s" id="wd-hour" inputmode="numeric" value="${two(c.hour)}" aria-label="Hour (0 to 23)"><b>:</b>
              <input class="input num w-s" id="wd-min" inputmode="numeric" value="${two(c.minute)}" aria-label="Minute (0 to 59)"></div>
            <div class="chips mt-s">${[["Morning", 8], ["Noon", 12], ["Evening", 19], ["Midnight", 0]].map(([l, hh]) => `<button class="chip" type="button" data-hour="${hh}">${l}</button>`).join("")}</div>`
          : missing("clock", "the clock"),
        foot: c ? `<button class="btn primary" id="wd-time">${icon("restore")}Set time</button><span class="hint">Hour 0 to 23, minute 0 to 59.</span>` : "" })}
      ${card({ title: "Health", badges: h ? badge(`${Math.round(h.value)} of ${h.max}`, h.value >= h.max ? "ok" : "") : "",
        sub: "The player's health as the save holds it, from 1 to 250.",
        body: h ? `<div class="meter"><i style="width:${Math.min(100, (100 * h.value) / (h.max || 250)).toFixed(1)}%"></i></div>
            <div class="row tight mt-s"><input class="input num w-s" id="wd-health" inputmode="numeric" value="${Math.round(h.value)}" aria-label="Health (1 to ${h.max})">
              <button class="btn sm ghost" id="wd-hmax" type="button" ${h.value >= h.max ? "disabled" : ""}>Max</button></div>`
          : missing("health", "the player's health"),
        foot: h ? `<button class="btn primary" id="wd-health-go">Set health</button><span class="hint">1 to ${h.max}.</span>` : "" })}
    </div>
    <div class="grid-2 mt">${people.join("") || card({ title: "Criminal profile", body: missing("profile", "the characters") })}</div>
    <div class="grid-2 mt">
      ${card({ title: "News", badges: n ? `${badge(`${n.unread} unread of ${n.articles}`, n.unread ? "warn" : "ok")}${expBadge()}` : expBadge(),
        sub: "Marks every article in the phone's news app as read.",
        body: n ? "" : missing("news", "the news app"),
        foot: n ? `<button class="btn" id="wd-news" ${exp && n.unread ? "" : "disabled"}>${icon("tick")}${n.unread ? "Mark all read" : "Everything is read"}</button>${expHint}` : "" })}
      ${card({ title: "Radio", badges: r ? `${badge(`${r.lockedMusic + r.lockedTalk} locked of ${r.tracks}`, r.lockedMusic + r.lockedTalk ? "warn" : "ok")}${expBadge()}` : expBadge(),
        sub: r ? `${plural(r.lockedMusic, "music track")} and ${plural(r.lockedTalk, "talk track")} still locked. The Vault Radio is ${r.vault.unlocked ? "unlocked" : "locked"}.` : "",
        body: r ? (r.vault.problem && !r.vault.unlocked ? note("The Vault Radio isn't laid out the way STUMF expects in this save, so it's left alone.", "warn") : "") : missing("radio", "the radio"),
        foot: r ? `<button class="btn" id="wd-music" ${exp && r.lockedMusic ? "" : "disabled"}>Unlock music</button>
            <button class="btn ghost" id="wd-talk" ${exp && r.lockedMusic + r.lockedTalk ? "" : "disabled"}>Unlock talk too</button>
            ${r.vault.canUnlock ? `<button class="btn ghost" id="wd-vault" ${dis}>Unlock The Vault Radio</button>` : ""}${expHint}` : "" })}
    </div>`;

    const send = (body) => ctx.edit("/api/save/world", { ...body, experimental: exp }, (res) => res.done && res.done.length ? cap(res.done.join("; ")) + "." : "Nothing to change.");
    $$("[data-hour]", box).forEach((b) => b.onclick = () => { $("#wd-hour", box).value = two(b.dataset.hour); $("#wd-min", box).value = "00"; });
    onPress($("#wd-time", box), () => {
      const hour = wholeNumber($("#wd-hour", box).value), minute = wholeNumber($("#wd-min", box).value);
      if (!(hour >= 0 && hour <= 23)) { toast("The hour goes from 0 to 23.", "bad"); $("#wd-hour", box).focus(); return null; }
      if (!(minute >= 0 && minute <= 59)) { toast("The minute goes from 0 to 59.", "bad"); $("#wd-min", box).focus(); return null; }
      return send({ time: { hour, minute } });
    });
    ["#wd-hour", "#wd-min"].forEach((id) => { const i = $(id, box); if (i) i.onkeydown = (e) => { if (e.key === "Enter") $("#wd-time", box).click(); }; });
    const hmax = $("#wd-hmax", box);
    if (hmax) hmax.onclick = () => { $("#wd-health", box).value = h.max; };
    onPress($("#wd-health-go", box), () => {
      const v = wholeNumber($("#wd-health", box).value);
      if (!(v >= 1 && v <= h.max)) { toast(`Health goes from 1 to ${h.max}.`, "bad"); $("#wd-health", box).focus(); return null; }
      return send({ health: v });
    });
    const hi = $("#wd-health", box);
    if (hi) hi.onkeydown = (e) => { if (e.key === "Enter") $("#wd-health-go", box).click(); };
    $$("[data-prof]", box).forEach((sel) => sel.onchange = () => {
      const key = sel.dataset.prof, num = $(`[data-prof-num="${key}"]`, box);
      ui.custom[key] = sel.value === "custom";
      num.hidden = !ui.custom[key];
      if (!num.hidden) num.focus();
    });
    $$("[data-prof-go]", box).forEach((b) => onPress(b, () => {
      const key = b.dataset.profGo, sel = $(`[data-prof="${key}"]`, box), clear = $(`[data-prof-clear="${key}"]`, box);
      const ch = {};
      if (sel.value === "custom") {
        const t = String($(`[data-prof-num="${key}"]`, box).value).trim().replace(",", ".");
        const v = Number(t);
        if (t === "" || !Number.isFinite(v) || v < pmin || v > pmax) { toast(`A profile score goes from ${pmin} to ${pmax}.`, "bad"); return null; }
        ch.profile = v;
      } else ch.profile = sel.value;
      if (clear && clear.checked && !clear.disabled) ch.profileLevel = 0;
      return send({ [key]: ch });
    }));
    $$("[data-vest]", box).forEach((b) => onPress(b, async () => {
      const ch = (w.characters || []).find((x) => x.key === b.dataset.vest);
      if (!(await confirmBox(`Remove ${ch.name}'s vests?`, `<p>Takes every body armour vest out of ${esc(ch.name)}'s inventory and outfit, and the armour to 0. Use it for the vest colour bug, then buy a new vest in game.</p>`, "Remove vests", { danger: true }))) return null;
      return send({ [ch.key]: { removeVest: true } });
    }));
    onPress($("#wd-news", box), () => send({ news: "read" }));
    onPress($("#wd-music", box), () => send({ radio: "music" }));
    onPress($("#wd-talk", box), () => send({ radio: "all" }));
    onPress($("#wd-vault", box), () => send({ radio: "vault" }));
  }
})();
