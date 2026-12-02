import json
import os

from pkagent.context import AgentContext
from pkagent.env import SimTableEnv
from pkagent.graph import build_agent_graph
from pkagent.llm import get_chat_model
from pkagent.memory import Memory
from pkagent.opponents import OpponentModel
from pkagent.risk import RiskManager, SessionPlan
from pkagent.simulator import play_session
from pkagent.strategy import Brain


def _run(tmp_path, llm_kind, hands=30, seed=5):
    env = SimTableEnv(seed=seed)
    brain = Brain(OpponentModel(), RiskManager(2000, 20, SessionPlan(max_hands=hands)), trials=200, seed=seed)
    ctx = AgentContext(env=env, brain=brain, memory=Memory(str(tmp_path / "m.sqlite")), model_name=llm_kind,
                       trace_path=str(tmp_path / "t.jsonl"))
    g = build_agent_graph(ctx, get_chat_model(llm_kind))
    out = g.invoke({"max_hands": hands}, config={"recursion_limit": 100000})
    return ctx, out


def test_graph_runs_with_scripted_model(tmp_path):
    ctx, out = _run(tmp_path, "fake")
    events = [e["event"] for e in ctx.trace]
    assert "plan" in events and "review" in events
    hands = [e for e in ctx.trace if e["event"] == "hand"]
    assert len(hands) >= 1
    decs = [e for e in ctx.trace if e["event"] == "decision"]
    assert all(d["clicked"] for d in decs)
    for d in decs:
        if d["source"] == "slm":
            assert any(c["name"] == "submit_decision" for c in d["tool_calls"])
            assert d["tool_calls"][0]["name"] == "compare_options"
    # every line of the trace is valid JSON
    for line in open(tmp_path / "t.jsonl"):
        json.loads(line)


def test_graph_runs_without_model(tmp_path):
    ctx, out = _run(tmp_path, "none", hands=20, seed=6)
    decs = [e for e in ctx.trace if e["event"] == "decision"]
    assert decs and all(d["source"].startswith("code") for d in decs)


def test_agent_beats_random_in_short_sim():
    a = play_session("agent", 300, seed=3, trials=150)
    r = play_session("random", 300, seed=3, trials=150)
    assert a["bb_per_100"] > r["bb_per_100"]


def test_normalize_submission_accepts_option_keys():
    """Qwen 2.5 3B (GCP run) submitted option keys like 'raise_0.5pot' as the action."""
    from pkagent.llm import normalize_submission
    legal = {"raise_kind": "raise", "max_to": 2000, "min_to": 40}
    opts = {"call": -3.0, "raise_0.5pot": {"to": 120, "ev": 5.0}}
    assert normalize_submission({"action": "raise_0.5pot", "amount": 999}, legal, opts)["amount"] == 120
    assert normalize_submission({"action": "bet_all-in"}, legal, opts) == {"action": "raise", "amount": 2000,
                                                                           "normalized": "bet_all-in"}
    assert normalize_submission({"action": "Call"}, legal, opts)["action"] == "call"


def test_plan_accepts_numbers_as_strings():
    """Llama 3.2 3B (GCP run) sent stop_loss_bb as a string and crashed plan_session."""
    from pkagent.risk import SessionPlan
    d = SessionPlan().to_dict()
    clean = {k: type(d[k])(float(v)) for k, v in {"stop_loss_bb": "120", "bluff_budget": "0.5"}.items()}
    p = SessionPlan(**{**d, **clean})
    assert p.stop_loss_bb == 120 and p.bluff_budget == 0.5


def test_bluff_veto_blocks_model_bluff_the_bluff_engine_rejected():
    from pkagent.graph import bluff_veto
    from pkagent.strategy import Decision
    code = Decision("call", None, "call: equity 28%", "standard", [], 0.0, "code")
    rejected = [{"name": "bluff_analysis", "result": '{"recommend": false, "reasons": ["a calling station is in the hand"]}'}]
    allowed = [{"name": "bluff_analysis", "result": '{"recommend": true, "reasons": ["clearly +EV"]}'}]
    assert "calling station" in bluff_veto("bluff", code, rejected)
    assert bluff_veto("bluff", code, allowed) == ""
    assert bluff_veto("value", code, rejected) == ""
    assert "did not check" in bluff_veto("bluff", code, [])
