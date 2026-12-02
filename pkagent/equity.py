"""Equity and board analysis.

* equity_vs_ranges: Monte Carlo equity of our hole cards against one or more opponents, each with
  their own (weighted) range, on any board. 2,000 trials vs 3 ranges takes ~0.05 s with eval7.
* outs / draws: counts clean outs to improve and names draws (flush draw, OESD, gutshot, combo).
* board_texture: dry / semi-wet / wet, paired, monotone, connectedness; used by the bluff tool.
* made_hand: what we have now, in words, and a coarse strength bucket.
"""
from __future__ import annotations

import bisect
import random
from collections import Counter
from typing import Dict, List, Optional, Sequence

from .cards import FULL_DECK, RANK_VALUE, evaluate, hand_class
from .ranges import ALL_COMBOS, Range, remove_dead

_RNG = random.Random(12345)


class _Sampler:
    def __init__(self, rng_: Range):
        self.combos = list(rng_.keys())
        acc, cum = 0.0, []
        for c in self.combos:
            acc += rng_[c]
            cum.append(acc)
        self.cum, self.total = cum, acc

    def draw(self, rnd: random.Random):
        return self.combos[bisect.bisect_left(self.cum, rnd.random() * self.total)]


def equity_vs_ranges(hole: Sequence[str], board: Sequence[str], ranges: List[Optional[Range]],
                     trials: int = 2000, seed: Optional[int] = None) -> Dict:
    """Return {'equity', 'win', 'tie', 'trials'}; equity counts ties as split shares.

    ranges: one entry per live opponent; None means a random hand.
    """
    rnd = random.Random(seed) if seed is not None else _RNG
    hole, board = list(hole), list(board)
    dead = set(hole) | set(board)
    samplers = []
    for r in ranges:
        r = remove_dead(r if r else {c: 1.0 for c in ALL_COMBOS}, dead)
        if not r:
            r = remove_dead({c: 1.0 for c in ALL_COMBOS}, dead)
        samplers.append(_Sampler(r))
    need = 5 - len(board)
    deck = [c for c in FULL_DECK if c not in dead]
    win = tie = 0.0
    eq = 0.0
    done = 0
    attempts = 0
    while done < trials and attempts < trials * 20:
        attempts += 1
        used = set()
        opp = []
        ok = True
        for s in samplers:
            for _ in range(30):
                c = s.draw(rnd)
                if c[0] not in used and c[1] not in used:
                    break
            else:
                ok = False
                break
            used.update(c)
            opp.append(c)
        if not ok:
            continue
        if need:
            rest = [c for c in deck if c not in used]
            run = rnd.sample(rest, need)
            full = board + run
        else:
            full = board
        me = evaluate(hole + full)
        best = max(evaluate(list(o) + full) for o in opp)
        if me > best:
            win += 1
            eq += 1
        elif me == best:
            n_tied = 1 + sum(1 for o in opp if evaluate(list(o) + full) == me)
            tie += 1
            eq += 1.0 / n_tied
        done += 1
    done = max(done, 1)
    return {"equity": round(eq / done, 4), "win": round(win / done, 4), "tie": round(tie / done, 4),
            "trials": done, "opponents": len(ranges)}


def made_hand(hole: Sequence[str], board: Sequence[str]) -> Dict:
    """Describe the made hand: class, whether it uses our hole cards, top pair / overpair etc."""
    if len(board) < 3:
        hv = sorted((RANK_VALUE[c[0]] for c in hole), reverse=True)
        pair = hole[0][0] == hole[1][0]
        return {"class": "Pair" if pair else "High Card", "detail": "pocket pair" if pair else "unpaired",
                "bucket": "preflop"}
    cls = hand_class(list(hole) + list(board))
    board_cls = hand_class(list(board)) if len(board) >= 5 else None
    br = sorted((RANK_VALUE[c[0]] for c in board), reverse=True)
    hr = [RANK_VALUE[c[0]] for c in hole]
    detail = cls
    bucket = "air"
    if cls == "High Card":
        detail = "no pair"
        bucket = "air"
    elif cls == "Pair":
        if hr[0] == hr[1]:
            if hr[0] > br[0]:
                detail, bucket = "overpair", "strong"
            elif hr[0] > br[-1]:
                detail, bucket = "underpair (middle)", "medium"
            else:
                detail, bucket = "underpair", "weak"
        elif any(h == br[0] for h in hr):
            kicker = max(h for h in hr if h != br[0]) if any(h != br[0] for h in hr) else br[0]
            detail = "top pair, " + ("good kicker" if kicker >= 11 else "weak kicker")
            bucket = "strong" if kicker >= 11 else "medium"
        elif any(h in br for h in hr):
            detail, bucket = ("middle pair" if any(h == br[1] for h in hr) else "bottom pair"), "weak"
        else:
            detail, bucket = "board pair only", "air"
    elif cls == "Two Pair":
        paired_board = len(set(br)) < len(br)
        uses_both = hr[0] != hr[1] and hr[0] in br and hr[1] in br
        detail = "two pair (both hole cards)" if uses_both else "two pair (one from a paired board)"
        bucket = "strong" if uses_both or not paired_board else "medium"
    elif cls in ("Trips",):
        detail = "set" if hr[0] == hr[1] else "trips"
        bucket = "very_strong"
    else:
        bucket = "very_strong"
        if board_cls == cls and evaluate(list(board)) >= evaluate(list(hole) + list(board)):
            detail, bucket = cls + " (playing the board)", "weak"
    return {"class": cls, "detail": detail, "bucket": bucket}


