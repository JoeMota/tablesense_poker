"""CPU opponents for the self-hosted table and the simulator.

Four distinct, exploitable styles so the agent's opponent model has something to learn:

  rock     tight-passive: plays ~12% of hands, rarely raises, folds to pressure unless strong
  maniac   loose-aggressive: plays ~55%, raises and bluffs a lot, overplays draws
  station  calling station: plays ~45%, calls down with any pair or draw, almost never raises/folds
  tag      tight-aggressive regular: ~22%, raises first in, c-bets, folds marginal hands to big bets

Bots only use their own hole cards and public information (board, pot, bets).
"""
from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Dict, Optional, Tuple

from .engine import HoldemTable
from .equity import made_hand, outs
from .ranges import hand_percentile


@dataclass
class Style:
    name: str
    vpip: float          # share of hands played
    pfr: float           # share of hands raised preflop
    aggression: float    # postflop: probability to bet/raise with a betting hand
    bluff: float         # postflop: probability to bet with air when checked to
    stickiness: float    # 0..1: how reluctant to fold to bets
    bet_size: float      # postflop bet as fraction of pot


STYLES = {
    "rock": Style("rock", 0.12, 0.06, 0.35, 0.03, 0.25, 0.5),
    "maniac": Style("maniac", 0.55, 0.35, 0.80, 0.45, 0.55, 0.9),
    "station": Style("station", 0.45, 0.04, 0.15, 0.03, 0.92, 0.5),
    "tag": Style("tag", 0.22, 0.17, 0.65, 0.25, 0.40, 0.66),
}

STRENGTH = {"air": 0.08, "weak": 0.35, "medium": 0.55, "strong": 0.78, "very_strong": 0.95}


class Bot:
    def __init__(self, style: str, seed: Optional[int] = None):
        self.style = STYLES[style]
        self.rng = random.Random(seed)

    def act(self, t: HoldemTable, seat: int) -> Tuple[str, Optional[int]]:
        lg = t.legal(seat)
        s = t.seats[seat]
        st = self.style
        r = self.rng.random()
        to_call, pot = lg["to_call"], lg["pot"]
        if t.street == "preflop":
            pct = hand_percentile(s.hole)
            raised = t.current_bet > t.bb
            if pct <= st.pfr * (0.45 if raised else 1.0) and lg["can_raise"]:
                mult = 3 if not raised else 3
                to = t.current_bet * mult if raised else t.bb * (3 + (r < 0.3))
                return ("raise", min(lg["max_to"], max(lg["min_to"], to)))
            play = st.vpip * (0.55 if raised else 1.0) + (0.1 * st.stickiness if raised else 0)
            if pct <= play or (to_call == 0):
                return ("call", None) if to_call else ("check", None)
            if to_call <= t.bb // 2 and pct <= st.vpip * 1.4:      # complete the small blind
                return ("call", None)
            return ("fold", None)
        mh = made_hand(s.hole, t.board)
        strength = STRENGTH.get(mh["bucket"], 0.3)
        o = outs(s.hole, t.board) if len(t.board) < 5 else {"outs": 0, "draws": []}
        draw = o["outs"] >= 8 or any("flush draw" in d or "open-ended" in d for d in o.get("draws", []))
        if draw:
            strength = max(strength, 0.45)
        if to_call == 0:
            bet_hand = strength >= 0.55 or (draw and r < st.aggression)
            if (bet_hand and r < st.aggression + 0.2) or (strength < 0.3 and r < st.bluff):
                if lg["can_raise"]:
                    to = int(pot * st.bet_size * (0.8 + 0.4 * self.rng.random()))
                    return ("bet", min(lg["max_to"], max(lg["min_to"], to)))
            return ("check", None)
        price = to_call / max(1, pot + to_call)          # share of the final pot we must put in
        # raise with very strong hands (or as a bluff for maniacs)
        if lg["can_raise"] and ((strength >= 0.78 and r < st.aggression) or
                                (strength < 0.3 and r < st.bluff * 0.3)):
            to = int(t.current_bet * 2.5 + pot * 0.3)
            return ("raise", min(lg["max_to"], max(lg["min_to"], to)))
        call_bar = price * (1.15 - st.stickiness)        # stickier players call with less
        if strength >= call_bar or (draw and price < 0.35 + 0.2 * st.stickiness) or \
                (mh["bucket"] in ("weak", "medium") and r < st.stickiness * 0.9):
            return ("call", None)
        return ("fold", None)


def default_lineup(seed: int = 0):
    """Hero in seat 0 plus one bot of each style."""
    names = ["Hero", "Rocky", "Max", "Carl", "Tina"]
    styles = [None, "rock", "maniac", "station", "tag"]
    bots = {i: Bot(st, seed + i) for i, st in enumerate(styles) if st}
    return names, styles, bots
