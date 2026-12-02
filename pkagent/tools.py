"""LangChain tools the local SLM can call.

Toolsets:
  decision (v2, default, 6 tools): compare_options, opponent_profile, bluff_analysis, hand_strength,
                                   risk_check, submit_decision
  decision_full (v1, 14 tools):    the above plus calculate_equity, pot_odds, estimate_range,
                                   board_texture, bet_sizing, recall_bluff_history, table_state, outs_and_draws
  plan:    session_stats/past sessions, run_quick_simulation, submit_plan
  review:  session stats, opponent profiles, bluff history
  recover: list_screen_buttons, click_control (allow-listed), wait_seconds

Every number comes from code. Tools read the current observation from the shared context, so the
model cannot pass in made-up cards; it can only choose *which* question to ask (and, for
calculate_equity / estimate_range, propose an alternative range width to test a read).
"""
from __future__ import annotations

import json
from typing import List, Optional

from langchain_core.tools import tool

from . import analytics, sizing
from .context import AgentContext
from .equity import board_texture as _texture, equity_vs_ranges, outs as _outs
from .ranges import estimate_range as _estimate_range, range_to_string, top_range
from .risk import SessionPlan
from .strategy import option_evs

SAFE_CONTROLS = {"fold", "check", "call", "bet", "raise", "next_hand", "dismiss", "sit_in"}


def _clean_opp(o):
    return {k: v for k, v in o.items() if k != "fold_fn"}


