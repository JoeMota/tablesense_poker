# Run analysis

6 sessions, 360 hands, 551 decisions, 97 tool calls, 78 model steps.

| run | env | model | hands | net_bb | bb_per_100 | model_calls | model_changed_action | fallbacks | bluffs | bluffs_won_no_showdown | failed_clicks | model_ms_p50 | model_ms_p90 | tokens_in | tokens_out | stop_reason |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 247-none-20261202-051345 | 247 | none | 0 | 0.0 | 0.0 | 0 | 0 | 0 | 0 | 0 | 0 |  |  | 0 | 0 |  |
| 247-ollama-20261202-051530 | 247 | qwen2.5:3b | 0 | 0.0 | 0.0 | 0 | 0 | 0 | 0 | 0 | 0 |  |  | 0 | 0 |  |
| browser-ollama-20261202-050723 | browser | qwen2.5:3b | 60 | 139.8 | 233.1 | 6 | 0 | 3 | 1 | 1 | 0 | 24174 | 28291 | 21420 | 701 | hand limit 60 reached |
| sim-none-20261202-051337 | sim | none | 150 | 347.9 | 232.0 | 0 | 0 | 0 | 1 | 1 | 0 |  |  | 0 | 0 | hand limit 150 reached |
| sim-ollama-20261202-045851 | sim | qwen2.5:3b | 150 | 241.6 | 161.0 | 19 | 1 | 7 | 2 | 1 | 0 | 22991 | 34281 | 78452 | 2327 | hand limit 150 reached |
| sim-ollama-20261202-051318 | sim | llama3.2:3b | 0 | 0.0 | 0.0 | 0 | 0 | 0 | 0 | 0 | 0 |  |  | 0 | 0 |  |

## Model-judged decisions by street

| street | judged | model changed the action |
|---|---|---|
| preflop | 12 | 1 |
| flop | 3 | 0 |
| turn | 6 | 0 |
| river | 4 | 0 |

## Bets and raises by kind (value, bluff, semi-bluff ...)

| group | bets | won, all folded | won at showdown | lost | net of those hands (bb) |
|---|---|---|---|---|---|
| value | 104 | 53 | 32 | 19 | +526.1 |
| bluff | 3 | 2 | 0 | 1 | -49.4 |
| semi-bluff | 1 | 1 | 0 | 0 | +3.0 |

## By street and kind

| group | bets | won, all folded | won at showdown | lost | net of those hands (bb) |
|---|---|---|---|---|---|
| preflop / value | 65 | 38 | 9 | 18 | +267.4 |
| turn / value | 14 | 4 | 9 | 1 | +369.4 |
| river / value | 13 | 4 | 9 | 0 | +427.0 |
| flop / value | 12 | 7 | 5 | 0 | +428.6 |
| flop / bluff | 3 | 2 | 0 | 1 | -49.4 |
| turn / semi-bluff | 1 | 1 | 0 | 0 | +3.0 |

## By the opponent targeted (heads-up: their style; otherwise multiway)

| group | bets | won, all folded | won at showdown | lost | net of those hands (bb) |
|---|---|---|---|---|---|
| multiway (2 opponents) | 31 | 21 | 3 | 7 | +64.9 |
| calling station | 17 | 8 | 9 | 0 | +165.1 |
| multiway (3 opponents) | 15 | 2 | 6 | 7 | +66.2 |
| maniac | 13 | 9 | 4 | 0 | +199.6 |
| multiway (4 opponents) | 12 | 6 | 2 | 4 | +56.0 |
| rock | 10 | 10 | 0 | 0 | +12.5 |
| tight-aggressive | 8 | 0 | 6 | 2 | +84.7 |
| unknown | 2 | 0 | 2 | 0 | +20.6 |

## By who decided (code fast path, small model, risk override)

| group | bets | won, all folded | won at showdown | lost | net of those hands (bb) |
|---|---|---|---|---|---|
| code | 101 | 53 | 29 | 19 | +526.1 |
| slm | 5 | 2 | 2 | 1 | +134.1 |
| slm-fallback | 2 | 1 | 1 | 0 | +136.9 |

