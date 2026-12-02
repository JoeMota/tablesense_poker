"""Playwright environment for 247freepoker.com: free, play-money Texas Hold'em against four computer
players (no money, no human opponents). Same site family and engine as 247blackjack.com.

The game is a CreateJS <canvas> inside an iframe. perceive247.js reads only what is on screen; this
module turns that into the agent's standard observation (see pkagent/env.py), rebuilds the action log
from the players' speech bubbles and bet changes, and acts with real mouse clicks at the positions
where the game draws its buttons. The raise amount is set by dragging the slider knob and reading the
amount the slider shows back before pressing OK.

Rules seen on the site (2026-12-02): 5 seats (you + 4 computer players), $1,000 starting stacks,
blinds $1/$2 (raised over time by the site), levels Easy / Medium / Hard.
"""
from __future__ import annotations

import json
import os
import re
import time
from typing import Dict, List, Optional

URL = "https://www.247freepoker.com/"
FRAME_SELECTOR = 'iframe[src*="game/frame.html"]'
PERCEIVE_JS = open(os.path.join(os.path.dirname(__file__), "perceive247.js")).read()
CONSENT_REJECT = ["Reject all", "Reject All", "Decline", "Do not consent", "Only necessary", "Necessary only",
                  "Manage options"]
PLAY_PHASES = {"Preflop": "preflop", "Flop": "flop", "Turn": "turn", "River": "river",
               "PreflopDeal": "preflop", "FlopDeal": "flop", "TurnDeal": "turn", "RiverDeal": "river"}
END_PHASES = {"Showdown", "Payout"}
SAFE_MENU = ["play", "newGame", "playAgain", "resume", "continue", "ok", "next", "level", "start", "close"]
FORBIDDEN_MENU = {"rate", "rateUs", "feedback", "moreGames", "games", "share", "link", "store"}


def _bubble_action(text: str) -> Optional[str]:
    t = (text or "").lower()
    if "all" in t and "in" in t:
        return "allin"
    for k in ("fold", "check", "call", "raise", "bet"):
        if k in t:
            return k
    return None


