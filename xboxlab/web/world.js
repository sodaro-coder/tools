/* STUMF's Mods: World & cheats. Revealing the map, gym memberships and the story cheats.
   GET /api/save/cheats; POST /api/save/map, /api/save/gyms {ids}, /api/save/cheats {ids, storyFlag}. */
"use strict";
(function () {
  const ARROW = { UP: "↑", DOWN: "↓", LEFT: "←", RIGHT: "→" };

  defineArea({
    id: "world", label: "World & cheats", group: "Shortcuts", icon: "map",
    about: "Reveal the whole map, get gym memberships and unlock the story cheats.",
    exp: "gym memberships not yet seen in a game-written save",
    async render(host, ctx) {
      const data = await ctx.get("/api/save/cheats");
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
      <div class="mt"></div>${note("<b>Using a cheat turns off trophies and saving for that session</b>, as the game warns. A cheat shows “not in this save yet” until the game has listed it, usually after the first chapters.")}`;

      const story = () => { const s = $("#ch-story", host); return s.checked && !s.disabled; };
      const run = (ids) => ctx.edit("/api/save/cheats", { ids, storyFlag: story() }, (r) => r.unlocked && r.unlocked.length ? `Unlocked ${plural(r.unlocked.length, "cheat")}.` : story() ? "Cheats can now be used before the story ends." : "Nothing new to unlock.");
      onPress($("#map-all", host), () => ctx.edit("/api/save/map", {}, (r) => `Map revealed: ${r.added} regions added, ${r.visited} marked visited.`));
      onPress($("#gym-all", host), () => ctx.edit("/api/save/gyms", { ids: getGyms.map((x) => x.id) }, (r) => `Added ${plural(r.added.length, "gym membership")}.`));
      onPress($("#ch-all", host), () => {
        if (!open.length && !story()) { toast("Tick “Let me use cheats before the story ends” first.", "info"); return null; }
        return run(open.map((c) => c.unlock));
      });
      $$("[data-cheat]", host).forEach((b) => onPress(b, () => run([b.dataset.cheat])));
    },
  });
})();
