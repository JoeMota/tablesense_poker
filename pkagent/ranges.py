"""Hand ranges: top-X% ranges, position opening ranges, and opponent range estimation.

A range is a dict {combo: weight} where combo is a 2-card tuple like ('Ah','Kd'). Weights let the
opponent model narrow a range by action (e.g. a raiser's range keeps strong hands at weight 1.0 and
fades marginal ones) instead of a hard cut.
"""
from __future__ import annotations

from itertools import combinations
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

from .cards import FULL_DECK, RANK_VALUE, SUITS, hand_code
from .ranges_data import HAND_RANKING, HU_EQUITY

Combo = Tuple[str, str]
Range = Dict[Combo, float]

ALL_COMBOS: List[Combo] = [tuple(sorted(c, key=FULL_DECK.index)) for c in combinations(FULL_DECK, 2)]
CODE_RANK = {c: i for i, c in enumerate(HAND_RANKING)}           # 0 = best
COMBOS_PER_CODE = {c: (6 if len(c) == 2 else 4 if c[2] == "s" else 12) for c in HAND_RANKING}
_CUM = []
_t = 0
for _c in HAND_RANKING:
    _t += COMBOS_PER_CODE[_c]
    _CUM.append(_t / 1326)
CODE_PERCENTILE = {c: _CUM[i] for i, c in enumerate(HAND_RANKING)}  # fraction of hands at least this good


def combos_for(code: str) -> List[Combo]:
    r1, r2 = code[0], code[1]
    out = []
    if len(code) == 2:
        for a, b in combinations(SUITS, 2):
            out.append((r1 + a, r2 + b))
    else:
        for a in SUITS:
            for b in SUITS:
                if (code[2] == "s") == (a == b):
                    out.append((r1 + a, r2 + b))
    return out


def hand_percentile(hole: Sequence[str]) -> float:
    """0.005 for AA ... 1.0 for 32o: the share of all starting hands at least this strong."""
    return CODE_PERCENTILE[hand_code(hole)]


def top_codes(pct: float) -> List[str]:
    pct = max(0.0, min(1.0, pct))
    return [c for c in HAND_RANKING if CODE_PERCENTILE[c] <= pct + 1e-9] or HAND_RANKING[:1]


def top_range(pct: float, dead: Iterable[str] = (), fade: float = 0.0) -> Range:
    """Top `pct` of hands. fade>0 adds the next `fade` share at linearly decreasing weight."""
    dead = set(dead)
    rng: Range = {}
    for c in HAND_RANKING:
        p = CODE_PERCENTILE[c]
        if p <= pct + 1e-9:
            w = 1.0
        elif fade > 0 and p <= pct + fade:
            w = max(0.05, 1.0 - (p - pct) / fade)
        else:
            continue
        for combo in combos_for(c):
            if combo[0] not in dead and combo[1] not in dead:
                rng[combo] = w
    return rng


def range_between(lo: float, hi: float, dead: Iterable[str] = ()) -> Range:
    """Hands between percentile lo and hi (e.g. a calling range that excludes 3-bet hands)."""
    dead = set(dead)
    rng: Range = {}
    for c in HAND_RANKING:
        p = CODE_PERCENTILE[c]
        if lo < p <= hi + 1e-9:
            for combo in combos_for(c):
                if combo[0] not in dead and combo[1] not in dead:
                    rng[combo] = 1.0
    return rng


def remove_dead(rng: Range, dead: Iterable[str]) -> Range:
    d = set(dead)
    return {k: w for k, w in rng.items() if k[0] not in d and k[1] not in d}


def range_size(rng: Range) -> float:
    return sum(rng.values()) / 1326


def range_to_string(rng: Range, max_codes: int = 40) -> str:
    codes = {}
    for (a, b), w in rng.items():
        codes.setdefault(hand_code((a, b)), 0.0)
        codes[hand_code((a, b))] += w
    ordered = sorted(codes, key=lambda c: CODE_RANK[c])
    s = ", ".join(ordered[:max_codes])
    return s + (f" ... (+{len(ordered) - max_codes} more)" if len(ordered) > max_codes else "")


# Opening ranges by position (share of hands raised first-in), 6-max-ish, tightened for 4-handed
OPEN_PCT = {"UTG": 0.15, "UTG+1": 0.17, "MP": 0.19, "HJ": 0.22, "CO": 0.28, "BTN": 0.42, "SB": 0.36, "BB": 1.0}
CALL_OPEN_PCT = {"BTN": 0.16, "CO": 0.12, "SB": 0.10, "BB": 0.30}
THREEBET_PCT = 0.05


def opening_range_pct(position: str, players: int) -> float:
    base = OPEN_PCT.get(position, 0.2)
    # fewer players behind -> wider; heads-up button opens ~70%
    if players <= 2:
        return 0.70 if position in ("BTN", "SB") else 0.45
    if players == 3:
        return min(1.0, base * 1.35)
    return base


def estimate_range(vpip: float, pfr: float, preflop_action: str, postflop_aggr: int = 0,
                   dead: Iterable[str] = (), af: float = 1.5) -> Tuple[Range, str]:
    """Estimate an opponent's current range from their stats and what they did this hand.

    preflop_action: 'raise' | '3bet' | 'call' | 'limp' | 'check' (BB) | 'unknown'
    postflop_aggr: number of bets/raises they have made after the flop this hand; each one
    narrows the range toward the top (polarised ranges also keep some bluffs, which the
    equity tool handles through the 'fade' tail).
    """
    vpip = max(0.05, min(1.0, vpip))
    pfr = max(0.02, min(vpip, pfr))
    if preflop_action == "3bet":
        lo, hi, why = 0.0, max(0.03, pfr * 0.35), "3-bet range ~ top third of their raising range"
    elif preflop_action == "raise":
        lo, hi, why = 0.0, pfr, f"raising range = their PFR {pfr:.0%}"
    elif preflop_action in ("call", "limp"):
        lo, hi = (pfr * 0.6, vpip) if vpip - pfr > 0.08 else (0.0, vpip)
        why = f"calling range: between PFR and VPIP ({lo:.0%}-{hi:.0%})"
    elif preflop_action == "check":
        lo, hi, why = 0.0, 1.0, "checked the big blind: any two cards, minus most raising hands"
    else:
        lo, hi, why = 0.0, vpip, f"unknown action, using VPIP {vpip:.0%}"
    # a bet or raise from a passive player means much more than one from a maniac
    shrink = 0.35 if af < 1.0 else 0.5 if af < 2.0 else 0.65
    for _ in range(postflop_aggr):
        hi = max(lo + 0.02, lo + (hi - lo) * shrink)
    if postflop_aggr:
        why += f"; narrowed x{shrink} for each of {postflop_aggr} post-flop bet(s)/raise(s) (AF {af:.1f})"
    if lo > 0:
        rng = range_between(lo, hi, dead)
        if preflop_action == "check":
            rng = range_between(pfr * 0.5, 1.0, dead)
    else:
        rng = top_range(hi, dead, fade=min(0.1, hi * 0.3))
    if not rng:
        rng = top_range(max(hi, 0.05), dead)
    return rng, why
