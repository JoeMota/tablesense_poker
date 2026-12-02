"""The poker agent as a LangGraph state machine.

    START -> plan_session -> perceive -> (router)
        our_turn   -> decide -> [judge: SLM + tools, only when flagged] -> act -> perceive
        hand_over  -> record_hand (opponent model, memory, risk) -> next_hand -> perceive
        idle       -> next_hand -> perceive
        waiting    -> wait -> perceive
        unknown / repeated action failure -> recover [SLM + allow-listed click tools] -> perceive
        stop (stop-loss, stop-win, hand limit, busted) -> review [SLM + memory tools] -> END

Every hand: code computes equity vs opponent ranges, pot odds, opponent stats and the bluff analysis,
and proposes an action. The SLM is consulted on flagged spots (close calls, bluff spots, big pots,
thin reads); its answer is validated against the legal options and clamped by the risk manager.
"""
from __future__ import annotations

import time
from typing import Any, Dict, Optional, TypedDict

from langgraph.graph import END, START, StateGraph

from .context import AgentContext
from .llm import build_tool_agent, normalize_submission, run_tool_agent
from .risk import SessionPlan
from .simulator import learn_from_hand
from .strategy import Decision, option_evs
from .tools import build_tools

VALID = {"fold", "check", "call", "bet", "raise"}


class AgentState(TypedDict, total=False):
    phase: str
    hands_played: int
    max_hands: int
    recorded_hand: int
    failures: int
    stop_reason: Optional[str]
    hand_bluffed: bool
    review: str
    waits: int




def bluff_veto(kind, code_decision, tool_calls):
    """Return a reason to veto a model bluff, or "" to allow it.

    The model may turn a fold/check/call into a bet or raise with weak equity only when the bluff engine
    (bluff_analysis) recommended a bluff in this spot."""
    if kind not in ("bluff", "semi-bluff") or code_decision.action in ("bet", "raise"):
        return ""
    for c in tool_calls:
        if c.get("name") == "bluff_analysis":
            res = str(c.get("result", ""))
            if '"recommend": true' in res:
                return ""
            m = res.split('"reasons": [', 1)
            why = m[1].split('"')[1] if len(m) > 1 and '"' in m[1] else "not recommended"
            return f"bluff_analysis rejects a bluff here ({why})"
    return "the model did not check bluff_analysis before bluffing"

def _caption(env, line1, line2, line3="", color="#263238"):
    """On-screen caption for screen recordings (only environments that support it)."""
    fn = getattr(env, "show_caption", None)
    if fn:
        try:
            fn(line1, line2, line3, color)
        except Exception:
            pass

def code_option_key(d: Decision, options: Dict) -> str:
    if d.action in ("fold", "check", "call"):
        return d.action
    best, gap = None, None
    for k, v in options.items():
        if isinstance(v, dict):
            g = abs(v["to"] - (d.to or 0))
            if gap is None or g < gap:
                best, gap = k, g
    return best or d.action


