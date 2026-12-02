"""Where do bluffs win or lose? Plays the code agent for 2 seeds x 3000 hands and groups every hand in
which it bluffed by kind/street and by opponent: count, average net chips, win rate.

    python scripts/bluff_diagnostics.py > results/bluff_diagnostics.txt
"""
import os, sys, collections; sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from pkagent.env import SimTableEnv, obs_from_table
from pkagent.opponents import OpponentModel
from pkagent.risk import RiskManager, SessionPlan
from pkagent.strategy import Brain
from pkagent.simulator import learn_from_hand
agg=collections.defaultdict(lambda:[0,0,0])
for seed in (1,2):
    env=SimTableEnv(seed=seed); t=env.table
    brain=Brain(OpponentModel('Hero'),RiskManager(2000,20,SessionPlan(stop_loss_bb=10**9,stop_win_bb=10**9,max_hands=10**9)),trials=300,seed=seed)
    for h in range(3000):
        if t.seats[0].stack<800: t.seats[0].stack=2000
        env.next_hand(); bl=None
        while True:
            o=env.observe()
            if o['phase']!='our_turn': break
            d,f=brain.decide(o)
            if d.kind in('bluff','semi-bluff') and bl is None:
                bl=(d.kind,f['street'],"+".join(sorted(x['name'] for x in f['opponents'])), d.action)
            brain.record_action(d); env.act(d.action,d.to)
        o=obs_from_table(t,0); net=o['results']['net'][0]
        if bl:
            for key in [bl[:2], ('opp',bl[2]), ('all',)]:
                a=agg[key]; a[0]+=1; a[1]+=net; a[2]+= (net>0)
        learn_from_hand(brain.model,o)
for k,v in sorted(agg.items(), key=lambda x:-x[1][0]): print(k, 'n',v[0],'net/bluff',round(v[1]/v[0],1),'win%',round(100*v[2]/v[0]))
