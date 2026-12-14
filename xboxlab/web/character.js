/* STUMF's Mods: the Character tab (named stats, capacity bars, physique levels, skills, special meter, armour).
   Uses the helpers in app.js. */
const charUi = { who: 0, exp: false, keepTotal: true, cat: "progress" };

const UNIT = {
  ms: { show: (v) => (Number(v) / 3600000).toFixed(2), read: (t) => Math.round(Number(t) * 3600000), suffix: "h", cap: (c) => c / 3600000 },
  distance: { show: (v) => (Number(v) / 1000).toFixed(2), read: (t) => Number(t) * 1000, suffix: "km", cap: (c) => c / 1000 },
  percent: { show: (v) => Number(v).toFixed(2), read: (t) => Number(t), suffix: "%", cap: (c) => c },
  money: { show: (v) => String(v), read: (t) => Number(String(t).replace(/[^\d.]/g, "")), suffix: "$", cap: (c) => c },
  count: { show: (v) => String(v), read: (t) => Number(t), suffix: "", cap: (c) => c },
};

async function tabCharacter(body) {
  body.innerHTML = `<div class="panel empty">Loading character</div>`;
  let data;
  try { data = await api("GET", "/api/save/character"); } catch (e) { body.innerHTML = `<div class="panel empty"><h3>Character unavailable</h3><p>${esc(e.message)}</p></div>`; return; }
  charDraw(body, data);
}