## How the small model used its tools

25 model-judged decisions, 97 tool calls, 3.9 calls per decision.

| tool | calls | share of judged decisions that called it |
|---|---|---|
| compare_options | 25 | 100% |
| submit_decision | 25 | 100% |
| bluff_analysis | 24 | 96% |
| opponent_profile | 23 | 76% |

Most common tool sequences:

| sequence | decisions |
|---|---|
| compare_options → bluff_analysis → opponent_profile → submit_decision | 15 |
| compare_options → bluff_analysis → submit_decision | 5 |
| compare_options → bluff_analysis → opponent_profile → opponent_profile → submit_decision | 4 |
| compare_options → submit_decision | 1 |

## Example hands (when, why and how it bet or bluffed)

### sim-ollama-20261202-045851, hand 36: bluff called/failed

Hole **Qd Ad**, final board **Ks 4c 8s Qh 3d**, position BTN. Result **-1077 chips (-53.9 bb)**, showdown; shown: {'Hero': 'Qd Ad (Pair)', 'Rocky': 'Kh Kc (Trips)'}.

* **preflop** board -, pot 30, to call 20: equity 39% vs 40% needed (unpaired). **raise to 50** [value, by code] aimed at Rocky (tight-aggressive), Max (loose-aggressive).
  * why: open-raise AQs (top 4%, BTN opens 57%)
* **preflop** board -, pot 220, to call 100: equity 40% vs 31% needed (unpaired). **call** [standard, by code].
  * why: call: equity 40% x realisation 0.90 + implied odds >= price 31%
