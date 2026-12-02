"""Real-browser check: what perceive.js reads from the page equals the server's hero view.
Skipped when Playwright or a Chrome/Chromium binary is not available."""
import os
import time

import pytest

pw = pytest.importorskip("playwright.sync_api")

from pkagent.browser.env_web import CHROME_CANDIDATES, WebTableEnv
from pkagent.server.table_server import start_server_thread


def _browser_available():
    try:
        with pw.sync_playwright() as p:
            try:
                p.chromium.launch(headless=True).close()
                return True
            except Exception:
                return any(os.path.exists(c) for c in CHROME_CANDIDATES)
    except Exception:
        return False


@pytest.mark.skipif(not _browser_available(), reason="no browser for Playwright")
def test_perception_matches_server_and_clicks_work():
    srv = start_server_thread(port=8799, seed=9, bot_delay=0.03)
    env = WebTableEnv("http://127.0.0.1:8799", headless=True, min_action_delay=0.2).start()
    try:
        hands, checked = 0, 0
        for i in range(500):
            o = env.observe()
            if o["phase"] == "our_turn":
                api = srv.svc.state()
                for k in ("to_call", "call", "min_to", "max_to", "street_bet", "stack", "check", "fold", "can_raise"):
                    assert o["legal"].get(k) == api["legal"].get(k), k
                assert o["pot"] == api["pot"] and o["board"] == api["board"] and o["hero_hole"] == api["hero_hole"]
                assert all(s["hole"] in ([], ["??", "??"]) for s in o["seats"][1:])     # no hidden cards leak
                checked += 1
                lg = o["legal"]
                if lg["fold"] and lg["to_call"] > 150:
                    assert env.act("fold")
                elif lg["can_raise"] and i % 4 == 0:
                    assert env.act("raise", lg["min_to"])
                else:
                    assert env.act("call" if lg["to_call"] else "check")
            elif o["phase"] in ("hand_over", "idle"):
                if o["phase"] == "hand_over":
                    api = srv.svc.state()
                    assert o["results"]["net"] == api["results"]["net"]
                    hands += 1
                    if hands >= 4:
                        break
                assert env.next_hand()
            else:
                time.sleep(0.1)
        assert hands >= 4 and checked >= 3
    finally:
        env.close()
        srv.shutdown()
