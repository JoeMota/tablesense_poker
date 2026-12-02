"""Playwright environment for the TableSense Poker Room web table.

The agent sees the table only through the rendered page (perceive.js reads the DOM a human sees)
and acts with real mouse clicks and keyboard input on the page's buttons and raise box. Every action
is verified: after a click the environment waits until the page shows the action took effect
(the hand log grew, the phase changed, or a new hand started).
"""
from __future__ import annotations

import os
import time
from typing import Dict, List, Optional

PERCEIVE_JS = open(os.path.join(os.path.dirname(__file__), "perceive.js")).read()
CHROME_CANDIDATES = ["/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser",
                     "C:/Program Files/Google/Chrome/Application/chrome.exe",
                     "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"]


class WebTableEnv:
    name = "browser"

    def __init__(self, url: str, headless: bool = False, min_action_delay: float = 0.6, chrome: Optional[str] = None,
                 viewport=(1360, 820), verify_timeout: float = 8.0, screenshot_dir: Optional[str] = None):
        self.url = url
        self.headless = headless
        self.min_action_delay = max(0.2, min_action_delay)
        self.chrome = chrome
        self.viewport = viewport
        self.verify_timeout = verify_timeout
        self.screenshot_dir = screenshot_dir
        self._last = 0.0
        self.clicks = 0
        self.page = None
        self._pw = self._browser = None
        self.raw: Dict = {}

    # ------------------------------------------------------------------ lifecycle
    def start(self):
        from playwright.sync_api import sync_playwright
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
        rec = os.environ.get("RECORD_VIDEO_DIR")
        extra = {"record_video_dir": rec, "record_video_size": {"width": self.viewport[0], "height": self.viewport[1]}} \
            if rec else {}
        ctx = self._browser.new_context(viewport={"width": self.viewport[0], "height": self.viewport[1]}, **extra)
        self._ctx = ctx
        self.page = ctx.new_page()
        self.page.goto(self.url, wait_until="domcontentloaded", timeout=30000)
        try:
            self.page.wait_for_selector("#table", timeout=30000)
        except Exception:
            raise RuntimeError(f"table page did not load at {self.url}; got: {self.page.content()[:300]!r}")
        for _ in range(40):
            if self._perceive().get("ok") and self.raw.get("seats"):
                break
            time.sleep(0.25)
        return self

    def show_caption(self, line1, line2, line3="", color="#263238"):
        from .env247poker import Site247PokerEnv as Env247Poker
        Env247Poker.show_caption(self, line1, line2, line3, color)

    def close(self):
        try:
            if getattr(self, "_ctx", None):
                self._ctx.close()
        except Exception:
            pass
        try:
            if self._browser:
                self._browser.close()
            if self._pw:
                self._pw.stop()
        except Exception:
            pass

    def wait(self, seconds: float):
        time.sleep(seconds)

    # ------------------------------------------------------------------ perception
    def _perceive(self) -> Dict:
        try:
            self.raw = self.page.evaluate(PERCEIVE_JS)
        except Exception as e:
            self.raw = {"ok": False, "phase": "unknown", "why": repr(e)[:200]}
        return self.raw

    def observe(self) -> Dict:
        r = self._perceive()
        if not r.get("ok"):
            return {"phase": "unknown", "seats": [], "hero_seat": 0, "legal": {}, "history": [], "board": []}
        res = r.get("results")
        if res:                                   # JSON object keys arrive as strings
            for k in ("winners", "net", "shown"):
                res[k] = {int(s): v for s, v in (res.get(k) or {}).items()}
        return r

    def _sig(self):
        r = self.raw
        return (r.get("hand_id"), len(r.get("history", [])), r.get("phase"), r.get("street"))

    def list_buttons(self) -> List[str]:
        self._perceive()
        b = self.raw.get("buttons", {})
        return [k if k != "next_hand" else "next_hand" for k, v in b.items() if v]

    # ------------------------------------------------------------------ actions
    def _pace(self):
        dt = time.time() - self._last
        if dt < self.min_action_delay:
            time.sleep(self.min_action_delay - dt)
        self._last = time.time()

    def _click(self, action: str) -> bool:
        sel = f'#actions [data-action="{action}"]'
        loc = self.page.locator(sel)
        if loc.count() == 0 or not loc.first.is_visible():
            return False
        self._pace()
        box = loc.first.bounding_box()
        if box:
            self.page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
        else:
            loc.first.click()
        self.clicks += 1
        return True

    def _verify(self, before) -> bool:
        t0 = time.time()
        while time.time() - t0 < self.verify_timeout:
            time.sleep(0.15)
            self._perceive()
            if self._sig() != before:
                return True
        return False

    def act(self, action: str, to: Optional[int] = None) -> bool:
        self._perceive()
        before = self._sig()
        b = self.raw.get("buttons", {})
        if action in ("bet", "raise"):
            if not b.get("raise"):
                return False
            self._pace()
            box = self.page.locator("#raise-to")
            box.click(click_count=3)
            box.fill(str(int(to)))
            ok = self._click("raise")
        elif action == "call" and not b.get("call") and b.get("check"):
            ok = self._click("check")
        elif action == "check" and not b.get("check") and b.get("fold"):
            ok = self._click("fold")
        else:
            ok = self._click(action)
        return ok and self._verify(before)

    def next_hand(self) -> bool:
        self._perceive()
        if self.screenshot_dir and self.raw.get("hand_id") and self.raw["hand_id"] % 10 == 0:
            os.makedirs(self.screenshot_dir, exist_ok=True)
            try:
                self.page.screenshot(path=os.path.join(self.screenshot_dir, f"hand{self.raw['hand_id']:04d}.png"))
            except Exception:
                pass
        before = self._sig()
        if not self._click("next_hand"):
            return False
        ok = self._verify(before)
        # wait until our hole cards are rendered
        for _ in range(20):
            if len(self.raw.get("hero_hole", [])) == 2:
                break
            time.sleep(0.15)
            self._perceive()
        return ok

    def click_named(self, name: str) -> bool:
        if name == "next_hand":
            return self.next_hand()
        if name == "dismiss":
            return False
        return self._click(name)

    def screenshot(self, path: str):
        self.page.screenshot(path=path)
