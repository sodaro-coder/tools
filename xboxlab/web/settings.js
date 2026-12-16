/* STUMF's Mods: Settings. Save keys, this PC, updates and credits. window.SettingsUI.keysCard is also shown on
   Get a save when keys are missing. */
"use strict";
(function () {
  const UPDATE_ERRORS = {
    no_release: "No release is published yet, so there's nothing to update to.",
    not_newer: "You already have the newest version.",
    no_asset: "The newest release has no Windows app file to download.",
    no_checksum: "The newest release has no checksum file, so STUMF won't install it.",
    bad_checksum_file: "The release's checksum file couldn't be read, so STUMF won't install it.",
    bad_checksum: "The download didn't match the release's checksum, so STUMF deleted it. Try again later.",
    bad_host: "The update file isn't hosted on GitHub, so STUMF won't download it.",
    not_frozen: "This copy runs from source, so it can't replace itself. Run git pull in the repository folder, then start STUMF again.",
    offline: "Couldn't reach GitHub. Check your connection and try again.",
  };
  const updateFail = (e) => toast(UPDATE_ERRORS[e.code] || e.message || String(e), "bad");

  /* The save keys card. compact: the short version shown on Get a save. */
  function keysCard(host, { compact = false } = {}) {
    if (!host) return;
    const s = Store.status || {};
    host.innerHTML = card({ title: s.keys ? "Save keys ready" : "Add the GTA VI save keys", cls: s.keys ? "" : "warn", badges: badge(s.keys ? "Ready" : "Needed", s.keys ? "ok" : "warn"),
      sub: "GTA VI encrypts every save with the same four values. STUMF doesn't ship them: add them once, they're checked against a one-way fingerprint and kept only on this PC.",
      body: compact ? "" : `<p class="small faint">Public source: <span class="mono">${esc(s.keysSource || "")}</span>. A key file can be that script or a STUMF keys.json.</p>`,
      foot: `<button class="btn primary" data-k="fetch">${icon("download")}Get keys from the public source</button><button class="btn" data-k="file">${icon("key")}Use a key file</button>
        ${s.keys && !compact ? `<span class="spacer"></span><button class="btn danger" data-k="forget">${icon("trash")}Remove keys</button>` : ""}` });
    const done = async () => { await App.refreshStatus(); toast("Save keys verified and stored on this PC."); App.redraw(); };
    $$("[data-k]", host).forEach((b) => onPress(b, async () => {
      const k = b.dataset.k;
      if (k === "fetch") {
        const m = busy("Getting save keys", "Downloading and checking the fingerprint…");
        try { await api("POST", "/api/keys/fetch"); m.close(); await done(); } catch (e) { m.close(); fail(e); }
      } else if (k === "file") {
        const f = await App.pickFile(".py,.json,.txt");
        if (!f) return;
        await api("POST", "/api/keys", f);
        await done();
      } else if (await confirmBox("Remove the save keys?", "Encrypted saves won't open until you add them again.", "Remove keys", { danger: true })) {
        await api("DELETE", "/api/keys");
        await App.refreshStatus();
        toast("Save keys removed.");
        App.redraw();
      }
    }));
  }

  async function updatesCard(host) {
    if (!host) return;
    let s = { enabled: false };
    try { s = await api("GET", "/api/update/settings"); } catch (e) { /* keep the default: off */ }
    if (!host.isConnected) return;
    host.innerHTML = card({ title: "Updates", badges: badge(s.enabled ? "Checks at start" : "Off", s.enabled ? "ok" : ""),
      sub: "Off unless you turn it on. A check is one anonymous, read-only request to GitHub's public releases list. Nothing is downloaded until you press Update now.",
      body: `<label class="check"><input type="checkbox" id="u-on" ${s.enabled ? "checked" : ""}> Check for a new version when STUMF starts</label><div id="u-out"></div>
        <p class="small faint mt-s">Releases aren't code-signed yet, so Windows SmartScreen may warn on first run. Get STUMF only from the repository's own Releases page.</p>`,
      foot: `<button class="btn" id="u-now">${icon("restore")}Check now</button>` });
    $("#u-on", host).onchange = async (e) => {
      e.target.disabled = true;
      try { await api("POST", "/api/update/settings", { enabled: e.target.checked }); toast(e.target.checked ? "STUMF will check for updates when it starts." : "Update checks are off."); updatesCard(host); }
      catch (err) { e.target.checked = !e.target.checked; e.target.disabled = false; fail(err); }
    };
    onPress($("#u-now", host), async () => {
      const out = $("#u-out", host);
      out.innerHTML = loading("Asking GitHub…");
      let r;
      try { r = await api("POST", "/api/update/check", { manual: true }); }
      catch (e) { out.innerHTML = ""; updateFail(e); return; }
      if (r.skipped) { out.innerHTML = ""; return; }
      out.innerHTML = `<div class="mt-s">${note(`<b>${esc(r.message || (r.newer ? "A new version is out." : "You have the newest version."))}</b><br>This version ${esc(r.current)}${r.latest ? `, newest ${esc(r.latest)}` : ""}${r.published ? `, published ${esc(when(r.published))}` : ""}.
        ${r.newer && r.selfUpdate === false ? "<br>You're running STUMF from source: run <code>git pull</code> in the repository folder to update." : ""}
        ${r.newer ? `<div class="row mt-s">${r.selfUpdate === false ? "" : `<button class="btn primary sm" id="u-go">${icon("download")}Update now</button>`}${r.url && /^https:\/\/github\.com\//.test(r.url) ? `<a class="btn sm" href="${esc(r.url)}" target="_blank" rel="noopener noreferrer">Release page</a>` : ""}</div>` : ""}`, r.newer ? "warn" : "ok", r.newer ? "alert" : "check")}</div>`;
      onPress($("#u-go", host), () => runUpdate(r));
    });
  }

  async function runUpdate(r) {
    if (!await confirmBox(`Update to ${esc(r.latest)}?`, "STUMF downloads the Windows app from this release on GitHub, checks it against the release's SHA-256 checksum, then closes and starts the new version. Your old copy is kept next to it as <code>.old</code>. Save or send your edits first.", "Update now")) return;
    const b = busy("Updating STUMF", "Asking GitHub…");
    try {
      await runJob(api("POST", "/api/update/download"), b.stage);
      b.stage("Restarting STUMF…");
      const done = await api("POST", "/api/update/apply");
      b.close();
      dialog({ title: "Restarting STUMF", dismissable: false, body: `<p>The download checked out. STUMF closes now, swaps in version ${esc(done.version)} and opens again in a new window; you can close this one.</p>` });
      setTimeout(() => window.close(), 4000);
    } catch (e) { b.close(); updateFail(e); }
  }

  definePage({
    id: "settings",
    render(view) {
      const s = Store.status || {};
      view.innerHTML = `<div class="page-head"><div><span class="eyebrow">Tools</span><h1>Settings</h1><p class="lede">Save keys, updates and where STUMF keeps its files.</p></div></div>
        <div id="set-keys"></div><div class="mt"></div>
        <div class="grid-2">
          ${card({ title: "This PC", body: `<dl class="kv"><dt>Version</dt><dd>${esc(s.version)}</dd><dt>Encryption engine</dt><dd>${esc(s.crypto)}</dd>
            <dt>Data folder</dt><dd class="mono small">${esc(s.dataDir || "–")}</dd><dt>Save Vault</dt><dd class="mono small">${esc(s.vault || "–")}</dd><dt>Known names</dt><dd>${(s.names || 0).toLocaleString()}</dd>
            <dt>Experimental</dt><dd>${Store.exp ? badge("On", "warn") : badge("Off")} <span class="small faint">Switch it at the bottom left.</span></dd></dl>` })}
          <div id="set-upd">${card({ title: "Updates", body: loading() })}</div>
        </div>
        <div class="mt"></div>
        ${card({ title: "Credits", body: `<p class="faint" style="margin:0">STUMF's save engine and app are original code. The save format and Xbox storage behaviour were learned from public research: gta6-ps5-to-victory (format notes, MIT), the gta6-hash-database (names, MIT), xbox-cloud-save-downloader (MIT) and Save Garage's documentation. Not affiliated with Rockstar Games, Take-Two or Microsoft.</p>` })}`;
      keysCard($("#set-keys", view));
      updatesCard($("#set-upd", view));
    },
  });

  window.SettingsUI = { keysCard, updatesCard };
})();
