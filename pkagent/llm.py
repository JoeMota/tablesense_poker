"""Chat model factory and the tool-calling sub-agent (a small LangGraph ReAct loop).

kinds:
  ollama  - a local SLM served by Ollama (default qwen2.5:3b), via langchain-ollama
  fake    - ScriptedToolModel: deterministic, offline, calls the same tools a real model would.
            Used for tests and for running the whole graph without Ollama.
  none    - no model; the graph uses the code decision for every judgment call
"""
from __future__ import annotations

import json
import os
import re
import time
import uuid
from typing import Any, Dict, List, Optional, Sequence

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode

DEFAULT_MODEL = os.environ.get("PK_SLM_MODEL", "qwen2.5:3b")


def get_chat_model(kind: str = "ollama", model: str = DEFAULT_MODEL, host: Optional[str] = None):
    if kind == "none":
        return None
    if kind == "fake":
        return ScriptedToolModel()
    from langchain_ollama import ChatOllama
    return ChatOllama(model=model, temperature=0, num_predict=320,
                      base_url=host or os.environ.get("OLLAMA_HOST", "http://localhost:11434"))


def ollama_ready(model: str = DEFAULT_MODEL, host: Optional[str] = None) -> bool:
    import requests
    try:
        r = requests.get((host or os.environ.get("OLLAMA_HOST", "http://localhost:11434")) + "/api/tags", timeout=3)
        names = [m.get("name", "") for m in r.json().get("models", [])]
        return any(n == model or n.split(":")[0] == model.split(":")[0] for n in names)
    except Exception:
        return False


def option_to_action(key: str, options: Dict) -> Dict:
    """'raise_0.75pot' -> {'action': 'raise', 'amount': to}."""
    v = options.get(key)
    if key in ("fold", "check", "call"):
        return {"action": key, "amount": None}
    kind = key.split("_")[0]
    return {"action": kind, "amount": v["to"] if isinstance(v, dict) else None}


# ---------------------------------------------------------------------------- fake model
class ScriptedToolModel(BaseChatModel):
    """Offline stand-in that behaves like a disciplined tool-using model."""

    tools: List[Any] = []

    @property
    def _llm_type(self) -> str:
        return "scripted-tool-model"

    def bind_tools(self, tools: Sequence[Any], **kwargs):
        m = self.__class__()
        m.tools = list(tools)
        return m

    @staticmethod
    def _call(name: str, args: Dict) -> AIMessage:
        return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": f"call_{uuid.uuid4().hex[:8]}"}])

    def _generate(self, messages: List[BaseMessage], stop=None, run_manager=None, **kw) -> ChatResult:
        sys_txt = next((m.content for m in messages if isinstance(m, SystemMessage)), "")
        human = next((m.content for m in messages if isinstance(m, HumanMessage)), "")
        tool_msgs = [m for m in messages if isinstance(m, ToolMessage)]
        task = re.search(r"\[TASK:(\w+)\]", sys_txt)
        task = task.group(1) if task else "chat"
        state = {}
        m = re.search(r"STATE_JSON:\s*(\{.*\})", human, re.S)
        if m:
            state = json.loads(m.group(1))
        by_name = {}
        for tm in tool_msgs:
            try:
                by_name[tm.name] = json.loads(tm.content)
            except Exception:
                by_name[tm.name] = {}
        if task == "decision":
            triggers = " ".join(state.get("triggers", []))
            if "compare_options" not in by_name:
                msg = self._call("compare_options", {})
            elif "bluff" in triggers and "bluff_analysis" not in by_name:
                msg = self._call("bluff_analysis", {})
            elif "opponent_profile" not in by_name:
                msg = self._call("opponent_profile", {})
            else:
                co = by_name["compare_options"]
                opts = co.get("options", {})
                flat = {k: (v if isinstance(v, (int, float)) else v["ev"]) for k, v in opts.items()}
                best = co.get("best")
                code = state.get("code_choice", {})
                b = by_name.get("bluff_analysis", {})
                # keep the code's line when it is within 2% of the pot of the best EV (noise in the estimates)
                code_key = code.get("option_key")
                pot = max(1, state.get("pot", 1))
                if code_key in flat and flat[best] - flat[code_key] <= 0.02 * pot:
                    pick = code_key
                    why = f"code line {code_key} EV {flat[code_key]:+.0f} is within noise of best {best} {flat[best]:+.0f}"
                else:
                    pick = best
                    why = f"{best} has the highest EV {flat[best]:+.0f} (equity {co.get('equity')}, price " \
                          f"{co.get('required_equity')})"
                eq = co.get("equity", 0) or 0
                if pick.split("_")[0] in ("bet", "raise") and eq < 0.5 and code.get("action") not in ("bet", "raise") \
                        and not (b and b.get("recommend")):
                    pick = code_key if code_key in flat else pick
                    why = f"kept {pick}: betting with equity {eq} needs the bluff engine's approval"
                if b and b.get("recommend") and pick in ("check", "fold"):
                    why += f"; bluff engine EV {b.get('ev_bluff')} vs {b.get('ev_check')} was not enough"
                act = option_to_action(pick, opts)
                msg = self._call("submit_decision", {**act, "why": why})
        elif task == "plan":
            if "all_opponent_profiles" not in by_name:
                msg = self._call("all_opponent_profiles", {})
            else:
                profs = by_name.get("all_opponent_profiles") or []
                stations = [p["name"] for p in profs if p.get("style") == "calling station"]
                d = state.get("default_plan", {})
                msg = self._call("submit_plan", {"stop_loss_bb": d.get("stop_loss_bb", 150),
                                                 "stop_win_bb": d.get("stop_win_bb", 400),
                                                 "max_hands": d.get("max_hands", 200), "bluff_budget": 1.0,
                                                 "why": "standard plan; " + (f"value-bet, don't bluff {stations}"
                                                                             if stations else "no known stations")})
        elif task == "recover":
            if "list_screen_buttons" not in by_name:
                msg = self._call("list_screen_buttons", {})
            elif "click_control" not in by_name and "wait_seconds" not in by_name:
                btns = by_name["list_screen_buttons"].get("buttons", [])
                pick = next((p for p in ("dismiss", "next_hand", "sit_in") if p in btns), None)
                msg = self._call("click_control", {"name": pick}) if pick else self._call("wait_seconds", {"seconds": 1})
            else:
                msg = AIMessage(content="recovery attempted")
        elif task == "review":
            if "session_stats" not in by_name:
                msg = self._call("session_stats", {})
            else:
                s = by_name["session_stats"]
                msg = AIMessage(content=f"Session review: {s.get('hands')} hands, net {s.get('net_chips')} chips; "
                                        f"bluffs {s.get('ledger', {}).get('bluffs')} of "
                                        f"{s.get('ledger', {}).get('bluffs', 0) + s.get('ledger', {}).get('value_bets', 0)} "
                                        f"bets. A few hundred hands is mostly variance.")
        else:
            msg = AIMessage(content="ok")
        return ChatResult(generations=[ChatGeneration(message=msg)])


