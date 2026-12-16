/* STUMF's Mods: Money. Cash on hand, BuckMe checking (tiers and $85,000 stacks behind Experimental), BuckMe pending,
   Family Savings, the safehouse stash and the bank repair, for Lucia and Jason. */
"use strict";
(function () {
  const ui = { who: 0 };

  defineArea({
    id: "money", label: "Money", group: "Money & items", icon: "money",
    about: "Cash on hand, BuckMe checking, Family Savings and the safehouse stash for Lucia and Jason.",
    exp: "raising the BuckMe tier, $85,000 stacks past the tier's limit and BuckMe pending deposits",
    async render(host, ctx) {
      const bank = await ctx.get("/api/save/bank");
      const balances = Store.save.balances || {};
      const people = Object.values(balances);
      if (!people.length) {
        host.innerHTML = card({ body: emptyState({ ic: "alert", title: "Money isn't readable in this save", text: "Its inventory isn't laid out the way STUMF expects, so money editing is off to keep the save safe." }) });
        return;
      }
      if (!people.some((p) => p.index === ui.who)) ui.who = people[0].index;
      const b = people.find((p) => p.index === ui.who);
      const name = Object.keys(balances).find((k) => balances[k].index === ui.who);
      const c = (bank.characters || []).find((x) => x.index === ui.who) || {};
      const total = (b.cash || 0) + ["checking", "savings", "stash"].reduce((t, k) => t + (b[k] ? b[k].value : 0), 0);
      host.innerHTML = `
        <div class="row spread" style="margin-bottom:18px">${seg("who", people.map((p) => [p.index, Object.keys(balances).find((k) => balances[k].index === p.index)]), ui.who, "Character")}
          <span class="small faint">${esc(name)} holds ${money(total)} in all</span></div>
        <div class="grid-2">
          ${card({ title: "Cash on hand", sub: `The wallet holds up to ${money(b.cashLimit)}.`, badges: b.cashRows === 1 ? badge("Wallet found", "ok") : badge("No wallet in this save", "warn"),
            body: `<div class="big-money" id="m-live">${money(b.cash)}</div>
              <input type="range" min="0" max="${b.cashLimit}" step="100" value="${b.cash}" id="m-range" aria-label="${esc(name)} cash" ${b.cashRows === 1 ? "" : "disabled"} style="margin:16px 0 14px">
              <div class="row">${moneyInput(`id="m-cash" ${b.cashRows === 1 ? "" : "disabled"}`, b.cash, `${name} cash amount`)}
                <button class="btn primary" id="m-set" ${b.cashRows === 1 ? "" : "disabled"}>Set cash</button>
                <button class="btn ghost" id="m-fill" ${b.cashRows === 1 ? "" : "disabled"}>Fill wallet</button></div>` })}
          ${card({ title: "Bank", sub: "Fills the money slots the game has already given you, in the game's own order. The maximum grows as the story goes on.",
            body: c.error ? `<p class="muted">${esc(c.error)}</p>${accountsFallback(b)}` : bankBlocks(c, b) })}
        </div>
        <div class="mt"></div>
        ${note(`<b>What's safe.</b> Setting cash and filling the bank slots your story has given you is what the game itself does. Raising the tier, $85,000 stacks and BuckMe pending are <b>experimental</b>: players of another editor reported stacked money that showed but couldn't be spent, and thousands of rows froze the game, so STUMF stops at ${(c.checking && c.checking.stackCap) || 100} stacks. Balance stats and the bank's ledger are updated with every change.`)}`;

      bindSeg(host, "who", (v) => { ui.who = Number(v); ctx.reload(); });
      const range = $("#m-range", host), input = $("#m-cash", host), live = $("#m-live", host);
      const show = (v) => { live.textContent = money(v); input.classList.toggle("changed", Number(v) !== b.cash); };
      range.oninput = () => { input.value = range.value; show(range.value); };
      input.oninput = () => { const v = wholeNumber(input.value); if (!isNaN(v)) { range.value = Math.min(v, b.cashLimit); show(v); } };
      $("#m-fill", host).onclick = () => { input.value = b.cashLimit; range.value = b.cashLimit; show(b.cashLimit); input.focus(); };
      const setCash = () => press($("#m-set", host), async () => {
        const amount = wholeNumber(input.value);
        if (isNaN(amount)) { toast("Type a whole dollar amount, like 15000.", "bad"); input.focus(); return; }
        await ctx.edit("/api/save/cash", { character: ui.who, amount }, `${name}'s cash is now ${money(amount)}.`);
      });
      $("#m-set", host).onclick = setCash;
      input.onkeydown = (e) => { if (e.key === "Enter") setCash(); };

      $$("[data-max]", host).forEach((btn) => btn.onclick = () => { const i = $(`[data-amt="${btn.dataset.max}"]`, host); i.value = btn.dataset.v; i.classList.add("changed"); i.focus(); });
      $$("[data-amt]", host).forEach((i) => i.addEventListener("keydown", (e) => { if (e.key === "Enter") { const g = $(`[data-go="${i.dataset.amt}"]`, host); if (g) g.click(); } }));
      const amountOf = (k) => { const v = wholeNumber($(`[data-amt="${k}"]`, host).value); if (isNaN(v)) { toast("Type a whole dollar amount.", "bad"); return null; } return v; };
      const bankEdit = (payload, msg) => ctx.edit("/api/save/bank", { character: ui.who, ...payload }, msg);
      const go = (k, fn) => { const el = $(`[data-go="${k}"]`, host); if (el) onPress(el, fn); };
      go("checking", async () => {
        const amount = amountOf("checking"); if (amount === null) return;
        const tierSel = $("#m-tier", host), stacks = $("#m-stacks", host);
        await bankEdit({ action: "checking", amount, tier: ctx.exp && tierSel && tierSel.value !== "" ? Number(tierSel.value) : null, stacks: !!(ctx.exp && stacks && stacks.checked) },
          (r) => `Checking is now ${money(r.to)}${r.addedBoxes && r.addedBoxes.length ? `, ${r.addedBoxes.join(" and ")} box added` : ""}${r.newStackRows ? `, ${plural(r.newStackRows, "new stack")}` : ""}.`);
      });
      go("pending", async () => { const amount = amountOf("pending"); if (amount === null) return; await bankEdit({ action: "pending", amount }, (r) => `BuckMe pending is now ${money(r.to)} in ${plural(r.entries, "deposit")}.`); });
      go("savings", async () => { const amount = amountOf("savings"); if (amount === null) return; await bankEdit({ action: "savings", amount }, (r) => `Family Savings is now ${money(r.to)}${r.addedBoxes ? `, ${plural(r.addedBoxes, "box", "boxes")} added` : ""}.`); });
      go("stash", async () => { const amount = amountOf("stash"); if (amount === null) return; await bankEdit({ action: "stash", amount }, (r) => `Stash is now ${money(r.to)}.`); });
      go("repair", () => bankEdit({ action: "repair" }, (r) => `Moved ${money(r.moved)} into checking${r.dropped ? `; ${money(r.dropped)} didn't fit and was left out` : ""}.`));
      $$("[data-acct]", host).forEach((btn) => onPress(btn, async () => {
        const kind = btn.dataset.acct, amount = amountOf(kind); if (amount === null) return;
        await ctx.edit("/api/save/account", { character: ui.who, kind, amount }, `${kind === "checking" ? "Checking" : kind === "savings" ? "Family Savings" : "Stash"} is now ${money(amount)}.`);
      }));
      const stacks = $("#m-stacks", host), maxBtn = $('[data-max="checking"]', host);
      if (stacks && maxBtn) stacks.onchange = () => { const v = stacks.checked ? maxBtn.dataset.stack : maxBtn.dataset.own; maxBtn.dataset.v = v; maxBtn.textContent = `Max ${money(v)}`; };
    },
  });

  function acct(key, label, value, extra, controls, help = "") {
    return `<div class="acct"><div class="acct-name">${label}${extra}</div><div class="acct-value">${money(value)}</div>${controls ? `<div class="row">${controls}</div>` : ""}${help ? `<div class="acct-help">${help}</div>` : ""}</div>`;
  }
  const amountRow = (key, value, max, setLabel = "Set") => `${moneyInput(`data-amt="${key}"`, value, `${key} amount`)}<button class="btn sm primary" data-go="${key}">${setLabel}</button><button class="btn sm ghost" data-max="${key}" data-v="${max}">Max ${money(max)}</button>`;

  function bankBlocks(c, b) {
    const k = c.checking, p = c.pending, s = c.savings, st = c.stash;
    let html = "";
    if (k) {
      const tiers = k.boxes.map((x) => badge(`${x.tier}${x.have ? "" : " (locked)"}`, x.have ? "accent" : "")).join(" ");
      const next = k.boxes.map((x, i) => [x, i]).filter(([, i]) => i > k.tierIndex);
      if (k.needsRepair) {
        html += acct("checking", "BuckMe checking", k.value, k.tier ? badge(k.tier, "accent") : "", `<button class="btn sm primary" data-go="repair">Repair the bank</button>`,
          `${money(k.stuck)} sits where the game doesn't spend it${k.foreignBoxes ? ` (${plural(k.foreignBoxes, "Family Savings box", "Family Savings boxes")} under checking, from another editor)` : ""}. Repair moves it into checking's own boxes.`);
      } else {
        html += `<div class="acct"><div class="acct-name">BuckMe checking ${k.tier ? badge(k.tier, "accent") : ""}</div><div class="acct-value">${money(k.value)}</div>
          <div class="row">${moneyInput(`data-amt="checking"`, k.spendable + k.stacked, "Checking amount")}<button class="btn sm primary" data-go="checking">Set</button>
            <button class="btn sm ghost" data-max="checking" data-v="${k.ownLimit}" data-own="${k.ownLimit}" data-stack="${k.maxWithStacks}">Max ${money(k.ownLimit)}</button></div>
          <div class="acct-help">Tiers: ${tiers}${k.stacks ? ` · ${plural(k.stacks, "stack row")} holding ${money(k.stacked)}` : ""}</div>
          ${Store.exp ? `<div class="row" style="grid-column:1/-1">
            ${next.length ? `<label class="check">Raise tier to <select class="input sm auto" id="m-tier"><option value="">Keep ${esc(k.tier || "as is")}</option>${next.map(([x, i]) => `<option value="${i}">${esc(x.tier)} (up to ${money(k.boxes.slice(0, i + 1).reduce((a, y) => a + y.cap, 0))})</option>`).join("")}</select></label>` : ""}
            <label class="check"><input type="checkbox" id="m-stacks"> $85,000 stacks past ${money(k.ownLimit)}</label>${expBadge()}</div>` : ""}</div>`;
      }
    } else html += acct("checking", "BuckMe checking", 0, "", "", "Not in this save yet. It opens during the story.");
    if (p && Store.exp) {
      html += acct("pending", "BuckMe pending", p.value, expBadge(), p.queue ? amountRow("pending", p.value, p.max) : "",
        p.queue ? `Queued as up to 100 deposits of ${money(p.chunk)}; the game pays them into checking. ${plural(p.entries, "deposit")} waiting now.` : "This save's ledger has no pending queue, so pending money couldn't clear. Read only.");
    }
    if (s) html += acct("savings", "Family Savings", s.value, "", amountRow("savings", s.spendable, s.fullLimit),
      `${s.boxes} of 5 boxes${s.missing ? `; going past ${money(s.limit)} adds the ${plural(s.missing, "missing box", "missing boxes")} as the game lays them out` : ""}.`);
    else html += acct("savings", "Family Savings", 0, "", "", "Not in this save yet.");
    if (st) html += acct("stash", "Safehouse stash", st.value, "", amountRow("stash", st.value, st.limit),
      `${plural(st.boxes, "box", "boxes")} of $20,000${st.emptyBoxes ? `, ${st.emptyBoxes} empty (STUMF gives them a money row)` : ""}.`);
    else html += acct("stash", "Safehouse stash", 0, "", "", "Not in this save yet.");
    return html.replace('<div class="acct">', '<div class="acct" style="border-top:0;padding-top:0">');
  }

  /* When the bank view can't read a character, the plain account editors still can. */
  function accountsFallback(b) {
    return [["checking", "BuckMe checking"], ["savings", "Family Savings"], ["stash", "Safehouse stash"]].map(([kind, label]) => {
      const a = b[kind];
      if (!a) return acct(kind, label, 0, "", "", "Not in this save yet.");
      const usable = a.editableBoxes > 0 && !a.stuck;
      return acct(kind, label, a.value, a.tier ? badge(a.tier, "accent") : "",
        usable ? `${moneyInput(`data-amt="${kind}"`, a.spendable, `${label} amount`)}<button class="btn sm primary" data-acct="${kind}">Set</button><button class="btn sm ghost" data-max="${kind}" data-v="${a.max}">Max ${money(a.max)}</button>` : "",
        usable ? "" : a.stuck ? "Holds money the game can't spend (from another editor), so it's read only." : "No money slots yet. Deposit a little in game first.");
    }).join("");
  }
})();
