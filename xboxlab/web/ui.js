/* STUMF's Mods: shared building blocks for every screen. The API client, small DOM helpers, the components every
   page uses (cards, buttons, badges, pick lists, dialogs, toasts, loading/empty/error states) and the registry that
   feature files add their editing areas and pages to. Plain JS, no build step, no network beyond this app. */
"use strict";

const TOKEN = document.querySelector('meta[name="stumf-token"]').content;
const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];

/* ---------- formatting ---------- */
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const money = (n) => (Number(n) < 0 ? "-$" : "$") + Math.abs(Number(n || 0)).toLocaleString("en-US");
const bytes = (n) => n < 1024 ? `${n} B` : n < 1048576 ? `${(n / 1024).toFixed(1)} KB` : `${(n / 1048576).toFixed(2)} MB`;
const when = (v) => {
  if (v === null || v === undefined || v === "") return "unknown";
  const d = typeof v === "number" ? new Date(v * 1000) : new Date(v);
  return isNaN(d) ? String(v) : d.toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
};
const plural = (n, one, many) => `${Number(n).toLocaleString("en-US")} ${n === 1 ? one : many || `${one}s`}`;
/* A whole number typed by a person: "$12,500" -> 12500. Empty or junk -> NaN so callers can refuse it. */
const wholeNumber = (v) => { const s = String(v ?? "").replace(/[\s,$]/g, ""); return /^\d+$/.test(s) ? Number(s) : NaN; };
const debounce = (fn, ms = 250) => { let t; return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); }; };
const cap = (s) => String(s || "").charAt(0).toUpperCase() + String(s || "").slice(1);

