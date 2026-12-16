/* STUMF's Mods: step 3, Review changes. The change list (newest first, undo, redo, discard) and Compare: a
   value-by-value diff against the original, another save file or a vault backup (POST /api/save/diff). */
"use strict";
(function () {
  const cmp = { result: null, payload: null, name: "", q: "", against: "original" };

  const diffValue = (v, name) => v === null || v === undefined ? `<span class="faint">–</span>`
    : `<span class="num">${esc(typeof v === "string" ? v : JSON.stringify(v))}</span>${name ? `<div class="cell-sub">${esc(name)}</div>` : ""}`;

  definePage({
    id: "review",
    render(view) {
      const s = Store.save;
      if (!s) { App.go("#/start"); return; }
      const sub = location.hash.split("/")[2] || "";
      const tab = sub === "compare" ? "compare" : "changes";
      const n = s.changes.length;
      view.innerHTML = `<div class="page-head"><div><span class="eyebrow">Step 3 of 4</span><h1>Review changes</h1>
          <p class="lede">Everything you changed in ${esc(s.info.slot || s.name)}, newest first. Undo any time; nothing is written anywhere until you save.</p></div>
          <div class="row"><a class="btn ghost" href="#/edit">${icon("edit")}Keep editing</a><a class="btn primary" href="#/send">${icon("send")}Save & send</a></div></div>
        <div class="tabs" role="tablist"><a role="tab" href="#/review" aria-selected="${tab === "changes"}">Changes${n ? ` (${n})` : ""}</a><a role="tab" href="#/review/compare" aria-selected="${tab === "compare"}">Compare values</a></div>
        <div id="rv-body"></div>`;
      if (tab === "changes") drawChanges($("#rv-body", view));
      else drawCompare($("#rv-body", view));
    },
    redraw(view) { this.render(view); },
  });

  function drawChanges(body) {
    const s = Store.save, list = s.changes.slice().reverse(), n = list.length;
    const sent = Store.sent && Store.sent.count === n && n;
    body.innerHTML = n ? `${sent ? note(`<b>These changes were sent to Xbox ${esc(when(Store.sent.at / 1000))}.</b> New edits from here on go in the next send.`, "ok", "check") + '<div class="mt-s"></div>' : ""}
      ${card({ title: `${plural(n, "change")} so far`, sub: "Each line is one undo step.", badges: s.redo ? badge(`${plural(s.redo, "step")} to redo`, "accent") : "",
        body: `<ol class="change-list">${list.map((c, i) => `<li class="change ${i === 0 ? "latest" : ""}"><span class="n">${n - i}</span><div><b>${esc(c.label)}</b><span>${esc(c.detail)}</span></div><time>${esc(when(c.at))}</time></li>`).join("")}</ol>`,
        foot: `<button class="btn" id="rv-undo">${icon("undo")}Undo the last change</button><button class="btn ghost" id="rv-redo" ${s.redo ? "" : "disabled"}>${icon("redo")}Redo</button>
          <span class="spacer"></span><button class="btn danger" id="rv-discard">${icon("trash")}Discard every change</button>` })}`
      : card({ body: emptyState({ ic: "review", title: "No changes yet", text: "Edits you make show up here in order, and each one can be undone.",
          action: `<a class="btn primary" href="#/edit">${icon("edit")}Start editing</a>${s.redo ? `<button class="btn" id="rv-redo">${icon("redo")}Redo ${plural(s.redo, "step")}</button>` : ""}` }) });
    onPress($("#rv-undo", body), App.undo);
    onPress($("#rv-redo", body), App.redo);
    onPress($("#rv-discard", body), App.discardAll);
  }

  function drawCompare(body) {
    const d = cmp.result;
    body.innerHTML = `${card({ title: "Compare values", sub: "Value by value, with names. Nothing is changed in either save.",
      body: `<div class="list-tools">${seg("against", [["original", "What I changed"]], cmp.against === "original" && d ? "original" : "")}
          <button class="btn" id="d-file">${icon("upload")}Another save file…</button><button class="btn" id="d-vault">${icon("vault")}A vault backup…</button>
          ${searchBox("d-q", "Filter: a name, stat, item or value", cmp.q)}</div>` })}
      <div class="mt-s" id="d-out">${d ? "" : card({ body: emptyState({ ic: "review", title: "Pick what to compare", text: "“What I changed” compares this save with how it was when you opened it. Or compare it with another save, such as an older backup." }) })}</div>`;
    const run = async (payload) => {
      const out = $("#d-out", body);
      out.innerHTML = card({ body: loading("Comparing…") });
      try {
        const q = `q=${encodeURIComponent(cmp.q)}`;
        cmp.result = payload instanceof Blob ? await api("POST", `/api/save/diff?name=${encodeURIComponent(cmp.name)}&${q}`, payload) : await api("POST", `/api/save/diff?${q}`, payload);
        cmp.payload = payload;
      } catch (e) { out.innerHTML = card({ body: errorState(e, false) }); return; }
      if (body.isConnected) drawCompare(body);
    };
    bindSeg(body, "against", () => { cmp.against = "original"; run({ against: "original" }); });
    onPress($("#d-file", body), async () => { const f = await App.pickFile(); if (f) { cmp.against = "file"; cmp.name = f.name; await run(f); } });
    onPress($("#d-vault", body), async () => {
      const backups = (await api("GET", "/api/vault")).backups.filter((b) => b.valid);
      if (!backups.length) { toast("Nothing in the Save Vault yet.", "info"); return; }
      const pickedIdx = await dialog({ title: "Compare with a backup", intro: "Untouched copies of the saves you've opened, newest first.", wide: true,
        body: `<div class="navlist" style="max-height:52vh;overflow:auto">${backups.slice(0, 200).map((b, i) => `<button data-b="${i}"><span><span class="cell-name">${esc(b.original_name)}</span><span class="cell-sub" style="display:block">${esc(when(b.created_utc))}</span></span><span class="faint small">${bytes(b.size_bytes)}</span></button>`).join("")}</div>`,
        onMount: (box, close) => $$("[data-b]", box).forEach((x) => x.onclick = () => close(Number(x.dataset.b))) });
      if (pickedIdx === null || pickedIdx === undefined) return;
      cmp.against = "vault";
      await run({ against: "vault", path: backups[pickedIdx].path });
    });
    $("#d-q", body).oninput = debounce((e) => { cmp.q = e.target.value; if (cmp.payload) run(cmp.payload); }, 400);
    if (!d) return;
    const changedMoney = (d.money || []).filter((m) => !m.same);
    $("#d-out", body).innerHTML = `<div class="stats" style="margin-bottom:16px">
        <div class="stat"><span>Changed values</span><b>${d.counts.changed.toLocaleString()}</b></div><div class="stat"><span>Added</span><b>${d.counts.added.toLocaleString()}</b></div>
        <div class="stat"><span>Removed</span><b>${d.counts.removed.toLocaleString()}</b></div><div class="stat"><span>Compared with</span><b style="font-size:15px">${esc(d.against)}</b></div></div>
      ${d.money && d.money.length ? card({ title: "Money", badges: badge(`${changedMoney.length} changed`), body: `<div class="table-wrap"><table class="data"><thead><tr><th>Who</th><th>Account</th><th class="right">${esc(d.against)}</th><th class="right">This save</th></tr></thead><tbody>
          ${d.money.map((m) => `<tr><td>${esc(m.who)}</td><td>${esc(m.what)}</td><td class="right num">${m.left === null ? "–" : money(m.left)}</td><td class="right num ${m.same ? "" : "accent-text"}">${m.right === null ? "–" : money(m.right)}</td></tr>`).join("")}</tbody></table></div>` }) + '<div class="mt-s"></div>' : ""}
      ${card({ title: "By section", sub: `${plural(d.identicalSections, "section")} identical.`, body: d.sections.length ? `<div class="table-wrap"><table class="data"><thead><tr><th>Section</th><th class="right">Changed</th><th class="right">Added</th><th class="right">Removed</th></tr></thead><tbody>
          ${d.sections.map((x) => `<tr><td class="cell-name">${esc(x.name)}</td><td class="right num">${x.changed}</td><td class="right num">${x.added}</td><td class="right num">${x.removed}</td></tr>`).join("")}</tbody></table></div>` : `<p class="faint">The saves hold the same values.</p>` })}
      <div class="mt-s"></div>
      ${d.rows.length ? card({ title: "Every difference", body: `<div class="table-wrap tall"><table class="data"><thead><tr><th>What</th><th>Where</th><th class="right">Before</th><th class="right">After</th><th></th></tr></thead><tbody>
          ${d.rows.map((r, i) => `<tr><td>${badge(r.kind, r.kind === "changed" ? "" : r.kind === "added" ? "ok" : "bad")} <span class="cell-name">${esc(r.what || r.names[r.names.length - 1] || r.sectionName)}</span></td>
            <td class="cell-sub">${esc(r.sectionName)} / ${esc(r.names.slice(2).join(" / "))}</td><td class="right">${diffValue(r.old, r.oldName)}</td><td class="right">${diffValue(r.new, r.newName)}</td>
            <td class="right">${r.path.length && r.kind !== "removed" ? `<button class="btn sm ghost" data-goto="${i}">Open</button>` : ""}</td></tr>`).join("")}</tbody></table></div>
          ${d.truncated ? `<p class="list-meta">Showing ${d.shown.toLocaleString()} of ${d.total.toLocaleString()}. Filter to narrow it down.</p>` : ""}` })
        : d.total ? card({ body: emptyState({ ic: "search", title: "No difference matches the filter" }) }) : card({ body: emptyState({ ic: "check", title: "No differences", text: "Both saves hold the same values." }) })}`;
    $$("[data-goto]", body).forEach((b) => b.onclick = () => { const r = d.rows[Number(b.dataset.goto)]; window.Expert.openTree(r.section, r.path.slice(0, -1)); });
  }

  /* A new save or new edits make an old comparison stale. */
  Store.on((what) => { if (what === "save") { cmp.result = null; cmp.payload = null; } });
})();
