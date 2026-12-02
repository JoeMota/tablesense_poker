"""Turn the JSONL traces from run_agent.py into flat CSV tables, charts and a Markdown report.

    python scripts/analyze_runs.py results/runs results/gcp/runs --out results/analysis

Outputs (in --out):
    sessions.csv     one row per run (env, model, hands, net, bb/100, latency, tokens, agreement ...)
    hands.csv        one row per hand (run, hand, hole, board, position, net, showdown, bluffed, stack)
    decisions.csv    one row per decision (equity, pot odds, code vs final action, source, latencies, tokens)
    tool_calls.csv   one row per tool call the small model made (run, hand, street, tool, args)
    llm_steps.csv    one row per model step (latency, tokens in/out, tools requested)
    report.md        summary tables + figure links
    *.png            bankroll curves, latency histogram, tool usage, decision sources
"""
from __future__ import annotations

import argparse
import csv
import glob
import json
import os
import statistics as st
from collections import Counter, defaultdict


def load(paths):
    runs = {}
    for p in paths:
        files = sorted(glob.glob(os.path.join(p, "*.jsonl"))) if os.path.isdir(p) else [p]
        for fn in files:
            rid = os.path.basename(fn).replace(".jsonl", "")
            ev = []
            with open(fn) as f:
                for line in f:
                    line = line.strip()
                    if line:
                        try:
                            ev.append(json.loads(line))
                        except json.JSONDecodeError:
                            pass
            summ = fn.replace(".jsonl", "-summary.json")
            runs[rid] = {"events": ev, "summary": json.load(open(summ)) if os.path.exists(summ) else {},
                         "path": fn}
    return runs


def write_csv(path, rows):
    if not rows:
        return
    keys = []
    for r in rows:
        for k in r:
            if k not in keys:
                keys.append(k)
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        for r in rows:
            w.writerow({k: (json.dumps(v) if isinstance(v, (dict, list)) else v) for k, v in r.items()})