/* ---------- icons (stroke icons drawn for STUMF) ---------- */
const ICON = {
  home: '<path d="M3 10.5 12 3l9 7.5"/><path d="M5 9.5V21h14V9.5"/>',
  edit: '<path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z"/>',
  review: '<path d="M9 11l3 3 8-8"/><path d="M20 12v7a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h9"/>',
  cloud: '<path d="M17.5 19H8a5 5 0 1 1 .9-9.9A6 6 0 0 1 20 11a4 4 0 0 1-2.5 8Z"/>',
  vault: '<rect x="3" y="4" width="18" height="16" rx="2"/><circle cx="12" cy="12" r="3.5"/><path d="M12 8.5V7M12 17v-1.5M15.5 12H17M7 12h1.5"/>',
  file: '<path d="M14 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9Z"/><path d="M14 3v6h6"/>',
  search: '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/>',
  flask: '<path d="M9 3h6M10 3v6L4.5 18.5A1.7 1.7 0 0 0 6 21h12a1.7 1.7 0 0 0 1.5-2.5L14 9V3"/><path d="M7 15h10"/>',
  settings: '<circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M4.2 4.2l2.1 2.1M17.7 17.7l2.1 2.1M2 12h3M19 12h3M4.2 19.8l2.1-2.1M17.7 6.3l2.1-2.1"/>',
  upload: '<path d="M12 15V3"/><path d="m7 8 5-5 5 5"/><path d="M5 21h14"/>',
  download: '<path d="M12 3v12"/><path d="m7 10 5 5 5-5"/><path d="M5 21h14"/>',
  undo: '<path d="M9 14 4 9l5-5"/><path d="M4 9h11a5 5 0 0 1 0 10h-3"/>',
  redo: '<path d="m15 14 5-5-5-5"/><path d="M20 9H9a5 5 0 0 0 0 10h3"/>',
  restore: '<path d="M3 12a9 9 0 1 0 3-6.7L3 8"/><path d="M3 3v5h5"/><path d="M12 7v5l3 2"/>',
  check: '<circle cx="12" cy="12" r="9"/><path d="m8 12 3 3 5-6"/>',
  tick: '<path d="m5 12 5 5 9-10"/>',
  alert: '<circle cx="12" cy="12" r="9"/><path d="M12 8v5M12 16.5v.5"/>',
  info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 7.5v.5"/>',
  key: '<circle cx="7.5" cy="15.5" r="4.5"/><path d="m10.7 12.3 9.3-9.3M17 6l3 3M14.5 8.5l2 2"/>',
  send: '<path d="m22 2-7 20-4-9-9-4Z"/><path d="M22 2 11 13"/>',
  folder: '<path d="M3 6a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z"/>',
  pc: '<rect x="3" y="4" width="18" height="12" rx="2"/><path d="M8 20h8M12 16v4"/>',
  x: '<path d="M18 6 6 18M6 6l12 12"/>',
  menu: '<path d="M4 6h16M4 12h16M4 18h16"/>',
  arrow: '<path d="M5 12h14"/><path d="m13 6 6 6-6 6"/>',
  back: '<path d="M19 12H5"/><path d="m11 18-6-6 6-6"/>',
  money: '<rect x="2.5" y="6" width="19" height="12" rx="2"/><circle cx="12" cy="12" r="2.5"/><path d="M6 9.5v.01M18 14.5v.01"/>',
  gun: '<path d="M3 9h15l3-2v5h-5l-1 3h-4l-1 3H5l1-4H3Z"/>',
  box: '<path d="M21 8 12 3 3 8v8l9 5 9-5Z"/><path d="m3 8 9 5 9-5M12 13v8"/>',
  car: '<path d="M5 17h14v-5l-2-5H7l-2 5Z"/><circle cx="8" cy="17" r="2"/><circle cx="16" cy="17" r="2"/><path d="M5 12h14"/>',
  shirt: '<path d="M8 3 3 6l2 4 2-1v12h10V9l2 1 2-4-5-3a4 4 0 0 1-8 0Z"/>',
  mask: '<path d="M4 6c5-2 11-2 16 0 0 7-3 13-8 13S4 13 4 6Z"/><path d="M8.5 11h2M13.5 11h2"/>',
  trophy: '<path d="M8 21h8M12 17v4M7 4h10v5a5 5 0 0 1-10 0Z"/><path d="M17 5h3v2a3 3 0 0 1-3 3M7 5H4v2a3 3 0 0 0 3 3"/>',
  user: '<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>',
  map: '<path d="m9 4-6 2v14l6-2 6 2 6-2V4l-6 2Z"/><path d="M9 4v14M15 6v14"/>',
  bolt: '<path d="M13 2 4 14h7l-1 8 9-12h-7Z"/>',
  list: '<path d="M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01"/>',
  tree: '<path d="M5 3v18M5 8h6M5 16h6"/><rect x="11" y="5" width="9" height="6" rx="1.5"/><rect x="11" y="13" width="9" height="6" rx="1.5"/>',
  share: '<circle cx="18" cy="5" r="3"/><circle cx="6" cy="12" r="3"/><circle cx="18" cy="19" r="3"/><path d="m8.6 13.5 6.8 4M15.4 6.5l-6.8 4"/>',
  copy: '<rect x="8" y="8" width="13" height="13" rx="2"/><path d="M16 8V5a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h3"/>',
  trash: '<path d="M3 6h18M8 6V4h8v2M6 6l1 15h10l1-15"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  power: '<path d="M12 3v9"/><path d="M6.3 6.3a8 8 0 1 0 11.4 0"/>',
  link: '<path d="M10 14a5 5 0 0 0 7 0l3-3a5 5 0 0 0-7-7l-1 1"/><path d="M14 10a5 5 0 0 0-7 0l-3 3a5 5 0 0 0 7 7l1-1"/>',
  spark: '<path d="M12 3v4M12 17v4M3 12h4M17 12h4M5.6 5.6l2.8 2.8M15.6 15.6l2.8 2.8M5.6 18.4l2.8-2.8M15.6 8.4l2.8-2.8"/>',
};
const icon = (name) => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICON[name] || ""}</svg>`;

/* ---------- the local API ---------- */
/* Every call carries the per-launch token; the server also checks the Host header. A non-2xx reply becomes an Error
   with .code from the server's {"error", "message"}. */
async function api(method, path, body, raw = false) {
  const headers = { "X-STUMF-Token": TOKEN };
  let payload;
  if (body instanceof Blob || body instanceof ArrayBuffer) { payload = body; headers["Content-Type"] = "application/octet-stream"; }
  else if (body !== undefined) { payload = JSON.stringify(body); headers["Content-Type"] = "application/json"; }
  let res;
  try { res = await fetch(path, { method, headers, body: payload }); }
  catch (e) { const err = new Error("STUMF's engine isn't answering. If you closed its window, start STUMF again."); err.code = "offline"; throw err; }
  if (raw) {
    if (res.ok) return res;
    const data = await res.json().catch(() => ({}));
    const err = new Error(data.message || `Request failed (${res.status}).`); err.code = data.error; throw err;
  }
  const data = await res.json().catch(() => ({ error: "bad_reply", message: "STUMF's engine sent an unreadable reply." }));
  if (!res.ok) { const err = new Error(data.message || "Something went wrong."); err.code = data.error; err.status = res.status; throw err; }
  return data;
}
/* Slow work runs as a job: poll it until it's done, passing each progress line to onStage. */
async function runJob(start, onStage) {
  let job = await start;
  while (!job.done) {
    if (onStage) onStage(job.stage);
    await new Promise((r) => setTimeout(r, 400));
    job = await api("GET", `/api/job?id=${encodeURIComponent(job.id)}`);
  }
  if (job.error) { const err = new Error(job.error.message); err.code = job.error.code; throw err; }
  return job.result;
}
/* Save a file reply (an export zip) to the Downloads folder. */
async function saveDownload(res, fallback) {
  const blob = await res.blob();
  const name = (res.headers.get("Content-Disposition") || "").match(/filename="?([^";]+)"?/)?.[1] || fallback;
  const a = Object.assign(document.createElement("a"), { href: URL.createObjectURL(blob), download: name });
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
  return name;
}

/* ---------- toasts ---------- */
function toast(message, kind = "ok", { action, sticky } = {}) {
  const el = document.createElement("div");
  el.className = `toast ${kind}`;
  el.setAttribute("role", kind === "bad" ? "alert" : "status");
  el.innerHTML = `${icon(kind === "bad" ? "alert" : kind === "info" ? "info" : "check")}<div>${esc(message)}</div>
    ${action ? `<button class="toast-action" type="button">${esc(action.label)}</button>` : ""}<button type="button" aria-label="Dismiss">${icon("x")}</button>`;
  const close = () => el.remove();
  $$("button", el).pop().onclick = close;
  if (action) $(".toast-action", el).onclick = () => { close(); action.run(); };
  $("#toasts").append(el);
  while ($("#toasts").children.length > 4) $("#toasts").firstElementChild.remove();
  if (!sticky) setTimeout(close, kind === "bad" ? 9000 : action ? 7000 : 4200);
  return close;
}
const fail = (err) => { if (err && err.message) toast(err.message, "bad"); else toast(String(err || "Something went wrong."), "bad"); };

/* ---------- dialogs: focus is trapped inside and given back afterwards; Escape and the scrim close them ---------- */
function dialog({ title, intro = "", body = "", wide = false, actions = [], onMount, dismissable = true, cls = "" }) {
  return new Promise((resolve) => {
    const back = document.activeElement;
    const scrim = document.createElement("div");
    scrim.className = "scrim";
    const id = `dlg-${Math.random().toString(36).slice(2, 8)}`;
    scrim.innerHTML = `<div class="dialog ${wide ? "wide" : ""} ${cls}" role="dialog" aria-modal="true" aria-labelledby="${id}">
      ${title ? `<div class="dialog-head"><div><h2 id="${id}">${esc(title)}</h2>${intro ? `<p>${intro}</p>` : ""}</div>
        ${dismissable ? `<button class="btn ghost sm icon-only" data-x aria-label="Close">${icon("x")}</button>` : ""}</div>` : ""}
      ${body ? `<div class="dialog-body">${body}</div>` : ""}
      ${actions.length ? `<div class="dialog-foot">${actions.map((a, i) => `<button class="btn ${a.kind || ""}" data-act="${i}" type="button">${a.icon ? icon(a.icon) : ""}${esc(a.label)}</button>`).join("")}</div>` : ""}
    </div>`;
    const box = scrim.firstElementChild;
    let done = false;
    const close = (value = null) => {
      if (done) return;
      done = true;
      scrim.remove();
      document.removeEventListener("keydown", onKey, true);
      if (back && back.isConnected) back.focus({ preventScroll: true });
      resolve(value);
    };
    const onKey = (e) => {
      if (e.key === "Escape" && dismissable) { e.stopPropagation(); close(null); }
      if (e.key === "Tab") {
        const f = $$('button:not(:disabled), [href], input:not(:disabled), select:not(:disabled), textarea:not(:disabled), [tabindex]:not([tabindex="-1"])', box).filter((x) => x.offsetParent !== null || x === document.activeElement);
        if (!f.length) return;
        if (e.shiftKey && document.activeElement === f[0]) { e.preventDefault(); f[f.length - 1].focus(); }
        else if (!e.shiftKey && document.activeElement === f[f.length - 1]) { e.preventDefault(); f[0].focus(); }
      }
    };
    if (dismissable) scrim.addEventListener("mousedown", (e) => { if (e.target === scrim) close(null); });
    document.addEventListener("keydown", onKey, true);
    document.body.append(scrim);
    const x = $("[data-x]", box);
    if (x) x.onclick = () => close(null);
    actions.forEach((a, i) => { $(`[data-act="${i}"]`, box).onclick = async () => {
      if (a.run) { const v = await a.run(box, close); if (v === false) return; }
      close(a.value === undefined ? i : a.value);
    }; });
    if (onMount) onMount(box, close);
    const first = $("[autofocus]", box) || $("input:not([type=checkbox]):not([type=radio]), select, textarea", box) || $(".dialog-foot .btn.primary, .dialog-foot .btn.danger", box) || $("button", box);
    if (first) first.focus();
  });
}
async function confirmBox(title, html, action, { danger = false, cancel = "Cancel" } = {}) {
  const r = await dialog({ title, body: html, actions: [{ label: cancel, kind: "ghost", value: false }, { label: action, kind: danger ? "danger solid" : "primary", value: true }] });
  return r === true;
}
function busy(title, stage = "Working…") {
  let set = () => {};
  let closer = () => {};
  dialog({ title, dismissable: false, body: `<p data-stage>${esc(stage)}</p><div class="indeterminate mt-s"></div>`,
    onMount: (box, close) => { set = (s) => { if (s) $("[data-stage]", box).textContent = s; }; closer = close; } });
  return { stage: (s) => set(s), close: () => closer() };
}
function codeDialog(title, intro, code) {
  return dialog({ title, intro, body: `<textarea class="input code" rows="5" readonly aria-label="Code">${esc(code)}</textarea>`,
    actions: [{ label: "Close", kind: "ghost" }, { label: "Copy code", kind: "primary", icon: "copy", run: async (box) => {
      const t = $("textarea", box);
      try { await navigator.clipboard.writeText(code); toast("Copied."); }
      catch (e) { t.select(); document.execCommand && document.execCommand("copy"); toast("Copied."); }
    } }],
    onMount: (box) => { const t = $("textarea", box); t.addEventListener("focus", () => t.select()); } });
}

/* ---------- busy buttons: one press, one request ---------- */
/* Runs fn while the button shows a spinner and can't be pressed again; errors become a toast. */
async function press(button, fn) {
  if (button && (button.classList.contains("busy") || button.disabled)) return undefined;
  if (button) { button.classList.add("busy"); button.setAttribute("aria-busy", "true"); }
  try { return await fn(); }
  catch (e) { fail(e); return undefined; }
  finally { if (button && button.isConnected) { button.classList.remove("busy"); button.removeAttribute("aria-busy"); } }
}
/* Wire a click handler that always goes through press(). */
function onPress(el, fn) { if (el) el.onclick = (e) => { e.preventDefault(); press(el, () => fn(e)); }; }

/* ---------- small components (they return HTML strings) ---------- */
const badge = (text, tone = "") => `<span class="badge ${tone}">${esc(text)}</span>`;
const expBadge = () => badge("Experimental", "warn");
const note = (html, tone = "", ic) => `<div class="note ${tone}">${icon(ic || (tone === "warn" || tone === "bad" ? "alert" : "info"))}<div>${html}</div></div>`;
const loading = (text = "Loading…") => `<div class="loading" role="status"><span class="spinner"></span>${esc(text)}</div>`;
const emptyState = ({ ic = "info", title, text = "", action = "" }) => `<div class="state"><div><div class="ico">${icon(ic)}</div><h3>${esc(title)}</h3>${text ? `<p>${text}</p>` : ""}${action ? `<div class="row">${action}</div>` : ""}</div></div>`;
const errorState = (err, retry = true) => `<div class="state bad"><div><div class="ico">${icon("alert")}</div><h3>This part couldn't load</h3><p>${esc(err && err.message ? err.message : err)}</p>${retry ? `<div class="row"><button class="btn sm" data-retry>${icon("restore")}Try again</button></div>` : ""}</div></div>`;
function card({ title = "", sub = "", badges = "", body = "", foot = "", cls = "", id = "", attrs = "" }) {
  return `<section class="card ${cls}" ${id ? `id="${id}"` : ""} ${attrs}>
    ${title ? `<div class="card-head"><div><h2>${esc(title)}</h2>${sub ? `<p>${sub}</p>` : ""}</div>${badges ? `<div class="badges">${badges}</div>` : ""}</div>` : ""}
    ${body}${foot ? `<div class="card-foot">${foot}</div>` : ""}</section>`;
}
const sectionTitle = (title, sub = "", right = "") => `<div class="section-title"><div><h2>${esc(title)}</h2>${sub ? `<p>${sub}</p>` : ""}</div>${right}</div>`;
const searchBox = (id, placeholder, value = "", label) => `<div class="search">${icon("search")}<input class="input" type="search" id="${id}" placeholder="${esc(placeholder)}" value="${esc(value)}" aria-label="${esc(label || placeholder)}"></div>`;
const moneyInput = (attrs, value, label) => `<span class="input-money"><input class="input num" inputmode="numeric" ${attrs} value="${esc(value)}" aria-label="${esc(label)}"></span>`;
const seg = (name, options, current, label = "") => `<div class="seg" role="group" ${label ? `aria-label="${esc(label)}"` : ""}>${options.map(([v, l]) => `<button type="button" data-seg-${name}="${esc(v)}" aria-pressed="${String(v) === String(current)}">${esc(l)}</button>`).join("")}</div>`;
function bindSeg(root, name, fn) { $$(`[data-seg-${name}]`, root).forEach((b) => b.onclick = () => fn(b.getAttribute(`data-seg-${name}`))); }
/* One row of a pick list. owned rows show ticked and locked; off rows are locked with a reason. */
function pickRow({ type = "checkbox", name = "", value, label, sub = "", tag = "", owned = false, off = false, checked = false, gold = false, attrs = "" }) {
  const locked = owned || off;
  return `<label class="pick ${owned ? "is-owned" : ""} ${off && !owned ? "is-off" : ""}">
    <input type="${type}" ${name ? `name="${esc(name)}"` : ""} value="${esc(value)}" ${attrs} ${owned || checked ? "checked" : ""} ${locked ? "disabled" : ""}>
    <span class="pick-main"><span class="pick-name ${gold ? "gold" : ""}">${esc(label)}</span>${sub ? `<span class="pick-sub">${sub}</span>` : ""}</span>${tag}</label>`;
}
const ticked = (root, sel) => $$(`${sel}:checked:not(:disabled)`, root).map((x) => x.value);
function tickAll(root, sel, on = true) { $$(`${sel}:not(:disabled)`, root).forEach((x) => { x.checked = on; x.dispatchEvent(new Event("change", { bubbles: true })); }); }
/* Keep a search box's focus and caret when the list around it is drawn again. */
function keepFocus(id, fn) {
  const el = document.getElementById(id);
  const had = el && document.activeElement === el;
  const pos = had ? el.selectionStart : 0;
  fn();
  const now = document.getElementById(id);
  if (had && now) { now.focus(); try { now.setSelectionRange(pos, pos); } catch (e) { /* number inputs */ } }
}

