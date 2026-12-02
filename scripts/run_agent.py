"""Run the poker agent against the simulated table or the self-hosted web table in a real browser.

    python scripts/run_agent.py --env sim --llm fake --hands 200
    python scripts/run_agent.py --env sim --llm ollama --model qwen2.5:3b --hands 100
    python scripts/run_agent.py --env browser --llm ollama --hands 50          # starts the web table + Chromium
    python scripts/run_agent.py --env browser --url http://127.0.0.1:8765 ...  # table already running
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import platform
import time
from collections import Counter

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from pkagent.context import AgentContext
from pkagent.env import SimTableEnv
from pkagent.graph import build_agent_graph
from pkagent.llm import DEFAULT_MODEL, get_chat_model, ollama_ready
from pkagent.memory import Memory
from pkagent.opponents import OpponentModel
from pkagent.risk import RiskManager, SessionPlan
from pkagent.strategy import Brain


def _versions():
    out = {}
    for mod in ("langgraph", "langchain_core", "langchain_ollama", "playwright", "eval7", "treys"):
        try:
            from importlib.metadata import version
            out[mod] = version(mod.replace("_", "-"))
        except Exception:
            pass
    return out


def _pct(xs, q):
    xs = sorted(x for x in xs if x is not None)
    return xs[min(len(xs) - 1, int(q * len(xs)))] if xs else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--env", choices=["sim", "browser", "247"], default="sim",
                    help="sim: in-process table; browser: self-hosted web table; 247: the public 247freepoker.com")
    ap.add_argument("--level", default="Medium", help="247freepoker level (Easy / Medium / Hard)")
    ap.add_argument("--llm", choices=["ollama", "fake", "none"], default="ollama")
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--prompt", choices=["v1", "v2"], default="v2")
    ap.add_argument("--hands", type=int, default=100)
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--trials", type=int, default=1500, help="Monte Carlo trials per equity estimate")
    ap.add_argument("--headless", action="store_true")
    ap.add_argument("--url", default=None, help="web table URL (default: start a local one)")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--min-action-delay", type=float, default=0.6, help="seconds between browser clicks")
    ap.add_argument("--chrome", default=None, help="path to a Chrome/Chromium binary (optional)")
    ap.add_argument("--no-plan-llm", action="store_true")
    ap.add_argument("--no-bluff", action="store_true", help="switch off the bluff engine (ablation)")
    ap.add_argument("--fresh-memory", action="store_true", help="ignore opponent profiles from earlier sessions")
    ap.add_argument("--memory", default="results/agent_memory.sqlite")
    ap.add_argument("--outdir", default="results/runs")
    a = ap.parse_args()

    os.makedirs(a.outdir, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    tag = f"{a.env}-{a.llm}" + ("-nobluff" if a.no_bluff else "")
    trace = os.path.join(a.outdir, f"{tag}-{stamp}.jsonl")

    if a.llm == "ollama" and not ollama_ready(a.model):
        print(f"[!] Ollama model '{a.model}' not found. Start Ollama and run: ollama pull {a.model}\n"
              f"    (or use --llm fake / --llm none)")
        sys.exit(2)
    llm = get_chat_model(a.llm, a.model)

    server = None
    if a.env == "sim":
        env = SimTableEnv(seed=a.seed)
        poll = 0.0
    elif a.env == "247":
        from pkagent.browser.env247poker import Site247PokerEnv
        env = Site247PokerEnv(headless=a.headless, min_action_delay=max(0.8, a.min_action_delay), chrome=a.chrome,
                              level=a.level, screenshot_dir=trace.replace(".jsonl", "-screens"))
        env.start()
        poll = 0.3
    else:
        from pkagent.browser.env_web import WebTableEnv
        url = a.url
        if not url:
            from pkagent.server.table_server import start_server_thread
            server = start_server_thread(port=a.port, seed=a.seed)
            url = f"http://127.0.0.1:{a.port}"
        env = WebTableEnv(url, headless=a.headless, min_action_delay=a.min_action_delay, chrome=a.chrome,
                          screenshot_dir=trace.replace(".jsonl", "-screens"))
        env.start()
        poll = 0.25

    mem_path = a.memory
    if a.fresh_memory and os.path.exists(mem_path):
        mem_path = mem_path.replace(".sqlite", f"-{stamp}.sqlite")
    memory = Memory(mem_path)
    brain = Brain(OpponentModel(), RiskManager(2000, 20, SessionPlan(max_hands=a.hands)), trials=a.trials,
                  seed=a.seed, use_bluffs=not a.no_bluff)
    ctx = AgentContext(env=env, brain=brain, memory=memory,
                       model_name=a.model if a.llm == "ollama" else a.llm, trace_path=trace)
    graph = build_agent_graph(ctx, llm, plan_with_llm=not a.no_plan_llm, prompt=a.prompt, poll_s=poll)
    ctx.emit("session_start", run_id=os.path.basename(trace).replace(".jsonl", ""), config=vars(a),
             host=platform.node(), platform=platform.platform(), python=platform.python_version(),
             cpus=os.cpu_count(), versions=_versions(), ollama_host=os.environ.get("OLLAMA_HOST"))
    t0 = time.time()
    try:
        final = graph.invoke({"max_hands": a.hands}, config={"recursion_limit": 100000})
    finally:
        env.close()
        if server:
            server.shutdown()
    wall = time.time() - t0
    hands = [e for e in ctx.trace if e["event"] == "hand"]
    decs = [e for e in ctx.trace if e["event"] == "decision"]
    net = sum(h["net"] for h in hands)
    summary = {
        "env": a.env, "llm": a.llm, "model": ctx.model_name, "prompt": a.prompt, "bluff_engine": not a.no_bluff,
        "hands": len(hands), "net_chips": net, "bb_per_100": round(net / (2 if a.env == "247" else 20) / max(1, len(hands)) * 100, 1),
        "stop_reason": final.get("stop_reason"), "decisions": len(decs),
        "flagged": sum(1 for d in decs if d["flags"]),
        "model_calls": sum(1 for d in decs if d["source"].startswith("slm")),
        "model_changed_code": sum(1 for d in decs if d["source"] == "slm" and d["final"]["action"] != d["code"]["action"]),
        "fallbacks": sum(1 for d in decs if "fallback" in d["source"]),
        "bluffs": sum(1 for d in decs if d["final"]["kind"] in ("bluff", "semi-bluff", "preflop-bluff")),
        "bluff_hands_won_no_showdown": sum(1 for h in hands if h["bluffed"] and h["net"] > 0 and not h["showdown"]),
        "median_model_latency_ms": sorted(d.get("latency_ms", 0) for d in decs if d.get("latency_ms"))[
            len([d for d in decs if d.get("latency_ms")]) // 2] if any(d.get("latency_ms") for d in decs) else 0,
        "wall_seconds": round(wall, 1), "review": final.get("review"), "trace": trace,
    }
    lat = [d.get("latency_ms") for d in decs if d["source"].startswith("slm")]
    summary.update({
        "run_id": os.path.basename(trace).replace(".jsonl", ""),
        "model_latency_ms": {"p50": _pct(lat, 0.5), "p90": _pct(lat, 0.9), "max": max(lat) if lat else 0},
        "code_decide_ms_p50": _pct([d.get("code_ms") for d in decs], 0.5),
        "tokens_in": sum(d.get("tokens_in", 0) for d in decs), "tokens_out": sum(d.get("tokens_out", 0) for d in decs),
        "tool_usage": dict(Counter(c["name"] for d in decs for c in d.get("tool_calls", []))),
        "agreement_rate": round(sum(1 for d in decs if d["source"].startswith("slm") and d.get("agreed")) /
                                max(1, len(lat)), 3),
        "failed_clicks": sum(1 for d in decs if not d.get("clicked", True)),
        "showdowns": sum(1 for h in hands if h["showdown"]),
        "hands_won": sum(1 for h in hands if h["net"] > 0),
        "final_stack": hands[-1]["stack"] if hands else None,
    })
    ctx.emit("session_end", **{k: v for k, v in summary.items() if k != "trace"})
    import csv
    row = {k: (json.dumps(v) if isinstance(v, (dict, list)) else v) for k, v in summary.items()}
    idx = os.path.join(a.outdir, "sessions.csv")
    new = not os.path.exists(idx)
    with open(idx, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(row.keys()), extrasaction="ignore")
        if new:
            w.writeheader()
        w.writerow(row)
    with open(trace.replace(".jsonl", "-summary.json"), "w") as f:
        json.dump(summary, f, indent=2)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
