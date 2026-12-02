"""The bluff engine: when, how big, and how often to bluff.

Bluffing here is a deliberate, numbers-first decision, not a coin flip:

1. Fold equity. Each live opponent's fold probability for the candidate size comes from the
   opponent model (smoothed fold-to-bet, adjusted for size and street). All must fold, so the
   probabilities multiply. Calling stations push fold equity toward zero; rocks push it up.
2. Equity when called. A bluff that gets called is not always dead: semi-bluffs (draws) keep
   their outs. We discount raw equity because the calling range is stronger than the betting
   range (factor 0.75 on the flop/turn, 0.4 on the river where draws are dead).
3. EV per size. EV(bet) = FE * pot + (1 - FE) * (eq_called * (pot + 2*bet) - bet), tried at
   1/3, 1/2, 2/3, 3/4, pot and shove sizes; compared with EV(check) = equity * pot * realisation.
4. Credibility ("story"). Bluffs are more believable when we were the preflop aggressor, the
   board favours our range (A/K-high, paired, dry), and we hold blockers to the nuts. The story
   score shifts the fold estimate a little.
5. Balance. A balanced river betting range holds bluffs at bet / (pot + 2*bet) of its bets. The
   engine keeps a ledger of our value bets and bluffs and, when a bluff is only marginally +EV,
   mixes it at that target frequency with a seeded RNG so we are not exploitable by always/never
   bluffing in the same spot.
6. Guardrails (learned from the simulator): no bluffs into 3+ opponents, versus calling stations or
   maniacs (they call and re-raise light; semi-bluff raises into a maniac lost ~25 bb each), no
   raise-bluffs versus players who rarely fold, none while tilted (risk manager), and none with a
   showdown-value hand that wins often by checking.
"""
from __future__ import annotations

import random
from typing import Dict, List, Optional

from . import analytics
from .sizing import size_to_amount

SIZES = [0.33, 0.5, 0.66, 0.75, 1.0]


class BluffLedger:
    """Tracks our aggressive actions so bluff frequency can be kept near the balanced ratio."""

    def __init__(self):
        self.value_bets = 0
        self.bluffs = 0
        self.bluffs_won = 0
        self.bluffs_called = 0

    @property
    def bluff_share(self) -> float:
        n = self.value_bets + self.bluffs
        return self.bluffs / n if n else 0.0

    def to_dict(self):
        return {"value_bets": self.value_bets, "bluffs": self.bluffs, "bluff_share": round(self.bluff_share, 3),
                "bluffs_won": self.bluffs_won, "bluffs_called": self.bluffs_called}


def story_score(was_preflop_aggressor: bool, texture: Dict, blocker_score: float, position_ip: bool,
                barrels_so_far: int) -> Dict:
    s, why = 0.0, []
    if was_preflop_aggressor:
        s += 0.35
        why.append("we raised preflop, so our range is stronger here")
    if texture.get("ace_or_king_high"):
        s += 0.2
        why.append("A/K-high board favours the raiser")
    if texture.get("texture") == "dry":
        s += 0.15
        why.append("dry board: few draws for them to continue with")
    elif texture.get("texture") == "wet":
        s -= 0.15
        why.append("wet board: many hands continue")
    if texture.get("paired"):
        s += 0.05
    if blocker_score:
        s += 0.25 * blocker_score
        why.append("we hold a blocker to their strongest hands")
    if position_ip:
        s += 0.1
        why.append("in position")
    if barrels_so_far:
        s += 0.05 * barrels_so_far
        why.append("consistent with our earlier bets")
    return {"score": round(max(-0.3, min(1.0, s)), 2), "why": why}