function charDraw(body, data) {
  const p = data.people[charUi.who];
  const cats = data.categories.filter((c) => data.stats.some((s) => s.cat === c.key));
  if (!cats.some((c) => c.key === charUi.cat) && cats.length) charUi.cat = cats[0].key;
  const cat = data.categories.find((c) => c.key === charUi.cat);
  const rows = data.stats.filter((s) => s.cat === charUi.cat);
  const who = ["lucia", "jason"][charUi.who];
  body.innerHTML = `
    <div class="row" style="margin-bottom:14px">
      ${data.people.map((x) => `<button class="btn small ${x.index === charUi.who ? "primary" : "ghost"}" data-cw="${x.index}">${esc(x.name)}</button>`).join("")}
      <label class="row small muted" style="margin-left:auto"><input type="checkbox" id="c-exp" ${charUi.exp ? "checked" : ""}> Experimental (skills)</label>
    </div>
    <div class="grid-2">
      <div class="panel">
        <div class="panel-head"><h2>Bars</h2><span class="pill">0 to 100</span></div>
        ${p.bars ? p.bars.map((b) => `<div class="meter" style="margin:0 0 12px;padding:0;border:0;background:none">
          <div class="meter-top"><span>${esc(b.label)}${b.outOfStep ? ' <span class="pill warn">copies differ</span>' : ""}</span><b>${b.value}</b></div>
          <div class="bar"><i style="width:${Math.min(100, b.value)}%"></i></div>
          <div class="row" style="margin-top:8px"><input class="input num-in" style="max-width:90px" inputmode="numeric" value="${b.value}" data-bar="${b.key}" aria-label="${esc(b.label)}">
            <button class="btn small" data-bar-go="${b.key}">Set</button><button class="btn ghost small" data-bar-max="${b.key}">Max</button></div></div>`).join("")
          : `<p class="small muted">This save's character attributes weren't found.</p>`}
        <p class="small muted">Each bar is kept in four places (two attribute copies and two stats); STUMF sets all four alike. Reported working on a PS5 with another editor; synthetic-tested in STUMF.</p>
      </div>
      <div class="panel">
        <div class="panel-head"><h2>Levels</h2><span class="pill warn">experimental</span></div>
        ${p.levels ? `<table class="data"><tbody>${p.levels.map((l) => `<tr><td><div class="cell-name">${esc(l.label)}</div><div class="cell-sub">level ${l.value} (0 to ${l.max})${l.stat !== null && l.stat !== l.value ? ` · stats say ${l.stat}` : ""}</div></td>
          <td class="right"><select class="input" style="max-width:130px" data-level="${l.key}">${Array.from({ length: l.max + 1 }, (_, n) => `<option value="${n}" ${n === l.value ? "selected" : ""}>Level ${n}</option>`).join("")}</select></td></tr>`).join("")}</tbody></table>
          ${p.body !== undefined ? `<p class="small muted">Body value ${p.body} (4 × strength + weight). At the top strength level the game keeps weight at its lowest.</p>` : ""}`
          : `<p class="small muted">This save's physique record wasn't found.</p>`}
        <p class="small muted">Both copies the game keeps are set together, the level's progress starts again at 0, and the look values the game works out from the body follow.${who === "jason" ? " Jason's strength stops one level below Lucia's, the last level a game-written save shows for him." : ""}</p>
      </div>
    </div>
    <div class="grid-2" style="margin-top:16px">
      <div class="panel">
        <div class="panel-head"><h2>Skills and special meter</h2></div>
        ${p.skills ? `<div class="small muted" style="margin-bottom:8px">Skill values now: ${p.skills.values.join(", ")}</div>
          <div class="row"><input class="input num-in" style="max-width:90px" inputmode="numeric" value="${p.skills.max}" id="c-skill" aria-label="Skill value">
            <button class="btn small" id="c-skill-go" ${charUi.exp ? "" : "disabled"}>Raise skills</button><span class="pill warn">experimental</span></div>
          <p class="small muted">Raises the seven skill values up to ${p.skills.max}; never lowers one.</p>
          <div class="row" style="margin-top:10px"><span class="small">Special meter ${p.meter.value} of ${p.meter.max}</span><button class="btn small" id="c-meter" ${p.meter.value >= p.meter.max ? "disabled" : ""}>Fill</button></div>
          <p class="small muted">The game rewrites the meter when it saves, so it may not stay full.</p>` : `<p class="small muted">This save's character attributes weren't found.</p>`}
      </div>
      <div class="panel">
        <div class="panel-head"><h2>Body armour</h2>${p.armour ? `<span class="pill ${p.armour.value ? "ok" : ""}">${Math.round(p.armour.value)} of ${Math.round(p.armour.max || p.armour.full)}</span>` : ""}</div>
        ${p.armour ? `<p class="small muted">${p.armour.vest ? "You own the vest." : "Buy the body armour vest in game first: the armour belongs to it."} The game shows the armour while the vest is worn; put it on at a wardrobe.</p>
          <button class="btn small" id="c-armour" ${p.armour.vest && p.armour.value < p.armour.full ? "" : "disabled"}>Fill armour</button>` : `<p class="small muted">This save's armour record wasn't found.</p>`}
      </div>
    </div>
    <div class="panel" style="margin-top:16px">
      <div class="panel-head"><h2>Stats</h2><span class="pill">${data.stats.length} named${data.statsMissing ? `, ${data.statsMissing} not in this save yet` : ""}</span></div>
      <div class="chips" style="margin-bottom:12px">${cats.map((c) => `<button class="btn small ${c.key === charUi.cat ? "primary" : "ghost"}" data-cat="${c.key}">${esc(c.label)}</button>`).join("")}</div>
      ${cat && cat.note ? `<div class="note" style="margin-bottom:12px">${esc(cat.note)}</div>` : ""}
      <label class="small muted" style="display:block;margin-bottom:8px"><input type="checkbox" id="c-total" ${charUi.keepTotal ? "checked" : ""}> Move the game total with Lucia's and Jason's values</label>
      <div class="table-wrap"><table class="data"><thead><tr><th>Stat</th><th class="right">Game total</th><th class="right">Lucia</th><th class="right">Jason</th></tr></thead><tbody>
        ${rows.map((s) => `<tr><td><div class="cell-name">${esc(s.label)}${s.risk === "danger" ? ' <span class="pill warn">trophy</span>' : ""}</div><div class="cell-sub">${esc(s.help)}${s.unit !== "flag" && s.cap ? ` Up to ${UNIT[s.unit].cap(s.cap).toLocaleString()}${UNIT[s.unit].suffix}.` : ""}</div></td>
          ${["total", "lucia", "jason"].map((w) => `<td class="right">${charCell(s, w)}</td>`).join("")}</tr>`).join("")}
      </tbody></table></div>
      <p class="small muted">Labels are the game's own. Times are in hours and distances in kilometres; STUMF converts them to what the save stores.</p>
    </div>`;

  const send = async (action, payload) => {
    try {
      const r = await api("POST", "/api/save/character", { action, experimental: charUi.exp, ...payload });
      afterEdit(r, r.label || "Done.");
      charDraw(body, r.character);
    } catch (e) { fail(e); }
  };
  $$("[data-cw]", body).forEach((b) => b.onclick = () => { charUi.who = Number(b.dataset.cw); charDraw(body, data); });
  $("#c-exp", body).onchange = (e) => { charUi.exp = e.target.checked; charDraw(body, data); };
  $("#c-total", body).onchange = (e) => { charUi.keepTotal = e.target.checked; };
  $$("[data-cat]", body).forEach((b) => b.onclick = () => { charUi.cat = b.dataset.cat; charDraw(body, data); });
  $$("[data-bar-go]", body).forEach((b) => b.onclick = () => send("bar", { who, bar: b.dataset.barGo, value: Number($(`[data-bar="${b.dataset.barGo}"]`, body).value) }));
  $$("[data-bar-max]", body).forEach((b) => b.onclick = () => send("bar", { who, bar: b.dataset.barMax, value: 100 }));
  $$("[data-level]", body).forEach((s) => s.onchange = () => send("level", { who, level: s.dataset.level, value: Number(s.value) }));
  const skill = $("#c-skill-go", body);
  if (skill) skill.onclick = () => send("skills", { who, value: Number($("#c-skill", body).value) });
  const meter = $("#c-meter", body);
  if (meter) meter.onclick = () => send("meter", { who });
  const armour = $("#c-armour", body);
  if (armour) armour.onclick = () => send("armour", { who });
  $$("[data-stat]", body).forEach((input) => input.onchange = () => {
    const [key, w] = input.dataset.stat.split(":");
    const s = data.stats.find((x) => x.key === key);
    const value = s.unit === "flag" ? input.value === "true" : UNIT[s.unit].read(input.value);
    send("stat", { key, who: w, value, keepTotal: charUi.keepTotal });
  });
}

function charCell(s, w) {
  const v = s.values[w];
  if (!v) return `<span class="cell-sub">—</span>`;
  if (s.unit === "flag") return `<select class="input" style="max-width:100px" data-stat="${s.key}:${w}"><option value="true" ${v.value ? "selected" : ""}>Yes</option><option value="false" ${!v.value ? "selected" : ""}>No</option></select>`;
  const u = UNIT[s.unit];
  return `<input class="input num-in" style="max-width:120px" inputmode="decimal" value="${esc(u.show(v.value))}" data-stat="${s.key}:${w}" aria-label="${esc(s.label)} ${w}">${u.suffix ? `<div class="cell-sub">${u.suffix}</div>` : ""}`;
}
