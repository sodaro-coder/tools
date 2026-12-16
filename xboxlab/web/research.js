/* STUMF's Mods: Research. Name and hash lookup, research datasets, a read-only file scan, what works on Xbox, public
   research leads, and the experiment ledger. Uses /api/research/*. */
"use strict";
(function () {
  const TONE = { VERIFIED: "ok", DOCUMENTED: "ok", EXPERIMENTAL: "warn", UNKNOWN: "", DISPROVED: "bad" };
  const ui = { q: "", file: "", scan: null };

  definePage({
    id: "research",
    async render(view) {
      view.innerHTML = `<div class="page-head"><div><span class="eyebrow">Tools · names, scans, ledger</span><h1>Research</h1>
          <p class="lede">Look up save names and hashes, scan files you own for leads, and keep a record of what you've actually tested.</p></div></div>
        ${card({ title: "Name and hash lookup", sub: "A hash like 7c407083, or a name like currency_cash.",
          body: `<div class="list-tools">${searchBox("lk-q", "Hash or name", ui.q)}<select class="input auto" id="lk-file" aria-label="Where to look"><option value="">Built-in names only</option></select><button class="btn primary" id="lk-go">${icon("search")}Look up</button></div><div id="lk-out"></div>` })}
        <div class="mt"></div>
        <div class="grid-2">
          ${card({ title: "Research datasets", sub: "Ticked datasets are on this PC. Click one to download or refresh it from the public MIT-licensed database.", body: `<div id="ds">${loading()}</div>`, foot: `<button class="btn" id="ds-all">${icon("download")}Download all</button>` })}
          ${card({ title: "What works on Xbox", body: `<div id="cap">${loading()}</div>` })}
        </div>
        <div class="mt"></div>
        ${card({ title: "Public research leads", sub: "What others have reported about GTA VI. Not tested by STUMF, and not a promise it works on Xbox.", body: `<div id="fd">${loading()}</div>` })}
        <div class="mt"></div>
        ${card({ title: "File scan", sub: "Read-only. Finds readable strings about markets, phone apps, abilities, economy and unlocks. A match is a lead, not proof a feature exists.",
          body: `<div id="sc-out">${ui.scan ? "" : `<p class="faint small">No scan yet.</p>`}</div>`,
          foot: `<button class="btn" id="sc-go">${icon("folder")}Scan a folder</button><button class="btn ghost" id="sc-export" ${ui.scan ? "" : "disabled"}>${icon("download")}Export report</button>` })}
        <div class="mt"></div>
        ${card({ title: "Experiment ledger", sub: "Write down what you test so results can be repeated.", body: `<div id="ex">${loading()}</div>`, foot: `<button class="btn" id="ex-new">${icon("plus")}New record</button>` })}`;

      const lookup = async () => {
        ui.q = $("#lk-q", view).value.trim();
        ui.file = $("#lk-file", view).value;
        const out = $("#lk-out", view);
        if (!ui.q) { out.innerHTML = ""; toast("Type a hash or name first.", "info"); return; }
        out.innerHTML = loading("Looking up…");
        try {
          const { hits } = await api("GET", `/api/research/lookup?q=${encodeURIComponent(ui.q)}&file=${encodeURIComponent(ui.file)}`);
          out.innerHTML = hits.length ? `<div class="table-wrap tall mt-s"><table class="data"><tbody>${hits.map((h) => `<tr><td class="cell-sub">${esc(h.source)}</td>${h.fields.map((f) => `<td class="mono small">${esc(f)}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`
            : emptyState({ ic: "search", title: "No matches", text: "Try the other form: a name instead of a hash, or download more datasets." });
        } catch (e) { out.innerHTML = errorState(e, false); }
      };
      onPress($("#lk-go", view), lookup);
      $("#lk-q", view).onkeydown = (e) => { if (e.key === "Enter") $("#lk-go", view).click(); };

      const drawDatasets = async () => {
        const ds = await api("GET", "/api/research/datasets").catch((e) => ({ datasets: [], error: e }));
        if (!view.isConnected) return;
        const sel = $("#lk-file", view);
        sel.innerHTML = `<option value="">Built-in names only</option>` + ds.datasets.filter((d) => d.downloaded).map((d) => `<option value="${esc(d.file)}" ${ui.file === d.file ? "selected" : ""}>${esc(d.label)}</option>`).join("");
        $("#ds", view).innerHTML = ds.error ? errorState(ds.error, false) : ds.datasets.length ? `<div class="chips">${ds.datasets.map((d) => `<button type="button" class="chip" data-ds="${esc(d.label)}" aria-pressed="${d.downloaded}" title="${d.downloaded ? `On this PC, ${bytes(d.size)}` : "Not downloaded"}">${d.downloaded ? icon("tick") : icon("download")}${esc(d.label)}</button>`).join("")}</div>` : `<p class="faint">No datasets listed.</p>`;
        $$("[data-ds]", view).forEach((c) => onPress(c, () => dl(c.dataset.ds)));
      };
      const dl = async (label) => {
        const b = busy("Downloading research data", label === "*" ? "Every dataset" : label);
        try { await runJob(api("POST", "/api/research/download", { label }), b.stage); b.close(); toast("Download finished."); drawDatasets(); }
        catch (e) { b.close(); fail(e); }
      };
      onPress($("#ds-all", view), () => dl("*"));
      drawDatasets();

      api("GET", "/api/research/capabilities").catch(() => ({ games: [] })).then((cap) => {
        if (!view.isConnected) return;
        $("#cap", view).innerHTML = (cap.games || []).length ? `<div class="table-wrap"><table class="data"><thead><tr><th>Game</th><th>Status</th><th>How</th></tr></thead><tbody>${cap.games.map((g) => `<tr><td class="cell-name">${esc(g.name)}<div class="cell-sub">${esc(g.platform)}</div></td>
          <td>${badge(String(g.status || "").toLowerCase(), TONE[g.status] || "")}</td><td>${esc(g.method)}<div class="cell-sub">${esc(g.write_support)}</div></td></tr>`).join("")}</tbody></table></div>` : `<p class="faint">No capability notes on this PC.</p>`;
      });

      api("GET", "/api/research/findings").then((fd) => {
        if (!view.isConnected) return;
        const list = fd.findings || [];
        const safeLink = (u) => /^https:\/\/[^\s"'<>]+$/.test(u || "") ? u : "";
        $("#fd", view).innerHTML = !list.length ? `<p class="faint">No research leads on this PC.</p>`
          : `${fd.reviewed_utc ? `<p class="faint small">Reviewed ${esc(when(fd.reviewed_utc))}.</p>` : ""}<ul class="plain-list leads">${list.map((f) => {
            const link = safeLink(f.source);
            return `<li><div class="row between"><b>${esc(String(f.category || f.id || "").replace(/_/g, " "))}</b><span class="row nowrap">${badge(String(f.status || "unknown").replace(/_/g, " ").toLowerCase(), TONE[String(f.status || "").split("_")[0]] || "")}${f.confidence ? badge(`confidence: ${f.confidence}`) : ""}</span></div>
              <p>${esc(f.observation)}</p>
              <p class="faint small">${f.build ? `Build: ${esc(f.build)}. ` : ""}${f.next_test ? `Next test: ${esc(f.next_test)}` : ""}${link ? ` <a href="${esc(link)}" target="_blank" rel="noopener noreferrer">Source</a>` : ""}</p></li>`;
          }).join("")}</ul>`;
      }).catch((e) => { if (view.isConnected) $("#fd", view).innerHTML = errorState(e, false); });

      const drawScan = () => {
        const r = ui.scan;
        if (!r) return;
        $("#sc-out", view).innerHTML = `<p><b>${plural(r.files_scanned, "file")}</b> scanned, <b>${plural(r.findings_count, "lead")}</b>, ${r.skipped_count} skipped.</p>
          ${r.findings.length ? `<div class="table-wrap tall"><table class="data"><thead><tr><th>Lead</th><th>File</th><th class="right">Offset</th><th>Text</th></tr></thead><tbody>${r.findings.slice(0, 1000).map((f) => `<tr><td>${esc(f.category.replace(/_/g, " "))}</td><td class="cell-sub">${esc(f.file)}</td><td class="right num">0x${f.offset.toString(16)}</td><td class="small">${esc(f.evidence)}</td></tr>`).join("")}</tbody></table></div>` : ""}`;
        $("#sc-export", view).disabled = false;
      };
      drawScan();
      onPress($("#sc-go", view), async () => {
        const root = await App.pickPath("folder", "Choose a folder to scan");
        if (!root) return;
        const b = busy("Scanning files", "Starting…");
        try { ui.scan = await runJob(api("POST", "/api/research/scan", { root }), b.stage); b.close(); drawScan(); }
        catch (e) { b.close(); fail(e); }
      });
      onPress($("#sc-export", view), async () => {
        const p = await App.pickPath("save", "Save the scan report");
        if (p) toast(`Saved ${(await api("POST", "/api/research/export", { path: p })).path}`);
      });

      const drawLedger = async () => {
        const r = await api("GET", "/api/research/experiments").catch((e) => ({ experiments: [], error: e }));
        if (!view.isConnected) return;
        $("#ex", view).innerHTML = r.error ? errorState(r.error, false) : r.experiments.length ? `<div class="table-wrap tall"><table class="data"><thead><tr><th>Experiment</th><th>Status</th><th>Observed</th></tr></thead><tbody>${r.experiments.map((x) => `<tr><td class="cell-name">${esc(x.title)}<div class="cell-sub">${esc(x.hypothesis)}</div></td>
          <td>${badge(String(x.status || "").toLowerCase(), TONE[x.status] || "")}</td><td>${esc(x.observed)}</td></tr>`).join("")}</tbody></table></div>`
          : emptyState({ ic: "flask", title: "No records yet", text: "Write down what you test so results can be repeated." });
      };
      drawLedger();
      onPress($("#ex-new", view), () => dialog({ title: "New experiment record", wide: true,
        body: `<div class="field"><label for="xf-title">Title</label><input class="input" id="xf-title" data-f="title"></div>
          <div class="field"><label for="xf-h">What you expect to happen</label><input class="input" id="xf-h" data-f="hypothesis"></div>
          <div class="field"><label for="xf-env">Setup (console, game version, STUMF version)</label><input class="input" id="xf-env" data-f="environment"></div>
          <div class="field"><label for="xf-steps">Steps, one per line</label><textarea class="input" id="xf-steps" rows="4" data-f="steps"></textarea></div>
          <div class="grid-2"><div class="field"><label for="xf-exp">Success looks like</label><input class="input" id="xf-exp" data-f="expected"></div>
            <div class="field"><label for="xf-obs">What happened</label><input class="input" id="xf-obs" data-f="observed" value="Not run yet"></div></div>
          <div class="field"><label for="xf-st">Evidence status</label><select class="input" id="xf-st" data-f="status">${["EXPERIMENTAL", "VERIFIED", "DOCUMENTED", "DISPROVED", "UNKNOWN"].map((s) => `<option value="${s}">${cap(s.toLowerCase())}</option>`).join("")}</select></div>`,
        actions: [{ label: "Cancel", kind: "ghost" }, { label: "Save record", kind: "primary", run: async (box, close) => {
          const rec = Object.fromEntries($$("[data-f]", box).map((i) => [i.dataset.f, i.value.trim()]));
          const missing = $$("[data-f]", box).find((i) => !i.value.trim());
          if (missing) { toast("Fill in every field.", "info"); missing.focus(); return false; }
          const ok = await press($(".dialog-foot .btn.primary", box), async () => { await api("POST", "/api/research/experiment", rec); return true; });
          if (ok) { close(true); toast("Record saved."); drawLedger(); }
          return false;
        } }] }));
    },
  });
})();
