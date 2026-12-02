"""The fast path: turns an observation into numbers (equity, odds, ranges, bluff analysis) and a
deterministic decision, and flags the spots that are real judgment calls for the language model.

Flags (any one sends the decision to the SLM + tools):
  * close call      - facing a bet and our realised equity is within 5 points of the price
  * bluff spot      - the bluff engine recommends a bluff/semi-bluff, or it is marginal either way
  * big pot         - the action risks >= 40% of our stack
  * thin read       - facing a pot-sized+ bet from an opponent we have seen < 5 hands
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from . import analytics, sizing
from .bluff import BluffLedger, analyze_bluff
from .equity import blockers, board_texture, equity_vs_ranges, made_hand, outs
from .opponents import OpponentModel
from .ranges import estimate_range, hand_percentile, opening_range_pct, range_size, range_to_string
from .cards import hand_code
from .risk import RiskManager


@dataclass
class Decision:
    action: str                      # fold | check | call | bet | raise
    to: Optional[int] = None
    reason: str = ""
    kind: str = "standard"           # standard | value | bluff | semi-bluff | preflop-bluff
    flags: List[str] = field(default_factory=list)
    ev: Optional[float] = None
    source: str = "code"

    def to_dict(self):
        return dict(self.__dict__)


def _pos_ip(obs: Dict, hero_seat: int) -> bool:
    n = len(obs["seats"])
    btn = obs["button"]
    live = [s["seat"] for s in obs["seats"] if s["in_hand"]]
    off = lambda i: (i - btn - 1) % n
    return off(hero_seat) == max(off(i) for i in live)


class Brain:
    def __init__(self, model: OpponentModel, risk: RiskManager, trials: int = 1500, seed: Optional[int] = None,
                 use_bluffs: bool = True):
        self.model = model
        self.risk = risk
        self.trials = trials
        self.ledger = BluffLedger()
        self.rng = random.Random(seed)
        self.use_bluffs = use_bluffs
        self.stats = {"decisions": 0, "flagged": 0, "slm_decisions": 0, "slm_overrides": 0, "bluffs": 0,
                      "value_bets": 0, "folds": 0}

    # ------------------------------------------------------------------ analysis
    def analyze(self, obs: Dict) -> Dict:
        hero = obs["seats"][obs["hero_seat"]]
        hole, board, hist = obs["hero_hole"], obs["board"], obs["history"]
        legal = obs["legal"]
        dead = list(hole) + list(board)
        opps = [s for s in obs["seats"] if s["in_hand"] and s["seat"] != obs["hero_seat"]]
        ranges, opp_info = [], []
        for o in opps:
            st = self.model.get(o["name"])
            pre = self.model.preflop_action_of(hist, o["name"])
            aggr = self.model.postflop_aggression_of(hist, o["name"])
            rng_, why = estimate_range(st.vpip, st.pfr, pre, aggr, dead, af=st.af)
            # how many times this opponent has called OUR post-flop bets this hand: each call means
            # a stronger hand and a lower chance they fold to the next barrel
            calls_vs_us, hero_bet_live = 0, False
            for a in hist:
                if a["street"] == "preflop":
                    continue
                if a["name"] == obs.get("hero_name", "Hero") and a["action"] in ("bet", "raise"):
                    hero_bet_live = True
                elif a["name"] == o["name"] and a["action"] == "call" and hero_bet_live:
                    calls_vs_us += 1
            ranges.append(rng_)
            opp_info.append({"name": o["name"], "seat": o["seat"], "stack": o["stack"], "position": o["position"],
                             "style": st.style(), "hands_seen": st.hands, "vpip": round(st.vpip, 2),
                             "pfr": round(st.pfr, 2), "fold_to_bet": round(st.fold_to_bet, 2), "af": round(st.af, 2),
                             "preflop_action": pre, "postflop_bets": aggr, "range_pct": round(range_size(rng_), 3),
                             "range_why": why, "range_sample": range_to_string(rng_, 12),
                             "calls_vs_us": calls_vs_us,
                             "fold_fn": (lambda frac, street, _st=st, _c=calls_vs_us:
                                         _st.fold_probability(frac, street) * (0.5 ** _c))})
        eq = equity_vs_ranges(hole, board, ranges, trials=self.trials, seed=self.rng.randint(0, 1 << 30))
        to_call, pot = legal.get("to_call", 0), obs["pot"]
        po = analytics.pot_odds(to_call, pot)
        mh = made_hand(hole, board)
        oi = outs(hole, board) if len(board) in (3, 4) else {"outs": 0, "draws": [], "hit_next": 0, "hit_by_river": 0}
        tex = board_texture(board)
        blk = blockers(hole, board)
        ip = _pos_ip(obs, obs["hero_seat"])
        pre_raises = [a for a in hist if a["street"] == "preflop" and a["action"] in ("raise", "bet")]
        aggressor = pre_raises[-1]["name"] if pre_raises else None
        eff = analytics.effective_stack(hero["stack"] + hero["bet"], [o["stack"] + o["bet"] for o in opps])
        return {
            "hole": hole, "board": board, "street": obs["street"], "position": hero["position"], "in_position": ip,
            "hand": hand_code(hole), "preflop_percentile": round(hand_percentile(hole), 3),
            "opponents": opp_info, "equity": eq["equity"], "equity_detail": eq, "pot": pot, "to_call": to_call,
            "pot_odds": po, "made_hand": mh, "outs": oi, "texture": tex, "blockers": blk,
            "spr": analytics.spr(eff, pot), "effective_stack": eff, "preflop_aggressor": aggressor,
            "hero_is_aggressor": aggressor == obs.get("hero_name", hero["name"]),
            "hero_barrels": sum(1 for a in hist if a["street"] != "preflop" and a["name"] == hero["name"]
                                and a["action"] in ("bet", "raise")),
            "legal": legal, "bb": obs["bb"], "stack": hero["stack"],
        }

    def bluff_analysis(self, f: Dict) -> Dict:
        return analyze_bluff(equity=f["equity"], pot=f["pot"], legal=f["legal"], street=f["street"],
                             opponents=f["opponents"], outs_info=f["outs"], texture=f["texture"],
                             blocker_score=f["blockers"]["score"], was_preflop_aggressor=f["hero_is_aggressor"],
                             position_ip=f["in_position"], made_bucket=f["made_hand"]["bucket"], ledger=self.ledger,
                             bluffing_allowed=self.use_bluffs and self.risk.bluffing_allowed(),
                             budget=self.risk.plan.bluff_budget, barrels_so_far=f["hero_barrels"], rng=self.rng)

    # ------------------------------------------------------------------ decision
    def decide(self, obs: Dict) -> (Decision, Dict):
        f = self.analyze(obs)
        d = self._preflop(obs, f) if obs["street"] == "preflop" else self._postflop(obs, f)
        legal = f["legal"]
        risked = (d.to - legal.get("street_bet", 0)) if d.action in ("bet", "raise") and d.to else \
            (legal.get("call", 0) if d.action == "call" else 0)
        stack_total = legal.get("stack", 0) + legal.get("street_bet", 0)
        if stack_total and risked / stack_total >= 0.4:
            d.flags.append(f"big pot: risks {risked / stack_total:.0%} of stack")
        big_bet = f["to_call"] >= 0.75 * max(1, f["pot"] - f["to_call"])
        if big_bet and obs["street"] != "preflop" and any(o["hands_seen"] < 5 for o in f["opponents"]):
            d.flags.append("thin read: big bet from an opponent seen < 5 hands")
        self.stats["decisions"] += 1
        if d.flags:
            self.stats["flagged"] += 1
        return d, f

    def _realization(self, f: Dict) -> float:
        if f["street"] == "river":
            return 1.0
        return 0.92 if f["in_position"] else 0.82

    def _preflop(self, obs: Dict, f: Dict) -> Decision:
        legal, bb = f["legal"], obs["bb"]
        hist = [a for a in obs["history"] if a["street"] == "preflop" and not a["action"].startswith("post")]
        raises = [a for a in hist if a["action"] in ("raise", "bet")]
        limpers = sum(1 for a in hist if a["action"] == "call") if not raises else 0
        players = sum(1 for s in obs["seats"] if s["hole"])
        pos, pct = f["position"], f["preflop_percentile"]
        if not raises:
            open_pct = opening_range_pct(pos, players)
            if limpers:
                open_pct *= 0.8                   # tighter iso-raise
            if pos == "BB" and legal.get("check"):
                open_pct = 0.12                   # raise limpers only with strong hands
            if pct <= open_pct and legal.get("can_raise"):
                to = sizing.clamp_to_legal(sizing.preflop_open_to(bb, limpers, pos), legal)
                return Decision("raise", to, f"open-raise {f['hand']} (top {pct:.0%}, {pos} opens {open_pct:.0%})",
                                "value")
            if legal.get("check"):
                return Decision("check", None, f"{f['hand']} not strong enough to raise from {pos}; check option")
            if pos == "SB" and limpers == 0 and pct <= 0.45:
                return Decision("call", None, f"complete small blind with {f['hand']} (top {pct:.0%})")
            if limpers and pct <= open_pct * 1.6 and legal.get("to_call", 0) <= bb:
                return Decision("call", None, f"over-limp {f['hand']} behind {limpers} limper(s)")
            return Decision("fold", None, f"fold {f['hand']} (top {pct:.0%}) from {pos}: outside {open_pct:.0%} range")
        eq = f["equity"]
        req = f["pot_odds"]["required_equity"]
        n_opp = len(f["opponents"])
        real = 0.9 if f["in_position"] else 0.8
        # set-mining / suited-connector implied odds when deep
        implied = 0.0
        if f["to_call"] <= 0.06 * f["effective_stack"]:
            if f["hand"][0] == f["hand"][1] or f["hand"].endswith("s"):
                implied = 0.05
        raise_thr = 0.58 + 0.06 * (n_opp - 1) + (0.05 if len(raises) >= 2 else 0.0)
        if eq >= raise_thr and legal.get("can_raise"):
            if len(raises) >= 2 or f["spr"] < 3:
                to = legal["max_to"] if (f["effective_stack"] <= 40 * bb or len(raises) >= 2 and eq > 0.62) \
                    else sizing.clamp_to_legal(raises[-1]["to"] * 2.4, legal)
            else:
                to = sizing.clamp_to_legal(sizing.threebet_to(raises[-1]["to"], f["in_position"],
                                                              sum(1 for a in hist if a["action"] == "call")), legal)
            ev = analytics.call_ev(eq, f["to_call"], f["pot"])
            return Decision("raise", to, f"re-raise for value: equity {eq:.0%} vs their ranges (threshold "
                                         f"{raise_thr:.0%})", "value", ev=ev)
        # light 3-bet bluff versus loose openers with hands that play well when called
        if len(raises) == 1 and n_opp == 1 and legal.get("can_raise") and self.use_bluffs and \
                self.risk.bluffing_allowed():
            opener = f["opponents"][0]
            light = f["hand"] in ("A5s", "A4s", "A3s", "A2s", "KTs", "QTs", "JTs", "T9s", "98s", "87s", "76s")
            if light and opener["pfr"] >= 0.22 and opener["fold_to_bet"] >= 0.35 and self.rng.random() < 0.4:
                to = sizing.clamp_to_legal(sizing.threebet_to(raises[-1]["to"], f["in_position"]), legal)
                d = Decision("raise", to, f"light 3-bet bluff with {f['hand']}: {opener['name']} opens wide "
                                          f"(PFR {opener['pfr']:.0%}) and folds to pressure {opener['fold_to_bet']:.0%}",
                             "preflop-bluff")
                d.flags.append("bluff spot: light 3-bet")
                return d
        ev = analytics.call_ev(eq, f["to_call"], f["pot"], real)
        if eq * real + implied >= req:
            d = Decision("call", None, f"call: equity {eq:.0%} x realisation {real:.2f}"
                                       f"{' + implied odds' if implied else ''} >= price {req:.0%}", ev=ev)
            if abs(eq * real + implied - req) <= 0.04:
                d.flags.append(f"close call: realised equity {eq * real + implied:.0%} vs price {req:.0%}")
            return d
        d = Decision("fold", None, f"fold: equity {eq:.0%} vs their range is below the {req:.0%} price", ev=ev)
        if abs(eq * real + implied - req) <= 0.04:
            d.flags.append(f"close call: realised equity {eq * real + implied:.0%} vs price {req:.0%}")
        return d

    def _postflop(self, obs: Dict, f: Dict) -> Decision:
        legal, eq, pot = f["legal"], f["equity"], f["pot"]
        n_opp = len(f["opponents"])
        main = max(f["opponents"], key=lambda o: o["stack"]) if f["opponents"] else {"style": "unknown"}
        real = self._realization(f)
        street = f["street"]
        streets_left = {"flop": 3, "turn": 2, "river": 1}[street]
        if f["to_call"] == 0:
            value_thr = 0.55 + 0.07 * (n_opp - 1)
            if eq >= value_thr and legal.get("can_raise"):
                frac = sizing.value_bet_fraction(eq, f["texture"]["texture"], main["style"], street)
                if f["spr"] <= 3:
                    frac = max(frac, sizing.geometric_fraction(pot, f["effective_stack"], streets_left))
                to = sizing.size_to_amount(frac, pot, legal)
                ev = analytics.bet_ev(eq * 0.85, main.get("fold_to_bet", 0.4) * 0.5, to - legal.get("street_bet", 0), pot)
                return Decision("bet", to, f"value bet {frac:.0%} pot: equity {eq:.0%} vs their ranges "
                                           f"({f['made_hand']['detail']}, {f['texture']['texture']} board)", "value", ev=ev)
            b = self.bluff_analysis(f)
            f["bluff"] = b
            if b["recommend"]:
                d = Decision("bet", b["to"], f"{b['kind']}: " + "; ".join(b["reasons"][:3]), b["kind"], ev=b["ev_bluff"])
                d.flags.append(f"bluff spot: {b['kind']} recommended")
                return d
            d = Decision("check", None, f"check: equity {eq:.0%} ({f['made_hand']['detail']}); "
                                        + (b["reasons"][-1] if b["reasons"] else "no bluff"), ev=b.get("ev_check"))
            if b.get("ev_bluff") is not None and b.get("ev_check") is not None and \
                    abs(b["ev_bluff"] - b["ev_check"]) <= 0.1 * pot:
                d.flags.append("bluff spot: bluff vs check is marginal")
            return d
        req = f["pot_odds"]["required_equity"]
        raise_thr = 0.72 + 0.05 * (n_opp - 1)
        ev_call = analytics.call_ev(eq, f["to_call"], pot, real)
        if eq >= raise_thr and legal.get("can_raise"):
            frac = sizing.value_bet_fraction(eq, f["texture"]["texture"], main["style"], street)
            to = sizing.size_to_amount(max(0.6, frac), pot, legal)
            return Decision("raise", to, f"raise for value: equity {eq:.0%} ({f['made_hand']['detail']})", "value",
                            ev=ev_call)
        b = self.bluff_analysis(f)
        f["bluff"] = b
        if b["recommend"] and b.get("semi_bluff") and b["ev_bluff"] > ev_call:
            d = Decision("raise", b["to"], f"semi-bluff raise: " + "; ".join(b["reasons"][:3]), "semi-bluff",
                         ev=b["ev_bluff"])
            d.flags.append("bluff spot: semi-bluff raise")
            return d
        implied = 0.0
        if street != "river" and f["outs"].get("outs", 0) >= 8 and f["spr"] > 3:
            implied = 0.04
        gap = eq * real + implied - req
        if gap >= 0:
            d = Decision("call", None, f"call: equity {eq:.0%} x {real:.2f}{' + implied' if implied else ''} >= "
                                       f"price {req:.0%} (pot odds {f['pot_odds']['odds']})", ev=ev_call)
        else:
            d = Decision("fold", None, f"fold: equity {eq:.0%} below price {req:.0%} "
                                       f"({f['made_hand']['detail']})", ev=ev_call)
        if abs(gap) <= 0.05:
            d.flags.append(f"close call: realised equity {eq * real + implied:.0%} vs price {req:.0%}")
        return d

    # ------------------------------------------------------------------ bookkeeping
    def record_action(self, d: Decision):
        if d.kind in ("bluff", "semi-bluff", "preflop-bluff"):
            self.ledger.bluffs += 1
            self.stats["bluffs"] += 1
        elif d.kind == "value" and d.action in ("bet", "raise"):
            self.ledger.value_bets += 1
            self.stats["value_bets"] += 1
        if d.action == "fold":
            self.stats["folds"] += 1


def option_evs(f: Dict, brain: "Brain") -> Dict:
    """EV (in chips, relative to folding now) of every legal option, for the model to compare.

    check  = equity x pot x realisation           call = equity x (pot + call) x realisation - call
    bet/raise at 1/2, 3/4, pot and all-in = FE x pot + (1 - FE) x (equity_when_called x final pot - chips added)
    FE multiplies each live opponent's fold probability from the opponent model. equity_when_called
    discounts our equity because a calling range is stronger than a random range.
    """
    legal, eq, pot = f["legal"], f["equity"], f["pot"]
    real = 1.0 if f["street"] == "river" else (0.92 if f["in_position"] else 0.82)
    out = {}
    if legal.get("to_call", 0) > 0:
        out["fold"] = 0.0
        out["call"] = analytics.call_ev(eq, legal["to_call"], pot, real)
    else:
        out["check"] = round(eq * pot * real, 2)
    if legal.get("can_raise"):
        strong = eq >= 0.6
        disc = (0.9 if strong else (0.4 if f["street"] == "river" else 0.75))
        for frac in (0.5, 0.75, 1.0, "all-in"):
            to = legal["max_to"] if frac == "all-in" else sizing.size_to_amount(frac, pot, legal)
            if to is None:
                continue
            added = to - legal.get("street_bet", 0)
            fe = 1.0
            unopened = f["street"] == "preflop" and legal.get("current_bet", 0) <= f["bb"]
            for o in f["opponents"]:
                if f["street"] != "preflop":
                    fe *= o["fold_fn"](added / max(1, pot), f["street"])
                elif unopened:
                    fe *= max(0.05, 1 - o["vpip"])           # they fold everything outside their VPIP
                else:
                    fe *= max(0.05, 0.25 + 0.5 * (1 - o["vpip"]))
            # strong hands get folds less often (they bet into calling ranges): shrink FE
            if strong:
                fe *= 0.6
            key = f"{legal.get('raise_kind', 'raise')}_{frac}" + ("" if frac == "all-in" else "pot")
            if legal.get("to_call", 0) > 0:
                ev = analytics.raise_ev(eq * disc, fe, to, legal["to_call"], pot, legal.get("street_bet", 0))
            else:
                ev = analytics.bet_ev(eq * disc, fe, added, pot)
            out[key] = {"to": int(to), "ev": ev, "fold_equity": round(fe, 3)}
    flat = {k: (v if isinstance(v, (int, float)) else v["ev"]) for k, v in out.items()}
    best = max(flat, key=flat.get)
    return {"options": out, "best": best, "best_ev": flat[best], "equity": eq,
            "required_equity": f["pot_odds"]["required_equity"], "realisation": real}
