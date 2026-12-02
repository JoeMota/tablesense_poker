"""Shared runtime context: the objects every tool and graph node can reach, plus the JSONL trace."""
from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from .memory import Memory
from .opponents import OpponentModel
from .risk import RiskManager
from .strategy import Brain


@dataclass
class AgentContext:
    env: Any
    brain: Brain
    memory: Memory
    model_name: str = "none"
    obs: Optional[Dict] = None
    facts: Optional[Dict] = None          # analysis of the current decision (brain.analyze)
    trace_path: Optional[str] = None
    trace: List[Dict] = field(default_factory=list)

    @property
    def model(self) -> OpponentModel:
        return self.brain.model

    @property
    def risk(self) -> RiskManager:
        return self.brain.risk

    def emit(self, event: str, **data) -> Dict:
        entry = {"t": round(time.time(), 3), "event": event, **data}
        self.trace.append(entry)
        if self.trace_path:
            with open(self.trace_path, "a") as f:
                f.write(json.dumps(entry, default=str) + "\n")
        return entry
