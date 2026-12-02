# Run analysis

5 sessions, 102 hands, 250 decisions, 26 tool calls, 21 model steps.

| run | env | model | hands | net_bb | bb_per_100 | model_calls | model_changed_action | fallbacks | bluffs | bluffs_won_no_showdown | failed_clicks | model_ms_p50 | model_ms_p90 | tokens_in | tokens_out | stop_reason |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 247-none-20261202-182252 | 247 | none | 21 | -241.0 | -1147.6 | 0 | 0 | 0 | 2 | 0 | 0 |  |  | 0 | 0 | stop-loss: down 222 bb |
| 247-none-20261202-193007 | 247 | none | 28 | 150.0 | 535.7 | 0 | 0 | 0 | 2 | 0 | 1 |  |  | 0 | 0 |  |
| 247-ollama-20261202-185707 | 247 | qwen2.5:3b | 40 | 64.0 | 160.0 | 3 | 0 | 0 | 0 | 0 | 18 | 131589 | 135727 | 10237 | 331 | hand limit 40 reached |
| sim-ollama-20261202-193003 | sim | qwen2.5:3b | 7 | -80.3 | -1147.1 | 3 | 3 | 0 | 3 | 0 | 0 | 131124 | 167641 | 14667 | 405 | stop-loss: down 80 bb |
| sim-ollama-20261202-194016 | sim | llama3.2:3b | 6 | -1.5 | -25.0 | 1 | 0 | 1 | 0 | 0 | 0 | 275832 | 275832 | 1645 | 30 |  |

## Model-judged decisions by street

| street | judged | model changed the action |
|---|---|---|
| preflop | 5 | 3 |
| flop | 1 | 0 |
| river | 1 | 0 |

## Bets and raises by kind (value, bluff, semi-bluff ...)

| group | bets | won, all folded | won at showdown | lost | net of those hands (bb) |
|---|---|---|---|---|---|
| value | 29 | 4 | 8 | 16 | -47.3 |
| bluff | 5 | 0 | 0 | 5 | -101.3 |
| semi-bluff | 2 | 0 | 0 | 2 | -202.5 |

## By street and kind

| group | bets | won, all folded | won at showdown | lost | net of those hands (bb) |
|---|---|---|---|---|---|
| preflop / value | 19 | 1 | 4 | 13 | -38.3 |
| river / value | 5 | 1 | 3 | 1 | +74.0 |
| turn / value | 4 | 2 | 1 | 1 | +175.0 |
| preflop / bluff | 3 | 0 | 0 | 3 | -79.8 |
| flop / value | 1 | 0 | 0 | 1 | -12.5 |
| flop / semi-bluff | 1 | 0 | 0 | 1 | -202.5 |
| turn / semi-bluff | 1 | 0 | 0 | 1 | -202.5 |
| flop / bluff | 1 | 0 | 0 | 1 | -7.0 |
| turn / bluff | 1 | 0 | 0 | 1 | -14.5 |

## By the opponent targeted (heads-up: their style; otherwise multiway)

| group | bets | won, all folded | won at showdown | lost | net of those hands (bb) |
|---|---|---|---|---|---|
| multiway (3 opponents) | 11 | 2 | 2 | 6 | +177.7 |
| multiway (2 opponents) | 10 | 1 | 2 | 7 | -131.3 |
| multiway (4 opponents) | 9 | 0 | 3 | 6 | -122.0 |
| loose-passive | 3 | 0 | 0 | 3 | -215.0 |
| unknown | 2 | 1 | 0 | 1 | +92.5 |
| calling station | 1 | 0 | 1 | 0 | +92.5 |

## By who decided (code fast path, small model, risk override)

| group | bets | won, all folded | won at showdown | lost | net of those hands (bb) |
|---|---|---|---|---|---|
| code | 33 | 4 | 8 | 20 | -54.3 |
| slm | 3 | 0 | 0 | 3 | -79.8 |

## How the small model used its tools

