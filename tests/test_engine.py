import random

from pkagent.cards import best_hand, hand_code, parse_cards
from pkagent.engine import HoldemTable


def test_parse_and_codes():
    assert parse_cards("AhKd") == ["Ah", "Kd"]
    assert parse_cards("A♥ 10♦") == ["Ah", "Td"]
    assert hand_code(["Kd", "As"]) == "AKo"
    assert hand_code(["9h", "9c"]) == "99"
    assert best_hand(["Ah", "Kh"], ["Qh", "Jh", "Th"])[1] == "Straight Flush"


def test_blinds_and_order_heads_up():
    t = HoldemTable(["A", "B"], seed=1, hero_seat=None)
    t.start_hand()
    # heads-up: button posts the small blind and acts first preflop
    assert t.seats[t.button].committed == 10
    assert t.to_act == t.button
    t.act(t.to_act, "call")
    t.act(t.to_act, "check")              # big blind option
    assert t.street == "flop"
    assert t.to_act != t.button           # big blind acts first after the flop


def test_min_raise_and_reopen():
    t = HoldemTable(["A", "B", "C"], seed=2, hero_seat=None)
    t.start_hand()
    lg = t.legal()
    assert lg["min_to"] == 40              # min raise = one big blind more
    t.act(t.to_act, "raise", 100)          # raise of 80
    lg = t.legal()
    assert lg["min_to"] == 180             # next raise must be at least 80 more


def test_side_pots_conserve_chips():
    t = HoldemTable(["A", "B", "C"], stacks=[100, 500, 1000], seed=3, hero_seat=None, rebuy_bots=False)
    t.start_hand()
    while not t.hand_over:
        t.act(t.to_act, "allin")
    assert sum(s.stack for s in t.seats) == 1600
    assert sum(t.results["net"].values()) == 0
    assert len(t.results["pots"]) >= 2


def test_random_play_stress():
    r = random.Random(0)
    for n in (2, 4, 6):
        t = HoldemTable([f"P{i}" for i in range(n)], stacks=[r.randint(100, 3000) for _ in range(n)], seed=n,
                        hero_seat=None)
        for _ in range(400):
            start = sum(s.stack if s.stack > 0 else t.start_stack for s in t.seats)
            t.start_hand()
            while not t.hand_over:
                lg = t.legal()
                x = r.random()
                if lg["can_raise"] and x < 0.15:
                    t.act(t.to_act, "raise", r.randint(lg["min_to"], lg["max_to"]))
                elif lg["fold"] and x < 0.4:
                    t.act(t.to_act, "fold")
                else:
                    t.act(t.to_act, "check" if lg["check"] else "call")
            assert sum(s.stack for s in t.seats) == start
            assert all(s.stack >= 0 for s in t.seats)


def test_hidden_cards_not_in_public_state():
    t = HoldemTable(["Hero", "B", "C"], seed=4, hero_seat=0)
    t.start_hand()
    ps = t.public_state(0)
    assert ps["seats"][0]["hole"] == t.seats[0].hole
    assert all(s["hole"] == ["??", "??"] for s in ps["seats"][1:])