def pct(xs, q):
    xs = sorted(x for x in xs if isinstance(x, (int, float)))
    return xs[min(len(xs) - 1, int(q * len(xs)))] if xs else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--out", default="results/analysis")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    runs = load(a.paths)

    sessions, hands, decisions, tools, steps = [], [], [], [], []
    raw_dec, hand_by = defaultdict(list), {}
    curves = {}
    for rid, r in runs.items():
        ev = r["events"]
        start = next((e for e in ev if e["event"] == "session_start"), {})
        cfg = start.get("config", {})
        env = cfg.get("env") or r["summary"].get("env") or rid.split("-")[0]
        bb = 2 if env == "247" else 20
        hs = [e for e in ev if e["event"] == "hand"]
        ds = [e for e in ev if e["event"] == "decision"]
        cum, c = [], 0
        for h in hs:
            c += h["net"]
            cum.append(c / bb)
            hands.append({"run": rid, "env": env, "hand_id": h["hand_id"], "hole": " ".join(h.get("hole", [])),
                          "board": " ".join(h.get("board", [])), "position": h.get("position"), "net": h["net"],
                          "net_bb": round(h["net"] / bb, 2), "stack": h.get("stack"), "showdown": h.get("showdown"),
                          "bluffed": h.get("bluffed"), "shown": h.get("shown")})
        curves[rid] = cum
        for h in hs:
            hand_by[(rid, h["hand_id"])] = h
        for d in ds:
            raw_dec[(rid, d["hand_id"])].append(d)
            decisions.append({
                "run": rid, "env": env, "hand_id": d["hand_id"], "street": d["street"],
                "hole": " ".join(d.get("hole", [])), "board": " ".join(d.get("board", [])),
                "position": d.get("position"), "pot": d.get("pot"), "to_call": d.get("to_call"),
                "equity": d.get("equity"), "required": d.get("required"), "made": d.get("made"),
                "n_opponents": d.get("n_active", len(d.get("opponents", []))),
                "flags": "|".join(d.get("flags", [])), "code_action": d["code"]["action"], "code_to": d["code"]["to"],
                "code_kind": d["code"]["kind"], "final_action": d["final"]["action"], "final_to": d["final"]["to"],
                "final_kind": d["final"]["kind"], "source": d["source"], "agreed": d.get("agreed"),
                "clicked": d.get("clicked"), "code_ms": d.get("code_ms"), "model_ms": d.get("latency_ms"),
                "act_ms": d.get("act_ms"), "llm_steps": d.get("llm_steps"), "tokens_in": d.get("tokens_in"),
                "tokens_out": d.get("tokens_out"), "slm_error": d.get("slm_error"),
                "why": d["final"].get("why"),
                "code_why": d["code"].get("reason"),
                "target": (d.get("target") or {}).get("primary"),
                "target_styles": "|".join(s_ or "" for s_ in (d.get("target") or {}).get("styles", [])),
                "fold_equity": (d.get("bluff_full") or d.get("bluff") or {}).get("fold_equity"),
                "bluff_ev": (d.get("bluff_full") or d.get("bluff") or {}).get("ev_bluff"),
                "check_ev": (d.get("bluff_full") or d.get("bluff") or {}).get("ev_check"),
                "model_tools": "|".join(c["name"] for c in d.get("tool_calls", [])),
                "risk_note": (d.get("risk_check") or {}).get("note"),
                "hand_net": (hand_by.get((rid, d["hand_id"])) or {}).get("net"),
                "hand_showdown": (hand_by.get((rid, d["hand_id"])) or {}).get("showdown")})
            for i, tc in enumerate(d.get("tool_calls", [])):
                tools.append({"run": rid, "hand_id": d["hand_id"], "street": d["street"], "order": i,
                              "tool": tc["name"], "args": tc.get("args"), "result": tc.get("result")})
            for i, s in enumerate(d.get("steps", [])):
                steps.append({"run": rid, "hand_id": d["hand_id"], "street": d["street"], "step": i,
                              "ms": s.get("ms"), "in_tok": s.get("in_tok"), "out_tok": s.get("out_tok"),
                              "tools": "|".join(s.get("tools", []))})
        model_ds = [d for d in ds if d["source"].startswith("slm")]
        lat = [d.get("latency_ms") for d in model_ds]
        net = sum(h["net"] for h in hs)
        sessions.append({
            "run": rid, "env": env, "llm": cfg.get("llm") or r["summary"].get("llm"),
            "model": cfg.get("model") if cfg.get("llm") == "ollama" else (cfg.get("llm") or r["summary"].get("model")),
            "prompt": cfg.get("prompt"), "bluff_engine": not cfg.get("no_bluff", False),
            "hands": len(hs), "net_chips": net, "net_bb": round(net / bb, 1),
            "bb_per_100": round(net / bb / max(1, len(hs)) * 100, 1),
            "decisions": len(ds), "model_calls": len(model_ds),
            "model_changed_action": sum(1 for d in model_ds if not d.get("agreed", True)),
            "fallbacks": sum(1 for d in ds if "fallback" in d["source"]),
            "risk_overrides": sum(1 for d in ds if "+risk" in d["source"]),
            "bluffs": sum(1 for d in ds if d["final"]["kind"] in ("bluff", "semi-bluff", "preflop-bluff")),
            "bluffs_won_no_showdown": sum(1 for h in hs if h.get("bluffed") and h["net"] > 0 and not h.get("showdown")),
            "showdowns": sum(1 for h in hs if h.get("showdown")),
            "failed_clicks": sum(1 for d in ds if d.get("clicked") is False),
            "model_ms_p50": pct(lat, 0.5), "model_ms_p90": pct(lat, 0.9),
            "code_ms_p50": pct([d.get("code_ms") for d in ds], 0.5),
            "tokens_in": sum(d.get("tokens_in") or 0 for d in ds),
            "tokens_out": sum(d.get("tokens_out") or 0 for d in ds),
            "stop_reason": next((e.get("reason") for e in ev if e["event"] == "stop"), r["summary"].get("stop_reason")),
            "wall_s": r["summary"].get("wall_seconds"),
        })

    write_csv(os.path.join(a.out, "sessions.csv"), sessions)
    write_csv(os.path.join(a.out, "hands.csv"), hands)
    write_csv(os.path.join(a.out, "decisions.csv"), decisions)
    write_csv(os.path.join(a.out, "tool_calls.csv"), tools)
    write_csv(os.path.join(a.out, "llm_steps.csv"), steps)

    figs = []
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        fig, ax = plt.subplots(figsize=(9, 5))
        for rid, cum in curves.items():
            if cum:
                ax.plot(range(1, len(cum) + 1), cum, label=rid, lw=1.4)
        ax.axhline(0, color="#888", lw=0.8)
        ax.set_xlabel("hand")
        ax.set_ylabel("cumulative result (big blinds)")
        ax.set_title("Bankroll by session")
        ax.legend(fontsize=7, loc="best")
        fig.tight_layout()
        fig.savefig(os.path.join(a.out, "bankroll.png"), dpi=130)
        figs.append(("Bankroll by session", "bankroll.png"))
        plt.close(fig)

        lat_by = defaultdict(list)
        for d in decisions:
            if d["source"].startswith("slm") and d["model_ms"]:
                lat_by[next(s["model"] for s in sessions if s["run"] == d["run"])].append(d["model_ms"] / 1000)
        if lat_by:
            fig, ax = plt.subplots(figsize=(8, 4.5))
            for m, xs in lat_by.items():
                ax.hist(xs, bins=30, alpha=0.6, label=f"{m} (n={len(xs)}, median {st.median(xs):.1f}s)")
            ax.set_xlabel("seconds per model-judged decision (whole ReAct loop)")
            ax.set_ylabel("decisions")
            ax.set_title("Small-model decision latency")
            ax.legend(fontsize=8)
            fig.tight_layout()
            fig.savefig(os.path.join(a.out, "latency.png"), dpi=130)
            figs.append(("Small-model decision latency", "latency.png"))
            plt.close(fig)

        tc = Counter(t["tool"] for t in tools)
        if tc:
            fig, ax = plt.subplots(figsize=(8, 4.5))
            names, vals = zip(*tc.most_common())
            ax.barh(names[::-1], vals[::-1], color="#4C78A8")
            ax.set_xlabel("calls")
            ax.set_title("Tools called by the small model")
            fig.tight_layout()
            fig.savefig(os.path.join(a.out, "tool_usage.png"), dpi=130)
            figs.append(("Tools called by the small model", "tool_usage.png"))
            plt.close(fig)

        src = Counter(d["source"] for d in decisions)
        if src:
            fig, ax = plt.subplots(figsize=(7, 4))
            names, vals = zip(*src.most_common())
            ax.bar(names, vals, color="#F58518")
            ax.set_ylabel("decisions")
            ax.set_title("Who made each decision")
            plt.setp(ax.get_xticklabels(), rotation=20, ha="right")
            fig.tight_layout()
            fig.savefig(os.path.join(a.out, "decision_sources.png"), dpi=130)
            figs.append(("Who made each decision", "decision_sources.png"))
            plt.close(fig)
    except ImportError:
        pass

    # ---- bets / raises / bluffs: when, why, against whom, and what happened
    bets = [d for d in decisions if d["final_action"] in ("bet", "raise")]
    def outcome(d):
        if d["hand_net"] is None:
            return "unknown"
        if d["hand_net"] > 0:
            return "won at showdown" if d["hand_showdown"] else "won, everyone folded"
        return "lost at showdown" if d["hand_showdown"] else "lost / gave up"
    for d in bets:
        d["outcome"] = outcome(d)
    write_csv(os.path.join(a.out, "bets_and_bluffs.csv"), bets)
    bb_of = {s_["run"]: (2 if s_["env"] == "247" else 20) for s_ in sessions}
    def table(key, title):
        g = defaultdict(list)
        for d in bets:
            g[key(d)].append(d)
        out = ["", f"## {title}", "", "| group | bets | won, all folded | won at showdown | lost | net of those hands (bb) |",
               "|---|---|---|---|---|---|"]
        seen = set()
        for k, xs in sorted(g.items(), key=lambda kv: -len(kv[1])):
            hs_ = {(x["run"], x["hand_id"]): x for x in xs}
            net = sum((x["hand_net"] or 0) / bb_of.get(x["run"], 20) for x in hs_.values())
            out.append(f"| {k} | {len(xs)} | {sum(x['outcome']=='won, everyone folded' for x in xs)} | "
                       f"{sum(x['outcome']=='won at showdown' for x in xs)} | "
                       f"{sum(x['outcome'].startswith('lost') for x in xs)} | {net:+.1f} |")
        return out
    extra = []
    if bets:
        extra += table(lambda d: d["final_kind"], "Bets and raises by kind (value, bluff, semi-bluff ...)")
        extra += table(lambda d: f"{d['street']} / {d['final_kind']}", "By street and kind")
        extra += table(lambda d: (d["target_styles"] if d["target_styles"] and "|" not in d["target_styles"]
                                  else f"multiway ({len(d['target_styles'].split('|'))} opponents)" if d["target_styles"] else "?"),
                       "By the opponent targeted (heads-up: their style; otherwise multiway)")
        extra += table(lambda d: d["source"], "By who decided (code fast path, small model, risk override)")
    # ---- tool usage patterns
    judged = [d for d in decisions if d["source"].startswith("slm")]
    if judged:
        tc = Counter(t["tool"] for t in tools)
        seqs = Counter(d["model_tools"] for d in judged if d["model_tools"])
        extra += ["", "## How the small model used its tools", "",
                  f"{len(judged)} model-judged decisions, {len(tools)} tool calls, "
                  f"{len(tools) / max(1, len(judged)):.1f} calls per decision.", "",
                  "| tool | calls | share of judged decisions that called it |", "|---|---|---|"]
        for name, n in tc.most_common():
            used = sum(1 for d in judged if name in d["model_tools"].split("|"))
            extra.append(f"| {name} | {n} | {used / len(judged):.0%} |")
        extra += ["", "Most common tool sequences:", "", "| sequence | decisions |", "|---|---|"]
        for sq, n in seqs.most_common(8):
            extra.append(f"| {sq.replace('|', ' → ')} | {n} |")
    # ---- readable example hands
    def pick_examples():
        cands = []
        for (rid, hid), ds_ in raw_dec.items():
            h = hand_by.get((rid, hid))
            if not h:
                continue
            kinds = {d["final"]["kind"] for d in ds_}
            score, tag = 0, []
            if kinds & {"bluff", "semi-bluff", "preflop-bluff"}:
                score += 3
                tag.append("bluff " + ("worked" if h["net"] > 0 and not h.get("showdown") else "called/failed"))
            if any(d["source"] == "slm" and d["final"]["action"] != d["code"]["action"] for d in ds_):
                score += 3
                tag.append("model changed the code's action")
            if any(d["source"].startswith("slm") for d in ds_):
                score += 1
            if "+risk" in "".join(d["source"] for d in ds_):
                score += 2
                tag.append("risk manager overrode")
            score += min(3, abs(h["net"]) / (bb_of.get(rid, 20) * 25))
            if score >= 2:
                cands.append((score, rid, hid, ", ".join(tag) or "big pot"))
        cands.sort(reverse=True)
        return cands[:10]
    ex = pick_examples()
    if ex:
        extra += ["", "## Example hands (when, why and how it bet or bluffed)"]
        for _, rid, hid, tag in ex:
            h = hand_by[(rid, hid)]
            bb = bb_of.get(rid, 20)
            extra += ["", f"### {rid}, hand {hid}: {tag}", "",
                      f"Hole **{' '.join(h.get('hole', []))}**, final board **{' '.join(h.get('board', [])) or '-'}**, "
                      f"position {h.get('position') or '?'}. Result **{h['net']:+} chips ({h['net'] / bb:+.1f} bb)**"
                      f"{', showdown' if h.get('showdown') else ', no showdown'}"
                      + (f"; shown: {h['shown']}" if h.get("shown") else "") + ".", ""]
            for d in raw_dec[(rid, hid)]:
                fin, cd = d["final"], d["code"]
                tgt = d.get("target") or {}
                line = (f"* **{d['street']}** board {' '.join(d.get('board', [])) or '-'}, pot {d.get('pot')}, to call "
                        f"{d.get('to_call')}: equity {d.get('equity', 0):.0%} vs {d.get('required', 0):.0%} needed "
                        f"({d.get('made')}). **{fin['action']}{' to ' + str(fin['to']) if fin.get('to') else ''}** "
                        f"[{fin['kind']}, by {d['source']}]")
                if tgt:
                    line += f" aimed at {', '.join(f'{n} ({s_})' for n, s_ in zip(tgt.get('names', []), tgt.get('styles', [])))}"
                extra.append(line + ".")
                why = fin.get("why") or ("(the model gave no reason)" if d["source"] == "slm" else cd.get("reason"))
                extra.append(f"  * why: {why}")
                if fin["action"] != cd["action"] or d["source"] != "code":
                    extra.append(f"  * code proposed: {cd['action']}{' to ' + str(cd['to']) if cd.get('to') else ''} ({cd.get('reason')})")
                b = d.get("bluff_full") or d.get("bluff")
                if b:
                    extra.append(f"  * bluff engine: recommend={b.get('recommend')}, fold equity {b.get('fold_equity')}, "
                                 f"EV bluff {b.get('ev_bluff')} vs check {b.get('ev_check')}, size {b.get('size_frac')} pot"
                                 + (f"; {'; '.join(b.get('reasons', [])[:3])}" if b.get("reasons") else ""))
                for tc_ in d.get("tool_calls", []):
                    res = (tc_.get("result") or "")[:160].replace("\n", " ")
                    extra.append(f"  * tool `{tc_['name']}`({json.dumps(tc_.get('args'))[:80]}) → {res}")
                if d.get("latency_ms") and d["source"].startswith("slm"):
                    extra.append(f"  * model time {d['latency_ms'] / 1000:.1f} s, {d.get('llm_steps', '?')} steps, "
                                 f"{d.get('tokens_in', 0)} tokens in / {d.get('tokens_out', 0)} out")

    cols = ["run", "env", "model", "hands", "net_bb", "bb_per_100", "model_calls", "model_changed_action",
            "fallbacks", "bluffs", "bluffs_won_no_showdown", "failed_clicks", "model_ms_p50", "model_ms_p90",
            "tokens_in", "tokens_out", "stop_reason"]
    lines = ["# Run analysis", "", f"{len(sessions)} sessions, {len(hands)} hands, {len(decisions)} decisions, "
             f"{len(tools)} tool calls, {len(steps)} model steps.", "",
             "| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for s in sessions:
        lines.append("| " + " | ".join("" if s.get(c) is None else str(s.get(c)) for c in cols) + " |")
    # per-street agreement and model behaviour
    by_street = defaultdict(lambda: [0, 0])
    for d in decisions:
        if d["source"].startswith("slm"):
            by_street[d["street"]][0] += 1
            by_street[d["street"]][1] += 0 if d["agreed"] else 1
    if by_street:
        lines += ["", "## Model-judged decisions by street", "", "| street | judged | model changed the action |",
                  "|---|---|---|"]
        for k in ("preflop", "flop", "turn", "river"):
            if k in by_street:
                lines.append(f"| {k} | {by_street[k][0]} | {by_street[k][1]} |")
    lines += extra
    for title, fn in figs:
        lines += ["", f"## {title}", "", f"![{title}]({fn})"]
    with open(os.path.join(a.out, "report.md"), "w") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines[:len(sessions) + 6]))
    print(f"\nwrote {a.out}/ (sessions, hands, decisions, tool_calls, llm_steps CSVs, report.md, {len(figs)} charts)")


if __name__ == "__main__":
    main()