7 model-judged decisions, 26 tool calls, 3.7 calls per decision.

| tool | calls | share of judged decisions that called it |
|---|---|---|
| compare_options | 7 | 100% |
| opponent_profile | 7 | 86% |
| bluff_analysis | 6 | 86% |
| submit_decision | 6 | 86% |

Most common tool sequences:

| sequence | decisions |
|---|---|
| compare_options → bluff_analysis → opponent_profile → submit_decision | 5 |
| compare_options → bluff_analysis → opponent_profile → opponent_profile → submit_decision | 1 |
| compare_options | 1 |

## Example hands (when, why and how it bet or bluffed)

### sim-ollama-20261202-193003, hand 7: bluff called/failed, model changed the code's action

Hole **Kc Js**, final board **2s 4h 8h 2h 7c**, position CO. Result **-1476 chips (-73.8 bb)**, showdown; shown: {'Hero': 'Kc Js (Pair)', 'Max': '4c Ac (Two Pair)', 'Carl': '9s Ks (Pair)'}.

* **preflop** board -, pot 30, to call 20: equity 24% vs 40% needed (unpaired). **raise to 50** [value, by code] aimed at Rocky (rock), Max (loose-aggressive), Carl (calling station).
  * why: open-raise KJo (top 12%, CO opens 28%)