def analyze_bluff(*, equity: float, pot: int, legal: Dict, street: str, opponents: List[Dict],
                  outs_info: Dict, texture: Dict, blocker_score: float, was_preflop_aggressor: bool,
                  position_ip: bool, made_bucket: str, ledger: BluffLedger, bluffing_allowed: bool = True,
                  budget: float = 1.0, barrels_so_far: int = 0, rng: Optional[random.Random] = None) -> Dict:
    """opponents: [{'name','style','fold_to_bet','fold_fn': callable(frac, street)->p}] for live opponents."""
    rng = rng or random.Random()
    reasons: List[str] = []
    out = {"recommend": False, "kind": "none", "size_frac": None, "to": None, "fold_equity": 0.0,
           "ev_bluff": None, "ev_check": None, "reasons": reasons}
    to_call = legal.get("to_call", 0)
    if not legal.get("can_raise"):
        reasons.append("cannot raise")
        return out
    if not bluffing_allowed or budget <= 0:
        reasons.append("bluffing paused by risk manager (tilt guard or plan)")
        return out
    n = len(opponents)
    if n == 0:
        return out
    if n >= 3:
        reasons.append(f"{n} opponents: too many to bluff")
        return out
    if any(o.get("style") == "calling station" for o in opponents):
        reasons.append("a calling station is in the hand: value-bet, don't bluff")
        return out
    if made_bucket == "medium":
        reasons.append("hand has showdown value: prefer checking/calling")
        return out
    if made_bucket in ("strong", "very_strong"):
        reasons.append("strong hand: this is a value bet, not a bluff")
        return out
    fighters = [o["name"] for o in opponents if o.get("af", 0) >= 3.0 and o.get("hands_seen", 0) >= 10]
    if fighters and to_call > 0:
        reasons.append(f"{', '.join(fighters)} re-raises a lot (aggression factor >= 3): no raise-bluffs")
        return out
    if to_call > 0 and any(o.get("fold_to_bet", 0.45) < 0.45 for o in opponents):
        reasons.append("facing a bet from a player who rarely folds: no raise-bluff")
        return out
    draws = outs_info.get("draws", [])
    semi = street != "river" and (outs_info.get("outs", 0) >= 8 or any(
        "flush draw" in d or "open-ended" in d for d in draws))
    if any(o.get("calls_vs_us", 0) >= 2 for o in opponents):
        reasons.append("they have called two of our bets already: they are not folding, give up the bluff")
        return out
    if any(o.get("style") in ("maniac", "loose-aggressive") for o in opponents):
        reasons.append("a maniac is in the hand: they call and re-raise light, so value-bet instead of bluffing")
        return out
    story = story_score(was_preflop_aggressor, texture, blocker_score, position_ip, barrels_so_far)
    discount = 0.4 if street == "river" else 0.75
    eq_called = equity * discount
    ev_check = round(equity * pot * (0.85 if position_ip else 0.7), 2) if to_call == 0 else 0.0
    best = None
    eff_spr = (legal.get("stack", 0)) / max(1, pot)
    unknown = any(o.get("hands_seen", 0) < 5 for o in opponents)
    sizes = SIZES + (["shove"] if eff_spr <= 1.5 else [])
    if unknown:
        sizes = [s_ for s_ in sizes if s_ == "shove" or s_ <= 0.75]
        reasons.append("unknown opponent: bluff sizes capped at 3/4 pot")
    for f in sizes:
        to = legal["max_to"] if f == "shove" else size_to_amount(f, pot, legal)
        if to is None:
            continue
        added = to - legal.get("street_bet", 0)
        frac = added / max(1, pot)
        fe = 1.0
        for o in opponents:
            p = o["fold_fn"](frac, street)
            fe *= max(0.0, min(0.85, p + 0.1 * story["score"]))
        if to_call:
            ev = analytics.raise_ev(eq_called, fe, to, to_call, pot, legal.get("street_bet", 0))
        else:
            ev = analytics.bet_ev(eq_called, fe, added, pot)
        cand = {"size_frac": f, "to": int(to), "fold_equity": round(fe, 3), "ev": ev,
                "breakeven_fold": analytics.breakeven_fold_freq(added, pot)}
        if best is None or ev > best["ev"]:
            best = cand
    if best is None:
        return out
    margin = best["ev"] - ev_check
    target = analytics.optimal_bluff_ratio(best["to"] - legal.get("street_bet", 0), pot)
    out.update({"fold_equity": best["fold_equity"], "ev_bluff": best["ev"], "ev_check": ev_check,
                "size_frac": best["size_frac"], "to": best["to"], "breakeven_fold": best["breakeven_fold"],
                "story": story, "semi_bluff": semi, "balanced_bluff_share": target,
                "current_bluff_share": round(ledger.bluff_share, 3)})
    reasons.append(f"best size {best['size_frac']} pot: fold equity {best['fold_equity']:.0%} vs "
                   f"break-even {best['breakeven_fold']:.0%}; EV bluff {best['ev']:+.0f} vs EV check/fold {ev_check:+.0f}")
    reasons += story["why"]
    if margin <= 0:
        reasons.append("bluff is -EV versus the alternative")
        return out
    # clearly profitable -> bluff; marginal -> mix at the balanced frequency
    clear = margin > 0.15 * pot
    if clear:
        go = rng.random() < min(1.0, budget)
        reasons.append("clearly +EV" + ("" if go else ", but skipped by bluff budget"))
    else:
        freq = target * budget
        if ledger.bluff_share > target + 0.1:
            freq *= 0.5
            reasons.append("already bluffing more than the balanced share: mixing in fewer bluffs")
        go = rng.random() < max(0.15, min(0.9, freq * 2))
        reasons.append(f"marginal +EV: mixed at ~{max(0.15, min(0.9, freq * 2)):.0%} (balanced bluff share {target:.0%})"
                       + (" -> bluff" if go else " -> no bluff this time"))
    if go:
        out["recommend"] = True
        out["kind"] = "semi-bluff" if semi else "bluff"
    return out
