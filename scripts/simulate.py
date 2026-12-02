"""Baseline comparison: each hero policy plays the same seeded tables against the four CPU styles.

    python scripts/simulate.py --hands 20000 --seeds 4 --out results/sim_baselines.json
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from pkagent.simulator import play_session

POLICIES = ["random", "always-call", "bot-tag", "agent-nobluff", "agent"]


def _run(args):
    policy, hands, seed, trials = args
    r = play_session(policy, hands, seed=seed, trials=trials)
    r["seed"] = seed
    return r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hands", type=int, default=5000, help="hands per seed")
    ap.add_argument("--seeds", type=int, default=4)
    ap.add_argument("--trials", type=int, default=400)
    ap.add_argument("--policies", default=",".join(POLICIES))
    ap.add_argument("--workers", type=int, default=os.cpu_count())
    ap.add_argument("--out", default="results/sim_baselines.json")
    a = ap.parse_args()
    jobs = [(p, a.hands, 1000 + s, a.trials) for p in a.policies.split(",") for s in range(a.seeds)]
    with ProcessPoolExecutor(max_workers=a.workers) as ex:
        res = list(ex.map(_run, jobs))
    table = []
    for p in a.policies.split(","):
        rs = [r for r in res if r["policy"] == p]
        n = sum(r["hands"] for r in rs)
        mean = sum(r["bb_per_100"] * r["hands"] for r in rs) / n
        # combine CIs of independent seeds
        se = math.sqrt(sum((r["ci95_bb_per_100"] / 1.96) ** 2 * r["hands"] ** 2 for r in rs)) / n
        row = {"policy": p, "hands": n, "bb_per_100": round(mean, 2), "ci95": round(1.96 * se, 2),
               "per_seed": [r["bb_per_100"] for r in rs]}
        if p.startswith("agent"):
            agg = {}
            for r in rs:
                for k, v in r["brain"].items():
                    agg[k] = agg.get(k, 0) + v
            row["brain"] = agg
            b = {}
            for r in rs:
                for k, v in r["bluffs"].items():
                    b.setdefault(k, {"count": 0, "won_without_showdown": 0})
                    b[k]["count"] += v["count"]
                    b[k]["won_without_showdown"] += v["won_without_showdown"]
            row["bluffs"] = b
            row["opponent_reads_seed0"] = [{k: o[k] for k in ("name", "hands", "vpip", "pfr", "af", "fold_to_bet",
                                                               "style")} for o in rs[0]["opponents"]]
        table.append(row)
        print(f"{p:15s} {row['bb_per_100']:+9.1f} bb/100  ±{row['ci95']:.1f}  ({n} hands)", flush=True)
    # paired comparison: every policy sees the same cards hand-for-hand (the table RNG only shuffles),
    # so per-hand differences against a reference policy cancel much of the card luck
    paired = []
    ref = "agent-nobluff" if "agent-nobluff" in a.policies.split(",") else None
    if ref:
        for p in a.policies.split(","):
            if p == ref:
                continue
            diffs = []
            for s in range(a.seeds):
                rp = next(r for r in res if r["policy"] == p and r["seed"] == 1000 + s)
                rr = next(r for r in res if r["policy"] == ref and r["seed"] == 1000 + s)
                diffs += [x - y for x, y in zip(rp["nets"], rr["nets"])]
            m = sum(diffs) / len(diffs)
            sd = math.sqrt(sum((d - m) ** 2 for d in diffs) / (len(diffs) - 1))
            row = {"policy": p, "vs": ref, "diff_bb_per_100": round(m / 20 * 100, 2),
                   "ci95": round(1.96 * sd / math.sqrt(len(diffs)) / 20 * 100, 2)}
            paired.append(row)
            print(f"paired: {p:15s} minus {ref}: {row['diff_bb_per_100']:+8.1f} bb/100 ±{row['ci95']:.1f}", flush=True)
    for r in res:
        r.pop("nets", None)
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    with open(a.out, "w") as f:
        json.dump({"config": vars(a), "results": table, "paired": paired}, f, indent=2)


if __name__ == "__main__":
    main()
