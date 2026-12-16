/* STUMF's Mods: File lab. Read-only tools: inspect a file, compare two files byte by byte, check a JSON file.
   POST /api/tools/inspect?name= (raw), /api/tools/inspect-path {path}, /api/tools/compare {a, b}, /api/tools/json {path}. */
"use strict";
(function () {
  definePage({
    id: "files",
    render(view) {
      view.innerHTML = `<div class="page-head"><div><span class="eyebrow">Tools · read-only</span><h1>File lab</h1>
          <p class="lede">Look inside any file without changing it: identify GTA VI saves, compare two versions byte by byte, or check a JSON file.</p></div></div>
        <div class="grid-3">
          <button class="choice" id="f-inspect" type="button"><div class="ico">${icon("file")}</div><h3>Inspect a file</h3><p>Size, SHA-256, first bytes, and whether it's a GTA VI save.</p></button>
          <button class="choice" id="f-compare" type="button"><div class="ico">${icon("search")}</div><h3>Compare two files</h3><p>Count and locate every differing byte.</p></button>
          <button class="choice" id="f-json" type="button"><div class="ico">${icon("check")}</div><h3>Check a JSON file</h3><p>Validate and pretty-print it.</p></button>
        </div>
        <p class="hint mt-s">Big file, or one that's already in a folder on this PC? <button class="btn ghost sm" id="f-inspect-path" type="button">Inspect a file by its path</button></p>
        <div class="mt" id="f-out"></div>`;
      const out = $("#f-out", view);
      const showInspect = (r, reopen) => {
        const s = r.save || {};
        const what = !r.save ? "Not checked (path inspections read the bytes only)" : s.kind === "asav" ? `GTA VI ${esc(s.platform)} save, slot ${esc(s.slot)}, “${esc(s.title)}”, ${esc(s.completion)}% complete${s.headerOk ? "" : ` ${badge(s.problem || "header problem", "bad")}`}`
          : s.kind === "jsav" ? "Decrypted GTA VI save (JSAV)" : "Not a GTA VI save";
        out.innerHTML = card({ title: r.name, badges: !r.save ? "" : s.kind !== "other" ? badge("GTA VI save", "ok") : badge("Other file"),
          body: `<dl class="kv"><dt>Size</dt><dd>${bytes(r.size)}</dd>${r.modified ? `<dt>Last changed</dt><dd>${esc(when(r.modified))}</dd>` : ""}<dt>SHA-256</dt><dd class="mono">${esc(r.sha256)}</dd><dt>Identified as</dt><dd>${what}</dd></dl>
            <h3 class="mt" style="margin-bottom:8px">First 256 bytes</h3><pre class="code">${esc(r.head)}</pre>`,
          foot: (s.kind === "asav" || s.kind === "jsav") && reopen ? `<button class="btn primary" id="f-edit">${icon("edit")}Open in the editor</button>` : "" });
        onPress($("#f-edit", out), reopen);
      };
      onPress($("#f-inspect", view), async () => {
        const f = await App.pickFile();
        if (!f) return;
        out.innerHTML = card({ body: loading(`Reading ${f.name}…`) });
        let r;
        try { r = await api("POST", `/api/tools/inspect?name=${encodeURIComponent(f.name)}`, f); }
        catch (e) { out.innerHTML = card({ body: errorState(e, false) }); return; }
        showInspect(r, () => App.openBlob(f));
      });
      onPress($("#f-inspect-path", view), async () => {
        const path = await App.pathDialog("Inspect a file by its path", "Reads the file where it is, so size doesn't matter. Nothing is changed.", { action: "Inspect" });
        if (!path) return;
        out.innerHTML = card({ body: loading("Reading the file…") });
        let r;
        try { r = await api("POST", "/api/tools/inspect-path", { path }); }
        catch (e) { out.innerHTML = card({ body: errorState(e, false) }); return; }
        showInspect({ name: r.path, size: r.size, modified: r.modified_utc, sha256: r.sha256, head: r.first_bytes_hex }, null);
      });
      onPress($("#f-compare", view), async () => {
        const a = await App.pickPath("file", "First file"); if (!a) return;
        const b = await App.pickPath("file", "Second file"); if (!b) return;
        out.innerHTML = card({ body: loading("Comparing…") });
        let r;
        try { r = await api("POST", "/api/tools/compare", { a, b }); }
        catch (e) { out.innerHTML = card({ body: errorState(e, false) }); return; }
        out.innerHTML = card({ title: r.same ? "Identical files" : `${r.different_byte_count_in_overlap.toLocaleString()} bytes differ`, badges: badge(r.same ? "Same" : "Different", r.same ? "ok" : "warn"),
          body: `<dl class="kv"><dt>First file</dt><dd>${esc(r.left)} (${bytes(r.left_size)})</dd><dt>Second file</dt><dd>${esc(r.right)} (${bytes(r.right_size)})</dd>
            <dt>Size difference</dt><dd>${plural(r.length_difference, "byte")}</dd><dt>First differences</dt><dd class="mono">${r.first_different_offsets.slice(0, 40).map((o) => "0x" + o.toString(16)).join(", ") || "none"}</dd></dl>` });
      });
      onPress($("#f-json", view), async () => {
        const p = await App.pickPath("file", "Choose a JSON file"); if (!p) return;
        out.innerHTML = card({ body: loading("Checking…") });
        let r;
        try { r = await api("POST", "/api/tools/json", { path: p }); }
        catch (e) { out.innerHTML = card({ title: "Not valid JSON", body: errorState(e, false) }); return; }
        out.innerHTML = card({ title: "Valid JSON", badges: badge("OK", "ok"), body: `<pre class="code">${esc(r.preview)}</pre>${r.truncated ? `<p class="list-meta">Only the start is shown.</p>` : ""}` });
      });
    },
  });
})();
