/* STUMF's Mods: Ammo & items. Every item both characters carry, with the quantity of each one that can change. */
"use strict";
(function () {
  const ui = { q: "", cat: "ammo", who: "all" };
  const LIMIT = 400;

  defineArea({
    id: "inventory", label: "Ammo & items", group: "Money & items", icon: "box", needs: "inventory",
    about: "How much ammo you carry and the count of every other item in the inventory.", exp: "",
    async render(host, ctx) {
      const rows = (await ctx.get("/api/save/inventory")).rows;
      const cats = [...new Set(rows.map((r) => r.category))];
      if (ui.cat !== "all" && !cats.includes(ui.cat)) ui.cat = "all";
      const people = [...new Set(rows.map((r) => r.character))];
      host.innerHTML = card({
        body: `<div class="list-tools">${seg("cat", [["all", "Everything"], ...cats.map((c) => [c, cap(c)])], ui.cat, "Kind of item")}
            ${people.length > 1 ? `<select class="input sm auto" id="inv-who" aria-label="Who">${[["all", "Both characters"], ...people.map((p) => [p, p])].map(([v, l]) => `<option value="${esc(v)}" ${ui.who === v ? "selected" : ""}>${esc(l)}</option>`).join("")}</select>` : ""}
            ${searchBox("inv-q", "Find an item", ui.q)}</div>
          <div id="inv-table"></div>`,
      }) + `<div class="mt"></div>${note("Type a new quantity and press Enter (or click away) to save it. Money items are changed on the <a href=\"#/edit/money\">Money</a> page so the bank's records stay in step.")}`;
      bindSeg(host, "cat", (v) => { ui.cat = v; ctx.reload(); });
      const who = $("#inv-who", host);
      if (who) who.onchange = () => { ui.who = who.value; draw(); };
      $("#inv-q", host).oninput = debounce((e) => { ui.q = e.target.value; draw(); }, 120);
      draw();
      function draw() {
        const q = ui.q.toLowerCase();
        const shown = rows.filter((r) => (ui.cat === "all" || r.category === ui.cat) && (ui.who === "all" || r.character === ui.who) && (!q || `${r.label} ${r.item} ${r.slot}`.toLowerCase().includes(q)));
        const box = $("#inv-table", host);
        box.innerHTML = shown.length ? `<div class="table-wrap tall"><table class="data"><thead><tr><th>Item</th><th>Who</th><th>Kind</th><th class="right">Quantity</th></tr></thead><tbody>
          ${shown.slice(0, LIMIT).map((r) => `<tr><td><div class="cell-name">${esc(r.label)}</div><div class="cell-sub">${esc(r.item)}${r.parent ? ` · inside ${esc(r.parent)}` : ""}</div></td>
            <td>${esc(r.character)}</td><td class="faint">${esc(cap(r.category))}</td>
            <td class="right">${r.category === "money" ? `<a href="#/edit/money" class="small">Change on Money</a>` : !r.editable ? `<span class="num">${Number(r.quantity).toLocaleString()}</span>`
              : `<input class="input num w-s" inputmode="numeric" value="${r.quantity}" data-id="${esc(r.id)}" aria-label="${esc(r.label)} quantity, up to ${r.max}"><div class="cell-sub">up to ${Number(r.max).toLocaleString()}</div>`}</td></tr>`).join("")}
          </tbody></table></div>${shown.length > LIMIT ? `<p class="list-meta">Showing ${LIMIT} of ${shown.length}. Search to narrow it down.</p>` : ""}`
          : emptyState({ ic: "search", title: "No matching items", text: "Try another kind or clear the search." });
        $$("input[data-id]", box).forEach((input) => {
          input.onkeydown = (e) => { if (e.key === "Enter") input.blur(); if (e.key === "Escape") { input.value = rows.find((x) => x.id === input.dataset.id).quantity; input.blur(); } };
          input.onchange = async () => {
            const r = rows.find((x) => x.id === input.dataset.id);
            const quantity = wholeNumber(input.value);
            if (isNaN(quantity)) { toast("Quantities are whole numbers.", "bad"); input.value = r.quantity; return; }
            if (quantity === r.quantity) return;
            input.disabled = true;
            const res = await ctx.edit("/api/save/quantity", { character: r.characterIndex, row: r.row, quantity, expect: r.quantity }, (x) => `${r.label}: ${r.quantity} → ${x.new}.`);
            if (!res && input.isConnected) { input.disabled = false; input.value = r.quantity; }
          };
        });
      }
    },
  });
})();
