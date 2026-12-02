// Builds the 3-slide capstone deck. Numbers come from numbers.json (measured results).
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

(async () => {
  const pres = new pptxgen();
  pres.layout = "LAYOUT_16x9";
  pres.title = "TableSense Poker"; pres.author = "[Team name]";
  pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
  const C = pres.SchemeColor;

  pres.defineSlideMaster({ title: "DARK_TITLE", background: { color: THEME.colors.dk2 },
    objects: [
      { placeholder: { options: { name: "title", type: "title", x: 0.5, y: 0.45, w: 6.5, h: 1.9, fontSize: 28, bold: true,
          color: C.background1, valign: "top", fontFace: THEME.headFontFace }, text: "" } },
    ] });
  pres.defineSlideMaster({ title: "LIGHT_CONTENT", background: { color: THEME.colors.lt1 },
    objects: [
      { placeholder: { options: { name: "title", type: "title", x: 0.5, y: 0.25, w: 9.0, h: 0.6, fontSize: 20, bold: true,
          color: C.text2, valign: "middle", fontFace: THEME.headFontFace }, text: "" } },
    ], slideNumber: { x: 9.3, y: 5.25, fontSize: 10, color: C.accent4 } });

  // ---------------------------------------------------------------- slide 1: title
  pres.addSection({ title: "Title" });
  const s1 = pres.addSlide({ masterName: "DARK_TITLE", sectionTitle: "Title" });
  s1.addText("TableSense Poker: a small offline model that plays, bluffs and explains every bet",
    { placeholder: "title", align: "left", fontSize: 28 });
  s1.addText([
    { text: "[Team name]", options: { bold: true, breakLine: true } },
    { text: "[Member full name 1] · [Member full name 2] · [Member full name 3]", options: {} },
  ], { x: 0.5, y: 2.25, w: 6.4, h: 0.8, fontSize: 15, color: C.background1, isTextBox: true, margin: 0 });
  s1.addText([
    { text: "The problem: ", options: { bold: true, color: C.accent3 } },
    { text: "strong poker bots are opaque solvers that need big compute, and chat models can't count chips. " +
      "Can a 3-billion-parameter model, running offline on a CPU, make legal, explainable decisions " +
      "in a real browser game in real time?", options: { color: C.background1 } },
  ], { x: 0.5, y: 3.2, w: 6.4, h: 1.5, fontSize: 14, isTextBox: true, margin: 0, valign: "top" });
  s1.addText("CS 4390 / 5390 Agentic AI · Capstone · December 2, 2026",
    { x: 0.5, y: 5.0, w: 6.4, h: 0.3, fontSize: 11, color: C.accent6, isTextBox: true, margin: 0 });
  // card motif: two playing cards
  const card = (x, y, rot, rank, suit, red) => {
    s1.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w: 1.35, h: 1.9, rectRadius: 0.12, rotate: rot,
      fill: { color: THEME.colors.lt1 }, line: { color: THEME.colors.accent6, width: 1 },
      shadow: { type: "outer", color: "000000", blur: 8, offset: 3, angle: 45, opacity: 0.35 }, objectName: "card " + rank });
    s1.addText([{ text: rank, options: { breakLine: true } }, { text: suit, options: {} }],
      { x, y, w: 1.35, h: 1.9, rotate: rot, align: "center", valign: "middle", fontSize: 34, bold: true,
        color: red ? C.accent2 : C.text1, isTextBox: true, fontFace: THEME.headFontFace });
  };
  card(7.35, 1.2, -9, "A", "♣", false);
  card(8.25, 1.35, 8, "T", "♠", false);
  s1.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 7.1, y: 3.75, w: 2.6, h: 0.6, rectRadius: 0.3, fill: { color: THEME.colors.accent1 },
    line: { color: THEME.colors.accent3, width: 2 }, objectName: "chip" });
  s1.addText("Qwen 2.5 3B · CPU · offline", { x: 7.1, y: 3.75, w: 2.6, h: 0.6, align: "center", valign: "middle",
    fontSize: 12, bold: true, color: C.background1, isTextBox: true });
  s1.addNotes(
    "SPEAKER (about 50 s): We built TableSense Poker, an agent that plays No-Limit Hold'em on a public " +
    "play-money site (247freepoker.com, computer opponents only) by reading the game canvas and clicking like a person. " +
    "Hard decisions go to a small local model, Qwen 2.5 3B, that runs offline on a CPU and uses poker tools. " +
    "Every bet and bluff is logged with the tools used, the reason and the outcome.\n\n" +
    "WHY A SMALL MODEL: the agent has to run next to the browser with no API cost and no data leaving the machine " +
    "(offline and private), on ordinary CPU hardware (Google Cloud e2-standard-8 and Cloud Shell, 4 vCPU; no GPU). " +
    "Tradeoff: weaker reasoning and 23 s to several minutes per model call, which we handle with tools, gating and validation (slide 2).\n\n" +
    "REFERENCES: Brown & Sandholm, Superhuman AI for heads-up no-limit poker: Libratus beats top professionals, Science 2018. " +
    "Brown & Sandholm, Superhuman AI for multiplayer poker (Pluribus), Science 2019. " +
    "Zhuang et al., PokerBench: Training Large Language Models to become Professional Poker Players, AAAI 2025. " +
    "Yao et al., ReAct: Synergizing Reasoning and Acting in Language Models, ICLR 2023. " +
    "Qwen Team, Qwen2.5 Technical Report, 2024. Meta, Llama 3.2 model card, 2024.\n\n" +
    "AI ASSISTANCE: code, tests, analysis scripts, README and these slides were written with help from Claude (Anthropic); " +
    "the team reviewed, ran and tested everything. The decision model in the agent is Qwen 2.5 3B via Ollama.");

  // ---------------------------------------------------------------- slide 2: objective, example, hardest part
  pres.addSection({ title: "What it does" });
  const s2 = pres.addSlide({ masterName: "LIGHT_CONTENT", sectionTitle: "What it does" });
  s2.addText("Code plays routine hands; a 3B model decides close calls", { placeholder: "title", align: "left" });
  s2.addText([
    { text: "Objective: ", options: { bold: true, color: C.text2 } },
    { text: "an offline agent that plays a real poker site and explains each bet.  ", options: {} },
    { text: "User: ", options: { bold: true, color: C.text2 } },
    { text: "students and researchers who want to inspect how an agent bets and bluffs.", options: {} },
  ], { x: 0.5, y: 0.9, w: 9.0, h: 0.45, fontSize: 13, isTextBox: true, margin: 0, color: C.text1 });

  // input -> output flow (4 steps)
  const steps = [
    ["Input", "Turn, A♣T♠ on 7♦8♣K♠9♣, pot 120. Code flags a semi-bluff spot"],
    ["compare_options", "bet ½ pot EV +20.9 vs check +20.7"],
    ["bluff_analysis +\nopponent_profile", "fold equity 32% vs break-even 25%; Rocky is a rock"],
    ["Output", "Qwen bets 40 (semi-bluff). Rocky folds: +60 chips"],
  ];
  steps.forEach((st, i) => {
    const x = 0.5 + i * 2.28;
    s2.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 1.45, w: 2.05, h: 1.35, rectRadius: 0.1,
      fill: { color: i === 3 ? THEME.colors.accent1 : THEME.colors.lt2 }, line: { color: THEME.colors.lt2, width: 0.5 },
      objectName: "step " + (i + 1) });
    s2.addText([{ text: st[0], options: { bold: true, breakLine: true, fontSize: 13 } },
                { text: st[1], options: { fontSize: 11 } }],
      { x: x + 0.08, y: 1.5, w: 1.9, h: 1.25, valign: "top", isTextBox: true, margin: 2,
        color: i === 3 ? C.background1 : C.text1 });
    if (i < 3) s2.addText("›", { x: x + 2.04, y: 1.85, w: 0.25, h: 0.5, fontSize: 24, bold: true, color: C.accent2,
      align: "center", isTextBox: true, margin: 0 });
  });

  // chart: best-EV pick by approach
  s2.addChart(pres.charts.BAR, [{ name: "Picks the best-EV option (%)",
      labels: ["Code alone", `Qwen, no tools (${N.notools_valid}% legal)`, `Qwen + tools (${N.tools_raw_valid}% legal)`, `Qwen + tools + fix (${N.tools_fix_valid}% legal)`],
      values: [N.code_best, N.notools_best, N.tools_raw_best, N.tools_fix_best] }],
    { x: 0.4, y: 2.95, w: 4.6, h: 2.35, barDir: "bar", chartColors: [THEME.colors.accent4, THEME.colors.accent2,
      THEME.colors.accent6, THEME.colors.accent1], showValue: true, dataLabelPosition: "outEnd", dataLabelFontSize: 10,
      dataLabelFontFace: "+mn-lt", dataLabelFormatCode: "0\"%\"",
      showTitle: true, title: `Picks the best-EV option, same ${N.spots} close-call spots`,
      titleFontSize: 11, titleFontFace: "+mn-lt", titleColor: THEME.colors.dk1,
      catAxisLabelFontSize: 10, catAxisLabelFontFace: "+mn-lt", catAxisLabelColor: THEME.colors.dk1,
      valAxisHidden: true, valAxisMaxVal: 100, valGridLine: { style: "none" }, catGridLine: { style: "none" },
      showLegend: false, barGapWidthPct: 45, objectName: "benchmark chart" });
  s2.addText(`Each bar is a different approach. "Best" is the option compare_options estimates is best, so it is a consistency check, not a proven optimum.`,
    { x: 0.5, y: 5.25, w: 4.5, h: 0.3, fontSize: 9, italic: true, color: C.accent4, isTextBox: true, margin: 0 });

  s2.addText([
    { text: "Hardest part", options: { bold: true, fontSize: 14, color: C.text2, breakLine: true } },
    { text: "Getting a 3B model to give legal, useful answers fast enough. In the first cloud run only 40% of Qwen's answers were legal. It typed option names like \"raise_0.5pot\" instead of an action.",
      options: { fontSize: 11, breakLine: true } },
    { text: "Fix: the tools do the maths, only close calls go to the model (7-11% of decisions), and every answer is checked and mapped to a legal move. If it still fails, the code's move is used, so the agent never clicks an illegal action. Legal answers rose to 92%.",
      options: { fontSize: 11, breakLine: true } },
    { text: "Remaining limitation", options: { bold: true, fontSize: 14, color: C.accent2, breakLine: true } },
    { text: `Calls take 23 s (8 vCPU) to 5-8 min (busy 4 vCPU). Told to trust the bluff tool, Qwen bluffed 3 of 3 times (-1,606 chips), so we added a bluff veto. ${N.max_hands}-hand win rates are too noisy to rank agents.`,
      options: { fontSize: 11 } },
  ], { x: 5.25, y: 2.95, w: 4.1, h: 2.3, valign: "top", isTextBox: true, margin: 0, color: C.text1, paraSpaceAfter: 2 });
  s2.addNotes(
    "SPEAKER (about 70 s): The objective is an agent that plays a real site offline and can justify every decision. " +
    "Walk the example left to right: this hand is from our logged Qwen run (simulated table, seed 11, hand 145). " +
    "The code flagged a semi-bluff; the model called three tools, read the numbers and bet 40; the opponent folded.\n" +
    "Chart: same 25 close-call spots for every bar. Without tools Qwen shoves all-in on most spots. With tools, but before the " +
    "answer fix, many answers were illegal and fell back to code. With the fix it agrees with the EV tool 84% of the time. " +
    "Caveat: 'best' is our own EV estimate, so this measures whether the model reads and uses the tools.\n" +
    "Hardest part and limitation as on the slide. Real runtimes: median 23 s per model call on the 8-vCPU VM, about 130 s on " +
    "4-vCPU Cloud Shell while other jobs ran.\n\nSOURCES: results/gcp and results/pass2 in the source ZIP (slm_benchmark_*.json, runs/*.jsonl).");

  // ---------------------------------------------------------------- slide 3: contributions
  pres.addSection({ title: "Contributions" });
  const s3 = pres.addSlide({ masterName: "LIGHT_CONTENT", sectionTitle: "Contributions" });
  s3.addText("We built the agent, tools and logging; models and libraries are reused", { placeholder: "title", align: "left" });
  const colW = 4.35;
  s3.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 0.5, y: 1.0, w: colW, h: 3.0, rectRadius: 0.1,
    fill: { color: THEME.colors.lt2 }, line: { color: THEME.colors.lt2 }, objectName: "built card" });
  s3.addText([
    { text: "What we built", options: { bold: true, fontSize: 15, color: C.text2, breakLine: true } },
    { text: "Reads a canvas-only game (CreateJS objects) and clicks like a player, including menus, ads and the raise slider", options: { bullet: true, breakLine: true } },
    { text: "LangGraph agent: a fast code path, then a Qwen tool loop on close calls, with checks and a risk override", options: { bullet: true, breakLine: true } },
    { text: "Poker tools: equity, EV of each option, ranges, opponent profiles, and a bluff engine (fold equity, story, balance)", options: { bullet: true, breakLine: true } },
    { text: "Answer check and repair for small models (40% to 92% legal answers), plus a bluff veto", options: { bullet: true, breakLine: true } },
    { text: "Logs every bet and bluff with its tools, reason, target and result, plus the analysis and benchmark scripts", options: { bullet: true } },
  ], { x: 0.65, y: 1.08, w: colW - 0.3, h: 2.85, fontSize: 11, valign: "top", isTextBox: true, margin: 0, color: C.text1, paraSpaceAfter: 3 });

  s3.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 5.15, y: 1.0, w: colW, h: 1.45, rectRadius: 0.1,
    fill: { color: THEME.colors.lt1 }, line: { color: THEME.colors.accent6, width: 1 }, objectName: "reused card" });
  s3.addText([
    { text: "Reused, not ours", options: { bold: true, fontSize: 15, color: C.accent4, breakLine: true } },
    { text: "Qwen 2.5 3B and Llama 3.2 3B (via Ollama), LangGraph and LangChain, Playwright, eval7 and treys for hand evaluation, matplotlib. The game is 247freepoker.com (play money only).",
      options: { fontSize: 11 } },
  ], { x: 5.3, y: 1.08, w: colW - 0.3, h: 1.3, valign: "top", isTextBox: true, margin: 0, color: C.text1 });

  s3.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 5.15, y: 2.55, w: colW, h: 1.45, rectRadius: 0.1,
    fill: { color: THEME.colors.dk2 }, line: { color: THEME.colors.dk2 }, objectName: "vs existing card" });
  s3.addText([
    { text: "Compared with existing work", options: { bold: true, fontSize: 15, color: C.accent3, breakLine: true } },
    { text: "Solver bots (Libratus, Pluribus) are superhuman but need large compute and do not explain their bets. LLM poker studies (PokerBench) show models answer poorly without help. We show that tools plus answer checks let a 3B model act legally and explain itself on a CPU.",
      options: { fontSize: 11 } },
  ], { x: 5.3, y: 2.63, w: colW - 0.3, h: 1.3, valign: "top", isTextBox: true, margin: 0, color: C.background1 });

  // member contributions
  s3.addText("Who did what", { x: 0.5, y: 4.15, w: 9, h: 0.3, fontSize: 14, bold: true, color: C.text2, isTextBox: true, margin: 0 });
  const members = [["[Member 1]", "[e.g. browser perception and clicking]"], ["[Member 2]", "[e.g. agent graph, tools and bluff engine]"],
                   ["[Member 3]", "[e.g. cloud runs, benchmark and analysis]"]];
  members.forEach((m, i) => {
    s3.addText([{ text: m[0], options: { bold: true, breakLine: true } }, { text: m[1], options: {} }],
      { x: 0.5 + i * 3.05, y: 4.48, w: 2.85, h: 0.65, fontSize: 11, isTextBox: true, margin: 0, color: C.text1, valign: "top" });
  });
  s3.addNotes(
    "SPEAKER (about 50 s): Name what is new versus reused. Then each member states their own part (fill in the placeholders).\n\n" +
    "EVIDENCE: Qwen + tools + answer fix agreed with the EV tool on 84% of 25 close-call spots, against 36% for the code's first guess and " +
    `${N.notools_best}% for Qwen without tools. Live 247freepoker.com, Qwen agent: ${N.live_hands} hands, ${N.live_net}, 3 model calls, finished without an illegal action. ` +
    "First cloud run: 150-hand simulated sessions, code only +232 bb/100 vs Qwen +161 bb/100 (same seed; too few hands to separate them).\n\n" +
    "REUSED SOFTWARE AND MODELS: Ollama (ollama.com), Qwen2.5-3B-Instruct (Apache 2.0), Llama 3.2 3B (Llama 3.2 Community License), " +
    "LangGraph and LangChain Core, Playwright, eval7, treys, matplotlib. Game site: 247freepoker.com, free play chips, computer opponents.\n\n" +
    "REFERENCES: Brown & Sandholm 2018 (Libratus, Science); Brown & Sandholm 2019 (Pluribus, Science); Zhuang et al. 2025 (PokerBench, AAAI); " +
    "Yao et al. 2023 (ReAct, ICLR).\n\nAI ASSISTANCE: built with help from Claude (Anthropic) for code, analysis and slide drafting; the team reviewed and tested it.");

  await pres.writeFile({ fileName: __dirname + "/TableSense_Poker_slides.pptx" });
  await applyTheme(__dirname + "/TableSense_Poker_slides.pptx", THEME);
  console.log("written");
})();
