/* STUMF's Mods: play as another character, and take every piece of clothing off (Wardrobe → Play as & more).
   API: GET /api/save/playas; POST /api/save/playas {action:"wear", look, keepClothes, experimental:true} or
   {action:"putback"}; POST /api/save/wardrobe {action:"undress", who, experimental:true}. */
"use strict";
(function () {
  const ui = { look: "vicki", keep: false };
  const NAME = { lucia: "Lucia", jason: "Jason" };

  async function render(playHost, undressHost, ctx, who) {
    const name = NAME[who] || cap(who);
    let pa = null;
    if (who === "lucia") {
      try { pa = await ctx.get("/api/save/playas"); }
      catch (e) { if (e instanceof Stale) throw e; pa = { available: false, reason: e.message, looks: [] }; }
    }
    const exp = ctx.exp;
    const wearing = pa && pa.wearing;
    const looks = pa ? pa.looks || [] : [];
    if (looks.length && !looks.some((l) => l.id === ui.look)) ui.look = looks[0].id;
    const look = looks.find((l) => l.id === ui.look) || {};
    const realOn = Boolean(pa && pa.wearingRealPerson);
    const expNote = exp ? "" : `<span class="hint">Turn on Experimental (bottom left) to use this.</span>`;

    let play;
    if (who !== "lucia") {
      play = card({ title: "Play as another character", body: emptyState({ ic: "user", title: "Lucia only", text: "Saves that work put another character's look on Lucia only. Switch to Lucia above to use this." }) });
    } else if (wearing) {
      play = card({ title: "Play as another character", cls: "accent", badges: `${badge(`Now: ${pa.wearingName}`, "accent")}${expBadge()}`,
        body: `<p>Lucia is wearing <b>${esc(pa.wearingName)}</b>'s look.</p>
          ${pa.kept ? note("STUMF kept Lucia's own look on this PC, so you can put it back exactly.", "ok", "check")
            : note("STUMF has no kept copy of Lucia's own look for this save. To get it back, undo this change in Review, or open the original from the Save Vault.", "warn")}
          ${pa.wearing === "vicki" ? `<p class="small faint mt-s">Vicki looked like Lucia with a fuller body in STUMF 1.11 and earlier. If this look was written then, put Lucia back and play as Vicki again to get Vicki's own body.</p>` : ""}`,
        foot: `<button class="btn primary" id="pa-back" ${pa.kept ? "" : "disabled"}>${icon("restore")}Put Lucia back</button>` });
    } else {
      play = card({ title: "Play as another character", sub: "Lucia stays Lucia to the game, wearing another character's face, hair, body and, unless you keep her own, clothes.", badges: expBadge(),
        body: `${pa.available === false ? note(esc(pa.reason || "Not available on this save."), "warn") + '<div class="mt-s"></div>' : ""}
          ${looks.length ? `<div class="field"><span class="label" id="pa-l">Look</span><div class="tiles" role="radiogroup" aria-labelledby="pa-l">${looks.map((l) => `<button type="button" class="tile ${l.id === ui.look ? "on" : ""}" role="radio" aria-checked="${l.id === ui.look}" data-look="${esc(l.id)}">
              <span class="tile-ico">${icon("user")}</span><b>${esc(l.name)}</b><span class="small faint">${l.realPerson ? "Modelled on a real person" : "Story character"}</span></button>`).join("")}</div></div>
            ${look.realPerson ? `<p class="small faint">${esc(look.name)}'s look is modelled on a real person, so it's only worn with its own clothes.</p>`
              : `<label class="check"><input type="checkbox" id="pa-keep" ${ui.keep ? "checked" : ""}> Keep Lucia's own clothes (only the face, hair and body change)</label>`}` : ""}`,
        foot: `<button class="btn primary" id="pa-wear" ${pa.available && exp && look.id ? "" : "disabled"}>${icon("user")}Play as ${esc(look.name || "…")}</button>${expNote}` });
    }
    playHost.innerHTML = play + `<p class="small faint mt-s">Written the way working community saves do it: the look's own body build, skin and hair tint, and none of Lucia's body sliders, barber hair or piercings left underneath. STUMF keeps Lucia's own look on this PC so you can put it back. Tested on a test save, not yet on a console.</p>`;

    undressHost.innerHTML = card({ title: "Take off all clothes", badges: expBadge(),
      sub: `Every garment comes off ${esc(name)}: out of every look the game draws, and no wardrobe garment stays marked worn. Hair, tattoos, make-up and saved outfits stay, and nothing new is added, so the game's own base body shows.`,
      body: who === "lucia" && realOn ? note(`Not available while Lucia wears ${esc(pa.wearingName)}'s look, which is modelled on a real person. Put Lucia back first.`, "warn")
        : `<p class="small faint">The game may dress ${esc(name)} again when the save loads. You can undo this in Review.</p>`,
      foot: who === "lucia" && realOn ? "" : `<button class="btn danger" id="w-undress-go" ${exp ? "" : "disabled"}>${icon("shirt")}Take off all clothes</button>${expNote}` });

    $$("[data-look]", playHost).forEach((b) => b.onclick = () => { ui.look = b.dataset.look; render(playHost, undressHost, ctx, who).catch(() => {}); });
    const keep = $("#pa-keep", playHost);
    if (keep) keep.onchange = (e) => { ui.keep = e.target.checked; };
    const done = (r) => (r.done && r.done.length ? r.done.join("; ") : "Done.");
    onPress($("#pa-wear", playHost), async () => {
      const keepClothes = ui.keep && !look.realPerson;
      const ok = await confirmBox(`Play as ${look.name}?`, `Lucia will wear ${esc(look.name)}'s face, hair and body${keepClothes ? ", keeping her own clothes" : " and clothes"}. STUMF keeps her own look on this PC so you can put it back. This is experimental.`, `Play as ${look.name}`);
      if (ok) await ctx.edit("/api/save/playas", { action: "wear", look: look.id, keepClothes, experimental: true }, done);
    });
    onPress($("#pa-back", playHost), () => ctx.edit("/api/save/playas", { action: "putback" }, done));
    onPress($("#w-undress-go", undressHost), async () => {
      const ok = await confirmBox(`Take off all of ${name}'s clothes?`, `Every garment comes off ${esc(name)}. Hair, tattoos and saved outfits stay. This is experimental, and you can undo it in Review.`, "Take off all clothes", { danger: true });
      if (ok) await ctx.edit("/api/save/wardrobe", { action: "undress", who, experimental: true }, done);
    });
  }

  window.PlayAs = { render };
})();
