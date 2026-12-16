/* STUMF's Mods: PC ports (VIctory, Whiplash). Scan an export zip, a save folder or one save file, open a slot, and
   download the edited save in the port's own layout. window.PortsUI.sendPanel fills the Save & send step. */
"use strict";
(function () {
  const ui = { scan: null };

  async function download(form) {
    const res = await api("GET", `/api/ports/export?form=${form}`, undefined, true);
    const name = await saveDownload(res, "stumf-port.zip");
    toast(`Downloaded ${name}. Check your Downloads folder.`);
  }

  /* The Save & send step's panel for a save opened from a PC port. */
  async function sendPanel(host) {
    if (!host) return;
    let cur;
    try { cur = await api("GET", "/api/ports/current"); }
    catch (e) { host.innerHTML = `<div class="ico">${icon("pc")}</div><h3>Put it back in the PC port</h3>${errorState(e, false)}`; return; }
    if (!host.isConnected) return;
    if (!cur.open) { host.innerHTML = `<div class="ico">${icon("pc")}</div><h3>Put it back in the PC port</h3><p>This save wasn't opened from a PC port scan, so use Download zip instead.</p>`; return; }
    host.innerHTML = `<div class="ico">${icon("pc")}</div><h3>Download for ${esc(cur.platform)}</h3>
      <p>${esc(cur.slot)} is rebuilt and checked like any export, then written as version ${cur.version + 1} of the slot. ${cur.victoryExport ? "For VIctory, put the import zip in its Saves folder, then F1, IMPORT SAVE." : "Put the slot folder in place of the old one with the game closed."}</p>
      <div class="row">${cur.victoryExport ? `<button class="btn primary lg" data-pexp="import">${icon("download")}VIctory import zip</button>` : ""}
        <button class="btn ${cur.victoryExport ? "" : "primary lg"}" data-pexp="slot">${icon("download")}Slot folder zip</button></div>`;
    $$("[data-pexp]", host).forEach((b) => onPress(b, () => download(b.dataset.pexp)));
  }

  definePage({
    id: "ports",
    render(view) {
      view.innerHTML = `<div class="page-head"><div><span class="eyebrow">Tools · experimental</span><h1>PC ports</h1>
          <p class="lede">VIctory and Whiplash run the Xbox Series build on PC, so their story saves are the same container STUMF edits. Open one here, edit it, then download a copy to put back yourself. STUMF never writes into the game's folders.</p></div></div>
        <div id="pt-current"></div>
        <div class="grid-3">
          <button class="choice" id="pt-zip" type="button"><div class="ico">${icon("upload")}</div><h3>VIctory export zip</h3><p>From F1, then EXPORT SAVE. The download keeps every other save, so it's safe to import.</p></button>
          <button class="choice" id="pt-folder" type="button"><div class="ico">${icon("folder")}</div><h3>A save folder</h3><p>The game's 7952987A folder, a backup of it, or one slot's folder.</p></button>
          <button class="choice" id="pt-file" type="button"><div class="ico">${icon("file")}</div><h3>One save file</h3><p>A slot's blob “0” (its Save Game Data).</p></button>
        </div>
        <div class="mt" id="pt-out"></div>
        <div class="mt"></div>${note("<b>Not tested on VIctory or Whiplash yet.</b> Close the game before you put a save in place, and keep the vault copy until the edited save has loaded. Whiplash has no published import: put the slot folder in place of the old one with the game closed.", "warn")}`;
      const out = $("#pt-out", view);
      const scanned = (scan) => { ui.scan = scan; show(out); };
      onPress($("#pt-zip", view), async () => { const f = await App.pickFile(".zip"); if (f) scanned(await api("POST", `/api/ports/scan?name=${encodeURIComponent(f.name)}`, f)); });
      onPress($("#pt-file", view), async () => { const f = await App.pickFile(""); if (f) scanned(await api("POST", `/api/ports/scan?name=${encodeURIComponent(f.name)}`, f)); });
      onPress($("#pt-folder", view), async () => { const p = await App.pickPath("folder", "Choose the save folder"); if (p) scanned(await api("POST", "/api/ports/scan-path", { path: p })); });
      if (ui.scan) show(out);
      current($("#pt-current", view));
    },
  });

  async function current(host) {
    if (!Store.save || Store.save.source !== "port") return;
    let cur;
    try { cur = await api("GET", "/api/ports/current"); } catch (e) { return; }
    if (!cur.open || !host.isConnected) return;
    host.innerHTML = card({ title: `${cur.slot} is open from ${cur.platform}`, cls: "accent", sub: `${plural(Store.save.changes.length, "change")} so far. Download it in the port's own layout when you're done.`,
      foot: `${cur.victoryExport ? `<button class="btn primary" data-pexp="import">${icon("download")}VIctory import zip</button>` : ""}<button class="btn ${cur.victoryExport ? "" : "primary"}" data-pexp="slot">${icon("download")}Slot folder zip</button><a class="btn ghost" href="#/edit">${icon("edit")}Keep editing</a>` }) + '<div class="mt"></div>';
    $$("[data-pexp]", host).forEach((b) => onPress(b, () => download(b.dataset.pexp)));
  }

  function show(out) {
    const scan = ui.scan;
    out.innerHTML = card({ title: scan.name, badges: badge(scan.platform, "accent"), sub: `${plural(scan.saves.length, "story save")} found.`,
      body: `<div class="tiles">${scan.saves.map((s) => `<div class="tile"><span class="slot">${esc(s.slot)}</span>
          <span class="small faint">${s.autosave ? "Autosave" : esc(s.display || "Manual save")}${s.version ? ` · version ${s.version}` : ""}</span>
          <span class="small">${s.info && s.info.title ? esc(s.info.title) : ""}${s.info && s.info.completion !== undefined ? ` · ${Number(s.info.completion).toFixed(1)}%` : ""}</span>
          ${s.version && !s.manifestOk ? `<span class="small" style="color:var(--warn)">Manifest unreadable: the newest copy is used</span>` : ""}
          <button class="btn primary sm" data-pt="${s.index}">${icon("edit")}Open and edit</button></div>`).join("")}</div>` });
    $$("[data-pt]", out).forEach((b) => onPress(b, async () => {
      if (!await App.confirmReplace()) return;
      try {
        Store.setSave(await api("POST", "/api/ports/open", { index: Number(b.dataset.pt) }));
        toast("Opened. An untouched backup is in your Save Vault.");
        App.go("#/edit");
      } catch (e) { App.handleOpenError(e); }
    }));
  }

  window.PortsUI = { sendPanel };
})();
