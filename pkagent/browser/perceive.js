// Reads the poker table from the rendered page (DOM only: what a human player can see) and returns
// the observation the agent uses. Hidden cards appear as data-card="hidden" and are never read.
() => {
  const T = document.getElementById("table");
  if (!T) return { ok: false, phase: "unknown", why: "no table element" };
  const int = v => (v === undefined || v === null || v === "" ? 0 : parseInt(v, 10));
  const bool = v => v === "true";
  const vis = el => !!el && !el.hidden && el.offsetParent !== null;
  const seats = [...document.querySelectorAll("#seats .seat")].map(d => ({
    seat: int(d.dataset.seat), name: d.dataset.name, stack: int(d.dataset.stack), bet: int(d.dataset.bet),
    committed: int(d.dataset.committed), position: d.dataset.position || "", folded: bool(d.dataset.folded),
    all_in: bool(d.dataset.allIn), in_hand: bool(d.dataset.inHand), is_hero: bool(d.dataset.hero),
    hole: [...d.querySelectorAll(".cards .card")].map(c => c.dataset.card === "hidden" ? "??" : c.dataset.card),
    hand_class: (d.querySelector(".handclass") || {}).dataset?.class || "",
  })).sort((a, b) => a.seat - b.seat);
  const heroSeat = int(T.dataset.heroSeat);
  const hero = seats.find(s => s.seat === heroSeat) || {};
  const board = [...document.querySelectorAll("#board .card")].map(c => c.dataset.card).filter(c => c !== "hidden");
  const pot = int(document.getElementById("pot").dataset.pot);
  const street = document.getElementById("street").dataset.street;
  const history = [...document.querySelectorAll("#log li")].map(li => ({
    street: li.dataset.street, seat: int(li.dataset.seat), name: li.dataset.name, action: li.dataset.act,
    amount: int(li.dataset.amount), to: int(li.dataset.to), to_call: int(li.dataset.toCall), all_in: bool(li.dataset.allIn),
  }));
  const btn = a => document.querySelector(`#actions [data-action="${a}"]`);
  const buttons = {};
  const screen = {};
  for (const a of ["fold", "check", "call", "raise", "next_hand", "rebuy"]) {
    const b = btn(a);
    const shown = a === "raise" ? vis(document.getElementById("raise-box")) : vis(b);
    buttons[a] = shown;
    if (shown) { const r = b.getBoundingClientRect(); screen[a] = { x: r.x + r.width / 2, y: r.y + r.height / 2 }; }
  }
  const inp = document.getElementById("raise-to");
  const callAmt = buttons.call ? int(btn("call").dataset.amount) : 0;
  const maxBet = Math.max(0, ...seats.map(s => s.bet));
  const legal = {};
  const ourTurn = buttons.fold || buttons.check || buttons.call || buttons.raise;
  if (ourTurn) {
    Object.assign(legal, {
      fold: buttons.fold, check: buttons.check, call: callAmt, to_call: buttons.call ? Math.max(0, maxBet - hero.bet) : 0,
      can_raise: buttons.raise, raise_kind: buttons.raise ? (btn("raise").dataset.kind || "raise") : "raise",
      min_to: buttons.raise ? int(inp.min) : 0, max_to: buttons.raise ? int(inp.max) : 0,
      current_bet: maxBet, street_bet: hero.bet, stack: hero.stack, pot: pot,
    });
  }
  let results = null;
  const res = document.getElementById("result");
  if (vis(res)) {
    const winners = {}, net = {}, shown = {};
    res.querySelectorAll(".winner").forEach(w => winners[int(w.dataset.seat)] = int(w.dataset.amount));
    res.querySelectorAll(".net").forEach(w => net[int(w.dataset.seat)] = int(w.dataset.net));
    const showdown = res.dataset.showdown === "true";
    if (showdown) seats.forEach(s => { if (s.in_hand && s.hole.length && !s.hole.includes("??"))
      shown[s.seat] = { hole: s.hole, class: s.hand_class, name: s.name }; });
    results = { showdown, winners, net, shown, board };
  }
  const phase = T.dataset.phase;
  return {
    ok: true, phase: ourTurn ? "our_turn" : (buttons.next_hand || buttons.rebuy) ? (phase === "idle" ? "idle" : "hand_over") :
      (phase === "hand_over" ? "hand_over" : phase === "idle" ? "idle" : "waiting"),
    hand_id: int(document.getElementById("hand-id").dataset.hand), street, board, pot,
    button: int(T.dataset.button), bb: int(T.dataset.bb), sb: int(T.dataset.sb), hero_seat: heroSeat,
    hero_name: hero.name, hero_hole: (hero.hole || []).filter(c => c !== "??"), legal, seats, history, results,
    buttons, screen, banner: document.getElementById("turn-banner").textContent,
  };
}
