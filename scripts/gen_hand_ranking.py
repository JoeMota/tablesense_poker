import os, sys, random; sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import eval7
from pkagent.cards import RANKS, FULL_DECK
rng=random.Random(7)
E={c:eval7.Card(c) for c in FULL_DECK}
codes=[]
R=RANKS[::-1]
for i,a in enumerate(R):
    for j,b in enumerate(R):
        if i==j: codes.append(a+b)
        elif i<j: codes.append(a+b+'s'); codes.append(a+b+'o')
def rep(code):
    if len(code)==2: return [code[0]+'s',code[1]+'h']
    return [code[0]+'s', code[1]+('s' if code[2]=='s' else 'h')]
def eq(hole, nopp, n):
    deck=[c for c in FULL_DECK if c not in hole]; w=0.0
    for _ in range(n):
        d=rng.sample(deck,5+2*nopp); board=d[:5]
        me=eval7.evaluate([E[c] for c in hole+board])
        best=max(eval7.evaluate([E[c] for c in d[5+2*k:7+2*k]+board]) for k in range(nopp))
        w+= 1 if me>best else (0.5 if me==best else 0)
    return w/n
res=[]
for c in codes:
    h=rep(c); e1=eq(h,1,4000); e3=eq(h,3,3000)
    res.append((0.5*e1+0.5*e3*2, c, round(e1,4), round(e3,4)))
res.sort(reverse=True)
print("HAND_RANKING = [")
for k in range(0,169,13): print("    "+", ".join(repr(r[1]) for r in res[k:k+13])+",")
print("]\nHU_EQUITY = {"+", ".join(f"{r[1]!r}: {r[2]}" for r in res)+"}")
