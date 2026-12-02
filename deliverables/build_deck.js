// Plain capstone deck: 3 graded slides + 3 backup slides. White background, one font, real screenshots and the real chart.
const pptxgen = require("pptxgenjs");
const fs = require("fs");
const { applyTheme } = require(process.env.PPTX_SKILL + "/scripts/apply_theme.js");
const N = JSON.parse(fs.readFileSync(__dirname + "/numbers.json", "utf8"));
const IMG = __dirname + "/img/";

const THEME = {
  name: "TableSense Plain", headFontFace: "Calibri", bodyFontFace: "Calibri",
  colors: { dk1: "222222", lt1: "FFFFFF", dk2: "1F4E3D", lt2: "F2F2F2",
            accent1: "1F6F50", accent2: "B03A2E", accent3: "C9A227", accent4: "666666",
            accent5: "2E7D32", accent6: "999999", hlink: "1F6F50", folHlink: "666666" },
};
const K = THEME.colors;

const REFS = "REFERENCES: Brown & Sandholm, Superhuman AI for heads-up no-limit poker: Libratus beats top professionals, Science 2018. " +
  "Brown & Sandholm, Superhuman AI for multiplayer poker (Pluribus), Science 2019. " +
  "Zhuang et al., PokerBench: Training Large Language Models to become Professional Poker Players, AAAI 2025. " +
  "Yao et al., ReAct: Synergizing Reasoning and Acting in Language Models, ICLR 2023. " +
  "Qwen Team, Qwen2.5 Technical Report, 2024. Meta, Llama 3.2 model card, 2024.";
const AI = "AI ASSISTANCE: code, tests, analysis scripts, README and these slides were written with help from Claude (Anthropic); " +
  "the team reviewed, ran and tested everything. The decision model inside the agent is Qwen 2.5 3B via Ollama.";
const REUSED = "REUSED SOFTWARE AND MODELS: Ollama, Qwen2.5-3B-Instruct (Apache 2.0), Llama 3.2 3B (Llama 3.2 Community License), " +
  "LangGraph and LangChain Core, Playwright, eval7, treys, matplotlib. Game: 247freepoker.com, free play chips, computer opponents.";

