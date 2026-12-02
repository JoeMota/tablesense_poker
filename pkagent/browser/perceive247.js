// Perception for 247freepoker.com (free play-money Texas Hold'em against 4 computer players).
// Evaluated inside the game iframe. The game draws to a <canvas> with CreateJS (same engine as
// 247blackjack), so this walks the display objects the game keeps for what it has drawn and returns
// ONLY what a player can see: our two cards, face-up board cards, opponents' cards only when they are
// turned face up at showdown, stacks, bets, pot, the speech bubbles ("Call", "Raise $40"), the dealer
// button, which action buttons are lit, the raise slider, and where each control is on screen.
// It never reads the deck or a face-down card's data.
(() => {
  const out = { ok: false, t: Date.now() };
  try {
    const b = window.com && window.com.battleline;
    if (!b || !b.Game || !b.Game.instance) { out.error = "game not loaded"; return out; }
    const sm = b.Game.instance.screenManager;
    const cvs = document.querySelectorAll("canvas");
    const cv = cvs[cvs.length - 1];
    const rect = cv.getBoundingClientRect();
    const sx = rect.width / cv.width, sy = rect.height / cv.height;
    const isVis = (d) => { while (d) { if (d.visible === false || d.alpha === 0) return false; d = d.parent; } return true; };
    const center = (disp) => {
      if (!disp || !disp.localToGlobal) return null;
      let bb = null; try { bb = disp.getBounds && disp.getBounds(); } catch (e) {}
      const p = disp.localToGlobal(bb ? bb.x + bb.width / 2 : 0, bb ? bb.y + bb.height / 2 : 0);
      return { x: Math.round(rect.left + p.x * sx), y: Math.round(rect.top + p.y * sy), visible: isVis(disp) };
    };
    const SUIT = { H: "h", D: "d", C: "c", S: "s" };
    const RANK = { "10": "T", T: "T" };
    const faceUp = (c) => { const t = c && c._turnAnim; return !!(c && c._data && t && t.currentFrame >= 4 && t.currentFrame <= 9 && isVis(c._clip)); };
    const code = (c) => { const r = c._data.rank.letter, s = c._data.suit.letter; return (RANK[r] || r) + (SUIT[s] || s.toLowerCase()); };
    const screenNames = Object.keys(b).filter(k => /Screen$/.test(k) && typeof b[k] === "function");
    out.screens = sm._list.map(s => screenNames.filter(k => { try { return s instanceof b[k] && !/^(Screen|BaseScreen|BaseScreenBasic)$/.test(k); } catch (e) { return false; } }).pop() || "Unknown");
    // buttons on non-gameplay screens (title, level select, game over, ads...)
    out.menus = [];
    sm._list.forEach((s, i) => {
      if (s instanceof b.GameplayScreen) return;
      const btns = [];
      for (const k of Object.keys(s)) {
        const v = s[k];
        if (v && typeof v === "object" && v.onClick && v.display) { const c = center(v.display); if (c && c.visible) btns.push({ name: k.replace(/Button$/, "").replace(/_btn$/, ""), enabled: v._enabled !== false, ...c }); }
      }
      out.menus.push({ screen: out.screens[i], buttons: btns });
    });
    const gs = sm._list.find(s => s instanceof b.GameplayScreen);
    if (!gs) { out.ok = true; out.phase = "NoGameplay"; return out; }
    const ctl = gs.controller;
    const ph = ctl.phase;
    out.phase = ph ? ph.name || (ph.constructor && ph.constructor.name) : null;
    const plist = [gs.user, gs.opponent1, gs.opponent2, gs.opponent3, gs.opponent4];
    const txt = (t) => (t && isVis(t) ? (t.text || "") : "");
    out.players = plist.map((p, i) => {
      const cards = (p._cards || []).filter(c => c && c._data);
      const shown = cards.filter(faceUp).map(code);
      return {
        seat: i, name: i === 0 ? "You" : (p._nameText && p._nameText.text) || ("P" + i),
        money: p._money, round_bet: p._roundBet ? p._roundBet.amount : 0, hand_bet: p._handBet ? p._handBet.amount : 0,
        folded: !!p._folded, all_in: !!p._allIn, withdrawn: !!p._withdrawn, has_cards: cards.length === 2 && !p._folded,
        acts: p.handActs || 0, bubble: txt(p._bubbleText), cards: shown,
      };
    });
    out.dealer = ctl.dealer ? ctl.dealer._index : -1;
    out.sb_seat = ctl.smallBlind ? ctl.smallBlind._index : -1;
    out.bb_seat = ctl.bigBlind ? ctl.bigBlind._index : -1;
    out.actor = ph && ph._actor ? ph._actor._index : -1;
    out.board = (gs.community._cards || []).filter(faceUp).map(code);
    let pot = 0; try { pot = (gs.pot._stashes || []).reduce((a, s) => a + (s && s.value || 0), 0); } catch (e) {}
    out.pot_stashes = pot;
    out.pot_label = gs.pot._current && gs.pot._current.moneyText ? gs.pot._current.moneyText.text : "";
    out.max_raise = ph && ph.maxRaise;
    const bmap = { fold: gs.foldButton, check: gs.checkButton, call: gs.callButton, raise: gs.raiseButton, allin: gs.allInButton };
    out.buttons = {};
    for (const [k, v] of Object.entries(bmap)) { const c = center(v.display); out.buttons[k] = { enabled: v._enabled !== false && !!(c && c.visible), label: txt(v.display && v.display.label_txt), ...(c || {}) }; }
    const rs = gs.raiseSlider;
    out.slider = { visible: isVis(rs._clip), min: rs.min, max: rs.max, value: rs.value, all_in: rs.allInValue,
                   amount_text: rs.amountText ? rs.amountText.text : "", ok: center(rs.okButton && rs.okButton.display),
                   back: center(rs.backButton && rs.backButton.display), knob: center(rs.knob), track: null };
    try { const tr = rs.slider.display || rs.slider; const bb = tr.getBounds(); const a = tr.localToGlobal(bb.x, bb.y + bb.height / 2), z = tr.localToGlobal(bb.x + bb.width, bb.y + bb.height / 2);
          out.slider.track = { x0: Math.round(rect.left + a.x * sx), x1: Math.round(rect.left + z.x * sx), y: Math.round(rect.top + a.y * sy), vertical: Math.abs(z.x - a.x) < bb.height }; } catch (e) { out.slider.track_error = String(e); }
    out.canvas = { left: rect.left, top: rect.top, w: rect.width, h: rect.height };
    out.ok = true;
  } catch (e) { out.error = String(e && e.stack || e); }
  return out;
})()
