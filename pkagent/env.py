"""Environments with one interface, so the agent graph runs unchanged on any of them.

    env.observe() -> obs dict        (what a player sees: own cards, board, pot, stacks, actions)
    env.act(action, to=None) -> bool (fold / check / call / bet / raise with a 'raise to' amount)
    env.next_hand() -> bool          (press "Next hand")

SimTableEnv runs the engine + CPU bots in-process (no browser). The browser environment
(pkagent/browser/env_web.py) reads the same fields from the web page and clicks real buttons.

Observation fields:
    phase       our_turn | waiting | hand_over | idle
    hand_id, street, board, pot, button, bb, sb
    hero_seat, hero_name, hero_hole
    legal       {fold, check, call, to_call, can_raise, raise_kind, min_to, max_to, street_bet, stack, pot}
    seats       [{seat, name, stack, bet, committed, folded, all_in, in_hand, position, hole}]
    history     [{street, seat, name, action, amount, to, to_call, all_in}] for this hand
    results     None, or {showdown, winners{seat:amount}, shown{seat:{hole, class, name}}, net{seat:chips}}
"""
from __future__ import annotations

from typing import Dict, List, Optional

from .bots import Bot, default_lineup
from .engine import HoldemTable


def obs_from_table(t: HoldemTable, hero: int) -> Dict:
    ps = t.public_state(hero)
    if t.hand_id == 0:
        phase = "idle"
    elif t.hand_over:
        phase = "hand_over"
    elif t.to_act == hero:
        phase = "our_turn"
    else:
        phase = "waiting"
    res = None
    if t.results:
        res = {"showdown": t.results["showdown"],
               "winners": {int(k): v for k, v in t.results["winners"].items()},
               "shown": {int(k): {**v, "name": t.seats[int(k)].name} for k, v in t.results.get("shown", {}).items()},
               "net": {int(k): v for k, v in t.results["net"].items()}, "board": t.results["board"]}
    hist = [{k: a[k] for k in ("street", "seat", "name", "action", "amount", "to", "to_call", "all_in")}
            for a in ps["history"]]
    return {"phase": phase, "hand_id": t.hand_id, "street": ps["street"], "board": ps["board"], "pot": ps["pot"],
            "button": ps["button"], "to_act": ps["to_act"], "bb": t.bb, "sb": t.sb, "hero_seat": hero, "hero_name": t.seats[hero].name,
            "hero_hole": list(t.seats[hero].hole), "legal": ps["legal"], "seats": ps["seats"], "history": hist,
            "results": res}


class SimTableEnv:
    name = "sim"

    def __init__(self, seed: Optional[int] = None, start_stack: int = 2000, sb: int = 10, bb: int = 20,
                 lineup=None):
        names, styles, bots = lineup or default_lineup(seed or 0)
        self.styles = styles
        self.table = HoldemTable(names, [start_stack] * len(names), sb, bb, seed=seed, hero_seat=0,
                                 rebuy_bots=True, start_stack=start_stack)
        self.bots: Dict[int, Bot] = bots
        self.hero = 0
        self.actions = 0

    def _run_bots(self):
        t = self.table
        guard = 0
        while not t.hand_over and t.to_act is not None and t.to_act != self.hero:
            a, to = self.bots[t.to_act].act(t, t.to_act)
            t.act(t.to_act, a, to)
            guard += 1
            if guard > 500:
                raise RuntimeError("bot loop")

    def observe(self) -> Dict:
        if self.table.hand_id and not self.table.hand_over:
            self._run_bots()
        return obs_from_table(self.table, self.hero)

    def act(self, action: str, to: Optional[int] = None) -> bool:
        t = self.table
        if t.hand_over or t.to_act != self.hero:
            return False
        try:
            t.act(self.hero, action, to)
        except ValueError:
            return False
        self.actions += 1
        return True

    def next_hand(self) -> bool:
        if self.table.hand_id and not self.table.hand_over:
            return False
        if self.table.seats[self.hero].stack <= 0:
            return False
        self.table.start_hand()
        return True

    def wait(self, s: float):
        pass

    def close(self):
        pass
