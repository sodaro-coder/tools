/* STUMF's Mods: bank extras in the Money tab (tiers, $85,000 stacks, BuckMe pending, Family Savings boxes, stash rows,
   bank repair). Uses the helpers in app.js. */
const bankUi = { exp: false };

async function bankPanel(body) {
  const host = document.createElement("div");
  host.className = "bank-extras";
  host.style.marginTop = "16px";
  host.innerHTML = `<div class="panel empty">Loading bank details</div>`;
  body.appendChild(host);
  let data;
  try { data = await api("GET", "/api/save/bank"); } catch (e) { host.innerHTML = `<div class="panel empty"><h3>Bank details unavailable</h3><p>${esc(e.message)}</p></div>`; return; }
  const num = (v) => Number(String(v).replace(/\D/g, ""));
  host.innerHTML = `
    <div class="panel-head" style="margin:0 0 10px"><h2>Bank extras</h2>
      <label class="row small muted"><input type="checkbox" id="bank-exp" ${bankUi.exp ? "checked" : ""}> Experimental (new tiers, stacks)</label></div>
    <div class="grid-2">${data.characters.map((c) => c.error ? `<div class="panel"><h2>${esc(c.name)}</h2><p class="muted">${esc(c.error)}</p></div>` : bankCard(c, data)).join("")}</div>
    <div class="note" style="margin-top:16px"><strong>What's safe and what isn't.</strong> Filling the boxes your story has given you is what the game itself does.
      Raising the tier adds the next checking boxes before the story does, and $85,000 stacks are extra money rows under the Silver box:
      both are <strong>experimental</strong>. Players of another editor reported stacked money that showed but couldn't be spent, and thousands of rows froze the game, so STUMF stops at ${data.characters.find((c) => c.checking)?.checking.stackCap || 100} stacks.
      BuckMe pending deposits follow the game's own queue and were reported working on a PS5 with another editor; in STUMF they are synthetic-tested only.
      Repair moves money left in Family Savings boxes under checking (by other editors) into checking's own boxes.</div>`;

  $("#bank-exp", host).onchange = (e) => { bankUi.exp = e.target.checked; host.remove(); bankPanel(body); };
  const send = async (payload, message) => {
    try {
      const r = await api("POST", "/api/save/bank", payload);
      if (!r.changed) { toast("Nothing to change."); return; }
      afterEdit(r, message(r));
      refreshEditor();
    } catch (e) { fail(e); }
  };
  $$("[data-bank]", host).forEach((card) => {
    const character = Number(card.dataset.bank);
    const val = (key) => num($(`[data-b="${key}"]`, card)?.value || 0);
    $$("[data-b-max]", card).forEach((b) => b.onclick = () => { const input = $(`[data-b="${b.dataset.bMax}"]`, card); input.value = b.dataset.v; input.classList.add("changed"); });
    const on = (sel, fn) => { const el = $(sel, card); if (el) el.onclick = fn; };
    on("[data-go=checking]", () => {
      const tier = $("[data-b=tier]", card)?.value;
      send({ action: "checking", character, amount: val("checking"), tier: tier === "" ? null : tier, stacks: bankUi.exp && $("[data-b=stacks]", card)?.checked },
        (r) => `Checking set to ${money(r.to)}${r.addedBoxes.length ? `, ${r.addedBoxes.join(" and ")} box added` : ""}${r.newStackRows ? `, ${r.newStackRows} new stack(s)` : ""}.`);
    });
    on("[data-go=savings]", () => send({ action: "savings", character, amount: val("savings") }, (r) => `Family Savings set to ${money(r.to)}${r.addedBoxes ? `, ${r.addedBoxes} box(es) added` : ""}.`));
    on("[data-go=stash]", () => send({ action: "stash", character, amount: val("stash") }, (r) => `Stash set to ${money(r.to)}.`));
    on("[data-go=pending]", () => send({ action: "pending", character, amount: val("pending") }, (r) => `BuckMe pending set to ${money(r.to)} in ${r.entries} deposit(s).`));
    on("[data-go=repair]", () => send({ action: "repair", character }, (r) => `Moved ${money(r.moved)} into checking${r.dropped ? `; ${money(r.dropped)} didn't fit and was left out` : ""}.`));
  });
}

function bankCard(c, data) {
  const k = c.checking, p = c.pending, s = c.savings, st = c.stash;
  const tiers = k ? k.boxes.map((b, i) => `<span class="pill ${b.have ? "ok" : ""}" title="${money(b.cap)} box">${esc(b.tier)}${b.have ? ` ${money(b.amount)}` : ""}</span>`).join("") : "";
  const nextTiers = k ? k.boxes.map((b, i) => [b, i]).filter(([b, i]) => i > k.tierIndex) : [];
  const ownLimit = k ? k.ownLimit : 0;
  const stackMax = k ? k.maxWithStacks : 0;
  return `<div class="panel" data-bank="${c.index}">
    <div class="panel-head"><h2>${esc(c.name)}</h2><span class="pill ${c.itemRoom < 50 ? "warn" : ""}">${c.items.toLocaleString()} items</span></div>
    ${k ? `<div class="acct">
      <div class="acct-head"><span>Checking ${k.tier ? `<span class="pill">${esc(k.tier)}</span>` : ""}</span><b>${money(k.value)}</b></div>
      <div class="chips" style="margin:6px 0">${tiers}</div>
      ${k.stacks ? `<div class="small muted">${k.stacks} stack row(s) holding ${money(k.stacked)}</div>` : ""}
      ${k.needsRepair ? `<div class="small" style="color:var(--warn)">${money(k.stuck)} sits where the game doesn't spend it${k.foreignBoxes ? ` (${k.foreignBoxes} Family Savings box${k.foreignBoxes === 1 ? "" : "es"} under checking)` : ""}.</div>
        <div class="row" style="margin-top:6px"><button class="btn small primary" data-go="repair">Repair bank</button></div>` : `
      <div class="row"><input class="input num-in" inputmode="numeric" value="${k.spendable + k.stacked}" data-b="checking" aria-label="Checking amount">
        <button class="btn small" data-go="checking">Set</button><button class="btn ghost small" data-b-max="checking" data-v="${bankUi.exp ? stackMax : ownLimit}">Max ${money(bankUi.exp ? stackMax : ownLimit)}</button></div>
      ${bankUi.exp ? `<div class="row small" style="margin-top:6px">
        ${nextTiers.length ? `<label>Raise tier to <select class="input" data-b="tier" style="max-width:150px"><option value="">Keep ${esc(k.tier || "as is")}</option>${nextTiers.map(([b, i]) => `<option value="${i}">${esc(b.tier)} (up to ${money(k.boxes.slice(0, i + 1).reduce((a, x) => a + x.cap, 0))})</option>`).join("")}</select></label>` : ""}
        <label><input type="checkbox" data-b="stacks"> $85,000 stacks past ${money(ownLimit)}</label>
        <span class="pill warn">experimental</span></div>` : ""}`}
    </div>` : `<div class="acct"><div class="acct-head"><span class="muted">Checking</span><span class="small muted">Not in this save yet</span></div></div>`}
    ${p ? `<div class="acct">
      <div class="acct-head"><span>BuckMe pending <span class="pill warn">experimental</span></span><b>${money(p.value)}</b></div>
      ${p.queue ? `<div class="row"><input class="input num-in" inputmode="numeric" value="${p.value}" data-b="pending" aria-label="Pending amount">
        <button class="btn small" data-go="pending">Set</button><button class="btn ghost small" data-b-max="pending" data-v="${p.max}">Max ${money(p.max)}</button></div>
        <div class="small muted">Queued as up to 100 deposits of ${money(p.chunk)}; the game pays them into checking. ${p.entries} waiting now.</div>`
        : `<div class="small muted">This save's ledger has no pending queue, so pending money couldn't clear. Read-only.</div>`}
    </div>` : ""}
    ${s ? `<div class="acct">
      <div class="acct-head"><span>Family Savings</span><b>${money(s.value)}</b></div>
      <div class="row"><input class="input num-in" inputmode="numeric" value="${s.spendable}" data-b="savings" aria-label="Savings amount">
        <button class="btn small" data-go="savings">Set</button><button class="btn ghost small" data-b-max="savings" data-v="${s.fullLimit}">Max ${money(s.fullLimit)}</button></div>
      <div class="small muted">${s.boxes} of 5 boxes${s.missing ? `; going past ${money(s.limit)} adds the ${s.missing} missing box${s.missing === 1 ? "" : "es"} as the game lays them out` : ""}.</div>
    </div>` : ""}
    ${st ? `<div class="acct">
      <div class="acct-head"><span>Safehouse stash</span><b>${money(st.value)}</b></div>
      <div class="row"><input class="input num-in" inputmode="numeric" value="${st.value}" data-b="stash" aria-label="Stash amount">
        <button class="btn small" data-go="stash">Set</button><button class="btn ghost small" data-b-max="stash" data-v="${st.limit}">Max ${money(st.limit)}</button></div>
      <div class="small muted">${st.boxes} box${st.boxes === 1 ? "" : "es"} of $20,000${st.emptyBoxes ? `, ${st.emptyBoxes} empty (STUMF gives them a money row)` : ""}.</div>
    </div>` : ""}
  </div>`;
}
