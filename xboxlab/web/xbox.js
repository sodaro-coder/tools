/* STUMF's Mods: Xbox cloud. Connect the Xbox app, list and pull Story Mode saves, send an edited save back, and put
   the originals back (restore points). window.XboxUI is used by Get a save and Save & send. */
"use strict";
(function () {
  const cache = { saves: null };
  const xstatus = () => (Store.status && Store.status.xbox) || {};

  async function connect() {
    const b = busy("Connecting to the Xbox app", "Starting…");
    try {
      const r = await runJob(api("POST", "/api/xbox/connect"), b.stage);
      cache.saves = r.saves;
      b.close();
      await App.refreshStatus();
      toast(`Connected as ${r.gamertag}.`);
      App.redraw();
    } catch (e) { b.close(); fail(e); }
  }

  async function disconnect() {
    if (!await confirmBox("Disconnect the Xbox app?", "STUMF stops using your Xbox sign-in until you connect again. A save you already pulled stays open.", "Disconnect")) return;
    await api("POST", "/api/xbox/disconnect");
    cache.saves = null;
    await App.refreshStatus();
    App.redraw();
    toast("Disconnected.");
  }

  /* The cloud save tiles, each with Pull and edit. */
  async function savesList(host, { heading = false, refresh = false } = {}) {
    if (!host) return;
    if (!xstatus().connected) { host.innerHTML = ""; return; }
    if (!cache.saves || refresh) {
      host.innerHTML = loading("Listing your cloud saves…");
      try { cache.saves = (await api("GET", "/api/xbox/saves")).saves; }
      catch (e) { host.innerHTML = card({ body: errorState(e) }); const r = $("[data-retry]", host); if (r) r.onclick = () => savesList(host, { heading, refresh: true }); return; }
    }
    const saves = cache.saves;
    host.innerHTML = `${heading ? sectionTitle("Your Xbox cloud saves", "Story Mode saves synced from your console.", `<button class="btn sm ghost" id="xs-refresh">${icon("restore")}Refresh</button>`) : ""}
      ${saves.length ? `<div class="tiles">${saves.map((s, i) => `<div class="tile"><span class="slot">${esc(s.slot)}</span>
          <span class="small faint">${s.autosave ? "Autosave" : "Manual save"} · ${bytes(s.size)}</span><span class="small">Last synced ${esc(when(s.modified))}</span>
          <button class="btn primary sm" data-dl="${i}">${icon("download")}Pull and edit</button></div>`).join("")}</div>`
        : card({ body: emptyState({ ic: "cloud", title: "No Story Mode saves in the cloud", text: "Save in game on your Xbox, quit the game fully, wait for it to sync, then refresh." }) })}`;
    const rf = $("#xs-refresh", host);
    if (rf) rf.onclick = () => savesList(host, { heading, refresh: true });
    $$("[data-dl]", host).forEach((b) => b.onclick = () => pull(saves[Number(b.dataset.dl)]));
  }

  async function pull(s) {
    if (!await App.confirmReplace()) return;
    const m = busy(`Pulling ${s.slot}`, "Starting…");
    try {
      const summary = await runJob(api("POST", "/api/xbox/download", { name: s.name }), m.stage);
      m.close();
      Store.setSave(summary);
      toast(`${s.slot} pulled and backed up to your Save Vault.`);
      App.go("#/edit");
    } catch (e) { m.close(); if (e.code === "keys_missing") App.handleOpenError(e); else fail(e); }
  }

  async function send() {
    const s = Store.save;
    if (!s) return;
    const n = s.changes.length;
    const ok = await confirmBox(`Send ${esc(s.info.slot)} back to Xbox?`,
      `<p>${plural(n, "change")} will be written to your cloud save. STUMF checks the cloud copy hasn't changed since you pulled it, uploads, then reads it back to confirm every byte.</p>
       <p><b>Quit GTA VI fully on the console first</b> (Quick Resume too). The original stays in your Save Vault, and you can put it back from <i>Put originals back</i>.</p>`, "Send to Xbox");
    if (!ok) return;
    const b = busy("Sending to Xbox", "Starting…");
    try {
      await runJob(api("POST", "/api/xbox/upload"), b.stage);
      b.close();
      Store.sent = { count: n, at: Date.now() };
      cache.saves = null;
      toast("Sent and verified. Load the save on your Xbox, then save again in game.", "ok", { sticky: true });
      App.redraw();
    } catch (e) { b.close(); fail(e); }
  }

  /* Restore points: every pull keeps the cloud copy, so a send can be undone on the console too. */
  async function restorePoints(host) {
    if (!host) return;
    host.innerHTML = card({ body: loading("Reading restore points…") });
    let points;
    try { points = (await api("GET", "/api/xbox/originals")).points; }
    catch (e) { host.innerHTML = card({ body: errorState(e) }); const r = $("[data-retry]", host); if (r) r.onclick = () => restorePoints(host); return; }
    const connected = xstatus().connected;
    const replaced = points.filter((p) => p.sentOver);
    host.innerHTML = card({ title: "Cloud copies you can put back", badges: badge(`${replaced.length} sent over`, replaced.length ? "warn" : ""),
      sub: "It goes through the same checks as a send, and what's in the cloud now is backed up first, so a restore can be undone too.",
      body: points.length ? `<div class="table-wrap"><table class="data"><thead><tr><th>Slot</th><th>Copy</th><th>Pulled</th><th>Vault</th><th></th></tr></thead><tbody>
        ${points.slice(0, 60).map((p) => `<tr><td class="cell-name">${esc(p.slot)}${p.display && p.display !== p.slot ? `<div class="cell-sub">${esc(p.display)}</div>` : ""}</td>
          <td>${p.kind === "before" ? "From before a restore" : p.stumfEdit ? "STUMF's edited copy" : "Original pull"}${p.sentOver ? `<div class="cell-sub">Replaced by a send ${esc(when(p.lastSend))}</div>` : ""}</td>
          <td>${esc(when(p.pulledUtc))}</td><td>${p.verified ? badge("Verified", "ok") : badge("Damaged", "bad")}${p.thisAccount === false ? " " + badge("Other account") : ""}</td>
          <td class="right"><button class="btn sm ${p.sentOver && !p.stumfEdit ? "primary" : "ghost"}" data-restore="${esc(p.id)}" ${connected && p.verified && p.thisAccount !== false ? "" : "disabled"}>${icon("undo")}Put back</button></td></tr>`).join("")}
        </tbody></table></div>${connected ? "" : `<p class="list-meta">Connect the Xbox app to put a copy back.</p>`}`
        : emptyState({ ic: "restore", title: "Nothing pulled yet", text: "Pull a save from Xbox cloud and its cloud copy is kept here." }) });
    $$("[data-restore]", host).forEach((b) => onPress(b, async () => {
      const p = points.find((x) => x.id === b.dataset.restore);
      const ok = await confirmBox(`Put ${esc(p.slot)} back?`, `<p>Your cloud ${esc(p.slot)} will be replaced with the copy pulled ${esc(when(p.pulledUtc))}. What's in the cloud now is backed up to the vault first.</p><p><b>Quit GTA VI fully on the console</b> (Quick Resume too) before you continue.</p>`, "Put it back", { danger: true });
      if (!ok) return;
      const m = busy(`Restoring ${p.slot}`, "Starting…");
      try {
        const r = await runJob(api("POST", "/api/xbox/restore", { id: p.id }), m.stage);
        m.close();
        toast(r && r.already ? `${p.slot} already matches that copy. Nothing was sent.` : `${p.slot} is back to the copy from ${when(p.pulledUtc)}, verified.`);
        cache.saves = null;
        restorePoints(host);
      } catch (e) { m.close(); fail(e); }
    }));
  }

  const connectCard = () => {
    const x = xstatus();
    return x.connected ? card({ title: "Connected", badges: badge(x.gamertag || "Xbox", "ok"), sub: "Your Story Mode cloud saves are listed below.", foot: `<button class="btn ghost" id="x-disc">${icon("power")}Disconnect</button>` })
      : card({ title: "Connect the Xbox app", cls: "accent", sub: "Sign-in happens in the Xbox app on this PC. STUMF never sees your password.",
        body: x.available ? "" : note("Xbox cloud needs Windows with the Xbox app installed and signed in to the same account as your console.", "warn"),
        foot: `<button class="btn primary" id="x-conn" ${x.available ? "" : "disabled"}>${icon("cloud")}Connect Xbox app</button>` });
  };

  definePage({
    id: "xbox",
    render(view) {
      view.innerHTML = `<div class="page-head"><div><span class="eyebrow">Tools · experimental</span><h1>Xbox cloud</h1>
          <p class="lede">Pull a GTA VI Story Mode save from your Xbox cloud storage, edit it here, and send it back.</p></div></div>
        ${connectCard()}<div class="mt" id="x-saves"></div>
        <div class="mt"></div>${note("<b>Story Mode only, never GTA Online.</b> Before pulling a save, quit GTA VI on the console (Quick Resume too) and let it sync. Every pull is backed up to your Save Vault before anything else happens. Made a send you regret? Use <a href=\"#/restore\">Put originals back</a>.")}`;
      onPress($("#x-conn", view), connect);
      onPress($("#x-disc", view), disconnect);
      savesList($("#x-saves", view), { heading: true });
    },
  });

  definePage({
    id: "restore",
    render(view) {
      view.innerHTML = `<div class="page-head"><div><span class="eyebrow">Tools · experimental</span><h1>Put originals back</h1>
          <p class="lede">Every pull keeps the cloud copy in your Save Vault. If a send didn't work out in game, put the copy from before it back on your Xbox.</p></div></div>
        ${xstatus().connected ? "" : note("Connect the Xbox app on the <a href=\"#/xbox\">Xbox cloud</a> page to put a copy back.", "warn") + '<div class="mt-s"></div>'}
        <div id="rp"></div><div class="mt"></div>${note("Not yet run on a real Xbox. Quit the game fully on the console before you put a copy back.")}`;
      restorePoints($("#rp", view));
    },
  });

  window.XboxUI = { connect, disconnect, savesList, send, restorePoints };
})();