def build_agent_graph(ctx: AgentContext, llm=None, plan_with_llm: bool = True, prompt: str = "v2",
                      judge_all: bool = False, poll_s: float = 0.0):
    tools = build_tools(ctx)
    agents: Dict[str, Any] = {}
    if llm is not None:
        dec_tools = tools["decision"] if prompt == "v2" else tools["decision_full"]
        agents = {
            "decision": build_tool_agent(llm, dec_tools, "submit_decision", max_steps=6),
            "plan": build_tool_agent(llm, tools["plan"], "submit_plan", max_steps=4),
            "recover": build_tool_agent(llm, tools["recover"], None, max_steps=4),
            "review": build_tool_agent(llm, tools["review"], None, max_steps=4),
        }
    env, brain, mem = ctx.env, ctx.brain, ctx.memory
    risk = brain.risk

    # ------------------------------------------------------------------ nodes
    def plan_session(state: AgentState):
        obs = env.observe()
        for _ in range(30):                      # e.g. a public site still showing a menu or an ad break
            if obs.get("seats"):
                break
            if hasattr(env, "_enter_table"):
                env._enter_table()
            env.wait(1.0)
            obs = env.observe()
        ctx.obs = obs
        if not obs.get("seats"):
            if hasattr(env, "debug_dump"):
                env.debug_dump("no_table")
            ctx.emit("stop", reason="could not reach the table", env_log=getattr(env, "log", [])[-20:])
            return {"hands_played": 0, "failures": 0, "recorded_hand": -1, "waits": 0,
                    "stop_reason": "could not reach the table"}
        me = obs["seats"][obs["hero_seat"]]
        stack = me["stack"] + me["committed"]
        risk.start_stack = risk.stack = stack
        risk.bb = obs["bb"]
        brain.model.hero = obs["hero_name"]
        known = mem.load_opponents()
        if known:
            brain.model.load(known)
        default = risk.plan.to_dict()
        source, why = "default", "no model"
        if "plan" in agents and plan_with_llm:
            r = run_tool_agent(agents["plan"], "plan", {"stack": stack, "bb": obs["bb"], "default_plan": default,
                                                        "max_hands": state.get("max_hands")}, "submit_plan")
            if r["ok"]:
                sub = r.get("submitted") or {}
                clean = {}
                for k, v in sub.items():           # small models sometimes send numbers as strings ("150")
                    if k in SessionPlan.__dataclass_fields__:
                        try:
                            clean[k] = type(default[k])(float(v)) if isinstance(default[k], (int, float)) else v
                        except (TypeError, ValueError):
                            pass
                p = SessionPlan(**{**default, **clean})
                p.stop_loss_bb = int(max(50, min(300, p.stop_loss_bb)))
                p.stop_win_bb = int(max(100, min(1000, p.stop_win_bb)))
                p.bluff_budget = float(max(0.0, min(1.5, p.bluff_budget)))
                risk.plan = p
                source, why = "slm", sub.get("why", "")
            else:
                source, why = "fallback", r.get("error", "no submit")
            ctx.emit("plan_agent", tool_calls=r["tool_calls"], latency_ms=r["latency_ms"])
        if state.get("max_hands"):
            risk.plan.max_hands = state["max_hands"]
        mem.start_session(env.name, ctx.model_name, risk.plan.to_dict(), stack)
        ctx.emit("plan", source=source, why=why, plan=risk.plan.to_dict(), known_opponents=len(known))
        return {"hands_played": 0, "failures": 0, "recorded_hand": -1, "stop_reason": None, "waits": 0}

    def perceive(state: AgentState):
        obs = env.observe()
        ctx.obs = obs
        return {"phase": obs.get("phase", "unknown")}

    def router(state: AgentState) -> str:
        if state.get("stop_reason"):
            return "review"
        ph = ctx.obs.get("phase")
        if ph == "our_turn":
            return "decide"
        if ph == "hand_over":
            return "record_hand" if state.get("recorded_hand") != ctx.obs["hand_id"] else "next_hand"
        if ph == "idle":
            return "next_hand"
        if ph == "waiting":
            return "wait" if state.get("waits", 0) < 200 else "recover"
        return "recover"

    def wait(state: AgentState):
        env.wait(poll_s)
        return {"waits": state.get("waits", 0) + 1}

    def decide(state: AgentState):
        obs = ctx.obs
        t_start = time.time()
        d, f = brain.decide(obs)
        code_ms = round((time.time() - t_start) * 1000)
        try:
            all_opts = option_evs(f, brain)["options"]
        except Exception as e:  # never let logging break play
            all_opts = {"error": repr(e)[:120]}
        ctx.facts = f
        legal = obs["legal"]
        code = Decision(**d.to_dict())
        final, detail = d, {}
        triggers = list(d.flags) or (["judge_all"] if judge_all else [])
        if triggers and "decision" in agents:
            opts = option_evs(f, brain)["options"]
            obs["_code_choice"] = {"action": d.action, "to": d.to, "reason": d.reason}
            state_in = {"hand": f["hand"], "hole": f["hole"], "board": f["board"], "street": f["street"],
                        "position": f["position"], "pot": f["pot"], "to_call": f["to_call"],
                        "equity": f["equity"], "required_equity": f["pot_odds"]["required_equity"],
                        "made_hand": f["made_hand"]["detail"],
                        "opponents": [{k: o[k] for k in ("name", "style", "hands_seen", "preflop_action")}
                                      for o in f["opponents"]],
                        "allowed": [a for a in ("fold", "check", "call") if legal.get(a)] +
                                   ([legal["raise_kind"]] if legal.get("can_raise") else []),
                        "min_to": legal.get("min_to"), "max_to": legal.get("max_to"),
                        "code_choice": {"action": d.action, "to": d.to, "option_key": code_option_key(d, opts),
                                        "reason": d.reason}, "triggers": triggers}
            _caption(env, f"Hand {obs['hand_id']} {obs['street']}: {' '.join(f['hole'])} on {' '.join(f['board']) or '-'}",
                     f"Close call flagged ({'; '.join(d.flags)[:90]}). Code would {d.action}{' to ' + str(d.to) if d.to else ''}.",
                     "Asking Qwen 2.5 3B with tools (compare_options, bluff_analysis, opponent_profile) ...", "#b26a00")
            r = run_tool_agent(agents["decision"], "decision", state_in, "submit_decision",
                               system_key="decision" if prompt == "v2" else "decision_v1")
            sub = r.get("submitted") or {}
            ns = normalize_submission(sub, legal, opts)
            act = ns["action"]
            if ns["amount"] is not None:
                sub["amount"] = ns["amount"]
            legal_ok = (act == "fold" and legal.get("fold")) or (act == "check" and legal.get("check")) or \
                       (act == "call" and legal.get("to_call")) or (act in ("bet", "raise") and legal.get("can_raise"))
            if r["ok"] and act in VALID and legal_ok:
                amt = None
                if act in ("bet", "raise"):
                    try:
                        amt = int(float(sub.get("amount") or legal["min_to"]))
                    except (TypeError, ValueError):
                        amt = legal["min_to"]
                    amt = max(legal["min_to"], min(legal["max_to"], amt))
                kind = d.kind if act == d.action else ("bluff" if act in ("bet", "raise") and f["equity"] < 0.45
                                                       else "value" if act in ("bet", "raise") else "standard")
                final = Decision(act, amt, sub.get("why", ""), kind, d.flags, d.ev, "slm")
                veto = bluff_veto(kind, d, r.get("tool_calls") or [])
                if veto:
                    # Seen in the second Cloud Shell run: once its answers were accepted, Qwen took the highest
                    # compare_options EV every time, including bluff raises the bluff engine had rejected
                    # (3 of 3 overrides, all lost). A small model may not turn a passive move into a bluff
                    # unless bluff_analysis agrees.
                    final = Decision(d.action, d.to, d.reason + f" [model's {act} vetoed: {veto}]", d.kind, d.flags,
                                     d.ev, "slm-vetoed")
                    brain.stats["slm_vetoes"] = brain.stats.get("slm_vetoes", 0) + 1
                elif act != d.action:
                    brain.stats["slm_overrides"] += 1
            else:
                final = Decision(d.action, d.to, d.reason, d.kind, d.flags, d.ev, "slm-fallback")
            brain.stats["slm_decisions"] += 1
            detail = {"tool_calls": r["tool_calls"], "latency_ms": r["latency_ms"], "slm_error": r.get("error"),
                      "llm_steps": r.get("llm_steps", 0), "steps": r.get("steps", []),
                      "tokens_in": r.get("tokens_in", 0), "tokens_out": r.get("tokens_out", 0),
                      "slm_submitted": r.get("submitted"), "slm_text": r.get("text"),
                      "slm_normalized": ns.get("normalized") if r.get("submitted") else None,
                      "options": {k: v for k, v in opts.items()}}
        chk = risk.check(final.action, final.to, legal, final.ev, f["made_hand"]["bucket"], final.kind)
        if not chk["ok"]:
            kind = final.kind if chk["action"] == final.action else "standard"
            final = Decision(chk["action"], chk["to"], final.reason + f" [risk: {chk['note']}]", kind,
                             final.flags, final.ev, final.source + "+risk")
        else:
            final.action, final.to = chk["action"], chk["to"]
        brain.record_action(final)
        bluffed = state.get("hand_bluffed", False) or final.kind in ("bluff", "semi-bluff", "preflop-bluff")
        mem.log_decision(obs["hand_id"], obs["street"], f["hole"], f["board"], final.action, final.to, final.kind,
                         final.source, f["equity"], f["pot_odds"]["required_equity"], final.reason, final.flags)
        _src = {"code": "code fast path", "slm": "SMALL MODEL decided", "slm-fallback": "model answer invalid -> code", "slm-vetoed": "model bluff VETOED -> code"}.get(
            final.source.split("+")[0], final.source)
        _tools = ""
        if detail.get("tool_calls"):
            _tools = " | tools: " + " > ".join(c["name"] for c in detail["tool_calls"]) + f" ({detail.get('latency_ms', 0) / 1000:.0f} s)"
        _caption(env, f"Hand {obs['hand_id']} {obs['street']}: {' '.join(f['hole'])} on {' '.join(f['board']) or '-'}"
                 f" | equity {f['equity']:.0%} vs needed {f['pot_odds']['required_equity']:.0%}",
                 f"{final.action.upper()}{' to ' + str(final.to) if final.to else ''} [{final.kind}] - {_src}{_tools}",
                 (final.reason or "")[:170], "#1b5e20" if final.source.startswith("slm") else "#263238")
        t_act = time.time()
        ok = env.act(final.action, final.to)
        act_ms = round((time.time() - t_act) * 1000)
        ctx.emit("decision", hand_id=obs["hand_id"], street=obs["street"], hole=f["hole"], board=f["board"],
                 position=f["position"], pot=f["pot"], to_call=f["to_call"], equity=f["equity"],
                 required=f["pot_odds"]["required_equity"], made=f["made_hand"]["detail"],
                 opponents=[_brief(o) for o in f["opponents"]],
                 code={"action": code.action, "to": code.to, "kind": code.kind, "reason": code.reason},
                 final={"action": final.action, "to": final.to, "kind": final.kind, "why": final.reason},
                 source=final.source, flags=final.flags,
                 bluff={k: f["bluff"].get(k) for k in ("recommend", "kind", "fold_equity", "ev_bluff", "ev_check",
                                                       "size_frac")} if f.get("bluff") else None,
                 clicked=ok, code_ms=code_ms, act_ms=act_ms, decide_ms=round((t_act - t_start) * 1000),
                 legal={k: legal.get(k) for k in ("fold", "check", "call", "to_call", "can_raise", "raise_kind",
                                                   "min_to", "max_to")},
                 stack=obs["seats"][obs["hero_seat"]]["stack"], n_active=len(f["opponents"]),
                 agreed=(final.action == code.action),
                 risk_check={k: chk.get(k) for k in ("ok", "action", "to", "note")},
                 option_evs=all_opts,
                 target=_target(f, final),
                 code_tools=_code_tools(f),
                 bluff_full=_bluff_full(f.get("bluff")), **detail)
        fails = 0 if ok else state.get("failures", 0) + 1
        return {"failures": fails, "hand_bluffed": bluffed, "waits": 0,
                "stop_reason": "action failed repeatedly" if fails >= 4 else None}

    def record_hand(state: AgentState):
        obs = ctx.obs
        res = obs.get("results") or {}
        hero = obs["hero_seat"]
        net = int((res.get("net") or {}).get(hero, 0))
        learn_from_hand(brain.model, obs)
        me = obs["seats"][hero]
        risk.on_hand_end(me["stack"], net)
        mem.log_hand(obs["hand_id"], obs["hero_hole"], obs["board"], me.get("position", ""), net,
                     bool(res.get("showdown")), bool(state.get("hand_bluffed")), obs["history"])
        if state.get("hand_bluffed"):
            if net > 0 and not res.get("showdown"):
                brain.ledger.bluffs_won += 1
            elif res.get("showdown"):
                brain.ledger.bluffs_called += 1
        shown = {v.get("name"): " ".join(v.get("hole", [])) + f" ({v.get('class')})"
                 for v in (res.get("shown") or {}).values()}
        ctx.emit("hand", hand_id=obs["hand_id"], hole=obs["hero_hole"], board=obs["board"], net=net,
                 position=me.get("position", ""), history=obs.get("history"),
                 bluff_ledger={"won": brain.ledger.bluffs_won, "called": brain.ledger.bluffs_called},
                 stack=me["stack"], showdown=bool(res.get("showdown")), shown=shown,
                 bluffed=bool(state.get("hand_bluffed")), net_bb=round(risk.net_bb, 1))
        if obs["hand_id"] % 10 == 0:
            mem.save_opponents(brain.model.dump())
        return {"recorded_hand": obs["hand_id"], "hands_played": state.get("hands_played", 0) + 1,
                "hand_bluffed": False}

    def next_hand(state: AgentState):
        me = ctx.obs["seats"][ctx.obs["hero_seat"]]
        why = risk.should_stop(me["stack"])
        if state.get("max_hands") and state.get("hands_played", 0) >= state["max_hands"]:
            why = why or f"hand limit {state['max_hands']} reached"
        if why:
            ctx.emit("stop", reason=why)
            return {"stop_reason": why}
        ok = env.next_hand()
        if not ok:
            return {"failures": state.get("failures", 0) + 1,
                    "stop_reason": "could not start a new hand" if state.get("failures", 0) >= 3 else None}
        return {"failures": 0, "waits": 0}

    def recover(state: AgentState):
        detail = {}
        if "recover" in agents:
            r = run_tool_agent(agents["recover"], "recover", {"phase": ctx.obs.get("phase")}, None)
            detail = {"tool_calls": r["tool_calls"], "latency_ms": r["latency_ms"]}
        else:
            env.wait(1.0)
        ctx.emit("recover", phase=ctx.obs.get("phase"), **detail)
        n = state.get("failures", 0) + 1
        return {"failures": n, "waits": 0, "stop_reason": "unrecoverable screen" if n >= 6 else None}

    def review(state: AgentState):
        if not (ctx.obs or {}).get("seats"):
            ctx.emit("review", text="", stats={}, brain=brain.stats, ledger=brain.ledger.to_dict(), opponents=[])
            return {"review": ""}
        text = ""
        if "review" in agents:
            r = run_tool_agent(agents["review"], "review", {"hands": state.get("hands_played")}, None)
            text = r.get("text") or ""
            ctx.emit("review_agent", tool_calls=r["tool_calls"], latency_ms=r["latency_ms"])
        stats = mem.session_stats()
        me = ctx.obs["seats"][ctx.obs["hero_seat"]]
        mem.save_opponents(brain.model.dump())
        mem.end_session(me["stack"], state.get("hands_played", 0), state.get("stop_reason") or "", text)
        ctx.emit("review", text=text, stats=stats, brain=brain.stats, ledger=brain.ledger.to_dict(),
                 opponents=[s.summary() for s in brain.model.stats.values()])
        return {"review": text}

    g = StateGraph(AgentState)
    for name, fn in [("plan_session", plan_session), ("perceive", perceive), ("decide", decide), ("wait", wait),
                     ("record_hand", record_hand), ("next_hand", next_hand), ("recover", recover),
                     ("review", review)]:
        g.add_node(name, fn)
    g.add_edge(START, "plan_session")
    g.add_edge("plan_session", "perceive")
    g.add_conditional_edges("perceive", router, {"decide": "decide", "record_hand": "record_hand",
                                                 "next_hand": "next_hand", "wait": "wait", "recover": "recover",
                                                 "review": "review"})
    for n in ("decide", "wait", "record_hand", "next_hand", "recover"):
        g.add_edge(n, "perceive")
    g.add_edge("review", END)
    return g.compile()


