"""Bet sizing: preflop opens / 3-bets, value sizing by texture and opponent, geometric sizing."""
from __future__ import annotations

from typing import Dict, Optional


def preflop_open_to(bb: int, limpers: int = 0, position: str = "") -> int:
    base = 2.5 if position in ("BTN", "CO") else 3.0
    if position == "SB":
        base = 3.0
    return int(round((base + limpers) * bb))


def threebet_to(raise_to: int, in_position: bool, callers: int = 0) -> int:
    return int(round(raise_to * (3.0 if in_position else 4.0) + raise_to * callers))


def geometric_fraction(pot: float, stack: float, streets_left: int) -> float:
    """Pot fraction f such that betting f*pot on each remaining street gets all-in by the river:
    pot * (1+2f)^n = pot + 2*stack."""
    if streets_left <= 0 or pot <= 0:
        return 1.0
    f = (((pot + 2 * stack) / pot) ** (1.0 / streets_left) - 1) / 2
    return round(max(0.25, min(2.0, f)), 3)


def value_bet_fraction(equity: float, texture: str, opp_style: str, street: str) -> float:
    """Bigger on wet boards (charge draws) and versus sticky players; smaller on dry boards."""
    f = 0.55
    if texture == "wet":
        f += 0.2
    elif texture == "dry":
        f -= 0.15
    if opp_style in ("calling station", "loose-passive", "maniac"):
        f += 0.2
    elif opp_style in ("rock",):
        f -= 0.1
    if equity >= 0.85:
        f += 0.15
    if street == "river":
        f += 0.05
    return round(max(0.25, min(1.25, f)), 2)


def bluff_fraction(texture: str, opp_fold_to_bet: float, street: str) -> float:
    """Bluffs want the smallest size that still gets the folds: small on dry boards, larger on the
    river or against players who only fold to big bets."""
    f = 0.5 if texture == "dry" else 0.66
    if street == "river":
        f = 0.75
    if opp_fold_to_bet < 0.4:
        f += 0.2
    return round(min(1.2, f), 2)


def clamp_to_legal(to: float, legal: Dict) -> Optional[int]:
    if not legal.get("can_raise"):
        return None
    lo, hi = int(legal["min_to"]), int(legal["max_to"])
    t = int(round(to))
    # if the bet leaves a tiny stack behind, just shove
    if hi - t < 0.15 * hi:
        t = hi
    return max(lo, min(hi, t))


def size_to_amount(fraction: float, pot: int, legal: Dict) -> Optional[int]:
    """Convert a pot fraction into a 'raise to' amount. Facing a bet, the raise is
    call + fraction*(pot after call)."""
    to_call = legal.get("to_call", 0)
    street_bet = legal.get("street_bet", 0)
    if to_call > 0:
        after_call = pot + to_call
        to = street_bet + to_call + fraction * after_call
    else:
        to = street_bet + fraction * pot
    return clamp_to_legal(to, legal)