# ---------------------------------------------------------------------------- prompts
SYSTEMS = {
    "decision": (
        "[TASK:decision] You are the decision module of a poker agent playing No-Limit Hold'em for play money at a "
        "self-hosted practice table against CPU opponents. The fast path flagged this spot (see 'triggers').\n"
        "Follow these steps:\n"
        "1. Call compare_options. It returns the EV in chips of every legal option.\n"
        "2. If a trigger mentions bluff, call bluff_analysis.\n"
        "3. Call opponent_profile to check the read.\n"
        "4. Call submit_decision exactly once. Pick the option with the highest EV unless the opponent profile gives "
        "a concrete reason not to (e.g. never bluff a calling station or a maniac). Do not turn a check, call or "
        "fold into a bet or raise with equity below 50% unless bluff_analysis recommends it. action is fold, check, call, bet or raise; "
        "amount is the 'to' value of the option you picked (only for bet/raise). why: one sentence with the numbers.\n"
        "Never do arithmetic yourself and never invent cards."),
    "decision_v1": (
        "[TASK:decision] You are the decision module of a poker agent at a free play-money table. The fast path "
        "flagged this spot. Use the tools (equity, pot odds, opponent profile, ranges, bluff analysis, sizing, "
        "risk) as needed, then call submit_decision exactly once with a legal action. Be brief."),
    "plan": ("[TASK:plan] Plan a practice poker session. Look at what we know about the opponents, then call "
             "submit_plan once (stop-loss and stop-win in big blinds, hand limit, bluff budget 0-1.5). Keep risk low."),
    "recover": ("[TASK:recover] The table page is not in a state the agent recognises. List the buttons, then press "
                "the one that safely returns to play (dismiss, next_hand, sit_in). If nothing fits, wait."),
    "review": ("[TASK:review] Write a 3-4 sentence review of the poker session for the log: result in big blinds, "
               "how bluffs worked, which opponent was most profitable, whether this is within variance. "
               "Use the tools first."),
}


