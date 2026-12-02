"""Build every card of the demo video from the logged results."""
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

sys.path.insert(0, os.path.dirname(__file__))
from cards import page, img, esc, render, OUT  # noqa

R1 = "/home/user/gcp_results/results"           # first pass (VM)
R2 = "/home/user/gcp_results/pass2"              # second pass (Cloud Shell)
HERE = os.path.dirname(__file__)
N = json.load(open("/home/user/deliver/numbers.json"))


def load_jsonl(p):
    return [json.loads(x) for x in open(p)]


def decision(path, hand, street):
    L = load_jsonl(path)
    e = [x for x in L if x.get("event") == "decision" and x["hand_id"] == hand and x["street"] == street
         and str(x.get("source", "")).startswith("slm")][0]
    h = [x for x in L if x.get("event") == "hand" and x["hand_id"] == hand][0]
    return e, h


def chart_benchmark():
    labels = ["Code alone", "Qwen 2.5 3B\nno tools", "Qwen + tools\n(first run)", "Qwen + tools\n+ answer fix"]
    best = [N["code_best"], N["notools_best"], N["tools_raw_best"], N["tools_fix_best"]]
    valid = [100, N["notools_valid"], N["tools_raw_valid"], N["tools_fix_valid"]]
    fig, ax = plt.subplots(figsize=(11.6, 5.0), dpi=110)
    x = range(len(labels))
    b1 = ax.bar([i - 0.2 for i in x], best, 0.38, color=["#5c6b66", "#c62828", "#8d9a95", "#0b6e4f"], label="picks the best-EV option")
    b2 = ax.bar([i + 0.2 for i in x], valid, 0.38, color="#e0a526", alpha=0.85, label="answer is a legal move")
    for bars in (b1, b2):
        for r in bars:
            ax.text(r.get_x() + r.get_width() / 2, r.get_height() + 1.5, f"{r.get_height():.0f}%", ha="center", fontsize=13)
    ax.set_xticks(list(x)); ax.set_xticklabels(labels, fontsize=13)
    ax.set_ylim(0, 125); ax.set_yticks([]); [ax.spines[s].set_visible(False) for s in ("top", "right", "left")]
    ax.legend(frameon=False, fontsize=12, loc="upper center", ncol=2)
    ax.set_title(f"Same {N['spots']} close-call spots for every approach", fontsize=14)
    fig.tight_layout(); p = os.path.join(HERE, "chart_benchmark.png"); fig.savefig(p); plt.close(fig)
    return p


def tool_lines(e, n=4):
    out = []
    for c in (e.get("tool_calls") or [])[:n]:
        res = str(c.get("result", ""))
        try:
            j = json.loads(res)
        except Exception:
            j = None
        if c["name"] == "compare_options":
            o = e["option_evs"]
            best = max(o, key=lambda k: o[k]["ev"] if isinstance(o[k], dict) else o[k])
            s = ", ".join(f"{k} {(v['ev'] if isinstance(v, dict) else v):+.1f}" for k, v in o.items() if "all-in" not in k)
            res = f"EV per option: {s}  -> best: {best}"
        elif c["name"] == "bluff_analysis":
            import re
            g = lambda k: (re.search(r'"' + k + r'": ("[^"]*"|[^,}]*)', res) or [None, "?"])[1].strip('"')
            rs = re.search(r'"reasons": \["([^"]*)"', res)
            res = f"recommend={g('recommend')}  kind={g('kind')}  fold equity={g('fold_equity')}  " + (rs.group(1) if rs else "")
        elif c["name"] == "opponent_profile" and isinstance(j, list) and j:
            o = j[0]
            res = f"{o['name']}: {o['style']}, {o['hands']} hands, VPIP {o['vpip']:.0%}, folds to bets {o['fold_to_bet']:.0%}"
        elif c["name"] == "submit_decision":
            res = json.dumps(c.get("args", {}))
        out.append(f"<b>{esc(c['name'])}</b> &rarr; {esc(res[:230])}")
    return "<br>".join(out)


