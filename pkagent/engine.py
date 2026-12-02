"""No-Limit Texas Hold'em table engine (rules-exact, side pots, all-ins).

Used by three things, so every environment plays the same game:
  * the self-hosted web table (pkagent/server) that the agent plays in a real browser,
  * the click-level simulated table (pkagent/env.py) that runs the whole agent graph offline,
  * the fast simulator (pkagent/simulator.py) for baselines.

Rules: blinds posted before the deal, action starts left of the big blind preflop and left of
the button after the flop (heads-up: button = small blind, acts first preflop, last after).
A raise must be at least the previous raise size; a short all-in that is less than a full raise
does not change the minimum raise. Side pots are built from each player's total contribution.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from .cards import Deck, evaluate, hand_class

STREETS = ["preflop", "flop", "turn", "river"]


@dataclass
class Seat:
    name: str
    stack: int
    seat: int
    hole: List[str] = field(default_factory=list)
    folded: bool = False
    all_in: bool = False
    street_bet: int = 0          # chips put in on the current street
    committed: int = 0           # chips put in this hand
    sitting_out: bool = False
    is_hero: bool = False

    @property
    def in_hand(self) -> bool:
        return not self.folded and not self.sitting_out and bool(self.hole)

    @property
    def can_act(self) -> bool:
        return self.in_hand and not self.all_in


@dataclass
class Action:
    hand_id: int
    street: str
    seat: int
    name: str
    action: str                  # post_sb, post_bb, fold, check, call, bet, raise
    amount: int = 0              # chips added by this action
    to: int = 0                  # street bet level after this action
    pot_before: int = 0
    to_call: int = 0
    all_in: bool = False

    def to_dict(self):
        return dict(self.__dict__)


class HoldemTable:
    def __init__(self, names: List[str], stacks: Optional[List[int]] = None, sb: int = 10, bb: int = 20,
                 seed: Optional[int] = None, hero_seat: Optional[int] = 0, rebuy_bots: bool = True,
                 start_stack: int = 2000):
        self.rng = random.Random(seed)
        self.sb, self.bb = sb, bb
        self.start_stack = start_stack
        stacks = stacks or [start_stack] * len(names)
        self.seats = [Seat(n, s, i, is_hero=(i == hero_seat)) for i, (n, s) in enumerate(zip(names, stacks))]
        self.hero_seat = hero_seat
        self.rebuy_bots = rebuy_bots
        self.button = -1
        self.hand_id = 0
        self.board: List[str] = []
        self.street = "idle"
        self.to_act: Optional[int] = None
        self.current_bet = 0
        self.min_raise = bb
        self.needs: set = set()
        self.history: List[Action] = []        # this hand
        self.results: Optional[Dict] = None    # set when the hand ends
        self.deck: Optional[Deck] = None
        self.hand_over = True

    # ------------------------------------------------------------------ helpers
    @property
    def pot(self) -> int:
        return sum(s.committed for s in self.seats)

    def active_seats(self) -> List[Seat]:
        return [s for s in self.seats if not s.sitting_out]

    def _next(self, i: int, pred) -> Optional[int]:
        n = len(self.seats)
        for k in range(1, n + 1):
            j = (i + k) % n
            if pred(self.seats[j]):
                return j
        return None

    def players_in_hand(self) -> List[Seat]:
        return [s for s in self.seats if s.in_hand]

    def position_name(self, seat: int) -> str:
        """BTN / SB / BB / UTG / MP / CO for the current hand."""
        order = []
        i = self.button
        live = [s.seat for s in self.seats if s.hole]
        if not live or self.button < 0:
            return "?"
        for _ in range(len(self.seats)):
            if i in live:
                order.append(i)
            i = (i + 1) % len(self.seats)
        n = len(order)
        idx = order.index(seat) if seat in order else -1
        if n == 2:
            return ["BTN", "BB"][idx]
        names = {0: "BTN", 1: "SB", 2: "BB"}
        if idx in names:
            return names[idx]
        tail = ["UTG", "UTG+1", "MP", "HJ", "CO"]
        late = n - idx            # seats until the button
        if late == 1:
            return "CO"
        if late == 2 and n >= 6:
            return "HJ"
        return tail[min(idx - 3, 2)] if idx >= 3 else "?"

    # ------------------------------------------------------------------ hand flow
    def start_hand(self) -> int:
        for s in self.seats:
            if s.stack <= 0:
                if self.rebuy_bots and not s.is_hero:
                    s.stack = self.start_stack
                else:
                    s.sitting_out = True
            s.hole, s.folded, s.all_in, s.street_bet, s.committed = [], False, False, 0, 0
        live = [s for s in self.seats if not s.sitting_out]
        if len(live) < 2:
            raise RuntimeError("not enough players")
        self.hand_id += 1
        self.history, self.results, self.board = [], None, []
        self.hand_over = False
        self.deck = Deck(self.rng)
        self.button = self._next(self.button, lambda s: not s.sitting_out)
        heads_up = len(live) == 2
        sb_seat = self.button if heads_up else self._next(self.button, lambda s: not s.sitting_out)
        bb_seat = self._next(sb_seat, lambda s: not s.sitting_out)
        self.sb_seat, self.bb_seat = sb_seat, bb_seat
        for s in live:
            s.hole = self.deck.deal(2)
        self.street = "preflop"
        self.current_bet = 0
        self._post(sb_seat, self.sb, "post_sb")
        self._post(bb_seat, self.bb, "post_bb")
        self.current_bet = self.bb
        self.min_raise = self.bb
        self.needs = {s.seat for s in self.seats if s.can_act}
        self.to_act = self._next(bb_seat, lambda s: s.can_act)
        self._maybe_end_street()
        return self.hand_id

    def _post(self, seat: int, amount: int, kind: str):
        s = self.seats[seat]
        amt = min(amount, s.stack)
        pot_before = self.pot
        s.stack -= amt
        s.street_bet += amt
        s.committed += amt
        if s.stack == 0:
            s.all_in = True
        self.history.append(Action(self.hand_id, self.street, seat, s.name, kind, amt, s.street_bet, pot_before, 0,
                                   s.all_in))

    def legal(self, seat: Optional[int] = None) -> Dict:
        seat = self.to_act if seat is None else seat
        if seat is None or self.hand_over or seat != self.to_act:
            return {}
        s = self.seats[seat]
        to_call = max(0, self.current_bet - s.street_bet)
        call_amt = min(to_call, s.stack)
        max_to = s.street_bet + s.stack
        min_to = min(self.current_bet + self.min_raise if self.current_bet else self.bb, max_to)
        others_can_act = any(o.can_act for o in self.seats if o.seat != seat)
        can_raise = s.stack > call_amt and others_can_act
        return {
            "fold": to_call > 0,
            "check": to_call == 0,
            "call": call_amt if to_call > 0 else 0,
            "to_call": to_call,
            "can_raise": bool(can_raise),
            "raise_kind": "raise" if self.current_bet > 0 else "bet",
            "min_to": min_to if can_raise else 0,
            "max_to": max_to if can_raise else 0,
            "current_bet": self.current_bet,
            "street_bet": s.street_bet,
            "stack": s.stack,
            "pot": self.pot,
        }

    def act(self, seat: int, action: str, to: Optional[int] = None) -> Action:
        """action: fold | check | call | bet | raise | allin.  `to` = total street bet for bet/raise."""
        if self.hand_over:
            raise ValueError("hand is over")
        if seat != self.to_act:
            raise ValueError(f"not seat {seat}'s turn (to act: {self.to_act})")
        lg = self.legal(seat)
        s = self.seats[seat]
        pot_before = self.pot
        to_call = lg["to_call"]
        action = action.lower()
        if action == "allin":
            if lg["can_raise"] and s.street_bet + s.stack > self.current_bet:
                action, to = ("raise" if self.current_bet else "bet"), s.street_bet + s.stack
            elif to_call > 0:
                action = "call"
            else:
                action = "check"
        if action == "check" and not lg["check"]:
            raise ValueError("cannot check, facing a bet")
        if action == "call" and to_call == 0:
            action = "check"
        if action == "fold" and to_call == 0:
            action = "check"            # never fold for free
        added = 0
        if action == "fold":
            s.folded = True
        elif action == "check":
            pass
        elif action == "call":
            added = min(to_call, s.stack)
        elif action in ("bet", "raise"):
            if not lg["can_raise"]:
                raise ValueError("raise not allowed")
            to = int(to if to is not None else lg["min_to"])
            to = max(lg["min_to"], min(to, lg["max_to"]))
            added = to - s.street_bet
            action = "raise" if self.current_bet > 0 else "bet"
        else:
            raise ValueError(f"unknown action {action}")
        if added:
            s.stack -= added
            s.street_bet += added
            s.committed += added
            if s.stack == 0:
                s.all_in = True
        self.needs.discard(seat)
        if action in ("bet", "raise"):
            raise_size = s.street_bet - self.current_bet
            if raise_size >= self.min_raise:
                self.min_raise = raise_size
            self.current_bet = s.street_bet
            self.needs = {o.seat for o in self.seats if o.can_act and o.seat != seat}
        elif action == "call" and s.street_bet > self.current_bet:   # cannot happen, defensive
            self.current_bet = s.street_bet
        rec = Action(self.hand_id, self.street, seat, s.name, action, added, s.street_bet, pot_before, to_call,
                     s.all_in)
        self.history.append(rec)
        self._advance(seat)
        return rec

    def _advance(self, last_seat: int):
        live = self.players_in_hand()
        if len(live) == 1:
            self._award_uncontested(live[0])
            return
        # players who must still respond: anyone able to act whose bet is below current
        self.needs = {i for i in self.needs if self.seats[i].can_act}
        for o in self.seats:
            if o.can_act and o.street_bet < self.current_bet:
                self.needs.add(o.seat)
        if self.needs:
            self.to_act = self._next(last_seat, lambda s: s.seat in self.needs)
            return
        self._maybe_end_street(force=True)

    def _maybe_end_street(self, force: bool = False):
        if not force:                       # called right after the blinds are posted
            can = [s for s in self.seats if s.can_act]
            if len(can) >= 2:
                return
            if len(can) == 1 and can[0].street_bet < self.current_bet:
                self.needs = {can[0].seat}
                self.to_act = can[0].seat
                return
        while True:
            for s in self.seats:
                s.street_bet = 0
            self.current_bet = 0
            self.min_raise = self.bb
            if self.street == "river":
                self._showdown()
                return
            self.street = STREETS[STREETS.index(self.street) + 1]
            self.deck.deal(1)                                    # burn
            self.board += self.deck.deal(3 if self.street == "flop" else 1)
            can = [s for s in self.seats if s.can_act]
            if len(can) >= 2:
                self.needs = {s.seat for s in can}
                self.to_act = self._next(self.button, lambda s: s.can_act)
                return
            # 0 or 1 player can act -> run out the board

    def _award_uncontested(self, winner: Seat):
        pot = self.pot
        winner.stack += pot
        self.results = {"hand_id": self.hand_id, "showdown": False, "board": list(self.board),
                        "winners": {winner.seat: pot}, "pot": pot, "shown": {},
                        "net": {s.seat: (pot if s is winner else 0) - s.committed for s in self.seats if s.hole}}
        self._finish()

    def _showdown(self):
        live = self.players_in_hand()
        scores = {s.seat: evaluate(s.hole + self.board) for s in live}
        classes = {s.seat: hand_class(s.hole + self.board) for s in live}
        levels = sorted({s.committed for s in self.seats if s.committed > 0})
        winnings: Dict[int, int] = {}
        prev = 0
        pots = []
        for lvl in levels:
            contrib = sum(min(s.committed, lvl) - min(s.committed, prev) for s in self.seats)
            elig = [s.seat for s in live if s.committed >= lvl]
            prev = lvl
            if contrib <= 0:
                continue
            if not elig:            # only folded money above everyone live: goes to best remaining
                elig = [max(live, key=lambda s: s.committed).seat]
            best = max(scores[i] for i in elig)
            ws = sorted(i for i in elig if scores[i] == best)
            share, rem = divmod(contrib, len(ws))
            # odd chip to first winner left of the button
            order = sorted(ws, key=lambda i: (i - self.button - 1) % len(self.seats))
            for k, i in enumerate(order):
                winnings[i] = winnings.get(i, 0) + share + (1 if k < rem else 0)
            pots.append({"amount": contrib, "eligible": elig, "winners": ws})
        for i, w in winnings.items():
            self.seats[i].stack += w
        self.results = {"hand_id": self.hand_id, "showdown": True, "board": list(self.board), "pots": pots,
                        "winners": winnings, "pot": self.pot,
                        "shown": {s.seat: {"hole": list(s.hole), "class": classes[s.seat]} for s in live},
                        "net": {s.seat: winnings.get(s.seat, 0) - s.committed for s in self.seats if s.hole}}
        self._finish()

    def _finish(self):
        self.hand_over = True
        self.street = "showdown" if self.results.get("showdown") else "done"
        self.to_act = None
        self.needs = set()

    # ------------------------------------------------------------------ views
    def public_state(self, viewer: Optional[int] = None) -> Dict:
        """What a player sitting at `viewer` can see (own hole cards; others only at showdown)."""
        shown = (self.results or {}).get("shown", {}) if self.hand_over else {}
        seats = []
        for s in self.seats:
            hole = s.hole if (s.seat == viewer or s.seat in shown) else (["??", "??"] if s.in_hand else [])
            seats.append({"seat": s.seat, "name": s.name, "stack": s.stack, "bet": s.street_bet,
                          "committed": s.committed, "folded": s.folded, "all_in": s.all_in,
                          "in_hand": s.in_hand, "sitting_out": s.sitting_out, "hole": hole,
                          "position": self.position_name(s.seat) if s.hole else "",
                          "is_hero": s.seat == viewer})
        return {"hand_id": self.hand_id, "street": self.street, "board": list(self.board), "pot": self.pot,
                "button": self.button, "to_act": self.to_act, "current_bet": self.current_bet,
                "sb": self.sb, "bb": self.bb, "seats": seats, "hand_over": self.hand_over,
                "legal": self.legal(viewer) if viewer is not None and viewer == self.to_act else {},
                "history": [a.to_dict() for a in self.history],
                "results": self.results}
