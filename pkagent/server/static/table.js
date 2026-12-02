// TableSense Poker Room front end: polls /api/state and renders the hero's view of the table.
// Every element the agent reads carries data-* attributes, the same information a human sees.
const SUITS = { s: "♠", h: "♥", d: "♦", c: "♣" };
const SEAT_POS = [[50, 92], [10, 62], [22, 12], [78, 12], [90, 62], [50, 4]];
let state = null;
let lastVersion = -1, lastHand = -1;

function cardEl(code) {
  const d = document.createElement("div");
  if (!code || code === "??") { d.className = "card back"; d.dataset.card = "hidden"; return d; }
  d.className = "card" + ("hd".includes(code[1]) ? " red" : "");
  d.dataset.card = code;
  d.innerHTML = `<span>${code[0] === "T" ? "10" : code[0]}</span><small>${SUITS[code[1]]}</small>`;
  return d;
}

async function api(path, body) {
  const r = await fetch(path, body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  return r.json();
}

function lastActions(s) {
  const out = {};
  for (const a of s.history) out[a.seat] = a;
  return out;
}

function render(s) {
  const table = document.getElementById("table");
  table.dataset.phase = s.phase; table.dataset.heroSeat = s.hero_seat; table.dataset.toAct = s.to_act ?? "";
  table.dataset.bb = s.bb; table.dataset.sb = s.sb; table.dataset.button = s.button;
  document.getElementById("blinds").textContent = `${s.sb}/${s.bb}`;
  const hid = document.getElementById("hand-id"); hid.dataset.hand = s.hand_id; hid.textContent = `Hand #${s.hand_id}`;
  const st = document.getElementById("street"); st.dataset.street = s.street;
  st.textContent = { preflop: "Pre-flop", flop: "Flop", turn: "Turn", river: "River", showdown: "Showdown", done: "Hand over", idle: "Waiting" }[s.street] || s.street;
  const board = document.getElementById("board"); board.innerHTML = ""; s.board.forEach(c => board.appendChild(cardEl(c)));
  const pot = document.getElementById("pot"); pot.dataset.pot = s.pot; pot.textContent = `Pot: ${s.pot}`;
  const seats = document.getElementById("seats"); seats.innerHTML = "";
  const la = lastActions(s);
  const n = s.seats.length;
  s.seats.forEach((p, i) => {
    const rel = (p.seat - s.hero_seat + n) % n;
    const pos = n === 5 ? [[50, 90], [10, 55], [25, 10], [75, 10], [90, 55]][rel] : SEAT_POS[rel];
    const d = document.createElement("div");
    d.className = "seat" + (p.is_hero ? " hero" : "") + (p.folded ? " folded" : "") + (s.to_act === p.seat && !(s.phase === "hand_over") ? " to-act" : "");
    Object.assign(d.dataset, { seat: p.seat, name: p.name, stack: p.stack, bet: p.bet, committed: p.committed,
      position: p.position || "", folded: p.folded, allIn: p.all_in, inHand: p.in_hand, hero: p.is_hero });
    d.style.left = pos[0] + "%"; d.style.top = pos[1] + "%";
    const shown = s.results && s.results.shown && s.results.shown[p.seat];
    const a = la[p.seat];
    d.innerHTML = `<div class="name">${p.name}${s.button === p.seat ? '<span class="btn-marker">D</span>' : ""}</div>
      <div class="pos">${p.position || ""}</div><div class="cards"></div>
      <div class="stack">${p.sitting_out ? "out" : p.stack}${p.all_in ? " · ALL-IN" : ""}</div>
      <div class="bet">${p.bet ? "bet " + p.bet : ""}</div>
      <div class="lastact">${a && !a.action.startsWith("post") ? a.action + (a.amount ? " " + a.amount : "") : ""}</div>
      <div class="handclass" data-class="${shown ? shown.class : ""}">${shown ? shown.class : ""}</div>`;
    const cards = d.querySelector(".cards");
    (p.hole || []).forEach(c => cards.appendChild(cardEl(c)));
    seats.appendChild(d);
  });
  // log
  const log = document.getElementById("log"); log.innerHTML = "";
  s.history.forEach(a => {
    const li = document.createElement("li");
    Object.assign(li.dataset, { street: a.street, seat: a.seat, name: a.name, act: a.action, amount: a.amount, to: a.to,
      toCall: a.to_call, allIn: a.all_in });
    li.textContent = `[${a.street}] ${a.name} ${a.action.replace("_", " ")}${a.amount ? " " + a.amount : ""}${a.all_in ? " (all-in)" : ""}`;
    log.appendChild(li);
  });
  const past = document.getElementById("past"); past.innerHTML = "";
  (s.past_hands || []).slice().reverse().forEach(h => { const li = document.createElement("li"); li.textContent = h.text; past.appendChild(li); });
  // result
  const res = document.getElementById("result");
  if (s.results) {
    res.hidden = false;
    res.dataset.showdown = s.results.showdown; res.dataset.handId = s.hand_id;
    res.innerHTML = "";
    for (const [seat, amt] of Object.entries(s.results.winners)) {
      const w = document.createElement("div"); w.className = "winner"; w.dataset.seat = seat; w.dataset.amount = amt;
      w.textContent = `${s.seats[seat].name} wins ${amt}` + (s.results.showdown && s.results.shown[seat] ? ` with ${s.results.shown[seat].class}` : "");
      res.appendChild(w);
    }
    for (const [seat, net] of Object.entries(s.results.net)) {
      const e = document.createElement("span"); e.className = "net"; e.dataset.seat = seat; e.dataset.net = net; e.hidden = true;
      res.appendChild(e);
    }
  } else { res.hidden = true; res.innerHTML = ""; }
  // controls
  const lg = s.legal || {};
  const mine = s.phase === "our_turn";
  const banner = document.getElementById("turn-banner");
  banner.className = mine ? "your-turn" : "";
  banner.textContent = mine ? "Your turn" : ((s.phase === "hand_over") || s.phase === "idle" ? "Hand over: press Next hand" : `Waiting for ${s.to_act !== null && s.to_act !== undefined && s.seats[s.to_act] ? s.seats[s.to_act].name : "..."}`);
  const q = sel => document.querySelector(sel);
  q('[data-action="fold"]').hidden = !(mine && lg.fold);
  q('[data-action="check"]').hidden = !(mine && lg.check);
  const call = q('[data-action="call"]');
  call.hidden = !(mine && lg.to_call > 0); call.dataset.amount = lg.call || 0; call.textContent = `Call ${lg.call || 0}`;
  const rb = document.getElementById("raise-box");
  rb.hidden = !(mine && lg.can_raise);
  const rbtn = q('[data-action="raise"]');
  rbtn.dataset.kind = lg.raise_kind || "raise";
  rbtn.textContent = (lg.raise_kind === "bet" ? "Bet " : "Raise to ");
  const inp = document.getElementById("raise-to"), sl = document.getElementById("raise-slider");
  if (mine && lg.can_raise) {
    inp.min = sl.min = lg.min_to; inp.max = sl.max = lg.max_to;
    if (s.version !== lastVersion) { inp.value = sl.value = lg.min_to; }
  }
  const me = s.seats[s.hero_seat];
  q('[data-action="next_hand"]').hidden = !(((s.phase === "hand_over") || s.phase === "idle") && me.stack > 0);
  q('[data-action="rebuy"]').hidden = !(((s.phase === "hand_over") || s.phase === "idle") && me.stack <= 0);
  lastVersion = s.version;
}

async function poll() {
  try { state = await api("/api/state"); render(state); } catch (e) { }
  setTimeout(poll, 250);
}

document.addEventListener("click", async (ev) => {
  const b = ev.target.closest("button"); if (!b) return;
  if (b.classList.contains("preset") && state) {
    const lg = state.legal; const inp = document.getElementById("raise-to");
    let to;
    if (b.dataset.frac === "allin") to = lg.max_to;
    else { const f = parseFloat(b.dataset.frac); to = lg.to_call > 0 ? lg.street_bet + lg.to_call + f * (state.pot + lg.to_call) : lg.street_bet + f * state.pot; }
    inp.value = Math.max(lg.min_to, Math.min(lg.max_to, Math.round(to)));
    document.getElementById("raise-slider").value = inp.value;
    return;
  }
  const act = b.dataset.action; if (!act) return;
  b.disabled = true;
  try {
    if (act === "next_hand") await api("/api/next", {});
    else if (act === "rebuy") await api("/api/rebuy", {});
    else if (act === "raise") await api("/api/action", { action: b.dataset.kind || "raise", amount: document.getElementById("raise-to").value });
    else await api("/api/action", { action: act });
  } finally { b.disabled = false; }
  state = await api("/api/state"); render(state);
});
document.getElementById("raise-slider").addEventListener("input", e => { document.getElementById("raise-to").value = e.target.value; });
poll();
