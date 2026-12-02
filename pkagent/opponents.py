"""Opponent modelling from observed hand histories.

Tracks per-opponent counts (VPIP, PFR, 3-bet, aggression factor, c-bet, fold-to-bet, WTSD,
showdown hands) and turns them into smoothed stats (a Bayesian prior of ~8 hands toward population
averages, so a 3-hand sample does not swing wildly), a style label, an estimated range for the
current hand, and an expected fold probability for a given bet size (used by the bluff tool).
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Dict, Iterable, List, Optional

PRIOR_HANDS = 8
POP = {"vpip": 0.28, "pfr": 0.14, "threebet": 0.05, "af": 1.5, "cbet": 0.55, "fold_to_bet": 0.45, "wtsd": 0.28}


@dataclass
class OppStats:
    name: str
    hands: int = 0
    vpip_n: int = 0
    pfr_n: int = 0
    threebet_opp: int = 0
    threebet_n: int = 0
    post_bets: int = 0          # postflop bets + raises
    post_calls: int = 0
    post_checks: int = 0
    cbet_opp: int = 0
    cbet_n: int = 0
    faced_bet: int = 0
    folded_to_bet: int = 0
    saw_flop: int = 0
    showdowns: int = 0
    won_showdown: int = 0
    bluffs_shown: int = 0       # showed a weak hand after betting/raising the river
    shown: List[str] = field(default_factory=list)
    net: int = 0

    # -------- smoothed stats
    def _s(self, n, d, key):
        return (n + POP[key] * PRIOR_HANDS) / (d + PRIOR_HANDS)

    @property
    def vpip(self):
        return self._s(self.vpip_n, self.hands, "vpip")

    @property
    def pfr(self):
        return self._s(self.pfr_n, self.hands, "pfr")

    @property
    def threebet(self):
        return self._s(self.threebet_n, self.threebet_opp, "threebet")

    @property
    def af(self):
        return (self.post_bets + POP["af"] * 4) / (self.post_calls + 4)

    @property
    def cbet(self):
        return self._s(self.cbet_n, self.cbet_opp, "cbet")

    @property
    def fold_to_bet(self):
        return self._s(self.folded_to_bet, self.faced_bet, "fold_to_bet")

    @property
    def wtsd(self):
        return self._s(self.showdowns, self.saw_flop, "wtsd")

    def style(self) -> str:
        if self.hands < 5:
            return "unknown"
        loose = self.vpip >= 0.35
        tight = self.vpip <= 0.18
        aggr = self.af >= 2.0 or self.pfr >= 0.22
        if loose and aggr:
            return "maniac" if self.vpip >= 0.45 else "loose-aggressive"
        if loose and not aggr:
            return "calling station" if self.fold_to_bet < 0.35 else "loose-passive"
        if tight and not aggr:
            return "rock"
        if aggr:
            return "tight-aggressive"
        return "regular"

    def fold_probability(self, bet_frac_of_pot: float, street: str = "flop") -> float:
        """Rough chance they fold to a bet of `bet_frac_of_pot` x pot."""
        base = self.fold_to_bet
        size_adj = 0.15 * (min(bet_frac_of_pot, 1.5) - 0.6)   # bigger bets fold more often (saturates)
        street_adj = {"flop": 0.0, "turn": 0.03, "river": 0.06}.get(street, 0.0)
        return max(0.02, min(0.85, base + size_adj + street_adj))

    def summary(self) -> Dict:
        return {"name": self.name, "hands": self.hands, "vpip": round(self.vpip, 3), "pfr": round(self.pfr, 3),
                "3bet": round(self.threebet, 3), "af": round(self.af, 2), "cbet": round(self.cbet, 3),
                "fold_to_bet": round(self.fold_to_bet, 3), "wtsd": round(self.wtsd, 3), "style": self.style(),
                "showdowns": self.showdowns, "bluffs_shown": self.bluffs_shown, "shown": self.shown[-5:],
                "raw": {"vpip": f"{self.vpip_n}/{self.hands}", "pfr": f"{self.pfr_n}/{self.hands}",
                        "fold_to_bet": f"{self.folded_to_bet}/{self.faced_bet}"}}


class OpponentModel:
    def __init__(self, hero_name: str = "Hero"):
        self.hero = hero_name
        self.stats: Dict[str, OppStats] = {}

    def get(self, name: str) -> OppStats:
        if name not in self.stats:
            self.stats[name] = OppStats(name)
        return self.stats[name]

    def load(self, rows: Iterable[Dict]):
        for r in rows:
            d = {k: v for k, v in r.items() if k in OppStats.__dataclass_fields__}
            self.stats[d["name"]] = OppStats(**d)

    def dump(self) -> List[Dict]:
        return [asdict(s) for s in self.stats.values()]

    # ------------------------------------------------------------------ learning
    def update_from_hand(self, history: List[Dict], players: List[str], results: Optional[Dict] = None,
                         names_by_seat: Optional[Dict[int, str]] = None):
        """history: list of action dicts (street, name, action, amount, to_call) for one hand."""
        for p in players:
            if p != self.hero:
                self.get(p).hands += 1
        pre = [a for a in history if a["street"] == "preflop" and not a["action"].startswith("post")]
        raises_seen = 0
        preflop_raiser = None
        vp, pr, tb_opp, tb = set(), set(), set(), set()
        for a in pre:
            n = a["name"]
            if a["action"] in ("call", "raise", "bet"):
                vp.add(n)
            if a["action"] in ("raise", "bet"):
                pr.add(n)
                if raises_seen == 1:
                    tb.add(n)
                raises_seen += 1
                preflop_raiser = n
            elif raises_seen == 1:
                tb_opp.add(n)
        for n in vp:
            if n != self.hero:
                self.get(n).vpip_n += 1
        for n in pr:
            if n != self.hero:
                self.get(n).pfr_n += 1
        for n in tb_opp | tb:
            if n != self.hero:
                self.get(n).threebet_opp += 1
        for n in tb:
            if n != self.hero:
                self.get(n).threebet_n += 1
        post = [a for a in history if a["street"] != "preflop"]
        flop_players = {a["name"] for a in post}
        for n in flop_players:
            if n != self.hero:
                self.get(n).saw_flop += 1
        # c-bet: preflop raiser's first chance to bet on the flop
        flop = [a for a in post if a["street"] == "flop"]
        if preflop_raiser and preflop_raiser != self.hero:
            first = next((a for a in flop if a["name"] == preflop_raiser), None)
            facing = first is not None and first.get("to_call", 0) > 0
            if first and not facing:
                st = self.get(preflop_raiser)
                st.cbet_opp += 1
                if first["action"] in ("bet", "raise"):
                    st.cbet_n += 1
        for a in post:
            n = a["name"]
            if n == self.hero:
                continue
            st = self.get(n)
            if a["action"] in ("bet", "raise"):
                st.post_bets += 1
            elif a["action"] == "call":
                st.post_calls += 1
            elif a["action"] == "check":
                st.post_checks += 1
            if a.get("to_call", 0) > 0:
                st.faced_bet += 1
                if a["action"] == "fold":
                    st.folded_to_bet += 1
        if results and results.get("showdown"):
            for seat, info in results.get("shown", {}).items():
                n = (names_by_seat or {}).get(int(seat), info.get("name"))
                if not n or n == self.hero:
                    continue
                st = self.get(n)
                st.showdowns += 1
                if int(seat) in {int(k) for k in results.get("winners", {})}:
                    st.won_showdown += 1
                st.shown.append(" ".join(info.get("hole", [])) + f" ({info.get('class', '')})")
                river_aggr = any(a["name"] == n and a["street"] == "river" and a["action"] in ("bet", "raise")
                                 for a in history)
                if river_aggr and info.get("class") in ("High Card",):
                    st.bluffs_shown += 1
        if results:
            for seat, net in (results.get("net") or {}).items():
                n = (names_by_seat or {}).get(int(seat))
                if n and n != self.hero:
                    self.get(n).net += int(net)

    # ------------------------------------------------------------------ queries
    def preflop_action_of(self, history: List[Dict], name: str) -> str:
        acts = [a for a in history if a["street"] == "preflop" and not a["action"].startswith("post")]
        raises = 0
        mine = "unknown"
        for a in acts:
            if a["action"] in ("raise", "bet"):
                raises += 1
                if a["name"] == name:
                    mine = "3bet" if raises >= 2 else "raise"
            elif a["name"] == name and a["action"] == "call":
                if mine == "unknown":
                    mine = "call" if raises else "limp"
            elif a["name"] == name and a["action"] == "check":
                mine = "check"
        return mine

    def postflop_aggression_of(self, history: List[Dict], name: str) -> int:
        return sum(1 for a in history if a["street"] != "preflop" and a["name"] == name
                   and a["action"] in ("bet", "raise"))