def build_tool_agent(llm, tools, submit_name: Optional[str], max_steps: int = 6):
    """A ReAct loop as a LangGraph: llm -> (tool calls?) -> tools -> llm ... until submit or max steps."""
    bound = llm.bind_tools(tools)
    tool_node = ToolNode(tools, handle_tool_errors=True)

    def call_model(state: MessagesState):
        t = time.time()
        msg = bound.invoke(state["messages"])
        try:  # per-step latency, read back by run_tool_agent for the trace
            msg.response_metadata = {**(msg.response_metadata or {}), "step_ms": round((time.time() - t) * 1000)}
        except Exception:
            pass
        return {"messages": [msg]}

    def route(state: MessagesState):
        last = state["messages"][-1]
        calls = getattr(last, "tool_calls", None) or []
        if not calls:
            return END
        steps = sum(1 for m in state["messages"] if isinstance(m, AIMessage))
        if steps >= max_steps:
            return END
        return "tools"

    def after_tools(state: MessagesState):
        for m in reversed(state["messages"]):
            if isinstance(m, AIMessage):
                if any(c["name"] == submit_name for c in (m.tool_calls or [])):
                    return END
                break
        return "llm"

    g = StateGraph(MessagesState)
    g.add_node("llm", call_model)
    g.add_node("tools", tool_node)
    g.add_edge(START, "llm")
    g.add_conditional_edges("llm", route, {"tools": "tools", END: END})
    g.add_conditional_edges("tools", after_tools, {"llm": "llm", END: END})
    return g.compile()


def run_tool_agent(agent, task: str, state: Dict, submit_name: Optional[str], system_key: Optional[str] = None) -> Dict:
    t0 = time.time()
    msgs = [SystemMessage(SYSTEMS[system_key or task]), HumanMessage("STATE_JSON: " + json.dumps(state, default=str))]
    try:
        out = agent.invoke({"messages": msgs}, config={"recursion_limit": 30})
    except Exception as e:
        return {"ok": False, "error": repr(e)[:300], "latency_ms": round((time.time() - t0) * 1000), "tool_calls": []}
    calls, submitted, final_text = [], None, ""
    steps, results = [], {}
    tok_in = tok_out = 0
    for m in out["messages"]:
        if isinstance(m, ToolMessage):
            results[m.tool_call_id] = (m.content if isinstance(m.content, str) else str(m.content))[:400]
    for m in out["messages"]:
        if isinstance(m, AIMessage):
            um = getattr(m, "usage_metadata", None) or {}
            rm = m.response_metadata or {}
            ti = int(um.get("input_tokens") or rm.get("prompt_eval_count") or 0)
            to = int(um.get("output_tokens") or rm.get("eval_count") or 0)
            tok_in += ti
            tok_out += to
            steps.append({"ms": rm.get("step_ms"), "in_tok": ti, "out_tok": to,
                          "tools": [c["name"] for c in m.tool_calls or []]})
            for c in m.tool_calls or []:
                calls.append({"name": c["name"], "args": c["args"], "result": results.get(c.get("id"), None)})
                if c["name"] == submit_name:
                    submitted = c["args"]
            if m.content and not m.tool_calls:
                final_text = m.content if isinstance(m.content, str) else str(m.content)
    return {"ok": submitted is not None or (submit_name is None and bool(final_text)),
            "submitted": submitted, "text": final_text[:1000], "tool_calls": calls,
            "llm_steps": len(steps), "steps": steps, "tokens_in": tok_in, "tokens_out": tok_out,
            "latency_ms": round((time.time() - t0) * 1000)}


def normalize_submission(sub: Dict, legal: Dict, options: Optional[Dict] = None) -> Dict:
    """Map what a small model submits onto a legal action.

    Seen with Qwen 2.5 3B on the GCP run: it often submits the *option key* from compare_options as the action
    ("raise_0.5pot", "bet_all-in") instead of "raise" + amount. Those are unambiguous, so they are accepted:
    the action becomes bet/raise and the amount is that option's 'to'. Returns {"action", "amount", "normalized"}.
    """
    sub = dict(sub or {})
    act = str(sub.get("action", "")).strip().lower().replace(" ", "_")
    amt = sub.get("amount")
    norm = None
    options = options or {}
    if act in options and isinstance(options[act], dict):           # e.g. "raise_0.5pot"
        norm, amt = act, options[act].get("to")
        act = "raise"
    elif act in ("all-in", "allin", "all_in", "shove") or act.endswith("all-in") or act.endswith("all_in"):
        norm, amt, act = act, legal.get("max_to"), "raise"
    elif act.startswith("bet_") or act.startswith("raise_") or act.startswith("bet-") or act.startswith("raise-"):
        norm, act = act, "raise"
    if act in ("bet", "raise"):
        act = legal.get("raise_kind", act)
    return {"action": act, "amount": amt, "normalized": norm}
