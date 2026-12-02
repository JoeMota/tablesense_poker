# TableSense Poker: contribution statement

**Team:** [Team name]. **Members:** [Member full name 1], [Member full name 2], [Member full name 3].

## The problem

Superhuman poker bots exist, but they are game-theory solvers such as Libratus and Pluribus. They
need large compute, they don't run in someone's browser, and they can't explain a decision in plain
words. Language models can explain things, but on their own they reason poorly about poker. PokerBench
measured this. Small models are worse still: in our benchmark, Qwen 2.5 3B without tools picked the best
option only 8% of the time and raised or went all-in on 24 of 25 spots. We asked whether a 3-billion-parameter
model, running offline on a CPU, could make legal, explainable decisions in a real browser game, in real
time, and whether we could log enough to see when, why and how it bets and bluffs.

## What is new in this project

1. **A working agent on a canvas-only public game.** 247freepoker.com draws everything on a canvas.
   The agent reads the game's own display objects (cards, stacks, bets, buttons, the raise slider and
   menus) and acts with real mouse clicks. It also handles level select, ad breaks and end screens.
   Nothing about the site is hard-coded beyond a perception script and button names.
2. **A division of labour that suits a small model.** Code plays the routine 90%+ of moves in about
   50 ms. Only flagged close calls go to the model, which works through poker tools: compare_options
   (the EV of every legal option), bluff_analysis (fold equity, break-even, story, balance) and
   opponent_profile. The model chooses; the tools do the maths.
3. **Answer checks that small models need, found by measuring.** Two failures came out of real runs,
   and we fixed both:
   * Qwen typed option names in place of actions. Only 40% of its answers were legal. Mapping those
     names to the matching legal move raised that to 92%.
   * Once its answers were accepted, the model obeyed the EV tool even where the tool was wrong. It
     made three bluff raises that the bluff engine had rejected and lost 1,606 chips. A bluff veto now
     blocks a bluff unless bluff_analysis agrees.

   The code's move is always the fallback, and a risk manager adds stop-loss and bet-size limits, so the
   agent never clicks an illegal action.
4. **Full decision logging and analysis.** Every decision is a JSON event with:
   * the tools called and their outputs
   * the model's text, latency and token counts
   * the code's own proposal
   * the opponent targeted and the outcome of the hand

   `scripts/analyze_runs.py` turns the logs into CSV tables (one row per bet or bluff, with its tools,
   target and result), example hands narrated step by step, and charts.
5. **Evidence.** We measured:
   * a 25-spot benchmark across code alone, Qwen without tools, Qwen with tools, and Qwen with tools
     plus the answer fix, with Llama 3.2 3B as the alternative small model
   * 150-hand simulated sessions on the same seed
   * live sessions on 247freepoker.com

   Everything ran on Google Cloud CPUs (an e2-standard-8 VM, then Cloud Shell).

## What is reused (not our work)

* **Models:** Qwen2.5-3B-Instruct (Qwen Team, Alibaba; Apache 2.0) and Llama 3.2 3B (Meta; Llama 3.2
  Community License), both served by **Ollama**.
* **Software:** LangGraph and LangChain Core (agent graph, tool calling), langchain-ollama, Playwright
  (browser control and screen recording), eval7 and treys (hand evaluation), matplotlib, pytest.
* **Game:** 247freepoker.com (free play chips, computer opponents, no account).
* **Poker theory** (standard, not copied code): pot odds, minimum defence frequency, bluff-to-value
  ratios, geometric bet sizing, and VPIP/PFR/AF opponent statistics.
* **AI assistance:** code, tests, analysis scripts, the README and slide drafts were written with help
  from Claude (Anthropic). The team reviewed, ran and tested the work.

## Who did what

| Member | Contribution |
|---|---|
| [Member full name 1] | [e.g. browser perception and clicking on 247freepoker.com] |
| [Member full name 2] | [e.g. agent graph, poker tools and bluff engine] |
| [Member full name 3] | [e.g. Google Cloud runs, benchmark, analysis and video] |

## Honest limits

* On a CPU a model call takes 23 s (8 vCPUs) to several minutes (busy 4-vCPU Cloud Shell).
* The "best-EV" benchmark measures agreement with our own EV tool, not optimal play.
* There are too few hands to rank the agents by win rate.
* The opponents are simple computer players.
