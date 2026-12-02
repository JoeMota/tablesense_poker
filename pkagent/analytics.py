"""Pot odds, EV and stack-depth arithmetic. Pure functions, all unit-tested.

Conventions: `pot` is the pot *before* our action and already includes any bet we face.
"""
from __future__ import annotations

from typing import Dict, List, Optional


def pot_odds(to_call: float, pot: float) -> Dict:
    """Required equity to call = to_call / (pot + to_call)."""
    if to_call <= 0:
        return {"required_equity": 0.0, "odds": "free", "ratio": None}
    req = to_call / (pot + to_call)
    return {"required_equity": round(req, 4), "ratio": round(pot / to_call, 2),
            "odds": f"{pot / to_call:.1f}:1"}


def call_ev(equity: float, to_call: float, pot: float, realization: float = 1.0) -> float:
    """EV of calling now (chips), treating the hand as if it goes to showdown with no more betting.
    realization < 1 discounts equity we cannot realise (out of position, facing more bets)."""
    e = max(0.0, min(1.0, equity * realization))
    return round(e * (pot + to_call) - to_call, 2)


def bet_ev(equity_called: float, fold_prob: float, bet: float, pot: float) -> float:
    """EV of betting `bet` into `pot`: they fold with fold_prob (we win pot), else they call and we
    have equity_called against their calling range."""
    called = equity_called * (pot + 2 * bet) - bet
    return round(fold_prob * pot + (1 - fold_prob) * called, 2)


def breakeven_fold_freq(bet: float, pot: float) -> float:
    """A pure bluff of `bet` into `pot` profits if they fold more often than bet / (pot + bet)."""
    return round(bet / (pot + bet), 4) if bet > 0 else 0.0


def mdf(bet: float, pot: float) -> float:
    """Minimum defence frequency facing `bet` into `pot` (pot before the bet)."""
    return round(pot / (pot + bet), 4) if bet > 0 else 1.0


def optimal_bluff_ratio(bet: float, pot: float) -> float:
    """River balance: share of bluffs in a betting range that makes a caller indifferent:
    bet / (pot + 2 * bet)."""
    return round(bet / (pot + 2 * bet), 4) if bet > 0 else 0.0


def spr(effective_stack: float, pot: float) -> float:
    return round(effective_stack / pot, 2) if pot > 0 else float("inf")


def implied_odds_needed(to_call: float, pot: float, hit_prob: float) -> float:
    """Extra chips we must win on later streets when we hit to make a draw call break even."""
    if hit_prob <= 0:
        return float("inf")
    need = to_call / hit_prob - (pot + to_call)
    return round(max(0.0, need), 1)


def raise_ev(equity_called: float, fold_prob: float, raise_to: float, to_call: float, pot: float,
             our_street_bet: float = 0.0) -> float:
    """EV of raising to `raise_to` facing a bet. Added chips = raise_to - our_street_bet."""
    added = raise_to - our_street_bet
    villain_more = raise_to - (our_street_bet + to_call)           # what villain must add to call
    called_pot = pot + added + villain_more
    called = equity_called * called_pot - added
    return round(fold_prob * pot + (1 - fold_prob) * called, 2)


def effective_stack(hero_stack: int, others: List[int]) -> int:
    return min(hero_stack, max(others)) if others else hero_stack


def equity_needed_for_allin(stack_risked: float, pot: float) -> float:
    return round(stack_risked / (pot + 2 * stack_risked), 4) if stack_risked > 0 else 0.0