* **flop** board Ks 4c 8s, pot 320, to call 0: equity 18% vs 0% needed (no pair). **bet to 106** [bluff, by slm] aimed at Rocky (tight-aggressive).
  * why: bluff: best size 0.33 pot: fold equity 39% vs break-even 25%; EV bluff +103 vs EV check/fold +48; A/K-high board favours the raiser; in position
  * code proposed: bet to 106 (bluff: best size 0.33 pot: fold equity 39% vs break-even 25%; EV bluff +103 vs EV check/fold +48; A/K-high board favours the raiser; in position)
  * bluff engine: recommend=True, fold equity 0.39, EV bluff 102.87 vs check 47.87, size 0.33 pot; best size 0.33 pot: fold equity 39% vs break-even 25%; EV bluff +103 vs EV check/fold +48; A/K-high board favours the raiser; in position
  * tool `compare_options`({}) → {"options": {"check": 51.81, "bet_0.5pot": {"to": 160, "ev": 76.76, "fold_equity": 0.385}, "bet_0.75pot": {"to": 240, "ev": 57.58, "fold_equity": 0.423}, "bet_1
  * tool `bluff_analysis`({}) → {"recommend": true, "kind": "bluff", "size_frac": 0.33, "to": 106, "fold_equity": 0.39, "ev_bluff": 102.87, "ev_check": 47.87, "reasons": ["best size 0.33 pot: 
  * tool `submit_decision`({"action": "bet", "amount": 106, "why": "bluff: best size 0.33 pot: fold equity ) → {"received": {"action": "bet", "amount": 106, "why": "bluff: best size 0.33 pot: fold equity 39% vs break-even 25%; EV bluff +103 vs EV check/fold +48; A/K-high
  * model time 21.6 s, 3 steps, 3798 tokens in / 118 out
* **turn** board Ks 4c 8s Qh, pot 532, to call 0: equity 61% vs 0% needed (middle pair). **bet to 293** [value, by code] aimed at Rocky (tight-aggressive).
  * why: value bet 55% pot: equity 61% vs their ranges (middle pair, semi-wet board)
* **river** board Ks 4c 8s Qh 3d, pot 1646, to call 528: equity 58% vs 24% needed (middle pair). **call** [standard, by code].
  * why: call: equity 58% x 1.00 >= price 24% (pot odds 3.1:1)
  * bluff engine: recommend=False, fold equity 0.0, EV bluff None vs check None, size None pot; facing a bet from a player who rarely folds: no raise-bluff

### sim-ollama-20261202-045851, hand 145: bluff worked

Hole **Ts Ac**, final board **7d 8c Ks 9c**, position SB. Result **+60 chips (+3.0 bb)**, no showdown.

* **preflop** board -, pot 30, to call 10: equity 35% vs 25% needed (unpaired). **raise to 60** [value, by code] aimed at Rocky (rock).
  * why: open-raise ATo (top 11%, SB opens 70%)
* **flop** board 7d 8c Ks, pot 120, to call 0: equity 15% vs 0% needed (no pair). **check** [standard, by code].
  * why: check: equity 15% (no pair); marginal +EV: mixed at ~40% (balanced bluff share 20%) -> no bluff this time
  * bluff engine: recommend=False, fold equity 0.317, EV bluff 26.02 vs check 12.49, size 0.33 pot; best size 0.33 pot: fold equity 32% vs break-even 25%; EV bluff +26 vs EV check/fold +12; we raised preflop, so our range is stronger here; A/K-high board favours the raiser
* **turn** board 7d 8c Ks 9c, pot 120, to call 0: equity 21% vs 0% needed (no pair). **bet to 40** [semi-bluff, by slm] aimed at Rocky (rock).
  * why: semi-bluff: best size 0.33 pot: fold equity 32% vs break-even 25%; EV bluff +32 vs EV check/fold +18; we raised preflop, so our range is stronger here; A/K-high board favours the raiser
  * code proposed: bet to 40 (semi-bluff: best size 0.33 pot: fold equity 32% vs break-even 25%; EV bluff +32 vs EV check/fold +18; we raised preflop, so our range is stronger here; A/K-high board favours the raiser)
  * bluff engine: recommend=True, fold equity 0.318, EV bluff 32.33 vs check 17.67, size 0.33 pot; best size 0.33 pot: fold equity 32% vs break-even 25%; EV bluff +32 vs EV check/fold +18; we raised preflop, so our range is stronger here; A/K-high board favours the raiser
  * tool `compare_options`({}) → {"options": {"check": 20.69, "bet_0.5pot": {"to": 60, "ev": 20.85, "fold_equity": 0.302}, "bet_0.75pot": {"to": 90, "ev": 12.63, "fold_equity": 0.34}, "bet_1.0p
  * tool `bluff_analysis`({}) → {"recommend": true, "kind": "semi-bluff", "size_frac": 0.33, "to": 40, "fold_equity": 0.318, "ev_bluff": 32.33, "ev_check": 17.67, "reasons": ["best size 0.33 p
  * tool `opponent_profile`({}) → [{"name": "Rocky", "hands": 144, "vpip": 0.061, "pfr": 0.034, "3bet": 0.023, "af": 1.67, "cbet": 0.491, "fold_to_bet": 0.287, "wtsd": 0.72, "style": "rock", "sh
  * tool `submit_decision`({"action": "bet", "amount": 40, "why": "semi-bluff: best size 0.33 pot: fold equ) → {"received": {"action": "bet", "amount": 40, "why": "semi-bluff: best size 0.33 pot: fold equity 32% vs break-even 25%; EV bluff +32 vs EV check/fold +18; we ra
  * model time 28.3 s, 4 steps, 5766 tokens in / 144 out

### sim-ollama-20261202-045851, hand 118: model changed the code's action

Hole **Jh Kh**, final board **3c 4h Js 2h As**, position UTG. Result **-60 chips (-3.0 bb)**, showdown; shown: {'Carl': 'Jd Ac (Two Pair)', 'Tina': '8d 8h (Pair)'}.

* **preflop** board -, pot 30, to call 20: equity 22% vs 40% needed (unpaired). **raise to 60** [value, by code] aimed at Rocky (rock), Max (maniac), Carl (calling station), Tina (regular).
  * why: open-raise KJs (top 6%, UTG opens 15%)
* **preflop** board -, pot 300, to call 120: equity 30% vs 29% needed (unpaired). **fold** [standard, by slm].
  * why: (the model gave no reason)
  * code proposed: call (call: equity 30% x realisation 0.90 + implied odds >= price 29%)
  * tool `compare_options`({}) → {"options": {"fold": 0.0, "call": -3.46, "raise_0.5pot": {"to": 390, "ev": -6.05, "fold_equity": 0.304}, "raise_0.75pot": {"to": 495, "ev": -46.04, "fold_equity
  * tool `bluff_analysis`({}) → {"recommend": false, "kind": "none", "size_frac": null, "to": null, "fold_equity": 0.0, "ev_bluff": null, "ev_check": null, "reasons": ["a calling station is in
  * tool `opponent_profile`({"name": "Carl"}) → [{"name": "Carl", "hands": 117, "vpip": 0.506, "pfr": 0.025, "3bet": 0.006, "af": 0.2, "cbet": 0.6, "fold_to_bet": 0.053, "wtsd": 0.806, "style": "calling stati
  * tool `submit_decision`({"action": "fold", "amount": 0}) → {"received": {"action": "fold", "amount": 0, "why": ""}}
  * model time 13.8 s, 2 steps, 2212 tokens in / 80 out

### browser-ollama-20261202-050723, hand 44: bluff worked

Hole **5h 8s**, final board **5c 6c 3s**, position BB. Result **+30 chips (+1.5 bb)**, no showdown.

* **preflop** board -, pot 50, to call 0: equity 27% vs 0% needed (unpaired). **check** [standard, by code].
  * why: 85o not strong enough to raise from BB; check option
* **flop** board 5c 6c 3s, pot 50, to call 0: equity 51% vs 0% needed (middle pair). **bet to 20** [bluff, by slm] aimed at Rocky (rock).
  * why: bluff: best size 0.33 pot: fold equity 39% vs break-even 29%; EV bluff +28 vs EV check/fold +18; wet board: many hands continue; clearly +EV
  * code proposed: bet to 20 (bluff: best size 0.33 pot: fold equity 39% vs break-even 29%; EV bluff +28 vs EV check/fold +18; wet board: many hands continue; clearly +EV)
  * bluff engine: recommend=True, fold equity 0.386, EV bluff 28.15 vs check 17.85, size 0.33 pot; best size 0.33 pot: fold equity 39% vs break-even 29%; EV bluff +28 vs EV check/fold +18; wet board: many hands continue; clearly +EV
  * tool `compare_options`({}) → {"options": {"check": 20.91, "bet_0.5pot": {"to": 25, "ev": 28.53, "fold_equity": 0.416}, "bet_0.75pot": {"to": 38, "ev": 28.3, "fold_equity": 0.455}, "bet_1.0p
  * tool `submit_decision`({"amount": 20, "why": "bluff: best size 0.33 pot: fold equity 39% vs break-even ) → {"received": {"action": "bet", "amount": 20, "why": "bluff: best size 0.33 pot: fold equity 39% vs break-even 29%; EV bluff +28 vs EV check/fold +18; wet board:
  * model time 16.4 s, 2 steps, 2214 tokens in / 97 out

### sim-ollama-20261202-045851, hand 114: big pot

Hole **7h Kd**, final board **Ad 6d 3d 3c Ah**, position BB. Result **+1826 chips (+91.3 bb)**, showdown; shown: {'Hero': '7h Kd (Two Pair)', 'Max': 'Td 8h (Two Pair)', 'Carl': 'Jc 8s (Two Pair)'}.

* **preflop** board -, pot 70, to call 0: equity 29% vs 0% needed (unpaired). **check** [standard, by code].
  * why: K7o not strong enough to raise from BB; check option
* **flop** board Ad 6d 3d, pot 70, to call 0: equity 45% vs 0% needed (no pair). **check** [standard, by code].
  * why: check: equity 45% (no pair); a calling station is in the hand: value-bet, don't bluff
  * bluff engine: recommend=False, fold equity 0.0, EV bluff None vs check None, size None pot; a calling station is in the hand: value-bet, don't bluff
* **flop** board Ad 6d 3d, pot 178, to call 54: equity 47% vs 23% needed (no pair). **call** [standard, by code].
  * why: call: equity 47% x 0.82 + implied >= price 23% (pot odds 3.3:1)
  * bluff engine: recommend=False, fold equity 0.0, EV bluff None vs check None, size None pot; a calling station is in the hand: value-bet, don't bluff
* **turn** board Ad 6d 3d 3c, pot 232, to call 0: equity 32% vs 0% needed (board pair only). **check** [standard, by code].
  * why: check: equity 32% (board pair only); a calling station is in the hand: value-bet, don't bluff
  * bluff engine: recommend=False, fold equity 0.0, EV bluff None vs check None, size None pot; a calling station is in the hand: value-bet, don't bluff
* **turn** board Ad 6d 3d 3c, pot 616, to call 192: equity 31% vs 24% needed (board pair only). **call** [standard, by code].
  * why: call: equity 31% x 0.82 + implied >= price 24% (pot odds 3.2:1)
  * bluff engine: recommend=False, fold equity 0.0, EV bluff None vs check None, size None pot; a calling station is in the hand: value-bet, don't bluff
* **river** board Ad 6d 3d 3c Ah, pot 808, to call 0: equity 22% vs 0% needed (two pair (one from a paired board)). **check** [standard, by code].
  * why: check: equity 22% (two pair (one from a paired board)); a calling station is in the hand: value-bet, don't bluff
  * bluff engine: recommend=False, fold equity 0.0, EV bluff None vs check None, size None pot; a calling station is in the hand: value-bet, don't bluff
* **river** board Ad 6d 3d 3c Ah, pot 2092, to call 642: equity 26% vs 23% needed (two pair (one from a paired board)). **call** [standard, by slm].
  * why: call: equity 26% x 1.00 >= price 23% (pot odds 3.3:1)
  * code proposed: call (call: equity 26% x 1.00 >= price 23% (pot odds 3.3:1))
  * bluff engine: recommend=False, fold equity 0.0, EV bluff None vs check None, size None pot; a calling station is in the hand: value-bet, don't bluff
  * tool `compare_options`({}) → {"options": {"fold": 0.0, "call": 77.86, "raise_0.5pot": {"to": 2009, "ev": -1159.43, "fold_equity": 0.078}, "raise_0.75pot": {"to": 2692, "ev": -1522.06, "fold
  * tool `bluff_analysis`({}) → {"recommend": false, "kind": "none", "size_frac": null, "to": null, "fold_equity": 0.0, "ev_bluff": null, "ev_check": null, "reasons": ["a calling station is in
  * tool `opponent_profile`({}) → [{"name": "Max", "hands": 113, "vpip": 0.49, "pfr": 0.34, "3bet": 0.15, "af": 4.75, "cbet": 0.621, "fold_to_bet": 0.344, "wtsd": 0.828, "style": "maniac", "show
  * tool `submit_decision`({"action": "call", "amount": null, "why": "call: equity 26% x 1.00 >= price 23% ) → {"received": {"action": "call", "amount": null, "why": "call: equity 26% x 1.00 >= price 23% (pot odds 3.3:1)"}}
  * model time 26.7 s, 4 steps, 5621 tokens in / 109 out

### sim-ollama-20261202-045851, hand 9: big pot

Hole **Qs 8c**, final board **7h 4c 8d 8h 9d**, position BB. Result **+1628 chips (+81.4 bb)**, showdown; shown: {'Hero': 'Qs 8c (Trips)', 'Tina': '4h As (Two Pair)'}.

* **preflop** board -, pot 40, to call 0: equity 38% vs 0% needed (unpaired). **check** [standard, by code].
  * why: Q8o not strong enough to raise from BB; check option
* **flop** board 7h 4c 8d, pot 40, to call 0: equity 70% vs 0% needed (top pair, good kicker). **bet to 22** [value, by code] aimed at Tina (tight-aggressive).
  * why: value bet 55% pot: equity 70% vs their ranges (top pair, good kicker, semi-wet board)
* **turn** board 7h 4c 8d 8h, pot 133, to call 49: equity 92% vs 27% needed (trips). **raise to 176** [value, by code] aimed at Tina (tight-aggressive).
  * why: raise for value: equity 92% (trips)
* **river** board 7h 4c 8d 8h 9d, pot 675, to call 239: equity 94% vs 26% needed (trips). **raise to 1602** [value, by slm] aimed at Tina (tight-aggressive).
  * why: raise for value: equity 94% (trips)
  * code proposed: raise to 924 (raise for value: equity 94% (trips))
  * tool `compare_options`({}) → {"options": {"fold": 0.0, "call": 619.52, "raise_0.5pot": {"to": 696, "ev": 831.43, "fold_equity": 0.103}, "raise_0.75pot": {"to": 924, "ev": 970.22, "fold_equi
  * tool `bluff_analysis`({}) → {"recommend": false, "kind": "none", "size_frac": null, "to": null, "fold_equity": 0.0, "ev_bluff": null, "ev_check": null, "reasons": ["strong hand: this is a 
  * tool `opponent_profile`({"name": "Tina"}) → [{"name": "Tina", "hands": 8, "vpip": 0.328, "pfr": 0.195, "3bet": 0.044, "af": 2.25, "cbet": 0.55, "fold_to_bet": 0.56, "wtsd": 0.295, "style": "tight-aggressi
  * tool `submit_decision`({"action": "raise", "amount": 1602, "why": "raise for value: equity 94% (trips)") → {"received": {"action": "raise", "amount": 1602, "why": "raise for value: equity 94% (trips)"}}
  * model time 14.9 s, 2 steps, 2180 tokens in / 102 out

### browser-ollama-20261202-050723, hand 49: big pot

Hole **Ah Ks**, final board **Jd As 8s 2c 9c**, position BB. Result **+2040 chips (+102.0 bb)**, showdown; shown: {'Hero': 'Ah Ks (Pair)', 'Max': '6s Ad (Pair)'}.

* **preflop** board -, pot 90, to call 40: equity 63% vs 31% needed (unpaired). **raise to 240** [value, by code] aimed at Max (maniac).
  * why: re-raise for value: equity 63% vs their ranges (threshold 58%)
* **flop** board Jd As 8s, pot 490, to call 0: equity 83% vs 0% needed (top pair, good kicker). **bet to 368** [value, by code] aimed at Max (maniac).
  * why: value bet 75% pot: equity 83% vs their ranges (top pair, good kicker, semi-wet board)
* **turn** board Jd As 8s 2c, pot 1226, to call 0: equity 87% vs 0% needed (top pair, good kicker). **bet to 1103** [value, by slm-fallback] aimed at Max (maniac).
  * why: value bet 90% pot: equity 87% vs their ranges (top pair, good kicker, semi-wet board)
  * code proposed: bet to 1103 (value bet 90% pot: equity 87% vs their ranges (top pair, good kicker, semi-wet board))
  * tool `compare_options`({}) → {"options": {"check": 873.32, "bet_0.5pot": {"to": 613, "ev": 1291.81, "fold_equity": 0.157}, "bet_0.75pot": {"to": 920, "ev": 1434.89, "fold_equity": 0.168}, "
  * tool `bluff_analysis`({}) → {"recommend": false, "kind": "none", "size_frac": null, "to": null, "fold_equity": 0.0, "ev_bluff": null, "ev_check": null, "reasons": ["strong hand: this is a 
  * tool `opponent_profile`({}) → [{"name": "Max", "hands": 48, "vpip": 0.629, "pfr": 0.502, "3bet": 0.259, "af": 7.2, "cbet": 0.686, "fold_to_bet": 0.508, "wtsd": 0.698, "style": "maniac", "sho
  * tool `submit_decision`({"amount": 1584, "why": "value bet 90% pot: equity 87% vs their ranges (top pair) → {"received": {"action": "bet_all-in", "amount": 1584, "why": "value bet 90% pot: equity 87% vs their ranges (top pair, good kicker, semi-wet board)"}}
  * model time 24.2 s, 4 steps, 5218 tokens in / 114 out
* **river** board Jd As 8s 2c 9c, pot 3432, to call 0: equity 82% vs 0% needed (top pair, good kicker). **bet to 481** [value, by slm] aimed at Max (maniac).
  * why: value bet 100% pot: equity 82% vs their ranges (top pair, good kicker, wet board)
  * code proposed: bet to 481 (value bet 100% pot: equity 82% vs their ranges (top pair, good kicker, wet board))
  * tool `compare_options`({}) → {"options": {"check": 2806.35, "bet_0.5pot": {"to": 481, "ev": 2803.49, "fold_equity": 0.075}, "bet_0.75pot": {"to": 481, "ev": 2803.49, "fold_equity": 0.075}, 
  * tool `bluff_analysis`({}) → {"recommend": false, "kind": "none", "size_frac": null, "to": null, "fold_equity": 0.0, "ev_bluff": null, "ev_check": null, "reasons": ["strong hand: this is a 
  * tool `opponent_profile`({"name": "Max"}) → [{"name": "Max", "hands": 48, "vpip": 0.629, "pfr": 0.502, "3bet": 0.259, "af": 7.2, "cbet": 0.686, "fold_to_bet": 0.508, "wtsd": 0.698, "style": "maniac", "sho
  * tool `submit_decision`({"why": "value bet 100% pot: equity 82% vs their ranges (top pair, good kicker, ) → {"received": {"action": "bet", "amount": 481, "why": "value bet 100% pot: equity 82% vs their ranges (top pair, good kicker, wet board)"}}
  * model time 23.6 s, 3 steps, 3810 tokens in / 114 out

### sim-none-20261202-051337, hand 145: bluff worked

Hole **Ts Ac**, final board **7d 8c Ks**, position SB. Result **+60 chips (+3.0 bb)**, no showdown.

* **preflop** board -, pot 30, to call 10: equity 35% vs 25% needed (unpaired). **raise to 60** [value, by code] aimed at Rocky (rock).
  * why: open-raise ATo (top 11%, SB opens 70%)
* **flop** board 7d 8c Ks, pot 120, to call 0: equity 15% vs 0% needed (no pair). **bet to 40** [bluff, by code] aimed at Rocky (rock).
  * why: bluff: best size 0.33 pot: fold equity 38% vs break-even 25%; EV bluff +35 vs EV check/fold +13; we raised preflop, so our range is stronger here; A/K-high board favours the raiser
  * bluff engine: recommend=True, fold equity 0.38, EV bluff 34.66 vs check 12.52, size 0.33 pot; best size 0.33 pot: fold equity 38% vs break-even 25%; EV bluff +35 vs EV check/fold +13; we raised preflop, so our range is stronger here; A/K-high board favours the raiser

### sim-none-20261202-051337, hand 114: big pot

Hole **7h Kd**, final board **Ad 6d 3d 3c Ah**, position BB. Result **+2526 chips (+126.3 bb)**, showdown; shown: {'Hero': '7h Kd (Two Pair)', 'Max': 'Td 8h (Two Pair)', 'Carl': 'Jc 8s (Two Pair)'}.

* **preflop** board -, pot 70, to call 0: equity 30% vs 0% needed (unpaired). **check** [standard, by code].
  * why: K7o not strong enough to raise from BB; check option
* **flop** board Ad 6d 3d, pot 70, to call 0: equity 47% vs 0% needed (no pair). **check** [standard, by code].
  * why: check: equity 47% (no pair); a calling station is in the hand: value-bet, don't bluff
  * bluff engine: recommend=False, fold equity 0.0, EV bluff None vs check None, size None pot; a calling station is in the hand: value-bet, don't bluff
* **flop** board Ad 6d 3d, pot 216, to call 73: equity 46% vs 25% needed (no pair). **call** [standard, by code].
  * why: call: equity 46% x 0.82 + implied >= price 25% (pot odds 3.0:1)
  * bluff engine: recommend=False, fold equity 0.0, EV bluff None vs check None, size None pot; a calling station is in the hand: value-bet, don't bluff
* **turn** board Ad 6d 3d 3c, pot 289, to call 0: equity 32% vs 0% needed (board pair only). **check** [standard, by code].
  * why: check: equity 32% (board pair only); a calling station is in the hand: value-bet, don't bluff
  * bluff engine: recommend=False, fold equity 0.0, EV bluff None vs check None, size None pot; a calling station is in the hand: value-bet, don't bluff
* **turn** board Ad 6d 3d 3c, pot 783, to call 247: equity 28% vs 24% needed (board pair only). **call** [standard, by code].
  * why: call: equity 28% x 0.82 + implied >= price 24% (pot odds 3.2:1)
  * bluff engine: recommend=False, fold equity 0.0, EV bluff None vs check None, size None pot; a calling station is in the hand: value-bet, don't bluff
* **river** board Ad 6d 3d 3c Ah, pot 1030, to call 0: equity 23% vs 0% needed (two pair (one from a paired board)). **check** [standard, by code].
  * why: check: equity 23% (two pair (one from a paired board)); a calling station is in the hand: value-bet, don't bluff
  * bluff engine: recommend=False, fold equity 0.0, EV bluff None vs check None, size None pot; a calling station is in the hand: value-bet, don't bluff
* **river** board Ad 6d 3d 3c Ah, pot 2866, to call 918: equity 29% vs 24% needed (two pair (one from a paired board)). **call** [standard, by code].
  * why: call: equity 29% x 1.00 >= price 24% (pot odds 3.1:1)
  * bluff engine: recommend=False, fold equity 0.0, EV bluff None vs check None, size None pot; a calling station is in the hand: value-bet, don't bluff

### sim-ollama-20261202-045851, hand 89: big pot

Hole **6d 8d**, final board **8c 2h 6h Kd 3c**, position BB. Result **+699 chips (+35.0 bb)**, no showdown.

* **preflop** board -, pot 150, to call 40: equity 28% vs 21% needed (unpaired). **call** [standard, by code].
  * why: call: equity 28% x realisation 0.80 + implied odds >= price 21%
* **flop** board 8c 2h 6h, pot 190, to call 0: equity 77% vs 0% needed (two pair (both hole cards)). **bet to 142** [value, by code] aimed at Max (maniac), Carl (calling station).
  * why: value bet 75% pot: equity 77% vs their ranges (two pair (both hole cards), semi-wet board)
* **turn** board 8c 2h 6h Kd, pot 474, to call 0: equity 88% vs 0% needed (two pair (both hole cards)). **bet to 427** [value, by code] aimed at Carl (calling station).
  * why: value bet 90% pot: equity 88% vs their ranges (two pair (both hole cards), semi-wet board)
* **river** board 8c 2h 6h Kd 3c, pot 1328, to call 0: equity 96% vs 0% needed (two pair (both hole cards)). **bet to 2615** [value, by slm-fallback] aimed at Carl (calling station).
  * why: value bet 197% pot: equity 96% vs their ranges (two pair (both hole cards), wet board)
  * code proposed: bet to 2615 (value bet 197% pot: equity 96% vs their ranges (two pair (both hole cards), wet board))
  * tool `compare_options`({}) → {"options": {"check": 1272.62, "bet_0.5pot": {"to": 664, "ev": 1622.09, "fold_equity": 0.015}, "bet_0.75pot": {"to": 996, "ev": 1856.01, "fold_equity": 0.021}, 
  * tool `bluff_analysis`({}) → {"recommend": false, "kind": "none", "size_frac": null, "to": null, "fold_equity": 0.0, "ev_bluff": null, "ev_check": null, "reasons": ["a calling station is in
  * tool `submit_decision`({"why": "value bet 197% pot: equity 96% vs their ranges (two pair (both hole car) → {"received": {"action": "bet_all-in", "amount": 2615, "why": "value bet 197% pot: equity 96% vs their ranges (two pair (both hole cards), wet board)"}}
  * model time 17.9 s, 3 steps, 3609 tokens in / 97 out

## Bankroll by session

![Bankroll by session](bankroll.png)

## Small-model decision latency

![Small-model decision latency](latency.png)

## Tools called by the small model

![Tools called by the small model](tool_usage.png)

## Who made each decision

![Who made each decision](decision_sources.png)
