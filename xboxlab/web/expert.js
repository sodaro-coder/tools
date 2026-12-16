/* STUMF's Mods: Expert areas. "All stats" (every stat row in the save) and "Save tree" (raw values in every section,
   with search). Each edit is checked against the value it replaces and can be undone. */
"use strict";
(function () {
  const st = { q: "", owner: "all", type: "all" };
  const tree = { section: null, path: [], sections: null, q: "" };
  const LIMIT = 300;

  /* Read an edited value: booleans from a select, numbers that must be finite. */
  const readValue = (input, isBool) => {
    if (isBool) return input.value === "true";
    const t = String(input.value).trim().replace(",", ".");
    const v = Number(t);
    return t === "" || !Number.isFinite(v) ? NaN : v;
  };

  defineArea({
    id: "stats", label: "All stats", group: "Expert", icon: "list", needs: "stats",
    about: "Every stat row in the save, searchable, by who it belongs to. For stats the Character area doesn't name.",
    async render(host, ctx) {
      const rows = (await ctx.get("/api/save/stats")).rows;
      const owners = ["all", ...new Set(rows.map((r) => r.owner))];
      const types = ["all", ...new Set(rows.map((r) => r.type))];
      host.innerHTML = `${note("<b>These are the save's raw stat rows.</b> Names come from public research and may be partial. Change one stat at a time and test it in game; money stats are kept in step by the Money area.")}<div class="mt-s"></div>
        ${card({ body: `<div class="list-tools">${searchBox("stat-q", `Search ${rows.length.toLocaleString()} stats, e.g. accuracy or kills`, st.q)}
            <select class="input auto" id="stat-owner" aria-label="Whose stats">${owners.map((o) => `<option value="${esc(o)}" ${st.owner === o ? "selected" : ""}>${o === "all" ? "Everyone" : esc(o)}</option>`).join("")}</select>
            <select class="input auto" id="stat-type" aria-label="Value type">${types.map((t) => `<option value="${esc(t)}" ${st.type === t ? "selected" : ""}>${t === "all" ? "Every type" : esc(t)}</option>`).join("")}</select></div>
          <div id="stat-table"></div>` })}`;
      const draw = () => {
        const q = st.q.toLowerCase();
        const list = rows.filter((r) => (st.owner === "all" || r.owner === st.owner) && (st.type === "all" || r.type === st.type) && (!q || `${r.name} ${r.qualifier}`.toLowerCase().includes(q)));
        $("#stat-table", host).innerHTML = list.length ? `<div class="table-wrap tall"><table class="data"><thead><tr><th>Stat</th><th>Who</th><th>Type</th><th class="right">Value</th></tr></thead><tbody>
          ${list.slice(0, LIMIT).map((r) => `<tr><td><div class="cell-name">${esc(r.name.replace(/_/g, " "))}</div>${r.qualifier ? `<div class="cell-sub">${esc(r.qualifier)}</div>` : ""}</td><td>${esc(r.owner)}</td><td class="cell-sub">${esc(r.type)}</td>
            <td class="right">${r.protected ? `<span class="num">${Number(r.value).toLocaleString()}</span><div class="cell-sub">Kept in step by Money</div>`
              : r.type === "bool" ? `<select class="input auto" data-id="${esc(r.id)}" aria-label="${esc(r.name)}"><option value="true" ${r.value ? "selected" : ""}>On</option><option value="false" ${!r.value ? "selected" : ""}>Off</option></select>`
              : `<input class="input num" style="max-width:150px;margin-left:auto" inputmode="decimal" value="${esc(r.value)}" data-id="${esc(r.id)}" aria-label="${esc(r.name)}${r.qualifier ? ` ${esc(r.qualifier)}` : ""}">`}</td></tr>`).join("")}
          </tbody></table></div>${list.length > LIMIT ? `<p class="list-meta">Showing ${LIMIT} of ${list.length.toLocaleString()}. Search to narrow it down.</p>` : ""}`
          : emptyState({ ic: "search", title: "No stats match", text: "Try another word, or set Who and Type back to all." });
        $$("#stat-table [data-id]", host).forEach((input) => {
          const r = rows.find((x) => x.id === input.dataset.id);
          input.onchange = async () => {
            const value = readValue(input, r.type === "bool");
            if (Number.isNaN(value) || (typeof value === "number" && (value < r.min || value > r.max))) { toast(`${r.name}: enter a number from ${r.min} to ${r.max}.`, "bad"); input.value = r.value; return; }
            input.disabled = true;
            const res = await saveEdit("/api/save/stat", { group: r.group, row: r.row, value, expect: r.value }, (x) => `${r.name.replace(/_/g, " ")}: ${r.value} → ${x.new}`);
            if (res) r.value = res.new;
            if (input.isConnected) { input.disabled = false; input.value = r.type === "bool" ? String(Boolean(r.value)) : r.value; }
          };
          if (input.tagName === "INPUT") input.onkeydown = (e) => { if (e.key === "Enter") input.blur(); if (e.key === "Escape") { input.value = r.value; input.blur(); } };
        });
      };
      draw();
      $("#stat-q", host).oninput = debounce((e) => { st.q = e.target.value; draw(); }, 150);
      $("#stat-owner", host).onchange = (e) => { st.owner = e.target.value; draw(); };
      $("#stat-type", host).onchange = (e) => { st.type = e.target.value; draw(); };
    },
  });

  defineArea({
    id: "tree", label: "Save tree", group: "Expert", icon: "tree",
    about: "Every value in every section of the save, with search. Numbers and on/off switches can be changed.",
    async render(host, ctx) {
      if (!tree.sections) tree.sections = (await ctx.get("/api/save/sections")).sections;
      host.innerHTML = `${note("<b>This changes raw values.</b> Only numbers and on/off switches can be changed. Each edit is checked and can be undone, but the game may not expect every value: change one thing, then test it.", "warn")}<div class="mt-s"></div>
        <div class="list-tools">${searchBox("adv-q", "Search keys, names or values across the whole save", tree.q)}</div>
        <div class="split"><nav class="navlist" id="sec-list" aria-label="Sections">${tree.sections.map((s) => `<button data-sec="${s.index}" aria-current="${tree.section === s.index}"><span>${esc(s.name)}</span><span class="faint small">${bytes(s.bytes)}</span></button>`).join("")}</nav>
          <div class="card" id="tree-box" style="min-height:320px"></div></div>`;
      $$("[data-sec]", host).forEach((b) => b.onclick = () => { tree.section = Number(b.dataset.sec); tree.path = []; tree.q = ""; $("#adv-q", host).value = ""; markSection(host); drawNode(host); });
      $("#adv-q", host).oninput = debounce((e) => { tree.q = e.target.value; tree.q.trim() ? search(host) : drawNode(host); }, 300);
      if (tree.q.trim()) await search(host);
      else await drawNode(host);
    },
  });

  function markSection(host) { $$("[data-sec]", host).forEach((x) => x.setAttribute("aria-current", String(Number(x.dataset.sec) === tree.section))); }

  async function drawNode(host) {
    const box = $("#tree-box", host);
    if (!box) return;
    if (tree.section === null) { box.innerHTML = emptyState({ ic: "tree", title: "Pick a section", text: "Choose a section on the left, or search the whole save." }); return; }
    const { section, path } = tree;
    let node;
    try { node = await api("POST", "/api/save/tree", { section, path }); }
    catch (e) { box.innerHTML = errorState(e); const r = $("[data-retry]", box); if (r) r.onclick = () => drawNode(host); return; }
    if (tree.section !== section || tree.path !== path || !box.isConnected) return;
    const sec = tree.sections.find((s) => s.index === section);
    const crumbs = [`<button data-depth="0">${esc(sec ? sec.name : "section")}</button>`, ...path.map((p, i) => `<span>/</span><button data-depth="${i + 1}">${esc(typeof p === "number" ? `[${p}]` : p)}</button>`)].join("");
    box.innerHTML = `<div class="crumbs-path">${crumbs}</div>${node.kind === "scalar" ? `<pre class="code">${esc(JSON.stringify(node.value))}</pre>`
      : `<div class="table-wrap tall"><table class="data"><thead><tr><th>Key</th><th>Contents</th></tr></thead><tbody>${node.children.map((c, i) => `<tr>
        <td><div class="cell-name">${esc(c.name)}</div>${c.name !== String(c.key) ? `<div class="cell-sub mono">${esc(c.key)}</div>` : ""}</td>
        <td>${c.kind === "scalar" ? (c.editable ? (typeof c.value === "boolean" ? `<select class="input auto" data-raw="${i}" aria-label="${esc(c.name)}"><option value="true" ${c.value ? "selected" : ""}>true</option><option value="false" ${!c.value ? "selected" : ""}>false</option></select>`
            : `<input class="input num" style="max-width:200px" data-raw="${i}" value="${esc(c.value)}" aria-label="${esc(c.name)}">`) : `<span class="faint mono small">${esc(JSON.stringify(c.value).slice(0, 120))}</span>`)
          : `<button class="btn sm ghost" data-open="${i}">${c.kind === "object" ? "Object" : "List"} of ${c.size} ${icon("arrow")}</button>`}</td></tr>`).join("") || `<tr><td colspan="2" class="faint">Empty</td></tr>`}</tbody></table></div>
        ${node.truncated ? `<p class="list-meta">Showing the first ${node.children.length} of ${node.size}.</p>` : ""}`}`;
    $$("[data-depth]", box).forEach((b) => b.onclick = () => { tree.path = path.slice(0, Number(b.dataset.depth)); drawNode(host); });
    $$("[data-open]", box).forEach((b) => b.onclick = () => { tree.path = [...path, node.children[Number(b.dataset.open)].key]; drawNode(host); });
    $$("[data-raw]", box).forEach((input) => {
      const c = node.children[Number(input.dataset.raw)];
      input.onchange = async () => {
        const value = readValue(input, typeof c.value === "boolean");
        if (Number.isNaN(value)) { toast(`${c.name}: enter a number.`, "bad"); input.value = c.value; return; }
        input.disabled = true;
        const r = await saveEdit("/api/save/raw", { section, path: [...path, c.key], value, expect: c.value }, (x) => `${c.name}: ${c.value} → ${x.new}`);
        if (r) c.value = r.new;
        if (input.isConnected) { input.disabled = false; input.value = typeof c.value === "boolean" ? String(c.value) : c.value; }
      };
      if (input.tagName === "INPUT") input.onkeydown = (e) => { if (e.key === "Enter") input.blur(); if (e.key === "Escape") { input.value = c.value; input.blur(); } };
    });
  }

  async function search(host) {
    const box = $("#tree-box", host);
    const q = tree.q;
    box.innerHTML = loading("Searching the save…");
    let hits;
    try { hits = (await api("GET", `/api/save/search?q=${encodeURIComponent(q)}`)).hits; }
    catch (e) { box.innerHTML = errorState(e, false); return; }
    if (q !== tree.q || !box.isConnected) return;
    box.innerHTML = hits.length ? `<h3 style="margin:0 0 12px">${plural(hits.length, "match", "matches")}</h3><div class="navlist">${hits.map((h, i) => `<button data-hit="${i}"><span><span class="cell-name">${esc(h.name)}</span>
        <span class="cell-sub" style="display:block">${esc((tree.sections[h.section] || {}).name || h.section)} / ${esc(h.path.slice(-3).join(" / "))}</span></span><span class="faint small mono">${esc(h.preview)}</span></button>`).join("")}</div>`
      : emptyState({ ic: "search", title: "Nothing found", text: "Try an item name like “ammo_pistol” or a stat like “accuracy”." });
    $$("[data-hit]", box).forEach((b) => b.onclick = () => {
      const h = hits[Number(b.dataset.hit)];
      const leaf = !/^(object|array|list)/.test(h.preview);
      tree.section = h.section; tree.path = leaf ? h.path.slice(0, -1) : h.path; tree.q = "";
      $("#adv-q", host).value = "";
      markSection(host);
      drawNode(host);
    });
  }

  /* Open a place in the save tree from elsewhere (the Compare tab). */
  window.Expert = { openTree(section, path) { tree.section = section; tree.path = path || []; tree.q = ""; App.go("#/edit/tree"); } };
})();