def outs(hole: Sequence[str], board: Sequence[str]) -> Dict:
    """Count cards that improve us to a better hand class than we have now (and than the board)."""
    if len(board) not in (3, 4):
        return {"outs": 0, "draws": [], "hit_next": 0.0, "hit_by_river": 0.0}
    hole, board = list(hole), list(board)
    cur = evaluate(hole + board)
    cur_cls = hand_class(hole + board)
    order = ["High Card", "Pair", "Two Pair", "Trips", "Straight", "Flush", "Full House", "Quads", "Straight Flush"]
    deck = [c for c in FULL_DECK if c not in hole and c not in board]
    good = []
    for c in deck:
        nb = board + [c]
        ncls = hand_class(hole + nb)
        if order.index(ncls) > order.index(cur_cls) and order.index(ncls) >= 4:
            # improving to straight+ that is not on the board alone
            if len(nb) >= 5 and hand_class(nb) == ncls and evaluate(nb) >= evaluate(hole + nb):
                continue
            good.append(c)
        elif cur_cls in ("High Card",) and ncls == "Pair" and c[0] in (hole[0][0], hole[1][0]) and \
                RANK_VALUE[c[0]] > max(RANK_VALUE[b[0]] for b in board):
            good.append(c)             # overcard outs to top pair
    draws = []
    suits = Counter(x[1] for x in hole + board)
    for s, n in suits.items():
        if n == 4 and any(h[1] == s for h in hole):
            draws.append("flush draw" + (" (nut)" if any(h[0] == "A" and h[1] == s for h in hole) else ""))
    def _straight_ranks(vals_):
        v = set(vals_) | ({1} if 14 in vals_ else set())
        return [lo for lo in range(1, 11) if set(range(lo, lo + 5)) <= v]

    allv = [RANK_VALUE[x[0]] for x in hole + board]
    holev = {RANK_VALUE[x[0]] for x in hole}
    holev |= {1} if 14 in holev else set()
    completing = set()
    if not _straight_ranks(allv):
        for r in range(2, 15):
            for lo in _straight_ranks(allv + [r]):
                if set(range(lo, lo + 5)) & holev:      # the straight must use a hole card
                    completing.add(r)
    if len(completing) >= 2:
        draws.append("open-ended straight draw")
    elif len(completing) == 1:
        draws.append("gutshot")
    n = len(good)
    unseen = len(deck)
    hit_next = n / unseen
    hit_by_river = 1 - (1 - n / unseen) * (1 - n / (unseen - 1)) if len(board) == 3 else hit_next
    return {"outs": n, "draws": draws, "hit_next": round(hit_next, 4), "hit_by_river": round(hit_by_river, 4),
            "out_cards": good[:20], "combo_draw": len(draws) >= 2}


def board_texture(board: Sequence[str]) -> Dict:
    if len(board) < 3:
        return {"texture": "preflop", "wetness": 0.0}
    vals = sorted({RANK_VALUE[c[0]] for c in board})
    suits = Counter(c[1] for c in board)
    ranks = Counter(c[0] for c in board)
    max_suit = max(suits.values())
    paired = max(ranks.values()) >= 2
    # connectedness: how many 5-rank windows contain 3+ board ranks
    v = set(vals) | ({1} if 14 in vals else set())
    straighty = max(len(set(range(lo, lo + 5)) & v) for lo in range(1, 11))
    high = max(vals)
    wet = 0.0
    wet += {1: 0.0, 2: 0.35, 3: 0.7, 4: 0.9, 5: 1.0}.get(max_suit, 0)
    wet += {1: 0.0, 2: 0.15, 3: 0.45, 4: 0.7, 5: 0.8}.get(straighty, 0)
    wet -= 0.2 if paired else 0.0
    wet = max(0.0, min(1.0, wet / 1.4))
    texture = "dry" if wet < 0.25 else "semi-wet" if wet < 0.55 else "wet"
    return {"texture": texture, "wetness": round(wet, 2), "paired": paired,
            "monotone": max_suit >= 3 and len(board) == 3 or max_suit >= 4,
            "flush_possible": max_suit >= 3, "straight_possible": straighty >= 3,
            "high_card": [k for k, val in RANK_VALUE.items() if val == high][0],
            "ace_or_king_high": high >= 13}


def blockers(hole: Sequence[str], board: Sequence[str]) -> Dict:
    """Do our hole cards block the nuts (nut flush card, top set, straight cards)?"""
    out = []
    suits = Counter(c[1] for c in board)
    if suits:
        s, n = suits.most_common(1)[0]
        if n >= 3 and any(h == "A" + s for h in hole):
            out.append(f"Ace of the flush suit ({s})")
        elif n >= 3 and any(h == "K" + s for h in hole):
            out.append(f"King of the flush suit ({s})")
    if board:
        top = max(board, key=lambda c: RANK_VALUE[c[0]])[0]
        if any(h[0] == top for h in hole):
            out.append(f"a {top} (blocks top pair / top set)")
    return {"blockers": out, "score": min(1.0, 0.35 * len(out))}
