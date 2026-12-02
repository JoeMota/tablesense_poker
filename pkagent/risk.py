"""Bankroll and risk manager. The model can propose; this module disposes.

* stop-loss / stop-win / hand limit for the session (in big blinds),
* tilt guard: after losing a big pot, bluffing is paused for a few hands,
* per-decision risk cap: never put more than `max_marginal_risk` of the stack at risk on a
  decision whose estimated EV is below a margin, unless the hand is strong,
* clamps every bet to the legal range.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Dict, Optional


@dataclass
class SessionPlan:
    stop_loss_bb: int = 150           # stop if down this many big blinds
    stop_win_bb: int = 400            # stop if up this many
    max_hands: int = 200
    max_marginal_risk: float = 0.35   # share of stack allowed on thin-EV spots
    bluff_budget: float = 1.0         # multiplier on the bluff engine's frequency (0 = never bluff)
    tilt_pause_hands: int = 3
    max_bluff_risk: float = 0.3       # a bluff may not put more than this share of the stack in

    def to_dict(self):
        return asdict(self)


class RiskManager:
    def __init__(self, start_stack: int, bb: int, plan: Optional[SessionPlan] = None):
        self.start_stack = start_stack
        self.bb = bb
        self.plan = plan or SessionPlan()
        self.stack = start_stack
        self.hands = 0
        self.tilt_hands_left = 0
        self.stopped_reason: Optional[str] = None
        self.biggest_loss = 0

    @property
    def net_bb(self) -> float:
        return (self.stack - self.start_stack) / self.bb

    def on_hand_end(self, stack: int, net: int):
        self.stack = stack
        self.hands += 1
        if self.tilt_hands_left > 0:
            self.tilt_hands_left -= 1
        if net <= -40 * self.bb:
            self.tilt_hands_left = self.plan.tilt_pause_hands
        self.biggest_loss = min(self.biggest_loss, net)

    def should_stop(self, stack: Optional[int] = None) -> Optional[str]:
        s = self.stack if stack is None else stack
        net_bb = (s - self.start_stack) / self.bb
        if s <= 0:
            self.stopped_reason = "busted"
        elif net_bb <= -self.plan.stop_loss_bb:
            self.stopped_reason = f"stop-loss: down {-net_bb:.0f} bb"
        elif net_bb >= self.plan.stop_win_bb:
            self.stopped_reason = f"stop-win: up {net_bb:.0f} bb"
        elif self.hands >= self.plan.max_hands:
            self.stopped_reason = f"hand limit {self.plan.max_hands} reached"
        return self.stopped_reason

    def bluffing_allowed(self) -> bool:
        return self.tilt_hands_left == 0 and self.plan.bluff_budget > 0

    def check(self, action: str, to: Optional[int], legal: Dict, ev: Optional[float], strength: str,
              kind: str = "standard") -> Dict:
        """Approve or adjust a proposed action. Returns {'action','to','ok','note'}."""
        a = action
        note = "approved"
        if a in ("bet", "raise"):
            if not legal.get("can_raise"):
                a, to, note = ("call" if legal.get("to_call") else "check"), None, "raise not legal -> call/check"
            else:
                to = max(legal["min_to"], min(legal["max_to"], int(to or legal["min_to"])))
        if a == "call" and not legal.get("to_call"):
            a = "check"
        if a == "fold" and not legal.get("to_call"):
            a, note = "check", "never fold when checking is free"
        if a == "check" and legal.get("to_call"):
            a, note = "fold", "cannot check facing a bet -> fold"
        risked = (to - legal.get("street_bet", 0)) if a in ("bet", "raise") else (legal.get("call", 0) if a == "call" else 0)
        stack = legal.get("stack", 0) + legal.get("street_bet", 0)
        if stack and risked / max(1, stack) > self.plan.max_marginal_risk and ev is not None and ev < 0.5 * self.bb \
                and strength not in ("strong", "very_strong"):
            note = f"blocked: risking {risked / stack:.0%} of stack on a thin spot (EV {ev:+.1f})"
            a, to = ("check", None) if not legal.get("to_call") else ("fold", None)
        if a in ("bet", "raise") and kind in ("bluff", "semi-bluff", "preflop-bluff") and stack and \
                risked / stack > self.plan.max_bluff_risk and legal.get("pot", 0) < stack:
            cap = int(legal.get("street_bet", 0) + self.plan.max_bluff_risk * stack)
            if cap >= legal["min_to"]:
                to, note = cap, f"bluff capped at {self.plan.max_bluff_risk:.0%} of stack"
            else:
                a, to = ("check", None) if not legal.get("to_call") else ("fold", None)
                note = "blocked: bluff would risk too much of the stack"
        return {"action": a, "to": to if a in ("bet", "raise") else None, "ok": note == "approved", "note": note}

    def to_dict(self):
        return {"plan": self.plan.to_dict(), "stack": self.stack, "start": self.start_stack,
                "net_bb": round(self.net_bb, 1), "hands": self.hands, "tilt_hands_left": self.tilt_hands_left}
