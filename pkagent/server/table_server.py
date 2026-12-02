"""Self-hosted No-Limit Hold'em web table ("TableSense Poker Room") with CPU opponents.

Why self-hosted: real-money and most play-money poker sites forbid bots in their terms, so the agent
plays a table we run ourselves. It is a normal web page (HTML + JS polling a JSON API); the agent
sees it only through a real browser, exactly like a human, and clicks the same buttons.

    python -m pkagent.server.table_server --port 8765         # then open http://127.0.0.1:8765

The server never sends opponents' hole cards to the page until showdown (the API returns only the
hero seat's view), so the page cannot leak hidden information to the agent.
"""
from __future__ import annotations

import argparse
import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Optional

from ..bots import default_lineup
from ..engine import HoldemTable
from ..env import obs_from_table

STATIC = os.path.realpath(os.path.join(os.path.dirname(__file__), "static"))
MIME = {".html": "text/html; charset=utf-8", ".js": "application/javascript", ".css": "text/css",
        ".svg": "image/svg+xml", ".ico": "image/x-icon"}


class TableService:
    def __init__(self, seed: Optional[int] = None, bot_delay: float = 0.35, start_stack: int = 2000,
                 sb: int = 10, bb: int = 20):
        self.seed = seed
        self.bot_delay = bot_delay
        self.lock = threading.RLock()
        self.start_stack, self.sb, self.bb = start_stack, sb, bb
        self._new_table()
        self.running = True
        self.thread = threading.Thread(target=self._bot_loop, daemon=True)
        self.thread.start()

    def _new_table(self):
        names, styles, bots = default_lineup(self.seed or 0)
        self.table = HoldemTable(names, [self.start_stack] * len(names), self.sb, self.bb, seed=self.seed,
                                 hero_seat=0, rebuy_bots=True, start_stack=self.start_stack)
        self.bots = bots
        self.hero = 0
        self.version = 0
        self.past = []          # short summaries of finished hands
        self._summarised = 0

    def _bot_loop(self):
        while self.running:
            acted = False
            with self.lock:
                t = self.table
                if t.hand_id and not t.hand_over and t.to_act is not None and t.to_act != self.hero:
                    a, to = self.bots[t.to_act].act(t, t.to_act)
                    t.act(t.to_act, a, to)
                    self.version += 1
                    acted = True
                self._summarise()
            time.sleep(self.bot_delay if acted else 0.05)

    def _summarise(self):
        t = self.table
        if t.hand_over and t.results and self._summarised != t.hand_id:
            self._summarised = t.hand_id
            w = ", ".join(f"{t.seats[int(s)].name} +{a}" for s, a in t.results["winners"].items())
            self.past.append({"hand_id": t.hand_id, "text": f"Hand #{t.hand_id}: {w}"
                              + (" (showdown)" if t.results["showdown"] else "")})
            self.past = self.past[-12:]

    # ------------------------------------------------------------------ API
    def state(self):
        with self.lock:
            o = obs_from_table(self.table, self.hero)
            o["version"] = self.version
            o["past_hands"] = self.past
            o["styles_hidden"] = True
            return o

    def action(self, action: str, amount=None):
        with self.lock:
            t = self.table
            if t.hand_over or t.to_act != self.hero:
                return {"ok": False, "error": "not your turn"}
            try:
                t.act(self.hero, action, int(amount) if amount not in (None, "") else None)
            except (ValueError, TypeError) as e:
                return {"ok": False, "error": str(e)}
            self.version += 1
            return {"ok": True}

    def next_hand(self):
        with self.lock:
            t = self.table
            if t.hand_id and not t.hand_over:
                return {"ok": False, "error": "hand in progress"}
            if t.seats[self.hero].stack <= 0:
                return {"ok": False, "error": "you are out of chips: press Rebuy"}
            t.start_hand()
            self.version += 1
            return {"ok": True, "hand_id": t.hand_id}

    def rebuy(self):
        with self.lock:
            s = self.table.seats[self.hero]
            if self.table.hand_over or not self.table.hand_id:
                s.stack, s.sitting_out = self.start_stack, False
                self.version += 1
                return {"ok": True}
            return {"ok": False, "error": "hand in progress"}

    def reset(self, seed=None):
        with self.lock:
            if seed is not None:
                self.seed = int(seed)
            self._new_table()
            return {"ok": True}


def make_handler(svc: TableService):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, code, body: bytes, ctype="application/json"):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _json(self, obj, code=200):
            self._send(code, json.dumps(obj).encode())

        def do_GET(self):
            path = self.path.split("?")[0]
            if path == "/api/state":
                return self._json(svc.state())
            if path in ("/", "/index.html"):
                path = "/static/index.html"
            if path.startswith("/static/"):
                fp = os.path.realpath(os.path.join(STATIC, path[len("/static/"):]))
                if fp.startswith(STATIC + os.sep) and os.path.isfile(fp):
                    with open(fp, "rb") as f:
                        return self._send(200, f.read(), MIME.get(os.path.splitext(fp)[1], "application/octet-stream"))
            self._send(404, b"not found", "text/plain")

        def do_POST(self):
            n = int(self.headers.get("Content-Length") or 0)
            try:
                body = json.loads(self.rfile.read(n) or b"{}")
            except Exception:
                body = {}
            path = self.path.split("?")[0]
            if path == "/api/action":
                return self._json(svc.action(body.get("action", ""), body.get("amount")))
            if path == "/api/next":
                return self._json(svc.next_hand())
            if path == "/api/rebuy":
                return self._json(svc.rebuy())
            if path == "/api/reset":
                return self._json(svc.reset(body.get("seed")))
            self._json({"ok": False, "error": "unknown endpoint"}, 404)

    return H


class _Server:
    def __init__(self, httpd, svc):
        self.httpd, self.svc = httpd, svc

    def shutdown(self):
        self.svc.running = False
        self.httpd.shutdown()
        self.httpd.server_close()


def start_server_thread(port: int = 8765, seed: Optional[int] = None, bot_delay: float = 0.35, host="127.0.0.1"):
    svc = TableService(seed=seed, bot_delay=bot_delay)
    httpd = ThreadingHTTPServer((host, port), make_handler(svc))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return _Server(httpd, svc)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--bot-delay", type=float, default=0.6)
    a = ap.parse_args()
    svc = TableService(seed=a.seed, bot_delay=a.bot_delay)
    httpd = ThreadingHTTPServer((a.host, a.port), make_handler(svc))
    print(f"TableSense Poker Room on http://{a.host}:{a.port}  (Ctrl+C to stop)")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