class Site247PokerEnv:
    name = "247freepoker"

    def __init__(self, headless: bool = False, min_action_delay: float = 0.8, chrome: Optional[str] = None,
                 level: str = "Medium", screenshot_dir: Optional[str] = None, viewport=(1280, 1000)):
        self.headless = headless
        self.min_action_delay = max(0.4, min_action_delay)
        self.chrome = chrome
        self.level = level
        self.screenshot_dir = screenshot_dir
        self.viewport = viewport
        self._pw = self._browser = self.page = None
        self._last = 0.0
        self.clicks = 0
        self.slider_log: List[Dict] = []
        self.raw: Dict = {}
        self.hand_id = 0
        self._hand_key = None
        self._start_money: Dict[int, int] = {}
        self._payout_wait = 0.0
        self._acts: Dict[int, int] = {}
        self._round_bet: Dict[int, int] = {}
        self.history: List[Dict] = []
        self._results: Optional[Dict] = None
        self._last_street = "preflop"
        self._bb = 2
        self.log: List[str] = []

    # ------------------------------------------------------------------ lifecycle
    def start(self):
        from playwright.sync_api import sync_playwright
        from .env_web import CHROME_CANDIDATES
        self._pw = sync_playwright().start()
        kw = {"headless": self.headless}
        exe = self.chrome or os.environ.get("PK_CHROME")
        try:
            self._browser = self._pw.chromium.launch(executable_path=exe, **kw) if exe else self._pw.chromium.launch(**kw)
        except Exception:
            exe = next((c for c in CHROME_CANDIDATES if os.path.exists(c)), None)
            if not exe:
                raise
            self._browser = self._pw.chromium.launch(executable_path=exe, **kw)
        # A normal desktop Chrome user agent: headless Chromium otherwise announces "HeadlessChrome".
        ua = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
              "Chrome/131.0.0.0 Safari/537.36")
        rec = os.environ.get("RECORD_VIDEO_DIR")   # screen recording for demos: a .webm per session
        extra = {"record_video_dir": rec, "record_video_size": {"width": self.viewport[0], "height": self.viewport[1]}} \
            if rec else {}
        ctx = self._browser.new_context(viewport={"width": self.viewport[0], "height": self.viewport[1]},
                                        user_agent=ua if self.headless else None, locale="en-US", **extra)
        self._ctx = ctx
        self.page = ctx.new_page()
        self.page.goto(URL, wait_until="domcontentloaded", timeout=60000)
        self._dismiss_consent()
        self.page.wait_for_selector(FRAME_SELECTOR, timeout=60000)
        self.page.locator(FRAME_SELECTOR).scroll_into_view_if_needed()
        for i in range(120):
            r = self._perceive()
            if r.get("ok"):
                break
            if i % 10 == 9:
                self._dismiss_consent()
            time.sleep(0.5)
        self.log.append(f"game loaded: {self.raw.get('ok')} {self.raw.get('error', '')}")
        self._enter_table()
        r = self._perceive()
        at_table = "GameplayScreen" in (r.get("screens") or []) and not self._menu_buttons(r)
        self.log.append(f"at table: {at_table}, screens {r.get('screens')}")
        if not at_table:
            self.debug_dump("enter_failed")
        return self

    def debug_dump(self, tag: str):
        """Screenshot + raw perception for post-mortems (written next to the run's trace)."""
        d = self.screenshot_dir or "results/runs/247-debug"
        try:
            os.makedirs(d, exist_ok=True)
            self.page.screenshot(path=os.path.join(d, f"{tag}.png"))
            with open(os.path.join(d, f"{tag}.json"), "w") as f:
                json.dump({"raw": self.raw, "log": self.log[-50:], "url": self.page.url,
                           "frames": [fr.url for fr in self.page.frames]}, f, indent=1, default=str)
        except Exception as e:
            self.log.append(f"debug_dump failed: {e!r}")

    def show_caption(self, line1: str, line2: str, line3: str = "", color: str = "#263238"):
        """Overlay the agent's current reasoning on the page (for screen recordings)."""
        if not os.environ.get("RECORD_VIDEO_DIR"):
            return
        self.page.evaluate("""([a, b, c, col]) => {
            let d = document.getElementById('__agentcap');
            if (!d) { d = document.createElement('div'); d.id = '__agentcap';
              d.style.cssText = 'position:fixed;left:0;right:0;bottom:0;z-index:2147483647;padding:10px 16px;pointer-events:none;' +
                'font:600 17px/1.35 Arial,sans-serif;color:#fff;opacity:.94';
              document.body.appendChild(d); }
            d.style.background = col;
            const esc = s => String(s).replace(/[&<>]/g, ch => ({'&':'&amp;','<':'&lt;','>':'&gt;'}[ch]));
            d.innerHTML = '<div style="font-size:15px;opacity:.85">' + esc(a) + '</div><div style="font-size:20px">' +
              esc(b) + '</div>' + (c ? '<div style="font-size:15px;font-weight:400">' + esc(c) + '</div>' : '');
        }""", [line1, line2, line3, color])

    def close(self):
        try:
            if getattr(self, "_ctx", None):
                self._ctx.close()   # flushes the screen recording
        except Exception:
            pass
        try:
            if self._browser:
                self._browser.close()
            if self._pw:
                self._pw.stop()
        except Exception:
            pass

    def wait(self, s: float):
        time.sleep(s)

    def _frame(self):
        # The game iframe as a Playwright Frame (needed for evaluate). Found by URL: works on every
        # Playwright version (Locator.content_frame changed from a method to a property in 1.4x).
        for fr in self.page.frames:
            if "game/frame.html" in (fr.url or ""):
                return fr
        h = self.page.query_selector(FRAME_SELECTOR)
        fr = h.content_frame() if h else None
        if fr is None:
            raise RuntimeError("game iframe not found")
        return fr

    def _offset(self):
        box = self.page.locator(FRAME_SELECTOR).bounding_box()
        return (box["x"], box["y"]) if box else (0, 0)

    def _skip_ad(self) -> bool:
        """The site shows ad breaks between games with a 'Close Ad' button (div.ad-break-skip-btn) once allowed."""
        try:
            loc = self.page.locator(".ad-break-skip-btn")
            if loc.count() and loc.first.is_visible():
                box = loc.first.bounding_box()
                if box and box["width"] > 0:
                    self.page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
                    self.ads_skipped = getattr(self, "ads_skipped", 0) + 1
                    time.sleep(1.0)
                    return True
        except Exception:
            pass
        return False

    def _perceive(self) -> Dict:
        if time.time() - getattr(self, "_ad_check", 0) > 2.0:
            self._ad_check = time.time()
            self._skip_ad()
        try:
            self.raw = self._frame().evaluate(PERCEIVE_JS)
        except Exception as e:
            self.raw = {"ok": False, "error": repr(e)[:200]}
        return self.raw

    def _dismiss_consent(self):
        """Pick the most privacy-preserving option on a consent banner, if one appears."""
        time.sleep(1.5)
        for frame in [self.page.main_frame] + self.page.frames:
            for label in CONSENT_REJECT:
                try:
                    btn = frame.get_by_role("button", name=label)
                    if btn.count() and btn.first.is_visible():
                        btn.first.click()
                        time.sleep(0.5)
                        return
                except Exception:
                    pass

    def _menu_buttons(self, r: Dict) -> Dict[str, Dict]:
        out = {}
        menus = [m for m in r.get("menus", []) if any(b.get("enabled") for b in m.get("buttons", []))]
        for m in menus[-1:]:                      # only the topmost screen (overlays sit above the title screen)
            for b in m.get("buttons", []):
                if b["name"] in ("dimmer", "moreGames"):
                    continue
                if b.get("enabled") and b["name"] not in FORBIDDEN_MENU:
                    out[f"{m['screen']}:{b['name']}"] = b
        return out

    def _press_continue(self, r: Dict) -> bool:
        """Result overlays (EndScreen: 'Huge Win! ... Press anywhere to continue') only have a full-screen dimmer."""
        menus = [m for m in r.get("menus", []) if m.get("buttons")]
        if not menus:
            return False
        top = menus[-1]
        names = [b["name"] for b in top["buttons"] if b.get("enabled")]
        if names and set(names) <= {"dimmer"}:
            b = top["buttons"][0]
            self._click_xy(b["x"], b["y"])
            self.continues = getattr(self, "continues", 0) + 1
            time.sleep(0.8)
            return True
        return False

    def _enter_table(self):
        tries_level = 0
        for _ in range(40):
            r = self._perceive()
            if "GameplayScreen" in r.get("screens", []) and not self._menu_buttons(r):
                return
            btns = self._menu_buttons(r)
            if not btns and self._press_continue(r):
                continue
            pick = None
            levels = [k for k in btns if k.startswith("LevelSelectScreen:") and not k.endswith("Arrow")]
            if levels:   # the level card is a button named after the level shown; cycle with the arrows to ours
                if any(k.split(":")[1].lower() == self.level.lower() for k in levels) or tries_level >= 6:
                    pick = levels[0]
                else:
                    pick = next((k for k in btns if k.endswith("rightArrow")), levels[0])
                    tries_level += 1
                self._click_xy(btns[pick]["x"], btns[pick]["y"])
                time.sleep(1.0)
                continue
            for want in SAFE_MENU:
                pick = next((k for k in btns if k.split(":")[1].lower().startswith(want.lower())), None)
                if pick:
                    break
            if pick:
                self._click_xy(btns[pick]["x"], btns[pick]["y"])
            time.sleep(1.0)

    # ------------------------------------------------------------------ clicks
    def _pace(self):
        dt = time.time() - self._last
        if dt < self.min_action_delay:
            time.sleep(self.min_action_delay - dt)
        self._last = time.time()

    def _click_xy(self, x, y):
        self._pace()
        ox, oy = self._offset()
        self.page.mouse.click(ox + x, oy + y)
        self.clicks += 1

    def _click_button(self, name: str) -> bool:
        b = (self.raw.get("buttons") or {}).get(name)
        if not b or not b.get("enabled"):
            return False
        self._click_xy(b["x"], b["y"])
        return True

    # ------------------------------------------------------------------ observation
    def _track(self, r: Dict):
        """Rebuild the action log and hand boundaries from successive snapshots."""
        players = r.get("players") or []
        if not players:
            return
        hero = players[0]
        key = (r.get("dealer"), tuple(hero.get("cards", [])))
        new_hand = hero.get("has_cards") and len(hero.get("cards", [])) == 2 and key != self._hand_key and \
            r.get("phase") in ("Preflop", "PreflopDeal", "Blind")
        if new_hand:
            self._hand_key = key
            self.hand_id += 1
            self.history = []
            self._results = None
            self._start_money = {p["seat"]: p["money"] + p["hand_bet"] for p in players}
            self._acts = {p["seat"]: 0 for p in players}
            self._round_bet = {p["seat"]: 0 for p in players}
            # blinds
            for seat, kind in ((r.get("sb_seat"), "post_sb"), (r.get("bb_seat"), "post_bb")):
                if seat is not None and seat >= 0:
                    p = players[seat]
                    amt = p["round_bet"] if p["acts"] == 0 else 0
                    self.history.append({"street": "preflop", "seat": seat, "name": p["name"], "action": kind,
                                         "amount": amt, "to": amt, "to_call": 0, "all_in": False})
                    self._round_bet[seat] = amt
                    if kind == "post_bb" and amt:
                        self._bb = amt
        street = PLAY_PHASES.get(r.get("phase"), self._last_street)
        if street != self._last_street:
            self._round_bet = {p["seat"]: 0 for p in players}
            self._last_street = street
        cur_max = max([self._round_bet.get(p["seat"], 0) for p in players] + [0])
        for p in players:
            s = p["seat"]
            if p["acts"] > self._acts.get(s, 0):
                self._acts[s] = p["acts"]
                act = _bubble_action(p.get("bubble")) or ("fold" if p["folded"] else None)
                rb = p["round_bet"]
                added = max(0, rb - self._round_bet.get(s, 0))
                if act is None:
                    act = "call" if added and rb <= cur_max else ("raise" if added else "check")
                if act == "allin":
                    act = "raise" if rb > cur_max else "call"
                if act == "raise" and cur_max == 0:
                    act = "bet"
                self.history.append({"street": street, "seat": s, "name": p["name"], "action": act, "amount": added,
                                     "to": rb, "to_call": max(0, cur_max - self._round_bet.get(s, 0)),
                                     "all_in": p["all_in"]})
                self._round_bet[s] = rb
                cur_max = max(cur_max, rb)
        if r.get("phase") in END_PHASES and self.hand_id and self._results is None:
            self._pending_end = time.time()

    def _position(self, seat: int, r: Dict) -> str:
        live = [p["seat"] for p in r["players"] if not p["withdrawn"]]
        d = r.get("dealer", -1)
        if d < 0 or seat not in live:
            return ""
        order = [s for k in range(1, 6) for s in [(d + k) % 5] if s in live]   # SB first
        idx = order.index(seat)
        n = len(order)
        if n == 2:
            return ["BB", "BTN"][idx]
        names = {0: "SB", 1: "BB", n - 1: "BTN", n - 2: "CO"}
        return names.get(idx, "UTG" if idx == 2 else "MP")

    def observe(self) -> Dict:
        r = self._perceive()
        if not r.get("ok"):
            return {"phase": "unknown", "seats": [], "hero_seat": 0, "legal": {}, "history": [], "board": [],
                    "hero_hole": [], "results": None, "hero_name": "You", "bb": 2, "sb": 1, "pot": 0,
                    "hand_id": self.hand_id, "street": "", "button": -1}
        if "GameplayScreen" not in r.get("screens", []) or self._menu_buttons(r):
            # a menu, game-over or interstitial screen is on top
            return {"phase": "unknown", "seats": [], "hero_seat": 0, "legal": {}, "history": self.history,
                    "board": [], "hero_hole": [], "results": None, "hero_name": "You", "bb": 2, "sb": 1, "pot": 0,
                    "hand_id": self.hand_id, "street": "", "button": -1, "menus": r.get("menus")}
        self._track(r)
        players = r["players"]
        bb = self._bb
        seats = []
        for p in players:
            in_hand = p["has_cards"] and not p["folded"] and not p["withdrawn"]
            hole = p["cards"] if p["seat"] == 0 or len(p["cards"]) == 2 else (["??", "??"] if in_hand else [])
            seats.append({"seat": p["seat"], "name": p["name"], "stack": p["money"], "bet": p["round_bet"],
                          "committed": p["hand_bet"], "folded": p["folded"], "all_in": p["all_in"], "in_hand": in_hand,
                          "sitting_out": p["withdrawn"], "position": self._position(p["seat"], r), "hole": hole,
                          "is_hero": p["seat"] == 0})
        pot = sum(p["hand_bet"] for p in players)
        hero = players[0]
        btn = r.get("buttons", {})
        our_turn = r.get("actor") == 0 and any(btn.get(k, {}).get("enabled") for k in ("fold", "check", "call"))
        street = PLAY_PHASES.get(r.get("phase"), self._last_street)
        legal = {}
        if our_turn:
            cur = max(p["round_bet"] for p in players)
            to_call = max(0, cur - hero["round_bet"])
            sl = r.get("slider", {})
            stack_total = hero["money"] + hero["round_bet"]
            can_raise = bool(btn.get("raise", {}).get("enabled") or btn.get("allin", {}).get("enabled"))
            min_to = min(stack_total, cur + max(int(sl.get("min") or 2), 2))
            max_to = min(stack_total, cur + int(sl.get("max") or 0)) if sl.get("max") else stack_total
            if btn.get("allin", {}).get("enabled"):
                max_to = stack_total
            legal = {"fold": bool(btn.get("fold", {}).get("enabled")) and to_call > 0,
                     "check": to_call == 0, "call": min(to_call, hero["money"]) if to_call else 0,
                     "to_call": to_call, "can_raise": can_raise and hero["money"] > to_call,
                     "raise_kind": "raise" if cur > 0 else "bet", "min_to": min_to, "max_to": max_to,
                     "current_bet": cur, "street_bet": hero["round_bet"], "stack": hero["money"], "pot": pot}
        phase = "our_turn" if our_turn else "waiting"
        results = None
        if r.get("phase") in END_PHASES or (self.hand_id and not hero["has_cards"] and r.get("phase") in ("NewHand", "Setup")):
            phase = "hand_over"
            # Wait for the payout: chips are conserved, so until the pot has been pushed to the winner the
            # stacks add up to less than at the start of the hand. Reading net before that scored every
            # won pot as a loss (live run 247-none-20261202-182252).
            if self._start_money and r.get("phase") in END_PHASES:
                total_now = sum(p["money"] for p in players)
                total_start = sum(self._start_money.values())
                if total_now < total_start - 1:
                    self._payout_wait = self._payout_wait or time.time()
                    if time.time() - self._payout_wait < 12:
                        phase = "waiting"
        if phase == "hand_over":
            self._payout_wait = 0.0
        if phase == "hand_over" and self.hand_id:
            shown = {p["seat"]: {"hole": p["cards"], "class": "", "name": p["name"]}
                     for p in players if len(p["cards"]) == 2 and not p["folded"]}
            net = {p["seat"]: p["money"] - self._start_money.get(p["seat"], p["money"]) for p in players}
            results = {"showdown": len(shown) >= 2, "winners": {s: v for s, v in net.items() if v > 0},
                       "shown": shown if len(shown) >= 2 else {}, "net": net, "board": r.get("board", [])}
        return {"phase": phase, "hand_id": self.hand_id, "street": street, "board": r.get("board", []), "pot": pot,
                "button": r.get("dealer", -1), "to_act": r.get("actor"), "bb": bb, "sb": max(1, bb // 2), "hero_seat": 0,
                "hero_name": "You", "hero_hole": hero["cards"] if len(hero["cards"]) == 2 else [], "legal": legal,
                "seats": seats, "history": list(self.history), "results": results, "site_phase": r.get("phase")}

    # ------------------------------------------------------------------ actions
    def _wait_change(self, timeout=8.0) -> bool:
        before = (self.raw.get("actor"), self.raw.get("phase"), tuple(p["acts"] for p in self.raw.get("players", [])))
        t0 = time.time()
        while time.time() - t0 < timeout:
            time.sleep(0.2)
            r = self._perceive()
            now = (r.get("actor"), r.get("phase"), tuple(p["acts"] for p in r.get("players", [])))
            if now != before:
                return True
        return False

    def _set_slider(self, target_to: int, cur_bet: int) -> bool:
        """Drag the knob so the slider shows the raise we want; check the value the game reports."""
        sl = self.raw.get("slider") or {}
        tr, knob = sl.get("track"), sl.get("knob")
        lo, hi = sl.get("min") or 0, sl.get("max") or 0
        if not tr or not knob or hi <= lo:
            return False
        want = max(lo, min(hi, target_to - cur_bet))   # the slider value is the raise *on top of* the current bet
        if want == (sl.get("value") or lo):
            return True
        ox, oy = self._offset()
        # Measured on the site: the knob centre moves ~linearly from its position at `min` to the track end at
        # `max`. Start from that guess, then correct with the knob position / value the game reports back.
        k0 = knob["x"]                                   # knob centre at the current value (min when just opened)
        v0 = sl.get("value") or lo
        slope = (tr["x1"] - k0) / max(1, hi - v0)        # px per chip
        for _ in range(5):
            x = k0 + (want - v0) * slope
            x = max(tr["x0"], min(tr["x1"] + 8, x))
            self.page.mouse.move(ox + knob["x"], oy + knob["y"])
            self.page.mouse.down()
            self.page.mouse.move(ox + x, oy + knob["y"], steps=8)
            self.page.mouse.up()
            time.sleep(0.25)
            r = self._perceive()
            sl = r.get("slider") or {}
            knob = sl.get("knob") or knob
            v = sl.get("value") or 0
            self.slider_log.append({"want": want, "got": v, "x": round(x)})
            if abs(v - want) <= max(1, 0.03 * want):
                return True
            if v != v0 and knob["x"] != k0:
                slope = (knob["x"] - k0) / (v - v0)
            k0, v0 = knob["x"], v
        return True    # close enough: the game's own value is what gets bet; it is logged

    def act(self, action: str, to: Optional[int] = None) -> bool:
        r = self._perceive()
        btn = r.get("buttons", {})
        if action in ("bet", "raise"):
            stack_total = r["players"][0]["money"] + r["players"][0]["round_bet"]
            cur = max(p["round_bet"] for p in r["players"])
            if to is not None and to >= stack_total * 0.97 and btn.get("allin", {}).get("enabled"):
                ok = self._click_button("allin")
                return ok and self._wait_change()
            if not self._click_button("raise"):
                return self._click_button("allin") and self._wait_change()
            time.sleep(0.4)
            r = self._perceive()
            if (r.get("slider") or {}).get("visible"):
                self._set_slider(int(to or 0), cur)
                r = self._perceive()
                okb = (r.get("slider") or {}).get("ok")
                if okb and okb.get("visible"):
                    self._click_xy(okb["x"], okb["y"])
            return self._wait_change()
        if action == "call" and not btn.get("call", {}).get("enabled"):
            action = "check"
        if action == "check" and not btn.get("check", {}).get("enabled"):
            action = "call" if btn.get("call", {}).get("enabled") else "fold"
        ok = self._click_button(action)
        return ok and self._wait_change()

    def next_hand(self) -> bool:
        """The site deals the next hand by itself; wait for it (and step through interstitials)."""
        if self.screenshot_dir and self.hand_id and self.hand_id % 10 == 0:
            os.makedirs(self.screenshot_dir, exist_ok=True)
            try:
                self.page.screenshot(path=os.path.join(self.screenshot_dir, f"hand{self.hand_id:04d}.png"))
            except Exception:
                pass
        start = self.hand_id
        t0 = time.time()
        while time.time() - t0 < 45:
            o = self.observe()
            if self.hand_id > start:
                return True
            if self._press_continue(self.raw):
                continue
            if o["phase"] == "unknown":
                self._enter_table()
            time.sleep(0.4)
        return False

    def list_buttons(self) -> List[str]:
        r = self._perceive()
        return [k for k, v in (r.get("buttons") or {}).items() if v.get("enabled")] + list(self._menu_buttons(r))

    def click_named(self, name: str) -> bool:
        if name == "next_hand":
            return self.next_hand()
        if name == "dismiss":
            self._enter_table()
            return True
        return self._click_button(name)
