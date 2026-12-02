"""Cards, deck and hand evaluation.

Cards are two-character strings: rank in "23456789TJQKA" + suit in "shdc" (e.g. "Ah", "Td").
Hand evaluation uses eval7 (C extension, ~400k 7-card evals/s) when installed and falls back to
treys (pure Python, ~90k/s). Both return a score where higher is better.
"""
from __future__ import annotations

import random
from typing import Iterable, List, Optional, Sequence, Tuple

RANKS = "23456789TJQKA"
SUITS = "shdc"
RANK_VALUE = {r: i + 2 for i, r in enumerate(RANKS)}
FULL_DECK: List[str] = [r + s for r in RANKS for s in SUITS]
SUIT_SYMBOL = {"s": "♠", "h": "♥", "d": "♦", "c": "♣"}
SYMBOL_SUIT = {v: k for k, v in SUIT_SYMBOL.items()}

HAND_CLASSES = ["High Card", "Pair", "Two Pair", "Trips", "Straight", "Flush", "Full House", "Quads",
                "Straight Flush"]

try:                                    # fast path
    import eval7 as _e7

    _E7 = {c: _e7.Card(c) for c in FULL_DECK}

    def evaluate(cards: Sequence[str]) -> int:
        return _e7.evaluate([_E7[c] for c in cards])

    def hand_class(cards: Sequence[str]) -> str:
        t = _e7.handtype(evaluate(cards))
        return {"Trips": "Trips", "Quads": "Quads"}.get(t, t)

    BACKEND = "eval7"
except Exception:                       # pragma: no cover - fallback
    from treys import Card as _TC, Evaluator as _TE

    _TEV = _TE()
    _TR = {c: _TC.new(c) for c in FULL_DECK}
    _TMAP = {"Straight Flush": "Straight Flush", "Four of a Kind": "Quads", "Full House": "Full House",
             "Flush": "Flush", "Straight": "Straight", "Three of a Kind": "Trips", "Two Pair": "Two Pair",
             "Pair": "Pair", "High Card": "High Card", "Royal Flush": "Straight Flush"}

    def evaluate(cards: Sequence[str]) -> int:
        cs = [_TR[c] for c in cards]
        return 7463 - _TEV.evaluate(cs[:2], cs[2:])

    def hand_class(cards: Sequence[str]) -> str:
        cs = [_TR[c] for c in cards]
        return _TMAP[_TEV.class_to_string(_TEV.get_rank_class(_TEV.evaluate(cs[:2], cs[2:])))]

    BACKEND = "treys"


def normalize(card: str) -> str:
    """Accept 'Ah', 'AH', 'A♥', '10h', 'ah' -> 'Ah'."""
    c = card.strip()
    if not c:
        raise ValueError("empty card")
    suit = c[-1]
    suit = SYMBOL_SUIT.get(suit, suit).lower()
    rank = c[:-1].upper()
    if rank == "10":
        rank = "T"
    if rank not in RANK_VALUE or suit not in SUITS:
        raise ValueError(f"bad card {card!r}")
    return rank + suit


def parse_cards(s) -> List[str]:
    """'AhKd' / 'Ah Kd' / ['Ah','Kd'] / 'A♥ K♦' -> ['Ah','Kd']"""
    if s is None:
        return []
    if isinstance(s, (list, tuple)):
        return [normalize(x) for x in s if str(x).strip()]
    s = str(s).replace(",", " ").strip()
    if not s:
        return []
    if " " in s:
        return [normalize(x) for x in s.split()]
    out, i = [], 0
    while i < len(s):
        j = i + 3 if s[i:i + 2] == "10" else i + 2
        out.append(normalize(s[i:j]))
        i = j
    return out


def pretty(cards: Iterable[str]) -> str:
    return " ".join(c[0] + SUIT_SYMBOL[c[1]] for c in cards)


def hand_code(hole: Sequence[str]) -> str:
    """Two hole cards -> canonical 169-class code: 'AKs', 'AKo', 'TT'."""
    a, b = sorted(hole, key=lambda c: RANK_VALUE[c[0]], reverse=True)
    if a[0] == b[0]:
        return a[0] + b[0]
    return a[0] + b[0] + ("s" if a[1] == b[1] else "o")


class Deck:
    def __init__(self, rng: Optional[random.Random] = None):
        self.rng = rng or random.Random()
        self.cards = FULL_DECK[:]
        self.rng.shuffle(self.cards)

    def deal(self, n: int = 1) -> List[str]:
        out, self.cards = self.cards[:n], self.cards[n:]
        return out

    def remove(self, cards: Iterable[str]) -> None:
        s = set(cards)
        self.cards = [c for c in self.cards if c not in s]


def best_hand(hole: Sequence[str], board: Sequence[str]) -> Tuple[int, str]:
    cards = list(hole) + list(board)
    return evaluate(cards), hand_class(cards)
