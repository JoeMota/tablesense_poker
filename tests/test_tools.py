import random

from pkagent import analytics, sizing
from pkagent.bluff import BluffLedger, analyze_bluff
from pkagent.equity import board_texture, equity_vs_ranges, made_hand, outs
from pkagent.opponents import OpponentModel
from pkagent.ranges import estimate_range, hand_percentile, range_size, top_range
from pkagent.risk import RiskManager, SessionPlan


def test_pot_odds_and_ev():
    assert analytics.pot_odds(380, 240 + 380)["required_equity"] == round(380 / 1000, 4)
    assert analytics.call_ev(0.5, 100, 300) == 100.0
    assert analytics.breakeven_fold_freq(50, 100) == round(50 / 150, 4)
    assert analytics.mdf(100, 100) == 0.5
    assert analytics.optimal_bluff_ratio(100, 100) == round(100 / 300, 4)
    assert sizing.geometric_fraction(100, 400, 2) == 1.0     # pot 100 -> 300 -> 900 = all-in


def test_slide_example_flush_and_straight_draw():
    # deck slide 2: AhQh on Kh 7h 2c Js vs a wide shover, calling 380 into 240
    eq = equity_vs_ranges(["Ah", "Qh"], ["Kh", "7h", "2c", "Js"], [top_range(0.6)], trials=4000, seed=1)
    req = analytics.pot_odds(380, 240 + 380)["required_equity"]
    assert eq["equity"] > req
    o = outs(["Ah", "Qh"], ["Kh", "7h", "2c", "Js"])
    assert any("flush draw" in d for d in o["draws"]) and any("gutshot" in d or "open" in d for d in o["draws"])


def test_equity_sanity():
    aa = equity_vs_ranges(["Ah", "Ad"], [], [None], trials=3000, seed=2)["equity"]
    assert 0.8 < aa < 0.9
    nuts = equity_vs_ranges(["Ah", "Kh"], ["Qh", "Jh", "Th", "2c", "3d"], [None, None], trials=500, seed=3)
    assert nuts["equity"] == 1.0


def test_ranges():
    assert hand_percentile(["Ah", "As"]) < 0.01
    assert hand_percentile(["7c", "2d"]) > 0.9
    assert abs(range_size(top_range(0.2)) - 0.2) < 0.03
    tight, _ = estimate_range(0.2, 0.15, "3bet", 0)
    loose, _ = estimate_range(0.6, 0.1, "call", 0)
    assert range_size(tight) < range_size(loose)


def test_made_hand_and_texture():
    assert made_hand(["Kc", "Qd"], ["Kh", "7s", "2c"])["detail"].startswith("top pair")
    assert made_hand(["9c", "9d"], ["9h", "7s", "2c"])["detail"] == "set"
    assert board_texture(["Kh", "7s", "2c"])["texture"] == "dry"
    assert board_texture(["Jh", "Th", "9h"])["texture"] == "wet"


def _history(player, actions):
    return [{"street": st, "name": player, "action": a, "amount": 0, "to_call": tc} for st, a, tc in actions]


def test_opponent_model_learns_station():
    m = OpponentModel("Hero")
    for _ in range(30):
        h = _history("Carl", [("preflop", "call", 20), ("flop", "call", 50), ("turn", "call", 100)])
        m.update_from_hand(h, ["Hero", "Carl"])
    st = m.get("Carl")
    assert st.vpip > 0.8 and st.fold_to_bet < 0.2
    assert st.style() == "calling station"


def _opp(name, style, fold):
    return {"name": name, "style": style, "fold_to_bet": fold, "hands_seen": 40,
            "fold_fn": lambda frac, street: fold}


def _legal(pot):
    return {"to_call": 0, "can_raise": True, "min_to": 20, "max_to": 2000, "street_bet": 0, "stack": 2000, "pot": pot}


def test_bluff_engine_bluffs_folders_not_stations():
    tex = board_texture(["Ks", "7d", "2c"])
    kw = dict(equity=0.12, pot=200, legal=_legal(200), street="flop", outs_info={"outs": 0, "draws": []},
              texture=tex, blocker_score=0.35, was_preflop_aggressor=True, position_ip=True, made_bucket="air",
              ledger=BluffLedger(), rng=random.Random(0))
    folder = analyze_bluff(opponents=[_opp("Rocky", "rock", 0.75)], **kw)
    assert folder["recommend"] and folder["kind"] == "bluff"
    assert folder["fold_equity"] > folder["breakeven_fold"]
    station = analyze_bluff(opponents=[_opp("Carl", "calling station", 0.1)], **kw)
    assert not station["recommend"]
    many = analyze_bluff(opponents=[_opp("A", "rock", .7), _opp("B", "rock", .7), _opp("C", "rock", .7)], **kw)
    assert not many["recommend"]


def test_bluff_paused_on_tilt():
    r = RiskManager(2000, 20)
    r.on_hand_end(1000, -1000)
    assert not r.bluffing_allowed()


def test_risk_manager_clamps_and_stops():
    r = RiskManager(2000, 20, SessionPlan(stop_loss_bb=50))
    lg = {"to_call": 0, "check": True, "can_raise": True, "min_to": 40, "max_to": 2000, "street_bet": 0, "stack": 2000}
    assert r.check("fold", None, lg, 0, "air")["action"] == "check"           # never fold for free
    assert r.check("raise", 99999, lg, 100, "strong")["to"] == 2000           # clamp to legal max
    capped = r.check("bet", 2000, {**lg, "pot": 200}, 50, "air", kind="bluff")
    assert capped["to"] <= 0.3 * 2000 + 1
    assert r.should_stop(2000 - 51 * 20).startswith("stop-loss")
