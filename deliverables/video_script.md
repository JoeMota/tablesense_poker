# TableSense Poker: 5-minute demo video script

The file `TableSense_Poker_demo_silent.mp4` is a silent screen recording that follows this script. Read
the narration live over it. Times are mm:ss from the start of the video. The live-play section is sped
up, and the video labels each clip with its speed and real clock time. The real runtimes are given in the narration.

## Speaker plan (Team TableSense)

| Part | Speaker | Slides | Video |
|---|---|---|---|
| 1 | Joe Mota | Slide 1: title, team, problem (about 40 s) | 0:00-1:23: intro, how it decides, live hands 2 and 3 |
| 2 | Daniel Reyes | Slide 2, first half: objective, user, flow (about 35 s) | 1:23-2:53: live hand 5 (value raise, semi-bluff win), Qwen's logged bluff |
| 3 | Rogelio Lozano | Slide 2, second half: example, hardest part, limitation (about 35 s) | 2:53-3:51: Qwen overrules the code, the comparison chart |
| 4 | Gerardo Sillas | Slide 3: built vs reused, who did what (about 50 s) | 3:51-5:00: live results, how it bets, wrap-up |

Handoffs: each speaker ends with "...and now <next name>." In the video, the speaker changes at 1:23, 2:53 and 3:51 (the clock stamp in the bottom right corner shows the time). Backup slides 4-6 (metrics, agentic flow, tools) are for Q&A; whoever is asked answers.

| Time | Speaker | On screen | Narration (read live) |
|---|---|---|---|
| 0:00-0:08 | **Joe Mota** | Title card | "This is TableSense Poker: a poker agent that plays a real website with a small language model running offline on a plain CPU, and it explains every bet." |
| 0:08-0:28 | Joe Mota | How it decides: see, code fast path, close call goes to Qwen with tools, check, act and log | "The agent reads the game straight from the web page and clicks like a player. Routine moves are made by code in a tenth of a second. Close calls go to Qwen 2.5 3B, which uses our tools: one compares the value of each option, one checks whether a bluff makes sense, one describes the opponent. Every answer is checked before the agent clicks, and everything is logged." |
| 0:28-0:51 | Joe Mota | **Live game, hand 2** (2x): checks down 3-2, river call, wins with three of a kind | "This is the agent playing a real game on 247freepoker.com with free chips against computer players. It recorded this itself. The caption at the bottom is its live reasoning. Here it checks for free cards, makes a cheap call on the river, and wins with three of a kind." |
| 0:51-1:23 | Joe Mota | **Hand 3**: close call flagged (orange) → card "5 min 7 s cut" → Qwen folds | "Hand three is a close call, so the caption turns orange and the agent asks Qwen. On this 4-core machine with no GPU, Qwen took five minutes, so we cut the wait. It checked compare_options and bluff_analysis and folded: 17% equity against a 31% price. A good fold that cost only two chips." *(Hand off to Daniel.)* |
| 1:23-1:48 | **Daniel Reyes** | **Hand 5**: A♠Q♠ value raise preflop, then a call on the flop with the nut flush draw (1.5x) | "Hand five: ace-queen of spades, a top-4% hand, so the code raises for value. On the flop it picks up the nut flush draw and calls with good odds." |
| 1:48-2:15 | Daniel Reyes | Turn: semi-bluff spot flagged → card "7 min 52 s cut, bluff engine takes over" → bet 51, last player folds, stack 973 → 1,127 | "On the turn, the bluff engine sees a semi-bluff: about a quarter of the time the opponent folds, and the draw wins often when called. It asks Qwen, but after almost eight minutes Qwen still hasn't answered, so the agent recovers on its own and plays the bluff engine's bet. The last opponent folds, and we win 109 chips." |
| 2:15-2:53 | Daniel Reyes | Logged model decision, step by step: semi-bluff with A♣T♠, each tool call and output, Qwen bets 40, opponent folds | "Here's a decision made by Qwen itself, from our logs. Ace-ten on the turn with a straight draw. compare_options rates a half-pot bet slightly above checking. bluff_analysis says the opponent folds 32% of the time, more than the 25% needed. opponent_profile shows Rocky is very tight. Qwen bets 40, Rocky folds, plus 60 chips." *(Hand off to Rogelio.)* |
| 2:53-3:15 | **Rogelio Lozano** | The model changes the code's move: call becomes fold | "Qwen can also overrule the code. Here the code wanted to call with king-jack suited. The tools rated calling slightly negative and showed a calling station in the hand, so Qwen folded instead." |
| 3:15-3:51 | Rogelio Lozano | Chart: same 25 close-call spots for code alone, Qwen with no tools, Qwen with tools, Qwen with tools plus the answer fix | "Do the tools matter? Every approach faces the same 25 hard spots. The code alone picks the option our EV tool rates best 36% of the time. Qwen with no tools picks it only 8% of the time; it raised or went all-in on 24 of 25. With our tools and answer checks, Qwen gives a legal answer 92% of the time and agrees with the EV tool 84% of the time." *(Hand off to Gerardo.)* |
| 3:51-4:15 | **Gerardo Sillas** | Live results on 247freepoker.com | "On the live site, the Qwen agent won 128 chips over 40 hands with no illegal moves, and the code-only agent finished at +257 chips (+128 bb, 39 hands). That's too few hands to call a winner, but both play real games end to end." |
| 4:15-4:43 | Gerardo Sillas | When, why and how it bets and bluffs: bet breakdown and tool usage | "Because every bet is logged with its tools, target and result, we can see how it wins: mostly value bets against loose players, plus well-chosen bluffs against tight ones. And Qwen uses the tools in the same order every time: compare options, check the bluff, read the opponent, decide." |
| 4:43-5:00 | Gerardo Sillas | What we learned, repo link | "A 3-billion-parameter model on a CPU can run a live game agent when code handles routine moves, tools do the maths, and every answer is checked. Thank you." |

## Shot list and sources

| Shot | Source file |
|---|---|
| Title, architecture, inspector, chart, failure and summary cards | `video/build_cards.py` renders them from the logged runs into `video/cards/*.png` |
| Live play | Playwright recording of `run_agent.py --env 247 --llm ollama` with `RECORD_VIDEO_DIR` set, in Google Cloud Shell. The trace is `results/pass2/video_run/*.jsonl` |
| Semi-bluff and fold decisions | `results/gcp/runs/sim-ollama-20261202-045851.jsonl`, hands 145 and 118 |
| Benchmark chart | `results/gcp/slm_benchmark_*.json`, `results/pass2/slm_benchmark_qwen2.5_3b_*.json` |
| Bets and tool usage | `results/gcp/analysis/report.md`, `tool_usage.png` |

## Rehearsal notes

* Presentation order: graded slides 1-3 (about 2:40) → this 5:00 video → backup slides 4-6 (metrics, agentic flow, the 22 tools) for Q&A.

* The video lasts 5:00. With three slides at about 2:50, the total stays under 8 minutes.
* If you go over time, trim the 2:53-3:15 segment (the model overruling the code) first.
* Say the real runtimes out loud: 5 min 7 s and 7 min 52 s for the two live model calls (4-vCPU Cloud Shell, no GPU) and 28 s for the logged simulator call (8 vCPU). The top bar shows the real clock time for every live clip.