def inspector(name, e, h, title, tag, foot, outcome):
    code = e["code"]; fin = e["final"]
    body = f"""<h2>{esc(title)}</h2>
<div class="row"><div class="col box"><b>Spot</b><br>{esc(' '.join(e['hole']))} on {esc(' '.join(e['board']) or 'no board (preflop)')} · {esc(e['street'])} · {esc(e['position'])}<br>
pot {e['pot']} · to call {e['to_call']} · equity {e['equity']:.0%}<br>flag: {esc('; '.join(e.get('flags') or []))}</div>
<div class="col box"><b>Code's move</b><br>{esc(code['action'])}{' to ' + str(code['to']) if code.get('to') else ''}<br><span style="font-size:17px">{esc(code['reason'][:150])}</span></div></div>
<div class="box mono">{tool_lines(e)}</div>
<div class="row"><div class="col box dark"><b class="gold">Model's decision</b> (Qwen 2.5 3B, {e.get('latency_ms', 0) / 1000:.0f} s, {e.get('tokens_in')} tokens in)<br>
{esc(fin['action'].upper())}{' to ' + str(fin['to']) if fin.get('to') else ''} &nbsp;"{esc((fin.get('why') or '(no reason given)')[:150])}"</div>
<div class="col box"><b>Result</b><br>{esc(outcome)}</div></div>"""
    return name, page(body, light=True, tag=tag, foot=foot)


