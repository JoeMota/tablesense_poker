"""SLM judgment benchmark on flagged poker spots.

Collects N spots the fast path flags (close calls, bluff spots, big pots) from seeded simulations,
then asks the decision sub-agent (same LangGraph tool loop the live agent uses) for each one and
measures: valid answers, whether it followed the procedure (called compare_options first), agreement
with the best-EV option from compare_options, agreement with the code, EV regret, and latency.

    python scripts/benchmark_slm.py --llm fake --n 40
    python scripts/benchmark_slm.py --llm ollama --model qwen2.5:3b --n 40 --prompt v2
    python scripts/benchmark_slm.py --llm ollama --model llama3.2:3b --n 40 --prompt v1
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from pkagent.context import AgentContext
from pkagent.env import SimTableEnv
from pkagent.graph import code_option_key
from pkagent.llm import normalize_submission, DEFAULT_MODEL, build_tool_agent, get_chat_model, ollama_ready, run_tool_agent
from pkagent.memory import Memory
from pkagent.opponents import OpponentModel
from pkagent.risk import RiskManager, SessionPlan
from pkagent.simulator import learn_from_hand
from pkagent.strategy import Brain, option_evs
from pkagent.tools import build_tools


def collect_spots(n, seed=7, trials=600, warmup=150):
    """Play code-only; after a warm-up (so opponent reads exist) keep flagged spots with their context."""
    env = SimTableEnv(seed=seed)
    brain = Brain(OpponentModel("Hero"), RiskManager(2000, 20, SessionPlan(max_hands=10 ** 9, stop_loss_bb=10 ** 9,
                                                                            stop_win_bb=10 ** 9)), trials=trials, seed=seed)
    spots, h = [], 0
    while len(spots) < n and h < 5000:
        if env.table.seats[0].stack < 800:
            env.table.seats[0].stack = 2000
        env.next_hand()
        h += 1
        while True:
            obs = env.observe()
            if obs["phase"] != "our_turn":
                break
            d, f = brain.decide(obs)
            if d.flags and h > warmup and len(spots) < n:
                spots.append({"obs": json.loads(json.dumps(obs)), "decision": d.to_dict(),
                              "model_snapshot": brain.model.dump()})
            env.act(d.action, d.to)
        learn_from_hand(brain.model, env.observe())
    return spots


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--llm", choices=["ollama", "fake"], default="fake")
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--prompt", choices=["v1", "v2"], default="v2")
    ap.add_argument("--n", type=int, default=40)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    if a.llm == "ollama" and not ollama_ready(a.model):
        print(f"Ollama model {a.model} not available"); sys.exit(2)
    llm = get_chat_model(a.llm, a.model)
    spots = collect_spots(a.n)
    rows = []
    for i, s in enumerate(spots):
        model = OpponentModel("Hero")
        model.load(s["model_snapshot"])
        brain = Brain(model, RiskManager(2000, 20), trials=600, seed=i)
        ctx = AgentContext(env=None, brain=brain, memory=Memory(":memory:"), model_name=a.model)
        obs = s["obs"]
        d, f = brain.decide(obs)
        ctx.obs, ctx.facts = obs, f
        tools = build_tools(ctx)
        agent = build_tool_agent(llm, tools["decision"] if a.prompt == "v2" else tools["decision_full"],
                                 "submit_decision")
        ev = option_evs(f, brain)
        opts = ev["options"]
        flat = {k: (v if isinstance(v, (int, float)) else v["ev"]) for k, v in opts.items()}
        legal = obs["legal"]
        state_in = {"hand": f["hand"], "hole": f["hole"], "board": f["board"], "street": f["street"], "pot": f["pot"],
                    "to_call": f["to_call"], "equity": f["equity"], "required_equity": f["pot_odds"]["required_equity"],
                    "allowed": [x for x in ("fold", "check", "call") if legal.get(x)] +
                               ([legal["raise_kind"]] if legal.get("can_raise") else []),
                    "min_to": legal.get("min_to"), "max_to": legal.get("max_to"),
                    "opponents": [{k: o[k] for k in ("name", "style", "hands_seen")} for o in f["opponents"]],
                    "code_choice": {"action": d.action, "to": d.to, "option_key": code_option_key(d, opts)},
                    "triggers": d.flags}
        r = run_tool_agent(agent, "decision", state_in, "submit_decision",
                           system_key="decision" if a.prompt == "v2" else "decision_v1")
        sub = r.get("submitted") or {}
        ns = normalize_submission(sub, legal, opts)
        act = ns["action"]
        if ns["amount"] is not None:
            sub = {**sub, "amount": ns["amount"]}
        valid = r["ok"] and act in state_in["allowed"] + (["bet", "raise"] if legal.get("can_raise") else [])
        # map the answer to the nearest option to score its EV
        if act in ("fold", "check", "call"):
            key = act
        elif act in ("bet", "raise"):
            amt = sub.get("amount") or legal.get("min_to")
            try:
                amt = float(amt)
            except (TypeError, ValueError):
                amt = legal.get("min_to")
            key = min((k for k, v in opts.items() if isinstance(v, dict)), key=lambda k: abs(opts[k]["to"] - amt),
                      default=None)
        else:
            key = None
        code_key = code_option_key(d, opts)
        pick = key if valid and key in flat else code_key
        rows.append({"spot": i, "street": f["street"], "hand": f["hand"], "board": f["board"], "flags": d.flags,
                     "valid": bool(valid), "followed_procedure": bool(r["tool_calls"]) and
                     r["tool_calls"][0]["name"] == "compare_options",
                     "picked": pick, "best": ev["best"], "code": code_key,
                     "regret_chips": round(flat[ev["best"]] - flat.get(pick, flat[code_key]), 2),
                     "code_regret_chips": round(flat[ev["best"]] - flat.get(code_key, 0), 2),
                     "latency_ms": r["latency_ms"], "tool_calls": [c["name"] for c in r["tool_calls"]],
                     "why": sub.get("why")})
        print(f"[{i + 1}/{len(spots)}] {f['street']:7s} {f['hand']:4s} code={code_key:14s} model={str(key):14s} "
              f"best={ev['best']:14s} {r['latency_ms']} ms", flush=True)
    n = len(rows)
    summary = {
        "llm": a.llm, "model": a.model if a.llm == "ollama" else "scripted", "prompt": a.prompt, "spots": n,
        "valid_pct": round(100 * sum(r["valid"] for r in rows) / n, 1),
        "followed_procedure_pct": round(100 * sum(r["followed_procedure"] for r in rows) / n, 1),
        "picks_best_ev_pct": round(100 * sum(r["picked"] == r["best"] for r in rows) / n, 1),
        "code_picks_best_ev_pct": round(100 * sum(r["code"] == r["best"] for r in rows) / n, 1),
        "avg_regret_chips": round(statistics.mean(r["regret_chips"] for r in rows), 2),
        "code_avg_regret_chips": round(statistics.mean(r["code_regret_chips"] for r in rows), 2),
        "median_latency_ms": statistics.median(r["latency_ms"] for r in rows),
    }
    out = a.out or f"results/slm_benchmark_{summary['model'].replace(':', '_')}_{a.prompt}.json"
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w") as fh:
        json.dump({"summary": summary, "rows": rows}, fh, indent=2)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