/* ---------- app state shared by every file ---------- */
const Store = {
  status: null,       // GET /api/status
  save: null,         // the open save's Summary, or null
  exp: sessionStorage.getItem("stumf-exp") === "1",
  sent: null,         // {count, at} after a send to Xbox, so the UI can say the changes went
  listeners: new Set(),
  on(fn) { this.listeners.add(fn); return () => this.listeners.delete(fn); },
  emit(what) { this.listeners.forEach((fn) => { try { fn(what); } catch (e) { console.error(e); } }); },
  setSave(summary) {
    const changed = (summary && summary.sha256) !== (this.save && this.save.sha256);
    this.save = summary || null;
    if (changed) this.sent = null;
    this.emit("save");
  },
  setExp(on) {
    this.exp = !!on;
    sessionStorage.setItem("stumf-exp", this.exp ? "1" : "0");
    document.body.classList.toggle("exp-on", this.exp);
    this.emit("exp");
  },
};

/* ---------- registry: feature files add their editing areas and tool pages here ---------- */
/* An area: {id, label, icon, group, about, exp (what Experimental adds, or ""), needs (a Summary.features key),
   render(host, ctx)}. ctx.reload() draws the area again; ctx.edit(path, body, message) makes one checked edit. */
const AREA_GROUPS = ["Money & items", "Vehicles", "Looks", "Progress", "Shortcuts", "Expert"];
const Areas = [];
const Pages = {};
function defineArea(def) { Areas.push(def); }
function definePage(def) { Pages[def.id] = def; }
const areaById = (id) => Areas.find((a) => a.id === id);

/* One edit to the open save. Sends the request, takes the fresh summary, says what happened, and draws the area
   again so nothing on screen is stale. Returns the reply, or null when the edit was refused. */
async function saveEdit(path, body, message, { reload } = {}) {
  const before = Store.save ? Store.save.changes.length : 0;
  let r;
  try { r = await api("POST", path, body); }
  catch (e) { fail(e); return null; }
  if (r.summary) Store.setSave(r.summary);
  const after = Store.save ? Store.save.changes.length : 0;
  const text = typeof message === "function" ? message(r) : message;
  if (r.summary && after === before) toast(text && /^Nothing/.test(text) ? text : "Nothing to change: the save already has that.", "info");
  else toast(text || "Done.", "ok", { action: { label: "Undo", run: () => App.undo() } });
  if (reload) await reload(r);
  return r;
}

/* App-level actions the feature files call. app.js fills these in. */
const App = { undo: async () => {}, redo: async () => {}, go: (h) => { location.hash = h; }, openBlob: async () => {}, refreshStatus: async () => {}, pickFile: async () => null, pickPath: async () => "", confirmReplace: async () => true };
