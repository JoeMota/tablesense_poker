"""Long-term memory (SQLite): sessions, hands, decisions and persistent opponent profiles.

Opponent stats survive between sessions, so the agent starts its next session already knowing
that "Carl" never folds. The recall tools and the end-of-session review read from here.
"""
from __future__ import annotations

import json
import sqlite3
import time
from typing import Dict, List, Optional

SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
  id INTEGER PRIMARY KEY AUTOINCREMENT, started REAL, ended REAL, env TEXT, model TEXT, plan TEXT,
  start_stack INTEGER, end_stack INTEGER, hands INTEGER, stop_reason TEXT, summary TEXT);
CREATE TABLE IF NOT EXISTS hands (
  id INTEGER PRIMARY KEY AUTOINCREMENT, session_id INTEGER, ts REAL, hand_id INTEGER, hole TEXT, board TEXT,
  position TEXT, net INTEGER, showdown INTEGER, bluffed INTEGER, actions TEXT);
CREATE TABLE IF NOT EXISTS decisions (
  id INTEGER PRIMARY KEY AUTOINCREMENT, session_id INTEGER, ts REAL, hand_id INTEGER, street TEXT, hole TEXT,
  board TEXT, action TEXT, amount INTEGER, kind TEXT, source TEXT, equity REAL, required REAL, reason TEXT,
  flags TEXT, hand_net INTEGER);
CREATE TABLE IF NOT EXISTS opponents (
  name TEXT PRIMARY KEY, data TEXT, updated REAL);
"""


class Memory:
    def __init__(self, path: str = "results/agent_memory.sqlite"):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.executescript(SCHEMA)
        self.session_id: Optional[int] = None
        self._pending: List[int] = []

    def start_session(self, env: str, model: str, plan: Dict, stack: int) -> int:
        cur = self.db.execute("INSERT INTO sessions(started, env, model, plan, start_stack) VALUES (?,?,?,?,?)",
                              (time.time(), env, model, json.dumps(plan), stack))
        self.db.commit()
        self.session_id = cur.lastrowid
        return self.session_id

    def end_session(self, stack: int, hands: int, reason: str, summary: str = ""):
        self.db.execute("UPDATE sessions SET ended=?, end_stack=?, hands=?, stop_reason=?, summary=? WHERE id=?",
                        (time.time(), stack, hands, reason, summary, self.session_id))
        self.db.commit()

    def log_decision(self, hand_id: int, street: str, hole, board, action: str, amount, kind: str, source: str,
                     equity: float, required: float, reason: str, flags: List[str]):
        cur = self.db.execute(
            "INSERT INTO decisions(session_id, ts, hand_id, street, hole, board, action, amount, kind, source, equity,"
            " required, reason, flags) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (self.session_id, time.time(), hand_id, street, " ".join(hole), " ".join(board), action, amount, kind,
             source, equity, required, reason, json.dumps(flags)))
        self._pending.append(cur.lastrowid)
        self.db.commit()

    def log_hand(self, hand_id: int, hole, board, position: str, net: int, showdown: bool, bluffed: bool,
                 actions: List[Dict]):
        self.db.execute("INSERT INTO hands(session_id, ts, hand_id, hole, board, position, net, showdown, bluffed,"
                        " actions) VALUES (?,?,?,?,?,?,?,?,?,?)",
                        (self.session_id, time.time(), hand_id, " ".join(hole), " ".join(board), position, net,
                         int(showdown), int(bluffed), json.dumps(actions)))
        for did in self._pending:
            self.db.execute("UPDATE decisions SET hand_net=? WHERE id=?", (net, did))
        self._pending = []
        self.db.commit()

    def save_opponents(self, rows: List[Dict]):
        for r in rows:
            self.db.execute("INSERT OR REPLACE INTO opponents(name, data, updated) VALUES (?,?,?)",
                            (r["name"], json.dumps(r), time.time()))
        self.db.commit()

    def load_opponents(self) -> List[Dict]:
        return [json.loads(d) for (d,) in self.db.execute("SELECT data FROM opponents")]

    # ------------------------------------------------------------------ recall
    def session_stats(self, session_id: Optional[int] = None) -> Dict:
        sid = session_id or self.session_id
        n, net, sd, bl = self.db.execute(
            "SELECT COUNT(*), COALESCE(SUM(net),0), COALESCE(SUM(showdown),0), COALESCE(SUM(bluffed),0)"
            " FROM hands WHERE session_id=?", (sid,)).fetchone()
        rows = self.db.execute("SELECT kind, COUNT(*), COALESCE(SUM(hand_net),0) FROM decisions WHERE session_id=?"
                               " GROUP BY kind", (sid,)).fetchall()
        src = self.db.execute("SELECT source, COUNT(*) FROM decisions WHERE session_id=? GROUP BY source",
                              (sid,)).fetchall()
        return {"session_id": sid, "hands": n, "net_chips": net, "showdowns": sd, "hands_with_bluff": bl,
                "by_kind": {k: {"n": c, "hand_net": s} for k, c, s in rows}, "by_source": dict(src)}

    def bluff_history(self, opponent: Optional[str] = None, limit: int = 200) -> Dict:
        rows = self.db.execute("SELECT kind, hand_net FROM decisions WHERE kind IN ('bluff','semi-bluff',"
                               "'preflop-bluff') AND hand_net IS NOT NULL ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        won = sum(1 for _, n in rows if n > 0)
        return {"bluffs": len(rows), "won": won, "net": sum(n for _, n in rows),
                "success_rate": round(won / len(rows), 3) if rows else None}

    def past_sessions(self, limit: int = 5) -> List[Dict]:
        rows = self.db.execute("SELECT id, env, model, start_stack, end_stack, hands, stop_reason FROM sessions"
                               " WHERE ended IS NOT NULL ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [dict(zip(["id", "env", "model", "start", "end", "hands", "stop_reason"], r)) for r in rows]