def main():
    cards = []
    cards.append(("c00_title", page("""<div style="margin-top:150px"><h1 style="font-size:60px">TableSense Poker</h1>
<div class="sub" style="font-size:30px">A small offline model (Qwen 2.5 3B on a CPU) that plays a live poker site,<br>bluffs, and explains every bet</div>
<div class="sub" style="margin-top:40px;font-size:30px;font-weight:bold">Team TableSense: Joe Mota, Daniel Reyes, Rogelio Lozano, Gerardo Sillas</div><div class="sub" style="margin-top:14px;font-size:22px">CS 4390/5390 Agentic AI capstone · play money only, computer opponents</div></div>""")))
    cards.append(("c01_arch", page("""<h2>How it decides</h2>
<div class="flow"><div class="step"><b>1 Perceive</b>reads the game's canvas objects: cards, stacks, bets, buttons</div><div class="arrow">›</div>
<div class="step"><b>2 Code fast path</b>equity, pot odds, ranges, opponent model, bluff engine (90%+ of moves, ~50 ms)</div><div class="arrow">›</div>
<div class="step"><b>3 Close call?</b>flag it and ask Qwen 2.5 3B, which calls tools: compare_options, bluff_analysis, opponent_profile</div><div class="arrow">›</div>
<div class="step"><b>4 Check</b>legal move? answer repaired or vetoed, risk limits, else fall back to code</div><div class="arrow">›</div>
<div class="step"><b>5 Act + log</b>mouse click, then the tools, reason, target and result go to the trace</div></div>
<div class="sub" style="margin-top:34px">LangGraph state machine · Ollama on CPU (no GPU, no API) · Playwright browser · every decision logged as JSON</div>""",
        foot="Runs on Google Cloud Shell (4 vCPU) and an e2-standard-8 VM; no data leaves the machine")))

    e, h = decision(f"{R1}/runs/sim-ollama-20261202-045851.jsonl", 145, "turn")
    cards.append(inspector("c10_semibluff", e, h, "A model-directed semi-bluff, step by step", "logged decision, real run",
                           "First Google Cloud run, simulated table, seed 11, hand 145 (results/gcp/runs/sim-ollama-20261202-045851.jsonl)",
                           "Rocky (a rock) folds. Agent wins the pot: +60 chips, no showdown."))
    e, h = decision(f"{R1}/runs/sim-ollama-20261202-045851.jsonl", 118, "preflop")
    cards.append(inspector("c11_fold", e, h, "The model overrules the code: call becomes fold", "logged decision, real run",
                           "Same run, hand 118. The model gave no written reason (its JSON had only action and amount).",
                           "Folds K♥J♥ facing a raise with a calling station behind; compare_options rated call at -3.5, fold at 0."))

    cards.append(("c20_chart", page(f"<h2>Do the tools matter? Same spots, four approaches</h2>{img(chart_benchmark(), 'width:1160px')}",
                                    light=True, foot="Best-EV = the option compare_options rates highest, so this measures whether the model reads and uses the tools, not perfect play.")))

    cards.append(("c30_fail1", page("""<h2>Failure 1: illegal answers from a 3B model</h2>
<div class="row"><div class="col"><div class="box mono">model submitted:  {"action": "raise_0.5pot", "amount": 120}
legal actions:    fold, call, raise (min 80, max 1980)
first run:        answer rejected -> code's move used
                  7 of 19 model calls wasted (qwen sim, 150 hands)
                  only 40% of benchmark answers legal</div>
<div class="box"><b>Handled:</b> nothing illegal is ever clicked (the code's move is the fallback). <b>Fixed:</b> option names are mapped to the matching legal move and amount (normalize_submission).</div></div>
<div class="col" style="flex:0.55;text-align:center"><div class="big red">40%</div><div class="sub" style="color:#333">legal answers before</div><div class="big" style="margin-top:20px">92%</div><div class="sub" style="color:#333">after the fix</div></div></div>""",
        light=True, tag="failure handled")))
    cards.append(("c31_fail2", page(f"""<h2>Failure 2: an obedient model inherits the tool's blind spot</h2>
<div class="box">After the fix, Qwen's answers were accepted, and in the next simulated session it changed the code's move <b>3 of 3 times</b>, always to the option compare_options rated highest. All three were bluff raises. Two were into a calling station, where <b>bluff_analysis said no</b>. Result: <b class="red">-1,606 chips in 7 hands</b>, and the stop-loss ended the session.</div>
<div class="box mono">K♣J♠ preflop, code: call (equity 26%)
compare_options -> raise_all-in EV +453.6   (fold-equity estimate too optimistic)
bluff_analysis  -> recommend=false: "a calling station is in the hand"
Qwen            -> raise to 1870  "max EV of 453.62 chips ... no reason not to raise"</div>
<div class="box dark"><b class="gold">Handled:</b> risk manager stop-loss ended the session. <b class="gold">Fixed:</b> a bluff veto. The model may not turn a call or check into a bluff unless bluff_analysis agrees. {esc(N.get('veto_result_text', ''))}</div>""",
        light=True, tag="failure handled", foot="Cloud Shell second pass, simulated table seed 11 (results/pass2/runs/sim-ollama-20261202-193003.jsonl)")))

    cards.append(("c40_bets", page(f"""<h2>When, why and how it bets and bluffs (all logged sessions)</h2>
<div class="row"><div class="col">{img(f'{R1}/analysis/tool_usage.png', 'width:560px;border-radius:8px')}</div>
<div class="col"><div class="box">104 value bets: +526 bb over those hands<br>3 bluffs: -49 bb · 1 semi-bluff: +3 bb<br>Best targets: maniac +200 bb, calling station +165 bb (value, not bluffs)</div>
<div class="box">Model-judged spots: <b>compare_options → bluff_analysis → opponent_profile → submit_decision</b>, 3.9 tool calls per decision</div>
<div class="box">Every bet is a row in bets_and_bluffs.csv: tools and outputs, reason, target, outcome</div></div></div>""",
        light=True, foot="scripts/analyze_runs.py on the first Google Cloud run (results/gcp/analysis/report.md)")))

    cards.append(("c50_live", page(f"""<h2>Live on 247freepoker.com (play money, computer opponents)</h2>
<div class="row"><div class="col box"><b>Qwen agent</b><div class="big">{esc(N['live_net'].split(' ')[0])}</div>{esc(N['live_hands'])} hands, 111 decisions, 3 model calls (median 132 s on 4 vCPU), finished at the hand limit with no illegal action</div>
<div class="col box"><b>Code only (rerun after the payout fix)</b><div class="big">{esc(N.get('code_live_net', 'n/a'))}</div>{esc(N.get('code_live_note', ''))}</div></div>
<div class="box">A bug found live: the first code-only session scored won pots as losses because it read stacks before the payout landed, so the stop-loss fired early. Fixed by waiting for chips to be conserved before scoring.</div>""",
        light=True, foot="results/pass2/runs/247-*.jsonl · real wall time: 33 min for 40 hands with Qwen")))

    cards.append(("c60_end", page("""<div style="margin-top:110px"><h1>What we learned</h1>
<div class="sub">· A 3B model on a CPU can run a live game agent if the code does routine moves and tools do the maths<br>
· Checking and repairing answers matters as much as the prompt: legal answers 40% → 92%<br>
· An obedient small model copies its tools' mistakes, so guard it (bluff veto, risk limits)<br>
· Limits: 23 s to several minutes per model call on CPU; too few hands to rank win rates</div>
<div class="sub" style="margin-top:36px;color:#e0a526">github.com/JoeMota/tablesense_poker</div></div>""")))
    render(cards)
    print("ok", len(cards))


if __name__ == "__main__":
    main()
