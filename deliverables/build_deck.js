// Builds the capstone deck: 3 graded slides (simple, rubric order) + 3 backup slides for after the video.
// Numbers come from numbers.json (measured results).
const pptxgen = require("pptxgenjs");
const fs = require("fs");
const { applyTheme } = require(process.env.PPTX_SKILL + "/scripts/apply_theme.js");
const N = JSON.parse(fs.readFileSync(__dirname + "/numbers.json", "utf8"));

const THEME = {
  name: "TableSense Felt", headFontFace: "Cambria", bodyFontFace: "Calibri",
  colors: { dk1: "1B1F1D", lt1: "FFFFFF", dk2: "0B3D2E", lt2: "EEF3F0",
            accent1: "0B6E4F", accent2: "C62828", accent3: "E0A526", accent4: "5C6B66",
            accent5: "2E7D32", accent6: "8D9A95", hlink: "0B6E4F", folHlink: "5C6B66" },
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
  pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
  const C = pres.SchemeColor;

  pres.defineSlideMaster({ title: "DARK_TITLE", background: { color: K.dk2 },
    objects: [{ placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.9, w: 6.4, h: 1.0, fontSize: 40, bold: true,
      color: C.background1, valign: "top", fontFace: THEME.headFontFace }, text: "" } }] });
  pres.defineSlideMaster({ title: "LIGHT_CONTENT", background: { color: K.lt1 },
    objects: [
      { rect: { x: 0, y: 0, w: 10, h: 0.08, fill: { color: K.accent1 } } },
      { placeholder: { options: { name: "title", type: "title", x: 0.5, y: 0.25, w: 9.0, h: 0.65, fontSize: 26, bold: true,
        color: C.text2, valign: "middle", fontFace: THEME.headFontFace }, text: "" } }],
    slideNumber: { x: 9.3, y: 5.25, fontSize: 10, color: C.accent4 } });
  pres.defineSlideMaster({ title: "BACKUP", background: { color: K.lt2 },
    objects: [
      { rect: { x: 0, y: 0, w: 10, h: 0.08, fill: { color: K.accent3 } } },
      { text: { text: "BACKUP · after the video", options: { x: 7.3, y: 5.2, w: 2.4, h: 0.3, fontSize: 10, color: K.accent4, align: "right" } } },
      { placeholder: { options: { name: "title", type: "title", x: 0.5, y: 0.25, w: 9.0, h: 0.65, fontSize: 26, bold: true,
        color: C.text2, valign: "middle", fontFace: THEME.headFontFace }, text: "" } }] });

  const box = (s, x, y, w, h, fill, line) => s.addShape(pres.shapes.ROUNDED_RECTANGLE,
    { x, y, w, h, rectRadius: 0.08, fill: { color: fill }, line: { color: line || fill, width: 1 } });
  const txt = (s, t, o) => s.addText(t, Object.assign({ isTextBox: true, margin: 0, color: C.text1, valign: "top" }, o));

  // ============================================================ 1. title, team, problem
  pres.addSection({ title: "Graded slides" });
  const s1 = pres.addSlide({ masterName: "DARK_TITLE" });
  s1.addText("TableSense Poker", { placeholder: "title", align: "left" });
  txt(s1, "A small offline AI that plays real online poker, bluffs, and explains every bet",
    { x: 0.6, y: 1.75, w: 6.3, h: 0.8, fontSize: 18, color: C.background1 });
  txt(s1, [{ text: "Team TableSense", options: { bold: true, breakLine: true } },
           { text: "Joe Mota · Daniel Reyes · Rogelio Lozano · Gerardo Sillas", options: {} }],
    { x: 0.6, y: 2.75, w: 6.3, h: 0.7, fontSize: 15, color: C.background1 });
  s1.addShape(pres.shapes.RECTANGLE, { x: 0.6, y: 3.7, w: 0.06, h: 0.9, fill: { color: K.accent3 }, line: { color: K.accent3 } });
  txt(s1, [{ text: "Problem", options: { bold: true, color: C.accent3, breakLine: true } },
           { text: "Poker bots are black boxes that need big compute. Can a 3B model on a plain CPU play a live game legally and explain itself?", options: {} }],
    { x: 0.8, y: 3.7, w: 6.0, h: 1.0, fontSize: 14, color: C.background1 });
  const card = (x, y, rot, rank, suit) => {
    s1.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w: 1.35, h: 1.9, rectRadius: 0.12, rotate: rot,
      fill: { color: K.lt1 }, line: { color: K.accent6, width: 1 },
      shadow: { type: "outer", color: "000000", blur: 8, offset: 3, angle: 45, opacity: 0.35 } });
    s1.addText([{ text: rank, options: { breakLine: true } }, { text: suit, options: {} }],
      { x, y, w: 1.35, h: 1.9, rotate: rot, align: "center", valign: "middle", fontSize: 34, bold: true,
        color: C.text1, isTextBox: true, fontFace: THEME.headFontFace });
  };
  card(7.35, 1.1, -9, "A", "♣"); card(8.25, 1.25, 8, "T", "♠");
  s1.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 7.1, y: 3.65, w: 2.6, h: 0.55, rectRadius: 0.27,
    fill: { color: K.accent1 }, line: { color: K.accent3, width: 2 } });
  s1.addText("Qwen 2.5 3B · CPU · offline", { x: 7.1, y: 3.65, w: 2.6, h: 0.55, align: "center", valign: "middle",
    fontSize: 12, bold: true, color: C.background1, isTextBox: true });
  txt(s1, "CS 4390 / 5390 Agentic AI · Capstone · December 2, 2026", { x: 0.6, y: 5.0, w: 6.4, h: 0.3, fontSize: 11, color: C.accent6 });
  s1.addNotes("SPEAKER: Joe Mota (about 40 s). We built TableSense Poker, an agent that plays No-Limit Hold'em on a public play-money site " +
    "(247freepoker.com, computer opponents only) by reading the game canvas and clicking like a person. Hard decisions go to a small " +
    "local model, Qwen 2.5 3B, that runs offline on a CPU and uses poker tools we wrote. Every bet and bluff is logged with the tools " +
    "used, the reason and the outcome.\n\nWHY A SMALL MODEL: no API cost, no data leaves the machine, runs on ordinary CPU hardware " +
    "(Google Cloud e2-standard-8 and Cloud Shell, 4 vCPU, no GPU). Tradeoff: weaker reasoning and slow calls, handled with tools, " +
    "gating and answer checks.\n\n" + REFS + "\n\n" + AI);

  // ============================================================ 2. objective, user, flow, example, challenge, limitation
  const s2 = pres.addSlide({ masterName: "LIGHT_CONTENT" });
  s2.addText("How it works", { placeholder: "title", align: "left" });
  txt(s2, [{ text: "Objective  ", options: { bold: true, color: C.accent1 } },
           { text: "an offline agent that plays a real poker site and explains each bet", options: { breakLine: true } },
           { text: "User  ", options: { bold: true, color: C.accent1 } },
           { text: "students and researchers who want to see how an agent bets and bluffs", options: {} }],
    { x: 0.5, y: 0.95, w: 9, h: 0.6, fontSize: 14 });
  const flow = [["See", "read the game\nfrom the page"], ["Code", "routine move\nin 0.1 s"], ["Close call?", "ask Qwen 2.5 3B\nwith our tools"],
                ["Check", "legal? bluff veto?\nrisk limits"], ["Act + log", "click, record\nwhy and result"]];
  flow.forEach((f, i) => {
    const x = 0.5 + i * 1.86, hot = i === 2;
    box(s2, x, 1.75, 1.6, 1.05, hot ? K.accent1 : K.lt2);
    txt(s2, [{ text: f[0], options: { bold: true, fontSize: 15, breakLine: true } }, { text: f[1], options: { fontSize: 11 } }],
      { x: x + 0.05, y: 1.82, w: 1.5, h: 0.95, align: "center", color: hot ? C.background1 : C.text1 });
    if (i < 4) txt(s2, "›", { x: x + 1.6, y: 2.0, w: 0.26, h: 0.5, fontSize: 26, bold: true, color: C.accent2, align: "center" });
  });
  const cards = [
    ["Example", K.accent1, "In: A♣T♠, straight draw, tight opponent.\nTools: bet EV +20.9 > check; fold chance 32% > 25% needed.\nOut: Qwen bets 40, opponent folds, +60."],
    ["Hardest part", "9A6B00", `Making a 3B model answer legally. At first only ${N.tools_raw_valid}% of its answers were legal; with tools and answer checks, ${N.tools_fix_valid}%.`],
    ["Limitation", K.accent2, "Slow on CPU (5-8 min per call live). It trusts its tools too much, so we added a bluff veto."],
  ];
  cards.forEach((c, i) => {
    const x = 0.5 + i * 3.05;
    box(s2, x, 3.1, 2.85, 1.95, K.lt1, "D5DDD9");
    s2.addShape(pres.shapes.RECTANGLE, { x, y: 3.1, w: 2.85, h: 0.07, fill: { color: c[1] }, line: { color: c[1] } });
    txt(s2, [{ text: c[0], options: { bold: true, fontSize: 15, color: c[1], breakLine: true } },
             { text: c[2], options: { fontSize: 12 } }], { x: x + 0.15, y: 3.3, w: 2.55, h: 1.7, paraSpaceAfter: 4 });
  });
  s2.addNotes("SPEAKERS: Daniel Reyes (objective, user, flow, about 35 s), then Rogelio Lozano (example, hardest part, limitation, about 35 s). Objective and user as on the slide. The flow, left to right: the agent reads the table from the page; " +
    "code makes routine moves in a tenth of a second; only close calls (7-11% of decisions) go to Qwen, which calls our tools instead of " +
    "doing the maths; every answer is checked (legal move, bluff veto, risk limits) before it clicks; everything is logged.\n" +
    "Example: a logged Qwen hand (simulated table, seed 11, hand 145). Hardest part: in the first cloud run only 40% of Qwen's answers " +
    "were legal (it typed option names like raise_0.5pot); mapping and checking answers raised that to 92%, and the code's move is the " +
    "fallback, so the agent never clicks an illegal action. Limitation: 23 s per call on 8 vCPU, 5-8 minutes on busy 4-vCPU Cloud Shell; " +
    "told to trust the bluff tool, Qwen bluffed 3 of 3 times (-1,606 chips), which led to the bluff veto.\n\n" +
    "Then play the 5-minute video.\n\nSOURCES: results/gcp and results/pass2 in the source ZIP.");

  // ============================================================ 3. contributions: built vs reused, roles
  const s3 = pres.addSlide({ masterName: "LIGHT_CONTENT" });
  s3.addText("What we built and what we reused", { placeholder: "title", align: "left" });
  box(s3, 0.5, 1.05, 5.6, 2.95, K.lt2);
  txt(s3, "We built", { x: 0.7, y: 1.15, w: 5, h: 0.35, fontSize: 16, bold: true, color: C.accent1 });
  const built = ["Browser eyes + hands for a canvas game", "LangGraph agent with a code fast path", "22 poker tools the model can call",
                 "Bluff engine + bluff veto", "Answer check and repair (40% → 92% legal)", "Logging + analysis of every bet and bluff"];
  built.forEach((b, i) => {
    const x = 0.7 + (i % 2) * 2.7, y = 1.6 + Math.floor(i / 2) * 0.78;
    box(s3, x, y, 2.55, 0.65, K.lt1, "CFD8D4");
    txt(s3, b, { x: x + 0.1, y: y + 0.05, w: 2.35, h: 0.55, fontSize: 11.5, valign: "middle" });
  });
  box(s3, 6.3, 1.05, 3.2, 1.45, K.lt1, K.accent6);
  txt(s3, [{ text: "Reused", options: { bold: true, fontSize: 16, color: C.accent4, breakLine: true } },
           { text: "Qwen 2.5 3B, Llama 3.2 3B, Ollama, LangGraph, Playwright, eval7, treys. Game: 247freepoker.com (play money).", options: { fontSize: 11.5 } }],
    { x: 6.45, y: 1.15, w: 2.9, h: 1.3 });
  box(s3, 6.3, 2.6, 3.2, 1.4, K.dk2);
  txt(s3, [{ text: "vs. existing work", options: { bold: true, fontSize: 14, color: C.accent3, breakLine: true } },
           { text: "Solver bots (Libratus, Pluribus) need big compute and don't explain. LLM poker studies (PokerBench) find models weak alone. We add tools + checks to a 3B model on a CPU.", options: { fontSize: 11 } }],
    { x: 6.45, y: 2.68, w: 2.9, h: 1.3, color: C.background1 });
  txt(s3, "Who did what", { x: 0.5, y: 4.2, w: 9, h: 0.3, fontSize: 14, bold: true, color: C.text2 });
  [["Joe Mota", "[role]"], ["Daniel Reyes", "[role]"], ["Rogelio Lozano", "[role]"], ["Gerardo Sillas", "[role]"]].forEach((m, i) =>
    txt(s3, [{ text: m[0], options: { bold: true, breakLine: true } }, { text: m[1], options: {} }],
      { x: 0.5 + i * 2.28, y: 4.52, w: 2.15, h: 0.6, fontSize: 11.5 }));
  s3.addNotes("SPEAKER: Gerardo Sillas (about 50 s). Say what is new versus reused, then each member says their own part in one line (fill in the role placeholders).\n\n" +
    `EVIDENCE: Qwen + tools + answer fix agreed with the EV tool on ${N.tools_fix_best}% of ${N.spots} close-call spots, vs ${N.code_best}% for the code's first guess and ` +
    `${N.notools_best}% for Qwen without tools. Live 247freepoker.com, Qwen agent: ${N.live_hands} hands, ${N.live_net}, no illegal action.\n\n` +
    REUSED + "\n\n" + REFS + "\n\n" + AI);

  // ============================================================ backup A1: metrics
  pres.addSection({ title: "Backup (after the video)" });
  const b1 = pres.addSlide({ masterName: "BACKUP" });
  b1.addText("Metrics: do the tools matter?", { placeholder: "title", align: "left" });
  b1.addChart(pres.charts.BAR, [{ name: "Picks the best-EV option (%)",
      labels: ["Code alone", "Qwen, no tools", "Qwen + tools", "Qwen + tools + fix"],
      values: [N.code_best, N.notools_best, N.tools_raw_best, N.tools_fix_best] }],
    { x: 0.4, y: 1.0, w: 5.4, h: 3.6, barDir: "col", chartColors: [K.accent4, K.accent2, K.accent6, K.accent1],
      showValue: true, dataLabelPosition: "outEnd", dataLabelFontSize: 12, dataLabelFormatCode: "0\"%\"",
      showTitle: true, title: `Best-EV pick, same ${N.spots} close-call spots`, titleFontSize: 12, titleColor: K.dk1,
      catAxisLabelFontSize: 11, catAxisLabelColor: K.dk1, valAxisHidden: true, valAxisMaxVal: 100,
      valGridLine: { style: "none" }, showLegend: false, barGapWidthPct: 50 });
  txt(b1, `Legal answers: no tools ${N.notools_valid}% · tools ${N.tools_raw_valid}% · tools + fix ${N.tools_fix_valid}%. "Best" = our EV tool's pick, a consistency check.`,
    { x: 0.5, y: 4.65, w: 5.3, h: 0.45, fontSize: 10, italic: true, color: C.accent4 });
  const tiles = [[`${N.tools_fix_valid}%`, "legal answers after the fix (was 40%)"],
                 [N.live_net.split(" ")[0], `chips in ${N.live_hands} live hands on 247freepoker.com, no illegal clicks`],
                 ["2 of 5", `model decisions vetoed in the bluff-veto test (${N.veto_result}, ${N.veto_hands} hands)`]];
  tiles.forEach((t, i) => {
    const y = 1.05 + i * 1.3;
    box(b1, 6.1, y, 3.4, 1.15, K.lt1, "CFD8D4");
    txt(b1, t[0], { x: 6.25, y: y + 0.1, w: 3.1, h: 0.5, fontSize: 26, bold: true, color: C.accent1, fontFace: THEME.headFontFace });
    txt(b1, t[1], { x: 6.25, y: y + 0.62, w: 3.1, h: 0.5, fontSize: 11 });
  });
  b1.addNotes(`No tools: legal names every time but it raised or shoved on 24 of 25 spots (average regret 1,464 chips vs 52 for code). ` +
    `Code-only live rerun: ${N.code_live_result}. Win rates over ${N.max_hands} hands are too noisy to rank agents. Sources: results/gcp/slm_benchmark_*.json, results/pass2/*.`);

  // ============================================================ backup A2: agentic flow (LangGraph)
  const b2 = pres.addSlide({ masterName: "BACKUP" });
  b2.addText("Agentic flow: the LangGraph loop", { placeholder: "title", align: "left" });
  const node = (x, y, w, t, sub, hot) => { box(b2, x, y, w, 0.72, hot ? K.accent1 : K.lt1, hot ? K.accent1 : "B8C4BF");
    txt(b2, [{ text: t, options: { bold: true, fontSize: 12.5, breakLine: true } }, { text: sub, options: { fontSize: 10 } }],
      { x: x + 0.05, y: y + 0.07, w: w - 0.1, h: 0.62, align: "center", color: hot ? C.background1 : C.text1 }); };
  node(0.4, 1.15, 1.7, "plan_session", "stop-loss, hand limit");
  node(2.5, 1.15, 1.7, "perceive", "read canvas → state");
  node(4.6, 1.15, 1.4, "router", "whose turn?");
  const outs = [["decide", "our turn", true], ["wait", "others acting"], ["record_hand", "hand over"], ["next_hand", "deal again"], ["recover", "popup / error"]];
  outs.forEach((o, i) => node(6.5, 1.0 + i * 0.8, 1.6, o[0], o[1], o[2]));
  node(8.3, 1.15, 1.3, "review", "session report");
  [[2.1, 1.51, 2.5], [4.2, 1.51, 4.6], [6.0, 1.51, 6.5]].forEach(a =>
    b2.addShape(pres.shapes.LINE, { x: a[0], y: a[1], w: a[2] - a[0], h: 0, line: { color: K.accent4, width: 1.5, endArrowType: "triangle" } }));
  txt(b2, "every node loops back to perceive; review ends the session", { x: 0.4, y: 2.0, w: 5.6, h: 0.3, fontSize: 10, italic: true, color: C.accent4 });
  box(b2, 0.4, 2.45, 5.8, 2.6, K.lt1, "B8C4BF");
  txt(b2, [{ text: "Inside decide", options: { bold: true, fontSize: 14, color: C.accent1, breakLine: true } },
    { text: "1  Code runs the maths tools and picks a move (0.1 s)", options: { breakLine: true } },
    { text: "2  Flags: close call, bluff spot, thin read, big pot", options: { breakLine: true } },
    { text: "3  If flagged, Qwen 2.5 3B runs a tool loop and calls submit_decision", options: { breakLine: true } },
    { text: "4  Answer repaired → bluff veto → risk manager", options: { breakLine: true } },
    { text: "5  Invalid or vetoed → the code's move is played", options: { breakLine: true } },
    { text: "6  Click, then log state, tools, reason and result", options: {} }],
    { x: 0.6, y: 2.55, w: 5.5, h: 2.45, fontSize: 12, paraSpaceAfter: 3 });
  b2.addNotes("Built with LangGraph StateGraph (pkagent/graph.py). Nodes: plan_session, perceive, decide, wait, record_hand, next_hand, recover, review. " +
    "The router reads the perceived state each step. Model calls go through Ollama on CPU; the tool loop is ReAct-style (Yao et al. 2023).");

  // ============================================================ backup A3: tools we made
  const b3 = pres.addSlide({ masterName: "BACKUP" });
  b3.addText("The 22 tools we made", { placeholder: "title", align: "left" });
  const groups = [
    ["Maths", ["compare_options", "calculate_equity", "pot_odds", "hand_strength", "outs_and_draws", "board_texture"]],
    ["Opponents", ["opponent_profile", "estimate_range", "all_opponent_profiles", "table_state"]],
    ["Bluff + sizing", ["bluff_analysis", "bet_sizing", "recall_bluff_history", "run_quick_simulation"]],
    ["Safety + decision", ["risk_check", "submit_decision", "submit_plan"]],
    ["Memory + browser", ["session_stats", "past_sessions", "list_screen_buttons", "click_control", "wait_seconds"]],
  ];
  groups.forEach((g, i) => {
    const x = 0.4 + i * 1.86;
    box(b3, x, 1.05, 1.74, 3.3, K.lt1, "CFD8D4");
    txt(b3, g[0], { x: x + 0.1, y: 1.15, w: 1.55, h: 0.35, fontSize: 13, bold: true, color: C.accent1 });
    g[1].forEach((t, j) => txt(b3, t, { x: x + 0.1, y: 1.6 + j * 0.42, w: 1.62, h: 0.35, fontSize: 10.5 }));
  });
  txt(b3, [{ text: "How Qwen uses them: ", options: { bold: true } },
           { text: "compare_options → bluff_analysis → opponent_profile → submit_decision, in that order almost every call.", options: {} }],
    { x: 0.4, y: 4.5, w: 9.1, h: 0.5, fontSize: 12 });
  b3.addNotes("All tools are LangChain tools in pkagent/tools.py, built on our own equity (eval7/treys Monte Carlo), range, opponent-model, " +
    "bluff (pkagent/bluff.py) and risk (pkagent/risk.py) modules. Tool usage counts: results/gcp/analysis/report.md and tool_usage.png.");

  await pres.writeFile({ fileName: __dirname + "/TableSense_Poker_slides.pptx" });
  await applyTheme(__dirname + "/TableSense_Poker_slides.pptx", THEME);
  console.log("written");
})();
