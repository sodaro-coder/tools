/* STUMF's Mods: Character. Health and stamina bars, physique levels, repairing a body whose values disagree, skills,
   the special meter, body armour and the named stats the game shows (with Max all stats). Everything goes through
   POST /api/save/character {action, ...}. */
"use strict";
(function () {
  const ui = { who: 0, keepTotal: true, cat: "progress" };
  const UNIT = {
    ms: { show: (v) => (Number(v) / 3600000).toFixed(2), read: (t) => Math.round(Number(t) * 3600000), suffix: "hours", cap: (c) => c / 3600000 },
    distance: { show: (v) => (Number(v) / 1000).toFixed(2), read: (t) => Number(t) * 1000, suffix: "km", cap: (c) => c / 1000 },
    percent: { show: (v) => Number(v).toFixed(2), read: (t) => Number(t), suffix: "%", cap: (c) => c },
    money: { show: (v) => String(v), read: (t) => Number(String(t).replace(/[^\d.]/g, "")), suffix: "$", cap: (c) => c },
    count: { show: (v) => String(v), read: (t) => Number(t), suffix: "", cap: (c) => c },
  };
  const unitOf = (s) => UNIT[s.unit] || UNIT.count;
  /* What each bodyCheck problem code means, in words. */
  const PROBLEM = {
    body_value: "the body value doesn't match strength and weight",
    copies: "the stats and the record disagree",
    slots: "the muscle and body-fat slots disagree",
    top_weight: "top strength with a weight above the lowest",
    above_top: "past this character's top strength",
    weight_range: "a weight outside the game's range",
  };

  defineArea({
    id: "character", label: "Character", group: "Progress", icon: "user",
    about: "Health and stamina bars, strength and cardio levels, skills, the special meter, armour and the stats screen.",
    exp: "physique levels, raising skills and Max all stats",
    async render(host, ctx) {
      const data = await ctx.get("/api/save/character");
      draw(host, ctx, data);
    },
  });

  function draw(host, ctx, data) {
    const exp = ctx.exp;
    if (!data.people[ui.who]) ui.who = 0;
    const p = data.people[ui.who];
    const who = ["lucia", "jason"][ui.who];
    const cats = data.categories.filter((c) => data.stats.some((s) => s.cat === c.key));
    if (!cats.some((c) => c.key === ui.cat) && cats.length) ui.cat = cats[0].key;
    const cat = data.categories.find((c) => c.key === ui.cat);
    const rows = data.stats.filter((s) => s.cat === ui.cat);
    const missing = (what) => `<p class="small faint">STUMF couldn't find ${what} in this save.</p>`;
    const expHint = exp ? "" : `<span class="hint">Turn on Experimental to use this.</span>`;

    host.innerHTML = `<div class="row" style="margin-bottom:18px">${seg("who", data.people.map((x) => [x.index, x.name]), ui.who, "Character")}</div>
      ${repairCard(p)}
      <div class="grid-2">
        ${card({ title: "Bars", sub: "0 to 100. Each bar is kept in up to four places; STUMF sets them all alike.",
          body: p.bars ? p.bars.map((b) => `<div class="bar-row"><div class="top"><span>${esc(b.label)}${b.outOfStep ? ` ${badge("copies differ", "warn")}` : ""}</span><b class="num">${b.value}</b></div>
            <div class="meter"><i style="width:${Math.min(100, b.value)}%"></i></div>
            <div class="row tight mt-s"><input class="input num" style="max-width:90px" inputmode="numeric" value="${b.value}" data-bar="${b.key}" aria-label="${esc(b.label)}">
              <button class="btn sm" data-bar-go="${b.key}">Set</button><button class="btn sm ghost" data-bar-max="${b.key}" ${b.value >= 100 ? "disabled" : ""}>Max</button></div></div>`).join("") : missing("the character attributes") })}
        ${card({ title: "Physique levels", badges: expBadge(), sub: `Both copies the game keeps are set together and the level's progress starts again at 0.${who === "jason" ? " Jason's strength stops one level below Lucia's, the last level a game-written save shows for him." : ""}`,
          body: p.levels ? `<div class="table-wrap"><table class="data"><tbody>${p.levels.map((l) => `<tr><td><div class="cell-name">${esc(l.label)}</div><div class="cell-sub">Level ${l.value} of ${l.max}${l.stat !== null && l.stat !== l.value ? ` · stats say ${l.stat}` : ""}</div></td>
              <td class="right"><select class="input auto" data-level="${l.key}" aria-label="${esc(l.label)} level" ${exp ? "" : "disabled"}>${Array.from({ length: l.max + 1 }, (_, n) => `<option value="${n}" ${n === l.value ? "selected" : ""}>Level ${n}</option>`).join("")}</select></td></tr>`).join("")}</tbody></table></div>
            ${p.body !== undefined ? `<p class="small faint mt-s">Body value ${p.body} (4 × strength + weight). At the top strength level the game keeps weight at its lowest.</p>` : ""}${exp ? "" : `<p class="small faint mt-s">Turn on Experimental to change levels.</p>`}` : missing("the physique record") })}
      </div>
      <div class="grid-2 mt">
        ${card({ title: "Skills and special meter",
          body: p.skills ? `<div class="field"><span class="label">Skill values now</span><div class="chips">${p.skills.values.map((v) => `<span class="chip num">${v}</span>`).join("")}</div></div>
              <div class="field"><label for="c-skill">Raise every skill to ${expBadge()}</label><div class="row tight"><input class="input num" style="max-width:90px" inputmode="numeric" value="${p.skills.max}" id="c-skill" ${exp ? "" : "disabled"}>
                <button class="btn" id="c-skill-go" ${exp ? "" : "disabled"}>Raise skills</button>${expHint}</div><span class="help">Raises the seven skill values up to ${p.skills.max}; never lowers one.</span></div>
              <div class="bar-row"><div class="top"><span>Special meter</span><b class="num">${p.meter.value} of ${p.meter.max}</b></div><div class="meter"><i style="width:${Math.min(100, (p.meter.value / (p.meter.max || 100)) * 100)}%"></i></div>
                <div class="row mt-s"><button class="btn sm" id="c-meter" ${p.meter.value >= p.meter.max ? "disabled" : ""}>Fill the meter</button><span class="small faint">The game rewrites it when it saves, so it may not stay full.</span></div></div>`
            : missing("the character attributes") })}
        ${card({ title: "Body armour", badges: p.armour ? badge(`${Math.round(p.armour.value)} of ${Math.round(p.armour.max || p.armour.full)}`, p.armour.value ? "ok" : "") : "",
          body: p.armour ? `<p class="small faint">${p.armour.vest ? "You own the vest." : "Buy the body armour vest in game first: the armour belongs to it."} The game shows the armour while the vest is worn; put it on at a wardrobe.</p>` : missing("the armour record"),
          foot: p.armour ? `<button class="btn" id="c-armour" ${p.armour.vest && p.armour.value < p.armour.full ? "" : "disabled"}>Fill armour</button>` : "" })}
      </div>
      <div class="mt"></div>
      ${card({ title: "Stats screen", sub: "The game's own labels. Times are in hours and distances in kilometres; STUMF converts them to what the save stores. Press Enter or leave the box to save a value.",
        badges: badge(`${data.stats.length} named${data.statsMissing ? `, ${data.statsMissing} not in this save yet` : ""}`),
        body: `<div class="list-tools">${seg("cat", cats.map((c) => [c.key, c.label]), ui.cat, "Stat group")}</div>
          ${cat && cat.note ? note(esc(cat.note)) + '<div class="mt-s"></div>' : ""}
          <label class="check" style="margin-bottom:10px"><input type="checkbox" id="c-total" ${ui.keepTotal ? "checked" : ""}> Move the game total along with Lucia's and Jason's values</label>
          <div class="table-wrap"><table class="data"><thead><tr><th>Stat</th><th class="right">Game total</th><th class="right">Lucia</th><th class="right">Jason</th></tr></thead><tbody>
          ${rows.map((s) => `<tr><td><div class="cell-name">${esc(s.label)}${s.risk === "danger" ? ` ${badge("trophy", "warn")}` : ""}</div><div class="cell-sub">${esc(s.help)}${s.unit !== "flag" && s.cap ? ` Up to ${unitOf(s).cap(s.cap).toLocaleString()} ${unitOf(s).suffix}.` : ""}</div></td>
            ${["total", "lucia", "jason"].map((w) => `<td class="right">${cell(s, w)}</td>`).join("")}</tr>`).join("") || `<tr><td colspan="4">${emptyState({ title: "No stats in this group" })}</td></tr>`}
          </tbody></table></div>`,
        foot: `<button class="btn ${exp ? "" : "ghost"}" id="c-max" ${exp ? "" : "disabled"}>${icon("bolt")}Max all stats</button>${expBadge()}
          <label class="check"><input type="checkbox" id="c-max-trophy" ${exp ? "" : "disabled"}> Trophy counters too</label>
          <span class="hint">${exp ? "Raises every named stat with a cap to that cap, for Lucia, Jason and the game total; never lowers one. Percentages are left to Completion. Trophy counters can disagree with the game's own checklists, so they're left unless you tick them." : "Turn on Experimental to use this."}</span>` })}`;

    const send = (action, payload, msg) => ctx.edit("/api/save/character", { action, experimental: exp, ...payload }, msg || ((r) => r.label || "Done."));
    bindSeg(host, "who", (v) => { ui.who = Number(v); draw(host, ctx, data); });
    bindSeg(host, "cat", (v) => { ui.cat = v; draw(host, ctx, data); });
    $("#c-total", host).onchange = (e) => { ui.keepTotal = e.target.checked; };
    $$("[data-bar-go]", host).forEach((b) => onPress(b, () => {
      const v = wholeNumber($(`[data-bar="${b.dataset.barGo}"]`, host).value);
      if (!Number.isFinite(v) || v < 0 || v > 100) { toast("A bar goes from 0 to 100.", "bad"); return null; }
      return send("bar", { who, bar: b.dataset.barGo, value: v });
    }));
    $$("[data-bar]", host).forEach((i) => i.onkeydown = (e) => { if (e.key === "Enter") $(`[data-bar-go="${i.dataset.bar}"]`, host).click(); });
    $$("[data-bar-max]", host).forEach((b) => onPress(b, () => send("bar", { who, bar: b.dataset.barMax, value: 100 })));
    $$("[data-level]", host).forEach((s) => s.onchange = () => { s.disabled = true; send("level", { who, level: s.dataset.level, value: Number(s.value) }); });
    onPress($("#c-skill-go", host), () => {
      const v = wholeNumber($("#c-skill", host).value);
      if (!Number.isFinite(v) || v < 0 || v > p.skills.max) { toast(`Skills go from 0 to ${p.skills.max}.`, "bad"); return null; }
      return send("skills", { who, value: v });
    });
    onPress($("#c-meter", host), () => send("meter", { who }));
    onPress($("#c-repair", host), () => {
      const strength = Number($("#c-repair-at", host).value);
      return send("repairBody", { who, strength });
    });
    onPress($("#c-max", host), () => send("maxStats", { includeTrophies: $("#c-max-trophy", host).checked },
      (r) => r.raised ? `Max all stats: raised ${plural(r.raised, "stat")} to ${r.raised === 1 ? "its" : "their"} cap.` : "Nothing to raise: every stat with a cap is already there."));
    onPress($("#c-armour", host), () => send("armour", { who }));
    $$("[data-stat]", host).forEach((input) => {
      const commit = () => {
        const [key, w] = input.dataset.stat.split(":");
        const s = data.stats.find((x) => x.key === key);
        if (input.value === input.dataset.was) return;
        let value;
        if (s.unit === "flag") value = input.value === "true";
        else {
          value = unitOf(s).read(String(input.value).trim().replace(",", "."));
          if (input.value.trim() === "" || !Number.isFinite(value) || value < 0 || (s.cap && value > s.cap)) {
            toast(`${s.label}: enter a number from 0 to ${unitOf(s).cap(s.cap || 0).toLocaleString()}.`, "bad");
            input.value = input.dataset.was;
            return;
          }
        }
        input.dataset.was = input.value;
        input.disabled = true;
        send("stat", { key, who: w, value, keepTotal: ui.keepTotal });
      };
      input.onchange = commit;
      if (input.tagName === "INPUT") input.onkeydown = (e) => { if (e.key === "Enter") input.blur(); if (e.key === "Escape") { input.value = input.dataset.was; input.blur(); } };
    });
  }

  /* A body whose values disagree (after an edit in another tool, usually) stops the game changing muscle or fat. */
  function repairCard(p) {
    const c = p.bodyCheck;
    if (!c || !c.needsRepair) return "";
    const top = Math.max(0, Number(c.top) || 0);
    const pick = Math.min(top, Math.max(0, Number(c.pick) || 0));
    const problems = (c.problems || []).map((k) => `<li>${esc(PROBLEM[k] || k)}</li>`).join("");
    return card({ title: `Repair ${p.name}'s body`, cls: "warn", badges: badge("Needs repair", "warn"),
      sub: "This body's values disagree (after an edit), so the game can't change muscle or fat any more.",
      body: `${problems ? `<ul class="plain-list">${problems}</ul>` : ""}
        <p class="small faint mt-s">Body value now ${esc(c.value)}, strength ${esc(c.strength)}, weight ${esc(c.weight)}. Repairing writes every copy from the strength you pick, keeping the weight${top ? ` (at strength ${top}, the top, the game keeps weight at its lowest)` : ""}.</p>`,
      foot: `<label class="small muted" for="c-repair-at">Strength</label>
        <select class="input auto" id="c-repair-at">${Array.from({ length: top + 1 }, (_, n) => `<option value="${n}" ${n === pick ? "selected" : ""}>Level ${n}${n === pick ? " (suggested)" : ""}${n === top ? " (top)" : ""}</option>`).join("")}</select>
        <button class="btn primary" id="c-repair">${icon("restore")}Repair body</button>` }) + '<div class="mt"></div>';
  }

  function cell(s, w) {
    const v = s.values[w];
    if (!v) return `<span class="faint">–</span>`;
    if (s.unit === "flag") return `<select class="input auto" data-stat="${s.key}:${w}" data-was="${v.value ? "true" : "false"}" aria-label="${esc(s.label)}, ${w}"><option value="true" ${v.value ? "selected" : ""}>Yes</option><option value="false" ${!v.value ? "selected" : ""}>No</option></select>`;
    const u = unitOf(s), shown = u.show(v.value);
    return `<input class="input num" style="max-width:130px;margin-left:auto" inputmode="decimal" value="${esc(shown)}" data-was="${esc(shown)}" data-stat="${s.key}:${w}" aria-label="${esc(s.label)}, ${w}${u.suffix ? ` (${u.suffix})` : ""}">${u.suffix ? `<div class="cell-sub">${u.suffix}</div>` : ""}`;
  }
})();
