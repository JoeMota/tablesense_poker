# TableSense Poker: 5-minute demo video script

The file `TableSense_Poker_demo_silent.mp4` is a silent screen recording that follows this script. Read
the narration live over it. Times are mm:ss from the start of the video. The live-play section is sped
up, and the video labels it on screen. The real runtimes are given in the narration.

| Time | On screen | Narration (read live) |
|---|---|---|
| 0:00-0:10 | Title card | "This is TableSense Poker. It's a poker agent that plays a real website using a small language model that runs offline on a plain CPU, and it can explain every bet it makes." |
| 0:10-0:32 | How it decides: perceive, code fast path, close call goes to Qwen with tools, check, act and log | "The agent reads the poker game straight from the web page and plays it with mouse clicks. Normal decisions are made by code in about 50 milliseconds. When a decision is close, it asks Qwen 2.5 3B. Qwen doesn't do the maths itself. It uses tools: one compares the expected value of each option, one checks whether a bluff makes sense, and one describes the opponent. Every answer is checked before the agent clicks, and everything is logged." |
| 0:32-1:47 | **Live play on 247freepoker.com** (screen recording, labeled with its speed-up). Captions at the bottom show the hand, equity, the move and who decided it. Orange caption = a close call sent to the model | "This is a recording of a live session on 247freepoker.com, which uses free play chips against computer players. The text at the bottom is the agent's own reasoning: its cards, its chance of winning compared with the price, the move, and whether the code or the model decided. When the caption turns orange, the code has flagged a close call and is asking Qwen. Each of those calls took about two minutes on this 4-core machine, so we've cut that waiting out. The whole 40-hand session took 33 minutes in real time." |
| 1:47-2:22 | Model-directed semi-bluff: the spot, the code's suggestion, each tool call and its output, the model's decision, the result | "Here's one model decision from our logs. We hold ace-ten on the turn with a straight draw. The code flags it as a semi-bluff spot. Qwen calls compare_options, which rates betting half the pot slightly above checking. It calls bluff_analysis, which estimates the opponent folds 32% of the time, more than the 25% a bet needs to break even. And it calls opponent_profile, which shows Rocky is a very tight player. Qwen bets 40, Rocky folds, and we win the pot. That call took 28 seconds." |
| 2:22-2:42 | The model overrules the code: call becomes fold | "Sometimes the model disagrees with the code. Here the code wanted to call with king-jack suited. The tools rated calling slightly negative and showed a calling station in the hand, so Qwen folded instead. One weakness is that it often submits no written reason. The tool outputs are logged, so we can still see why." |
| 2:42-3:15 | Chart: the same 25 close-call spots for code alone, Qwen with no tools, Qwen with tools on the first run, and Qwen with tools plus the answer fix | "Do the tools matter? Every approach here faces the same 25 hard spots. On its own, the code picks the option our EV tool rates best 36% of the time. Qwen with no tools gives a legal answer 100% of the time and picks the best option 0% of the time; it mostly shoves all-in. With tools and the answer fix, Qwen gives a legal answer 92% of the time and agrees with the EV tool 84% of the time. To be fair, 'best' here is our own estimate, so this shows the model reads and uses the tools, not that its play is perfect." |
| 3:15-3:37 | Live results on 247freepoker.com: the Qwen agent vs code only | "On the live site, the Qwen agent won 128 chips in 40 hands with no illegal moves. The code-only agent, run again after a fix, finished at +257 chips (+128 bb, 39 hands). That's far too few hands to say which one is better. While testing live, we also caught a scoring bug: pots we won were counted before the chips arrived. We fixed it by waiting until the chip totals add up." |
| 3:37-3:57 | Failure 1: illegal answers. 40% legal before the fix, 92% after | "Now the failures. In our first cloud run, Qwen often typed an option name like 'raise half pot' instead of an action. Only 40% of its answers were legal. The agent stayed safe because it falls back to the code's move and never clicks anything illegal. But the model's input was wasted. We now map those option names to the right legal move, and legal answers went up to 92%." |
| 3:57-4:25 | Failure 2: an obedient model copies the tool's blind spot (three bluff raises, -1,606 chips, stop-loss), then the bluff veto | "Fixing that exposed a second failure. Once its answers were accepted, Qwen always took whatever option the EV tool rated highest, even shoving all-in with king-jack into a calling station, after the bluff tool had said no. It lost 1,606 chips in 7 hands before the stop-loss ended the session. Our fix is a bluff veto: the model can't turn a call into a bluff unless the bluff tool agrees. " |
| 4:25-4:45 | When, why and how it bets and bluffs: tool usage chart and the bet breakdown | "Because every bet is logged with its tools, its target and its result, we can study how the agent bets. Most of its profit came from value bets against the maniac and the calling station, not from bluffs. When the model is asked, it almost always uses the tools in the same order: compare options, check the bluff, look up the opponent, then decide." |
| 4:45-5:00 | What we learned, plus the repo link | "In short: a 3-billion-parameter model on a CPU can run a live game agent, as long as code handles the routine moves, tools do the maths, and every answer is checked. The main limits are speed and a model that trusts its tools too much. Thank you." |

## Shot list and sources

| Shot | Source file |
|---|---|
| Title, architecture, inspector, chart, failure and summary cards | `video/build_cards.py` renders them from the logged runs into `video/cards/*.png` |
| Live play | Playwright recording of `run_agent.py --env 247 --llm ollama` with `RECORD_VIDEO_DIR` set, in Google Cloud Shell. The trace is `results/pass2/video_run/*.jsonl` |
| Semi-bluff and fold decisions | `results/gcp/runs/sim-ollama-20261202-045851.jsonl`, hands 145 and 118 |
| Benchmark chart | `results/gcp/slm_benchmark_*.json`, `results/pass2/slm_benchmark_qwen2.5_3b_*.json` |
| Failure 2 | `results/pass2/runs/sim-ollama-20261202-193003.jsonl` |
| Bets and tool usage | `results/gcp/analysis/report.md`, `tool_usage.png` |

## Rehearsal notes

* The video lasts 5:00. With three slides at about 2:50, the total stays under 8 minutes.
* If you go over time, trim the 2:22-2:42 segment (the model overruling the code) first.
* Say the real runtimes out loud: 28 s for the logged model call, about 2 minutes per call on Cloud Shell, and 33 minutes for the 40-hand live session.
