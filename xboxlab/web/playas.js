/* STUMF's Mods: play as another character and take every piece of clothing off (Wardrobe tab). Uses the helpers in app.js. */
const playasUi = { look: "vicki", keep: false };

async function wardrobeExtras(host, who, exp, refresh) {
  const name = who === "lucia" ? "Lucia" : "Jason";
  let pa = null;
  if (who === "lucia") { try { pa = await api("GET", "/api/save/playas"); } catch (e) { pa = { available: false, reason: e.message, looks: [] }; } }
  const on = pa && pa.wearing;
  const picked = pa ? (pa.looks.find((l) => l.id === playasUi.look) || {}) : {};
  const lookName = picked.name || "";
  const keepOk = !picked.realPerson;
  const realOn = Boolean(pa && pa.wearingRealPerson);
  let playPanel;
  if (who !== "lucia") {
    playPanel = `<div class="panel">
      <div class="panel-head"><h2>Play as another character</h2></div>
      <p class="small muted">The working community saves put another character's look on Lucia only. Switch to Lucia to use this.</p></div>`;
  } else if (on) {
    playPanel = `<div class="panel">
      <div class="panel-head"><h2>Play as another character</h2><span class="pill hot">Now: ${esc(pa.wearingName)}</span></div>
      <p class="small">Lucia is wearing <strong>${esc(pa.wearingName)}</strong>'s look. ${pa.kept ? "STUMF kept her own look, so you can put it back exactly." : "STUMF has no kept copy of her own look for this save. Open the original from the Save Vault to get it back."}</p>
      <div class="row" style="margin-top:10px"><button class="btn primary small" id="pa-back" ${pa.kept ? "" : "disabled"}>Put Lucia back</button></div>
      <p class="small muted" style="margin-top:10px">Experimental: tested by STUMF on a test save only, not yet on a console.</p></div>`;
  } else {
    playPanel = `<div class="panel">
      <div class="panel-head"><h2>Play as another character</h2><span class="pill">Now: Lucia</span></div>
      ${pa.available === false ? `<p class="small muted">${esc(pa.reason || "Not available on this save.")}</p>` : ""}
      <div class="row" style="margin-bottom:10px">${pa.looks.map((l) => `<button class="btn small ${l.id === playasUi.look ? "primary" : "ghost"}" data-look="${l.id}">${esc(l.name)}</button>`).join("")}</div>
      ${keepOk ? `<label class="row small"><input type="checkbox" id="pa-keep" ${playasUi.keep ? "checked" : ""}> Keep Lucia's own clothes (only the face, hair and body change)</label>`
        : `<p class="small muted">${esc(lookName)}'s look is modelled on a real person, so it is only worn with its own clothes.</p>`}
      <div class="row" style="margin-top:12px"><button class="btn primary small" id="pa-wear" ${pa.available && exp ? "" : "disabled"}>Play as ${esc(lookName)}</button>
        ${exp ? "" : `<span class="small muted">Turn on Experimental at the top of this area first.</span>`}</div>
      <p class="small muted" style="margin-top:10px">Written the way working community saves do it: Lucia stays Lucia to the game and wears the other character's face, hair, body and clothes. STUMF keeps her own look on this PC so you can put it back. Experimental: tested by STUMF on a test save only, not yet on a console.</p></div>`;
  }
  host.innerHTML = `${playPanel}
    <div class="panel">
      <div class="panel-head"><h2>Take off all clothes</h2></div>
      <p class="small">Takes every piece of clothing off ${name}: garments come out of every look the game draws, and no wardrobe garment stays marked worn. Hair, tattoos and make-up stay, saved outfits stay as saved, and nothing new is added, so the game's own base body shows.</p>
      ${who === "lucia" && realOn ? `<p class="small muted" style="margin-top:12px">Not available while Lucia wears ${esc(pa.wearingName)}'s look, which is modelled on a real person. Put Lucia back first.</p>`
        : `<div class="row" style="margin-top:12px"><button class="btn danger small" id="w-undress" ${exp ? "" : "disabled"}>Take off all clothes</button>${exp ? "" : `<span class="small muted">Turn on Experimental at the top of this area first.</span>`}</div>`}
      <p class="small muted" style="margin-top:10px">Experimental: the game may dress ${name} again when the save loads. Undo it from Changes.</p></div>`;

  const post = async (url, payload) => {
    try { const r = await api("POST", url, payload); afterEdit(r, r.done.join("; ")); refresh(); } catch (e) { toast(e.message, "bad"); }
  };
  $$("[data-look]", host).forEach((b) => b.onclick = () => { playasUi.look = b.dataset.look; wardrobeExtras(host, who, exp, refresh); });
  const keep = $("#pa-keep", host);
  if (keep) keep.onchange = (e) => { playasUi.keep = e.target.checked; };
  const wear = $("#pa-wear", host);
  if (wear) wear.onclick = async () => {
    const look = pa.looks.find((l) => l.id === playasUi.look);
    const keepClothes = playasUi.keep && !look.realPerson;
    const ok = await confirmBox(`Play as ${look.name}?`, `Lucia will wear ${esc(look.name)}'s face, hair and body${keepClothes ? "" : " and clothes"}. STUMF keeps her own look on this PC so you can put it back. This is experimental.`, `Play as ${look.name}`);
    if (ok) post("/api/save/playas", { action: "wear", look: look.id, keepClothes, experimental: true });
  };
  const back = $("#pa-back", host);
  if (back) back.onclick = () => post("/api/save/playas", { action: "putback" });
  const undress = $("#w-undress", host);
  if (undress) undress.onclick = async () => {
    const ok = await confirmBox(`Take off all of ${name}'s clothes?`, `Every garment comes off ${esc(name)}. Hair, tattoos and saved outfits stay. This is experimental and can be undone from Changes.`, "Take off all clothes", { danger: true });
    if (ok) post("/api/save/wardrobe", { action: "undress", who, experimental: true });
  };
}