* **preflop** board -, pot 350, to call 100: equity 28% vs 22% needed (unpaired). **raise to 375** [bluff, by slm] aimed at Max (loose-aggressive), Carl (calling station).
  * why: raise: max EV of 16.98 chips vs required equity of 22 chips, and Max is a loose-aggressive player with a 37.4% VPIP, which is consistent with a calling station. Carl is a calling station with a 37.4% VPIP, which is consistent with Max's model.
  * code proposed: call (call: equity 28% x realisation 0.90 >= price 22%)
  * tool `compare_options`({}) → {"options": {"fold": 0.0, "call": 13.97, "raise_0.5pot": {"to": 375, "ev": 16.98, "fold_equity": 0.319}, "raise_0.75pot": {"to": 488, "ev": -28.18, "fold_equity
  * tool `bluff_analysis`({}) → {"recommend": false, "kind": "none", "size_frac": null, "to": null, "fold_equity": 0.0, "ev_bluff": null, "ev_check": null, "reasons": ["a calling station is in
  * tool `opponent_profile`({}) → [{"name": "Max", "hands": 6, "vpip": 0.374, "pfr": 0.223, "3bet": 0.044, "af": 1.83, "cbet": 0.54, "fold_to_bet": 0.36, "wtsd": 0.52, "style": "loose-aggressive
  * tool `submit_decision`({"action": "raise_0.5pot", "amount": 375, "why": "raise: max EV of 16.98 chips v) → {"received": {"action": "raise_0.5pot", "amount": 375, "why": "raise: max EV of 16.98 chips vs required equity of 22 chips, and Max is a loose-aggressive player
  * model time 131.1 s, 4 steps, 5396 tokens in / 160 out
* **preflop** board -, pot 2625, to call 750: equity 26% vs 22% needed (unpaired). **raise to 1870** [bluff, by slm] aimed at Max (loose-aggressive), Carl (calling station).
  * why: raise: max EV of 453.62 chips vs 22% price, no reason not to raise with 26% equity.
  * code proposed: call (call: equity 26% x realisation 0.90 >= price 22%)
  * tool `compare_options`({}) → {"options": {"fold": 0.0, "call": 41.77, "raise_0.5pot": {"to": 1870, "ev": 453.62, "fold_equity": 0.319}, "raise_0.75pot": {"to": 1870, "ev": 453.62, "fold_equ
  * tool `bluff_analysis`({}) → {"recommend": false, "kind": "none", "size_frac": null, "to": null, "fold_equity": 0.0, "ev_bluff": null, "ev_check": null, "reasons": ["a calling station is in
  * tool `opponent_profile`({}) → [{"name": "Max", "hands": 6, "vpip": 0.374, "pfr": 0.223, "3bet": 0.044, "af": 1.83, "cbet": 0.54, "fold_to_bet": 0.36, "wtsd": 0.52, "style": "loose-aggressive
  * tool `submit_decision`({"action": "raise_0.5pot", "amount": 1870, "why": "raise: max EV of 453.62 chips) → {"received": {"action": "raise_0.5pot", "amount": 935, "why": "raise: max EV of 453.62 chips vs 22% price, no reason not to raise with 26% equity."}}
  * model time 125.1 s, 4 steps, 5466 tokens in / 120 out

### sim-ollama-20261202-193003, hand 4: bluff called/failed, model changed the code's action

Hole **Ks 6d**, final board **-**, position BB. Result **-120 chips (-6.0 bb)**, no showdown.

* **preflop** board -, pot 80, to call 40: equity 35% vs 33% needed (unpaired). **raise to 120** [bluff, by slm] aimed at Tina (unknown).
  * why: raise: +EV against unknown opponent with 59% fold equity, +29 EV vs check/fold, in position, and clear +EV.
  * code proposed: fold (fold: equity 35% vs their range is below the 33% price)
  * tool `compare_options`({}) → {"options": {"fold": 0.0, "call": -0.95, "raise_0.5pot": {"to": 120, "ev": 34.05, "fold_equity": 0.605}, "raise_0.75pot": {"to": 150, "ev": 28.49, "fold_equity"
  * tool `bluff_analysis`({}) → {"recommend": true, "kind": "bluff", "size_frac": 0.66, "to": 139, "fold_equity": 0.593, "ev_bluff": 29.04, "ev_check": 0.0, "reasons": ["unknown opponent: bluf
  * tool `opponent_profile`({"name": "Tina"}) → [{"name": "Tina", "hands": 3, "vpip": 0.295, "pfr": 0.193, "3bet": 0.05, "af": 2.0, "cbet": 0.55, "fold_to_bet": 0.45, "wtsd": 0.36, "style": "unknown", "showdo
  * tool `submit_decision`({"action": "raise_0.5pot", "amount": 120, "why": "raise: +EV against unknown opp) → {"received": {"action": "raise_0.5pot", "amount": 120, "why": "raise: +EV against unknown opponent with 59% fold equity, +29 EV vs check/fold, in position, and 
  * model time 167.6 s, 3 steps, 3805 tokens in / 125 out
* **preflop** board -, pot 480, to call 240: equity 29% vs 33% needed (unpaired). **fold** [standard, by code].
  * why: fold: equity 29% vs their range is below the 33% price

### 247-none-20261202-182252, hand 21: bluff called/failed

Hole **Kh Td**, final board **9d 2d Jd 4h 4d**, position CO. Result **-405 chips (-202.5 bb)**, no showdown.

* **preflop** board -, pot 5, to call 2: equity 20% vs 29% needed (unpaired). **raise to 7** [value, by code] aimed at Deja (loose-passive), John (loose-passive), Mike (loose-passive), George (loose-passive).
  * why: open-raise KTo (top 13%, CO opens 22%)
* **flop** board 9d 2d Jd, pot 91, to call 56: equity 39% vs 38% needed (no pair). **raise to 130** [semi-bluff, by code] aimed at Deja (loose-passive), John (loose-passive).
  * why: semi-bluff raise: best size 0.5 pot: fold equity 48% vs break-even 59%; EV bluff +21 vs EV check/fold +0; we raised preflop, so our range is stronger here; wet board: many hands continue
  * bluff engine: recommend=True, fold equity 0.479, EV bluff 21.11 vs check 0.0, size 0.5 pot; best size 0.5 pot: fold equity 48% vs break-even 59%; EV bluff +21 vs EV check/fold +0; we raised preflop, so our range is stronger here; wet board: many hands continue
* **turn** board 9d 2d Jd 4h, pot 353, to call 0: equity 51% vs 0% needed (no pair). **bet to 116** [semi-bluff, by code] aimed at Deja (loose-passive).
  * why: semi-bluff: best size 0.33 pot: fold equity 30% vs break-even 25%; EV bluff +182 vs EV check/fold +127; we raised preflop, so our range is stronger here; wet board: many hands continue
  * bluff engine: recommend=True, fold equity 0.296, EV bluff 181.55 vs check 127.01, size 0.33 pot; best size 0.33 pot: fold equity 30% vs break-even 25%; EV bluff +182 vs EV check/fold +127; we raised preflop, so our range is stronger here; wet board: many hands continue
* **river** board 9d 2d Jd 4h 4d, pot 587, to call 0: equity 81% vs 0% needed (Flush). **bet to 150** [value, by code] aimed at Deja (loose-passive).
  * why: value bet 120% pot: equity 81% vs their ranges (Flush, wet board)

### 247-none-20261202-193007, hand 17: bluff called/failed

Hole ****, final board **4c Kc Qh As**, position CO. Result **-29 chips (-14.5 bb)**, no showdown.

* **preflop** board -, pot 3, to call 2: equity 23% vs 40% needed (unpaired). **raise to 5** [value, by code] aimed at Deja (calling station), John (loose-passive), Mike (loose-passive).
  * why: open-raise K7s (top 26%, CO opens 28%)
* **preflop** board -, pot 3, to call 2: equity 23% vs 40% needed (unpaired). **raise to 5** [value, by code] aimed at Deja (calling station), John (loose-passive), Mike (loose-passive).
  * why: open-raise K7s (top 26%, CO opens 28%)
* **flop** board 4c Kc Qh, pot 26, to call 10: equity 41% vs 28% needed (top pair, weak kicker). **call** [standard, by code].
  * why: call: equity 41% x 0.82 >= price 28% (pot odds 2.6:1)
  * bluff engine: recommend=False, fold equity 0.0, EV bluff None vs check None, size None pot; 3 opponents: too many to bluff
* **turn** board 4c Kc Qh As, pot 46, to call 0: equity 18% vs 0% needed (middle pair). **bet to 15** [bluff, by code] aimed at John (loose-passive), Mike (loose-passive).
  * why: bluff: best size 0.33 pot: fold equity 39% vs break-even 25%; EV bluff +15 vs EV check/fold +7; we raised preflop, so our range is stronger here; A/K-high board favours the raiser
  * bluff engine: recommend=True, fold equity 0.389, EV bluff 14.86 vs check 6.89, size 0.33 pot; best size 0.33 pot: fold equity 39% vs break-even 25%; EV bluff +15 vs EV check/fold +7; we raised preflop, so our range is stronger here; A/K-high board favours the raiser
* **turn** board 4c Kc Qh As, pot 155, to call 79: equity 25% vs 34% needed (middle pair). **fold** [standard, by code].
  * why: fold: equity 25% below price 34% (middle pair)
  * bluff engine: recommend=True, fold equity 0.801, EV bluff 98.71 vs check 0.0, size 0.5 pot; best size 0.5 pot: fold equity 80% vs break-even 60%; EV bluff +99 vs EV check/fold +0; we raised preflop, so our range is stronger here; A/K-high board favours the raiser

### 247-none-20261202-193007, hand 2: bluff called/failed

Hole **Ah 7s**, final board **6c 4c 6d 3h Js**, position CO. Result **-14 chips (-7.0 bb)**, showdown; shown: {'You': 'Ah 7s ()', 'George': '4h 7h ()'}.

* **preflop** board -, pot 5, to call 2: equity 15% vs 29% needed (unpaired). **call** [standard, by code].
  * why: over-limp A7o behind 1 limper(s)
* **flop** board 6c 4c 6d, pot 7, to call 0: equity 32% vs 0% needed (board pair only). **bet to 2** [bluff, by code] aimed at Mike (unknown), George (unknown).
  * why: bluff: unknown opponent: bluff sizes capped at 3/4 pot; best size 0.33 pot: fold equity 21% vs break-even 22%; EV bluff +2 vs EV check/fold +2; dry board: few draws for them to continue with
  * bluff engine: recommend=True, fold equity 0.214, EV bluff 2.02 vs check 1.92, size 0.33 pot; unknown opponent: bluff sizes capped at 3/4 pot; best size 0.33 pot: fold equity 21% vs break-even 22%; EV bluff +2 vs EV check/fold +2; dry board: few draws for them to continue with
* **turn** board 6c 4c 6d 3h, pot 21, to call 10: equity 62% vs 32% needed (board pair only). **call** [standard, by code].
  * why: call: equity 62% x 0.92 >= price 32% (pot odds 2.1:1)
  * bluff engine: recommend=True, fold equity 0.322, EV bluff 8.99 vs check 0.0, size 0.66 pot; unknown opponent: bluff sizes capped at 3/4 pot; best size 0.66 pot: fold equity 32% vs break-even 59%; EV bluff +9 vs EV check/fold +0; in position
* **river** board 6c 4c 6d 3h Js, pot 31, to call 0: equity 47% vs 0% needed (board pair only). **check** [standard, by code].
  * why: check: equity 47% (board pair only); bluff is -EV versus the alternative
  * bluff engine: recommend=False, fold equity 0.254, EV bluff 7.62 vs check 12.46, size 0.33 pot; unknown opponent: bluff sizes capped at 3/4 pot; best size 0.33 pot: fold equity 25% vs break-even 24%; EV bluff +8 vs EV check/fold +12; in position

### 247-ollama-20261202-185707, hand 33: big pot

Hole **Qd Ts**, final board **Jh 9d Js Kc 8d**, position BTN. Result **+171 chips (+85.5 bb)**, showdown; shown: {'You': 'Qd Ts ()', 'Mike': 'As 9h ()'}.

* **preflop** board -, pot 7, to call 2: equity 19% vs 22% needed (unpaired). **raise to 9** [value, by code] aimed at Deja (loose-passive), John (loose-passive), Mike (loose-passive), George (calling station).
  * why: open-raise QTo (top 17%, BTN opens 34%)
* **preflop** board -, pot 7, to call 2: equity 20% vs 22% needed (unpaired). **raise to 9** [value, by code] aimed at Deja (loose-passive), John (loose-passive), Mike (loose-passive), George (calling station).
  * why: open-raise QTo (top 17%, BTN opens 34%)
* **flop** board Jh 9d Js, pot 37, to call 0: equity 30% vs 0% needed (board pair only). **check** [standard, by code].
  * why: check: equity 30% (board pair only); 3 opponents: too many to bluff
  * bluff engine: recommend=False, fold equity 0.0, EV bluff None vs check None, size None pot; 3 opponents: too many to bluff
* **flop** board Jh 9d Js, pot 37, to call 0: equity 32% vs 0% needed (board pair only). **check** [standard, by code].
  * why: check: equity 32% (board pair only); 3 opponents: too many to bluff
  * bluff engine: recommend=False, fold equity 0.0, EV bluff None vs check None, size None pot; 3 opponents: too many to bluff
* **turn** board Jh 9d Js Kc, pot 37, to call 0: equity 74% vs 0% needed (Straight). **bet to 22** [value, by code] aimed at John (loose-passive), Mike (loose-passive), George (calling station).
  * why: value bet 60% pot: equity 74% vs their ranges (Straight, dry board)
* **river** board Jh 9d Js Kc 8d, pot 103, to call 0: equity 91% vs 0% needed (Straight). **bet to 98** [value, by code] aimed at John (loose-passive), Mike (loose-passive).
  * why: value bet 95% pot: equity 91% vs their ranges (Straight, semi-wet board)
* **river** board Jh 9d Js Kc 8d, pot 103, to call 0: equity 90% vs 0% needed (Straight). **bet to 98** [value, by code] aimed at John (loose-passive), Mike (loose-passive).
  * why: value bet 95% pot: equity 90% vs their ranges (Straight, semi-wet board)

### 247-none-20261202-193007, hand 16: big pot

Hole **As Ah**, final board **Qd 2c Kc Qc 9s**, position BTN. Result **+185 chips (+92.5 bb)**, showdown; shown: {'You': 'As Ah ()', 'Deja': '5h 2h ()'}.

* **preflop** board -, pot 5, to call 2: equity 65% vs 29% needed (pocket pair). **raise to 7** [value, by code] aimed at Deja (calling station), John (loose-passive), George (loose-passive).
  * why: open-raise AA (top 0%, BTN opens 34%)
* **flop** board Qd 2c Kc, pot 48, to call 10: equity 65% vs 17% needed (overpair). **call** [standard, by code].
  * why: call: equity 65% x 0.92 >= price 17% (pot odds 4.8:1)
  * bluff engine: recommend=False, fold equity 0.0, EV bluff None vs check None, size None pot; a calling station is in the hand: value-bet, don't bluff
* **turn** board Qd 2c Kc Qc, pot 86, to call 28: equity 69% vs 25% needed (two pair (one from a paired board)). **call** [standard, by code].
  * why: call: equity 69% x 0.92 >= price 25% (pot odds 3.1:1)
  * bluff engine: recommend=False, fold equity 0.0, EV bluff None vs check None, size None pot; a calling station is in the hand: value-bet, don't bluff
* **river** board Qd 2c Kc Qc 9s, pot 114, to call 0: equity 78% vs 0% needed (two pair (one from a paired board)). **bet to 114** [value, by code] aimed at Deja (calling station).
  * why: value bet 100% pot: equity 78% vs their ranges (two pair (one from a paired board), wet board)

### 247-none-20261202-193007, hand 5: big pot

Hole **Jc Qs**, final board **Jh 2d 5h Qh Kc**, position SB. Result **+197 chips (+98.5 bb)**, no showdown.

* **preflop** board -, pot 7, to call 1: equity 26% vs 12% needed (unpaired). **raise to 10** [value, by code] aimed at Deja (unknown), Mike (unknown), George (unknown).
  * why: open-raise QJo (top 16%, SB opens 29%)
* **flop** board Jh 2d 5h, pot 40, to call 0: equity 53% vs 0% needed (top pair, good kicker). **check** [standard, by code].
  * why: check: equity 53% (top pair, good kicker); 3 opponents: too many to bluff
  * bluff engine: recommend=False, fold equity 0.0, EV bluff None vs check None, size None pot; 3 opponents: too many to bluff
* **flop** board Jh 2d 5h, pot 72, to call 32: equity 51% vs 31% needed (top pair, good kicker). **call** [standard, by code].
  * why: call: equity 51% x 0.82 >= price 31% (pot odds 2.2:1)
  * bluff engine: recommend=False, fold equity 0.0, EV bluff None vs check None, size None pot; 3 opponents: too many to bluff
* **turn** board Jh 2d 5h Qh, pot 136, to call 0: equity 69% vs 0% needed (two pair (both hole cards)). **bet to 102** [value, by code] aimed at Deja (unknown), George (unknown).
  * why: value bet 75% pot: equity 69% vs their ranges (two pair (both hole cards), wet board)
* **river** board Jh 2d 5h Qh Kc, pot 342, to call 0: equity 75% vs 0% needed (two pair (both hole cards)). **bet to 150** [value, by code] aimed at George (unknown).
  * why: value bet 200% pot: equity 75% vs their ranges (two pair (both hole cards), wet board)

## Bankroll by session

![Bankroll by session](bankroll.png)

## Small-model decision latency

![Small-model decision latency](latency.png)

## Tools called by the small model

![Tools called by the small model](tool_usage.png)

## Who made each decision

![Who made each decision](decision_sources.png)
