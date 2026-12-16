/* STUMF's Mods: Save Vault. Untouched, fingerprinted copies of every save you opened or pulled: reopen one, export a
   verified copy, check one again, or move the vault. GET /api/vault; POST /api/vault/{open,export,verify,root}. */
"use strict";
(function () {
  const ui = { q: "" };

  definePage({
    id: "vault",
    async render(view) {
      view.innerHTML = `<div class="page-head"><div><span class="eyebrow">Tools · backups</span><h1>Save Vault</h1>
          <p class="lede">An untouched copy of every save you open or pull, each checked against its SHA-256 fingerprint before it can be used again.</p></div>
          <div class="row"><button class="btn" id="v-root">${icon("folder")}Change folder</button></div></div><div id="v-list">${card({ body: loading("Reading the vault…") })}</div>`;
      onPress($("#v-root", view), async () => {
        const p = await App.pickPath("folder", "Choose a vault folder");
        if (!p) return;
        await api("POST", "/api/vault/root", { root: p });
        toast("Vault folder changed.");
        draw(view);
      });
      draw(view);
    },
  });

  async function draw(view) {
    const box = $("#v-list", view);
    if (!box) return;
    let data;
    try { data = await api("GET", "/api/vault"); }
    catch (e) { box.innerHTML = card({ body: errorState(e) }); const r = $("[data-retry]", box); if (r) r.onclick = () => draw(view); return; }
    if (!box.isConnected) return;
    const { root, backups } = data;
    const bad = backups.filter((b) => !b.valid).length;
    box.innerHTML = card({ title: plural(backups.length, "backup"), sub: `Folder: <span class="mono">${esc(root)}</span>`, badges: bad ? badge(`${bad} failed the check`, "bad") : backups.length ? badge("All verified", "ok") : "",
      body: backups.length ? `<div class="list-tools">${searchBox("v-q", "Find a save by name", ui.q)}</div><div id="v-rows"></div>`
        : emptyState({ ic: "vault", title: "Nothing backed up yet", text: "Open or pull a save and its untouched original lands here automatically.", action: `<a class="btn primary" href="#/start">${icon("upload")}Get a save</a>` }) });
    if (!backups.length) return;
    const rows = () => {
      const q = ui.q.toLowerCase();
      const list = backups.filter((b) => !q || b.original_name.toLowerCase().includes(q));
      $("#v-rows", box).innerHTML = list.length ? `<div class="table-wrap tall"><table class="data"><thead><tr><th>Save</th><th>Backed up</th><th class="right">Size</th><th>Check</th><th></th></tr></thead><tbody>
        ${list.map((b) => { const i = backups.indexOf(b); return `<tr><td><div class="cell-name">${esc(b.original_name)}</div><div class="cell-sub mono" title="${esc(b.sha256 || "")}">${esc((b.sha256 || "").slice(0, 16))}${b.sha256 ? "…" : ""}</div></td>
          <td>${esc(when(b.created_utc))}</td><td class="right num">${bytes(b.size_bytes)}</td>
          <td>${b.valid ? badge("Verified", "ok") : badge("Failed: don't use", "bad")}</td>
          <td class="right"><div class="row tight end"><button class="btn sm primary" data-open="${i}" ${b.valid ? "" : "disabled"}>${icon("edit")}Open</button>
            <button class="btn sm ghost" data-export="${i}" ${b.valid ? "" : "disabled"}>${icon("download")}Export copy</button>
            <button class="btn sm ghost" data-verify="${i}" title="Check the fingerprint again">${icon("check")}<span class="sr-only">Check again</span></button></div></td></tr>`; }).join("")}
        </tbody></table></div>` : emptyState({ ic: "search", title: "No backup matches" });
      $$("[data-open]", box).forEach((b) => onPress(b, async () => {
        const bk = backups[Number(b.dataset.open)];
        if (!await App.confirmReplace("Open the backup")) return;
        try {
          const summary = await api("POST", "/api/vault/open", { path: bk.path });
          Store.setSave(summary);
          toast(`Opened the backup of ${bk.original_name}.`);
          App.go("#/edit");
        } catch (e) { App.handleOpenError(e); }
      }));
      $$("[data-export]", box).forEach((b) => onPress(b, async () => {
        const bk = backups[Number(b.dataset.export)];
        const dest = await App.pickPath("save", "Export a verified copy");
        if (!dest) return;
        const r = await api("POST", "/api/vault/export", { path: bk.path, destination: dest });
        toast(`Exported to ${r.path}`);
      }));
      $$("[data-verify]", box).forEach((b) => onPress(b, async () => {
        const bk = backups[Number(b.dataset.verify)];
        const r = await api("POST", "/api/vault/verify", { path: bk.path });
        if (r.valid) toast(`${bk.original_name}: the fingerprint matches.`);
        else toast(`${bk.original_name} failed its check: ${r.reason || r.message || "the file changed since it was backed up"}.`, "bad");
        if (Boolean(r.valid) !== Boolean(bk.valid)) draw(view);
      }));
    };
    rows();
    const q = $("#v-q", box);
    if (q) q.oninput = debounce((e) => { ui.q = e.target.value; rows(); }, 120);
  }
})();
