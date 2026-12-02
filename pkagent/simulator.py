"""Fast offline evaluation: the hero seat plays N hands against the four CPU styles.

Policies for the hero seat:
  random          legal random action (raise 20%, fold 30% when facing a bet)
  always-call     calls everything, never raises (a calling station)
  bot-tag         the same rule-based TAG bot the table uses (a decent scripted baseline)
  agent-nobluff   the agent's fast path with the bluff engine and light 3-bets switched off
  agent           the full fast path: equity vs ranges + opponent model + bluff engine
Results are in big blinds per 100 hands (bb/100) with a 95% confidence interval.
"""
from __future__ import annotations

import math
import random
import time
from typing import Dict, Optional

from .bots import Bot
from .env import SimTableEnv, obs_from_table
from .opponents import OpponentModel
from .risk import RiskManager, SessionPlan
from .strategy import Brain


def learn_from_hand(model: OpponentModel, obs: Dict):
    names = {s["seat"]: s["name"] for s in obs["seats"]}
    # everyone dealt in either posted a blind or acted preflop (folded players' cards are not shown)
    players = list(dict.fromkeys(a["name"] for a in obs["history"] if a["street"] == "preflop"))
    model.update_from_hand(obs["history"], players, obs["results"], names)


def play_session(policy: str, hands: int, seed: int = 0, trials: int = 400, start_stack: int = 2000,
                 progress: bool = False) -> Dict:
    env = SimTableEnv(seed=seed, start_stack=start_stack)
    t = env.table
    rnd = random.Random(seed + 99)
    model = OpponentModel(t.seats[0].name)
    risk = RiskManager(start_stack, t.bb, SessionPlan(stop_loss_bb=10 ** 9, stop_win_bb=10 ** 9, max_hands=10 ** 9))
    brain = Brain(model, risk, trials=trials, seed=seed, use_bluffs=(policy == "agent"))
    tag = Bot("tag", seed + 7)
    nets = []
    kinds = {"bluff": [0, 0], "semi-bluff": [0, 0], "preflop-bluff": [0, 0]}   # count, chips won when uncontested
    t0 = time.time()
    for h in range(hands):
        if t.seats[0].stack < 40 * t.bb:            # top up (cash-game style) so every hand is comparable
            t.seats[0].stack = start_stack
        env.next_hand()
        hand_bluff = None
        while True:
            obs = env.observe()
            if obs["phase"] != "our_turn":
                break
            lg = obs["legal"]
            if policy == "random":
                x = rnd.random()
                if lg["can_raise"] and x < 0.2:
                    env.act("raise", rnd.randint(lg["min_to"], lg["max_to"]))
                elif lg["fold"] and x < 0.5:
                    env.act("fold")
                else:
                    env.act("call" if lg["to_call"] else "check")
            elif policy == "always-call":
                env.act("call" if lg["to_call"] else "check")
            elif policy == "bot-tag":
                a, to = tag.act(t, 0)
                env.act(a, to)
            else:
                d, f = brain.decide(obs)
                chk = risk.check(d.action, d.to, lg, d.ev, f["made_hand"]["bucket"], d.kind)
                if chk["action"] == d.action:
                    brain.record_action(d)
                    if d.kind in kinds:
                        hand_bluff = d.kind
                env.act(chk["action"], chk["to"])
        obs = obs_from_table(t, 0)
        net = obs["results"]["net"].get(0, 0)
        nets.append(net)
        if hand_bluff:
            kinds[hand_bluff][0] += 1
            if not obs["results"]["showdown"] and net > 0:
                kinds[hand_bluff][1] += 1
        learn_from_hand(model, obs)
        risk.on_hand_end(t.seats[0].stack, net)
        if progress and (h + 1) % 1000 == 0:
            print(f"  {policy}: {h + 1} hands, {sum(nets) / t.bb / (h + 1) * 100:+.1f} bb/100", flush=True)
    n = len(nets)
    out_nets = nets
    mean = sum(nets) / n
    sd = math.sqrt(sum((x - mean) ** 2 for x in nets) / max(1, n - 1))
    bb = t.bb
    out = {"policy": policy, "hands": n, "bb_per_100": round(mean / bb * 100, 2),
           "ci95_bb_per_100": round(1.96 * sd / math.sqrt(n) / bb * 100, 2),
           "net_chips": int(sum(nets)), "seconds": round(time.time() - t0, 1), "nets": out_nets}
    if policy.startswith("agent"):
        out["brain"] = dict(brain.stats)
        out["bluffs"] = {k: {"count": v[0], "won_without_showdown": v[1]} for k, v in kinds.items()}
        out["opponents"] = [s.summary() for s in model.stats.values()]
    return out