(async () => {
  const pres = new pptxgen();
  pres.layout = "LAYOUT_16x9";
  pres.title = "TableSense Poker"; pres.author = "TableSense";
  pres.theme = { headFontFace: "Calibri", bodyFontFace: "Calibri" };
  const C = pres.SchemeColor;

  pres.defineSlideMaster({ title: "PLAIN", background: { color: K.lt1 },
    objects: [
      { line: { x: 0.5, y: 0.95, w: 9.0, h: 0, line: { color: K.accent1, width: 1.5 } } },
      { placeholder: { options: { name: "title", type: "title", x: 0.5, y: 0.3, w: 9.0, h: 0.6, fontSize: 28, bold: true,
        color: C.text1, valign: "bottom", fontFace: "Calibri" }, text: "" } }],
    slideNumber: { x: 9.2, y: 5.2, fontSize: 10, color: C.accent4 } });

  pres.defineSlideMaster({ title: "TITLE", background: { color: K.lt1 }, objects: [] });
  const T = (s, t, o) => s.addText(t, Object.assign({ isTextBox: true, margin: 0, color: C.text1, valign: "top", fontFace: "Calibri" }, o));
  const B = (t, extra) => ({ text: t, options: Object.assign({ bullet: true, breakLine: true }, extra || {}) });
  const H = (t) => ({ text: t, options: { bold: true, breakLine: true, color: C.accent1 } });
  const P = (t) => ({ text: t, options: { breakLine: true } });

  // ============================================================ 1. title, team, problem
  pres.addSection({ title: "Graded slides" });
  const s1 = pres.addSlide({ masterName: "TITLE" });
  T(s1, "TableSense Poker", { x: 0.5, y: 0.6, w: 5.2, h: 0.8, fontSize: 40, bold: true });
  s1.addShape(pres.shapes.LINE, { x: 0.5, y: 1.4, w: 2.5, h: 0, line: { color: K.accent1, width: 2 } });
  T(s1, "A small AI model that plays online poker on a regular CPU and explains its bets",
    { x: 0.5, y: 1.55, w: 5.0, h: 0.75, fontSize: 18, color: C.accent4 });
  T(s1, [H("Team TableSense"), P("Joe Mota, Daniel Reyes,"), P("Rogelio Lozano, Gerardo Sillas")],
    { x: 0.5, y: 2.35, w: 5.0, h: 1.0, fontSize: 16 });
  T(s1, [H("Problem"),
         { text: "Strong poker bots need a lot of compute and can't tell you why they bet. Can a 3B model running offline on a CPU play a real online game, make legal moves, and explain them?", options: {} }],
    { x: 0.5, y: 3.5, w: 5.0, h: 1.4, fontSize: 14 });
  T(s1, "CS 4390 / 5390 Agentic AI, Capstone, December 2, 2026", { x: 0.5, y: 5.05, w: 5.5, h: 0.3, fontSize: 11, color: C.accent4 });
  s1.addImage({ path: IMG + "win.png", x: 5.85, y: 0.75, w: 3.65, h: 2.85, altText: "The agent winning a hand on 247freepoker.com" });
  T(s1, "Our agent winning a hand on 247freepoker.com (play money)", { x: 5.85, y: 3.65, w: 3.65, h: 0.3, fontSize: 10, italic: true, color: C.accent4 });
  s1.addNotes("SPEAKER: Joe Mota (about 40 s). We built TableSense Poker, an agent that plays No-Limit Hold'em on a public play-money site " +
    "(247freepoker.com, computer opponents only) by reading the game canvas and clicking like a person. Hard decisions go to a small " +
    "local model, Qwen 2.5 3B, that runs offline on a CPU and uses poker tools we wrote. Every bet and bluff is logged with the tools " +
    "used, the reason and the outcome.\n\nWHY A SMALL MODEL: no API cost, no data leaves the machine, runs on ordinary CPU hardware " +
    "(Google Cloud e2-standard-8 and Cloud Shell, 4 vCPU, no GPU). Tradeoff: weaker reasoning and slow calls, handled with tools, " +
    "gating and answer checks.\n\n" + REFS + "\n\n" + AI);

  // ============================================================ 2. objective, user, how it works, example, challenge, limitation
  const s2 = pres.addSlide({ masterName: "PLAIN" });
  s2.addText("How it works", { placeholder: "title", align: "left" });
  T(s2, [
    { text: "Objective: ", options: { bold: true } }, P("an agent that plays a real poker site on its own and explains each bet."),
    { text: "User: ", options: { bold: true } }, P("students and researchers who want to study how an AI agent bets and bluffs."),
    { text: " ", options: { breakLine: true, fontSize: 6 } },
    { text: "Each turn:", options: { bold: true, breakLine: true } },
    B("The agent reads the table from the web page"),
    B("Simple spots: our code decides in about 0.1 s"),
    B("Close calls: Qwen 2.5 3B decides, using our poker tools"),
    B("Every answer is checked before the agent clicks"),
    { text: " ", options: { breakLine: true, fontSize: 6 } },
    { text: "Example: ", options: { bold: true } }, P("with A♣T♠ and a straight draw, the tools say a bet earns a bit more than checking and the opponent folds 32% of the time. Qwen bets 40 and the opponent folds (+60 chips)."),
    { text: "Hardest part: ", options: { bold: true } }, P(`at first only ${N.tools_raw_valid}% of Qwen's answers were legal moves. After we added answer checking, ${N.tools_fix_valid}% were.`),
    { text: "Limitation: ", options: { bold: true } }, { text: "it is slow on a CPU (minutes per model call), and it trusts its tools too much, so we added a bluff check.", options: {} },
  ], { x: 0.5, y: 1.15, w: 5.3, h: 4.0, fontSize: 13, paraSpaceAfter: 2 });
  s2.addImage({ path: IMG + "bet.png", x: 6.05, y: 1.2, w: 3.45, h: 2.69, altText: "Live table with the agent's reasoning caption" });
  T(s2, "Live game: the green caption is the agent's own reasoning for a semi-bluff bet (it won +109).",
    { x: 6.05, y: 3.95, w: 3.45, h: 0.5, fontSize: 10, italic: true, color: C.accent4 });
  s2.addNotes("SPEAKERS: Daniel Reyes (objective, user, how a turn works, about 35 s), then Rogelio Lozano (example, hardest part, limitation, about 35 s). " +
    "Each turn: the agent reads the table from the page; code makes routine moves in a tenth of a second; only close calls (7-11% of decisions) go to Qwen, " +
    "which calls our tools instead of doing the maths; every answer is checked (legal move, bluff veto, risk limits) before it clicks; everything is logged.\n" +
    "Example: a logged Qwen hand (simulated table, seed 11, hand 145). Hardest part: in the first cloud run only 40% of Qwen's answers " +
    "were legal (it typed option names like raise_0.5pot); mapping and checking answers raised that to 92%, and the code's move is the " +
    "fallback, so the agent never clicks an illegal action. Limitation: 23 s per call on 8 vCPU, 5-8 minutes on busy 4-vCPU Cloud Shell; " +
    "told to trust the bluff tool, Qwen bluffed 3 of 3 times (-1,606 chips), which led to the bluff veto.\n\n" +
    "Then play the 5-minute video.\n\nSOURCES: results/gcp and results/pass2 in the source ZIP.");

  // ============================================================ 3. built vs reused, roles
  const s3 = pres.addSlide({ masterName: "PLAIN" });
  s3.addText("What we built and what we reused", { placeholder: "title", align: "left" });
  T(s3, [H("We built"),
    B("Code that reads the game screen and clicks the buttons"),
    B("The agent loop (LangGraph) with a fast code path"),
    B("22 poker tools the model can call (odds, opponent stats, bluff check, bet size)"),
    B("Answer checking, a bluff check and risk limits"),
    B("Logging and analysis of every bet and bluff")],
    { x: 0.5, y: 1.15, w: 5.0, h: 2.6, fontSize: 14, paraSpaceAfter: 3 });
  T(s3, [H("We reused"),
    B("Qwen 2.5 3B and Llama 3.2 3B, run with Ollama"),
    B("LangGraph, Playwright, eval7, treys"),
    B("The game: 247freepoker.com (play money)"),
    { text: " ", options: { breakLine: true, fontSize: 6 } },
    H("Compared with existing work"),
    { text: "Libratus and Pluribus beat pros but need big compute and don't explain moves. PokerBench found LLMs play poorly on their own. We show a small model can play with tools and checks.", options: {} }],
    { x: 5.7, y: 1.15, w: 3.8, h: 2.8, fontSize: 13, paraSpaceAfter: 3 });
  T(s3, "Who did what", { x: 0.5, y: 4.0, w: 4, h: 0.3, fontSize: 14, bold: true, color: C.accent1 });
  s3.addTable([
    [{ text: "Joe Mota", options: { bold: true } }, { text: "Daniel Reyes", options: { bold: true } },
     { text: "Rogelio Lozano", options: { bold: true } }, { text: "Gerardo Sillas", options: { bold: true } }],
    ["[role]", "[role]", "[role]", "[role]"],
  ], { x: 0.5, y: 4.35, w: 9.0, colW: [2.25, 2.25, 2.25, 2.25], fontSize: 12, fontFace: "Calibri", color: K.dk1,
       border: { type: "solid", pt: 0.5, color: "BBBBBB" }, rowH: 0.32 });
  s3.addNotes("SPEAKER: Gerardo Sillas (about 50 s). Say what is new versus reused, then each member says their own part in one line (fill in the role placeholders).\n\n" +
    `EVIDENCE: Qwen + tools + answer fix agreed with the EV tool on ${N.tools_fix_best}% of ${N.spots} close-call spots, vs ${N.code_best}% for the code's first guess and ` +
    `${N.notools_best}% for Qwen without tools. Live 247freepoker.com, Qwen agent: ${N.live_hands} hands, ${N.live_net}, no illegal action.\n\n` +
    REUSED + "\n\n" + REFS + "\n\n" + AI);

  // ============================================================ backup 1: metrics
  pres.addSection({ title: "Backup (after the video)" });
  const b1 = pres.addSlide({ masterName: "PLAIN" });
  b1.addText("Backup: results", { placeholder: "title", align: "left" });
  b1.addImage({ path: IMG + "chart_benchmark.png", x: 0.5, y: 1.15, w: 6.0, h: 2.59, altText: "Benchmark chart" });
  T(b1, `Same ${N.spots} close-call spots for each approach. "Best" means the option our EV tool rates highest.`,
    { x: 0.5, y: 3.8, w: 6.0, h: 0.4, fontSize: 10, italic: true, color: C.accent4 });
  T(b1, [
    B(`Without tools, Qwen picked the best option only ${N.notools_best}% of the time (it raised or went all-in on 24 of 25)`),
    B(`With tools and answer checking: ${N.tools_fix_best}% best option, ${N.tools_fix_valid}% legal answers`),
    B(`Live on 247freepoker.com: ${N.live_net.split(" ")[0]} chips in ${N.live_hands} hands, no illegal clicks`),
    B(`Bluff check test: blocked 2 of 5 model decisions, ${N.veto_result} over ${N.veto_hands} hands`)],
    { x: 6.75, y: 1.15, w: 2.8, h: 3.5, fontSize: 12.5, paraSpaceAfter: 6 });
  b1.addNotes(`No tools: legal names every time but it raised or shoved on 24 of 25 spots (average regret 1,464 chips vs 52 for code). ` +
    `Code-only live rerun: ${N.code_live_result}. Win rates over ${N.max_hands} hands are too noisy to rank agents. Sources: results/gcp/slm_benchmark_*.json, results/pass2/*.`);

  // ============================================================ backup 2: agent loop
  const b2 = pres.addSlide({ masterName: "PLAIN" });
  b2.addText("Backup: the agent loop (LangGraph)", { placeholder: "title", align: "left" });
  T(b2, [H("Graph nodes"),
    B("plan_session: sets the stop-loss and hand limit"),
    B("perceive: reads the table from the page"),
    B("decide: our turn (details on the right)"),
    B("wait / next_hand / record_hand: other players acting, new hand, hand over"),
    B("recover: closes popups and fixes errors"),
    B("review: writes a session report at the end"),
    P("After each node the agent goes back to perceive.")],
    { x: 0.5, y: 1.15, w: 4.4, h: 3.9, fontSize: 13, paraSpaceAfter: 3 });
  T(b2, [H("Inside decide"),
    { text: "Code runs the math tools and picks a move", options: { bullet: { type: "number" }, breakLine: true } },
    { text: "It flags close calls, bluff spots and big pots", options: { bullet: { type: "number" }, breakLine: true } },
    { text: "If flagged, Qwen calls tools and submits a move", options: { bullet: { type: "number" }, breakLine: true } },
    { text: "The answer is fixed if needed, then the bluff check and risk limits run", options: { bullet: { type: "number" }, breakLine: true } },
    { text: "If the answer is invalid or blocked, the code's move is used", options: { bullet: { type: "number" }, breakLine: true } },
    { text: "The agent clicks and logs everything", options: { bullet: { type: "number" } } }],
    { x: 5.2, y: 1.15, w: 4.3, h: 3.9, fontSize: 13, paraSpaceAfter: 3 });
  b2.addNotes("Built with LangGraph StateGraph (pkagent/graph.py). Nodes: plan_session, perceive, decide, wait, record_hand, next_hand, recover, review. " +
    "The router reads the perceived state each step. Model calls go through Ollama on CPU; the tool loop is ReAct-style (Yao et al. 2023).");

  // ============================================================ backup 3: tools
  const b3 = pres.addSlide({ masterName: "PLAIN" });
  b3.addText("Backup: the 22 tools we wrote", { placeholder: "title", align: "left" });
  const hdr = ["Math", "Opponents", "Bluffing and sizing", "Safety and decision", "Memory and browser"].map(t => ({ text: t, options: { bold: true, fill: { color: K.lt2 } } }));
  const cols = [["compare_options", "calculate_equity", "pot_odds", "hand_strength", "outs_and_draws", "board_texture"],
                ["opponent_profile", "estimate_range", "all_opponent_profiles", "table_state"],
                ["bluff_analysis", "bet_sizing", "recall_bluff_history", "run_quick_simulation"],
                ["risk_check", "submit_decision", "submit_plan"],
                ["session_stats", "past_sessions", "list_screen_buttons", "click_control", "wait_seconds"]];
  const rows = [hdr];
  for (let r = 0; r < 6; r++) rows.push(cols.map(c => c[r] || ""));
  b3.addTable(rows, { x: 0.5, y: 1.2, w: 9.0, colW: [1.8, 1.8, 1.8, 1.8, 1.8], fontSize: 11.5, fontFace: "Calibri", color: K.dk1,
    border: { type: "solid", pt: 0.5, color: "BBBBBB" }, rowH: 0.36 });
  T(b3, "Qwen almost always uses them in the same order: compare_options, then bluff_analysis, then opponent_profile, then submit_decision.",
    { x: 0.5, y: 3.85, w: 9.0, h: 0.5, fontSize: 13 });
  b3.addNotes("All tools are LangChain tools in pkagent/tools.py, built on our own equity (eval7/treys Monte Carlo), range, opponent-model, " +
    "bluff (pkagent/bluff.py) and risk (pkagent/risk.py) modules. Tool usage counts: results/gcp/analysis/report.md and tool_usage.png.");

  await pres.writeFile({ fileName: __dirname + "/TableSense_Poker_slides.pptx" });
  await applyTheme(__dirname + "/TableSense_Poker_slides.pptx", THEME);
  console.log("written");
})();