def build_tools(ctx: AgentContext):
    def facts():
        return ctx.facts or {}

    @tool
    def table_state() -> str:
        """The current hand as parsed from the screen: hole cards, board, pot, stacks, positions, actions so far."""
        o = ctx.obs or {}
        return json.dumps({"hole": o.get("hero_hole"), "board": o.get("board"), "street": o.get("street"),
                           "pot": o.get("pot"), "legal": o.get("legal"),
                           "seats": [{k: s[k] for k in ("name", "stack", "bet", "position", "in_hand", "all_in")}
                                     for s in o.get("seats", [])],
                           "actions": [f"{a['name']} {a['action']} {a['amount'] or ''}".strip()
                                       for a in o.get("history", [])]})

    @tool
    def compare_options() -> str:
        """EV in chips of every legal option (fold, check, call, bet/raise at 1/2, 3/4, pot, all-in), using
        equity vs the opponents' estimated ranges and their fold probabilities. Start here."""
        f = facts()
        r = option_evs(f, ctx.brain)
        r["code_suggestion"] = (ctx.obs or {}).get("_code_choice")
        return json.dumps(r)

    @tool
    def calculate_equity(range_pct: Optional[float] = None) -> str:
        """Monte Carlo equity of our hand vs the live opponents. By default uses each opponent's estimated
        range; pass range_pct (0.05-1.0) to test 'what if they have the top X% of hands' instead."""
        f = facts()
        dead = list(f.get("hole", [])) + list(f.get("board", []))
        if range_pct:
            rs = [top_range(max(0.02, min(1.0, float(range_pct))), dead) for _ in f.get("opponents", [])]
            label = f"top {float(range_pct):.0%} for each opponent"
        else:
            rs = []
            for o in f.get("opponents", []):
                st = ctx.model.get(o["name"])
                r, _ = _estimate_range(st.vpip, st.pfr, o["preflop_action"], o["postflop_bets"], dead, af=st.af)
                rs.append(r)
            label = "estimated ranges"
        eq = equity_vs_ranges(f["hole"], f["board"], rs, trials=ctx.brain.trials)
        return json.dumps({**eq, "vs": label})

    @tool
    def pot_odds() -> str:
        """Price of calling: required equity, pot odds ratio, SPR, and implied odds needed for our draw."""
        f = facts()
        po = analytics.pot_odds(f.get("to_call", 0), f.get("pot", 0))
        hit = f.get("outs", {}).get("hit_next", 0)
        return json.dumps({**po, "spr": f.get("spr"), "effective_stack": f.get("effective_stack"),
                           "implied_chips_needed": analytics.implied_odds_needed(f.get("to_call", 0), f.get("pot", 0), hit)
                           if f.get("to_call") else 0})

    @tool
    def opponent_profile(name: Optional[str] = None) -> str:
        """Stats and style read for an opponent (VPIP, PFR, 3-bet, aggression, fold-to-bet, WTSD, hands shown).
        Without a name, profiles every opponent still in the hand."""
        f = facts()
        names = [name] if name else [o["name"] for o in f.get("opponents", [])]
        return json.dumps([ctx.model.get(n).summary() for n in names if n])

    @tool
    def estimate_range(name: str) -> str:
        """The range we put this opponent on for this hand, given their stats and actions, as hand classes."""
        f = facts()
        o = next((x for x in f.get("opponents", []) if x["name"] == name), None)
        if not o:
            return json.dumps({"error": f"{name} is not in the hand"})
        return json.dumps({"name": name, "range_pct": o["range_pct"], "why": o["range_why"], "hands": o["range_sample"]})

    @tool
    def hand_strength() -> str:
        """Our made hand (e.g. 'top pair, good kicker'), strength bucket, outs, draws and odds to hit."""
        f = facts()
        return json.dumps({"hand": f.get("hand"), "made": f.get("made_hand"), "outs": {k: v for k, v in
                           f.get("outs", {}).items() if k != "out_cards"}, "equity": f.get("equity"),
                           "preflop_percentile": f.get("preflop_percentile")})

    @tool
    def outs_and_draws() -> str:
        """Cards that improve us, the draws we hold, and the chance to hit on the next card / by the river."""
        f = facts()
        return json.dumps(_outs(f["hole"], f["board"]) if len(f.get("board", [])) in (3, 4) else
                          {"note": "outs only apply on the flop and turn"})

    @tool
    def board_texture() -> str:
        """Board texture: dry / semi-wet / wet, paired, flush and straight possibilities, high card."""
        return json.dumps(_texture(facts().get("board", [])))

    @tool
    def bluff_analysis() -> str:
        """The bluff engine: fold equity per size from the opponent model, EV of bluffing vs checking/folding,
        story credibility, blockers, and the balanced bluff frequency. Use before betting without a strong hand."""
        f = facts()
        b = f.get("bluff") or ctx.brain.bluff_analysis(f)
        return json.dumps({**b, "ledger": ctx.brain.ledger.to_dict()}, default=str)

    @tool
    def bet_sizing(purpose: str = "value") -> str:
        """Suggested bet as a pot fraction and 'raise to' amount. purpose: 'value' or 'bluff'."""
        f = facts()
        main = max(f.get("opponents", [{}]), key=lambda o: o.get("stack", 0)) if f.get("opponents") else {}
        if purpose == "bluff":
            frac = sizing.bluff_fraction(f["texture"]["texture"], main.get("fold_to_bet", 0.45), f["street"])
        else:
            frac = sizing.value_bet_fraction(f["equity"], f["texture"]["texture"], main.get("style", "unknown"),
                                             f["street"])
        to = sizing.size_to_amount(frac, f["pot"], f["legal"])
        return json.dumps({"purpose": purpose, "pot_fraction": frac, "raise_to": to,
                           "min_to": f["legal"].get("min_to"), "max_to": f["legal"].get("max_to")})

    @tool
    def risk_check(action: str, amount: Optional[int] = None) -> str:
        """Ask the risk manager whether an action is allowed (stack at risk, stop-loss, tilt guard, legality)."""
        f = facts()
        evs = option_evs(f, ctx.brain)["options"]
        ev = evs.get(action) if isinstance(evs.get(action), (int, float)) else None
        r = ctx.risk.check(action.lower(), amount, f["legal"], ev, f["made_hand"]["bucket"])
        return json.dumps({**r, "session": ctx.risk.to_dict()})

    @tool
    def recall_bluff_history() -> str:
        """How our past bluffs have worked out (from long-term memory)."""
        return json.dumps(ctx.memory.bluff_history())

    @tool
    def submit_decision(action: str, amount: Optional[int] = None, why: str = "") -> str:
        """Final answer. action: fold | check | call | bet | raise. amount: the total 'raise to' for bet/raise.
        why: one or two sentences quoting the numbers you used."""
        return json.dumps({"received": {"action": action, "amount": amount, "why": why}})

    # ---------------------------------------------------------------- plan / review
    @tool
    def session_stats() -> str:
        """Results of the current session so far (hands, net chips, showdowns, bluffs, decisions by source)."""
        return json.dumps({**ctx.memory.session_stats(), "risk": ctx.risk.to_dict(),
                           "brain": ctx.brain.stats, "ledger": ctx.brain.ledger.to_dict()})

    @tool
    def past_sessions() -> str:
        """Summaries of previous sessions from long-term memory."""
        return json.dumps(ctx.memory.past_sessions())

    @tool
    def all_opponent_profiles() -> str:
        """Profiles of every opponent seen (persisted across sessions)."""
        return json.dumps([s.summary() for s in ctx.model.stats.values()])

    @tool
    def run_quick_simulation(hands: int = 300, bluff_budget: float = 1.0) -> str:
        """Simulate the agent's fast path for `hands` hands (max 600) against the CPU styles with a given bluff
        budget; returns bb/100 and its confidence interval."""
        from .simulator import play_session
        import pkagent.strategy as _s
        r = play_session("agent" if bluff_budget > 0 else "agent-nobluff", max(50, min(600, int(hands))), seed=11,
                         trials=200)
        return json.dumps({k: r[k] for k in ("hands", "bb_per_100", "ci95_bb_per_100")})

    @tool
    def submit_plan(stop_loss_bb: int = 150, stop_win_bb: int = 400, max_hands: int = 200,
                    bluff_budget: float = 1.0, why: str = "") -> str:
        """Final session plan. The risk manager clamps it: stop_loss_bb 50-300, stop_win_bb 100-1000,
        bluff_budget 0-1.5."""
        return json.dumps({"received": True})

    # ---------------------------------------------------------------- recover
    @tool
    def list_screen_buttons() -> str:
        """Buttons visible on the table page right now."""
        lister = getattr(ctx.env, "list_buttons", None)
        return json.dumps({"buttons": lister() if lister else []})

    @tool
    def click_control(name: str) -> str:
        """Press an allow-listed table button (fold, check, call, next_hand, dismiss, sit_in)."""
        if name not in SAFE_CONTROLS:
            return json.dumps({"ok": False, "error": f"{name} is not allowed"})
        clicker = getattr(ctx.env, "click_named", None)
        ok = clicker(name) if clicker else (ctx.env.next_hand() if name == "next_hand" else False)
        return json.dumps({"ok": bool(ok)})

    @tool
    def wait_seconds(seconds: float = 1.0) -> str:
        """Wait for the table to update."""
        ctx.env.wait(max(0.0, min(5.0, float(seconds))))
        return json.dumps({"ok": True})

    decision = [compare_options, opponent_profile, bluff_analysis, hand_strength, risk_check, submit_decision]
    return {
        "decision": decision,
        "decision_full": decision[:-1] + [calculate_equity, pot_odds, estimate_range, board_texture, bet_sizing,
                                          recall_bluff_history, table_state, outs_and_draws, submit_decision],
        "plan": [past_sessions, all_opponent_profiles, run_quick_simulation, submit_plan],
        "review": [session_stats, all_opponent_profiles, recall_bluff_history],
        "recover": [list_screen_buttons, click_control, wait_seconds],
    }