def _target(f: Dict, d) -> Dict:
    """Who a bet/raise/bluff is aimed at: the live opponent(s) and their read at the time."""
    opps = f.get("opponents") or []
    if d.action not in ("bet", "raise"):
        return {}
    return {"n": len(opps), "names": [o["name"] for o in opps],
            "styles": [o.get("style") for o in opps],
            "fold_to_bet": [o.get("fold_to_bet") for o in opps],
            "primary": opps[0]["name"] if len(opps) == 1 else "multiway"}


def _code_tools(f: Dict) -> Dict:
    """Outputs of the calculators the fast path ran for this decision (the same functions the model's tools call)."""
    eqd = f.get("equity_detail") or {}
    return {
        "calculate_equity": {"equity": f.get("equity"), "trials": eqd.get("trials")},
        "pot_odds": f.get("pot_odds"),
        "hand_strength": {"made": (f.get("made_hand") or {}).get("detail"), "bucket": (f.get("made_hand") or {}).get("bucket"),
                          "preflop_percentile": f.get("preflop_percentile")},
        "outs_and_draws": {k: (f.get("outs") or {}).get(k) for k in ("outs", "draws", "hit_by_river")},
        "board_texture": f.get("texture"),
        "estimate_range": [{"name": o["name"], "range_pct": o.get("range_pct"), "why": o.get("range_why"),
                            "sample": o.get("range_sample")} for o in f.get("opponents") or []],
        "opponent_profile": [{k: o.get(k) for k in ("name", "style", "hands_seen", "vpip", "pfr", "af", "fold_to_bet",
                                                     "calls_vs_us")} for o in f.get("opponents") or []],
        "spr": f.get("spr"), "blockers": f.get("blockers"), "hero_is_aggressor": f.get("hero_is_aggressor"),
    }


def _bluff_full(b) -> Dict:
    if not b:
        return None
    return {k: v for k, v in b.items() if not callable(v)}


def _brief(o: Dict) -> Dict:
    return {k: o[k] for k in ("name", "style", "hands_seen", "vpip", "pfr", "fold_to_bet", "preflop_action",
                              "range_pct")}
