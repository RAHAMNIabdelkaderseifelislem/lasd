"""Persistent verified-experience memory for LASD.

Stores per-episode records AFTER verification (the engine guarantees no
episode can read its own outcome before its decisions).  Configurations:

  none      : nothing stored, nothing retrieved
  recent    : last N episodes (FIFO), returned as evidence
  retrieval : k-nearest neighbours on the structural feature vector
  full      : entire history (bounded by capacity)

Also provides aggregate per-(family, op) statistics used by bandit-evidence
LLM prompts.  All records carry verified outcomes only.
"""
from __future__ import annotations

import json
import math
import os
from collections import deque
from typing import Any, Deque, Dict, List, Optional

from .problems import feature_vector


class ExperienceMemory:
    def __init__(self, config: str = "retrieval", capacity: int = 20000,
                 recent_n: int = 40, k: int = 3):
        assert config in ("none", "recent", "retrieval", "full")
        self.config = config
        self.capacity = capacity
        self.recent_n = recent_n
        self.k = k
        self.records: Deque[Dict[str, Any]] = deque(maxlen=capacity)
        self._added = 0

    # ------------------------------------------------------------------ #
    def add(self, event: Dict[str, Any]) -> None:
        if self.config == "none":
            return
        feat = event.get("features") or {}
        vec = feat.get("_vec")
        rec = {
            "pid": event.get("pid"),
            "family": event.get("family"),
            "vec": vec,
            "outcome": event.get("outcome"),
            "wall_s": event.get("wall_s"),
            "ops": [t.get("op") for t in (event.get("op_trace") or [])],
            "root_op": (event.get("op_trace") or [{}])[0].get("op") if event.get("op_trace") else None,
            "supported": event.get("supported", True),
        }
        self.records.append(rec)
        self._added += 1

    # ------------------------------------------------------------------ #
    def recent(self, n: Optional[int] = None) -> List[Dict[str, Any]]:
        n = n or self.recent_n
        out = list(self.records)[-n:]
        out.reverse()  # most recent first
        return out

    def retrieve(self, family: str, vec: Optional[List[float]], k: Optional[int] = None) -> List[Dict[str, Any]]:
        if self.config == "none":
            return []
        k = k or self.k
        if vec is None:
            return []
        cand = [r for r in self.records if r["family"] == family and r["vec"]]
        if not cand:
            return []

        def cos(a, b):
            num = sum(x * y for x, y in zip(a, b))
            da = math.sqrt(sum(x * x for x in a)) or 1.0
            db = math.sqrt(sum(y * y for y in b)) or 1.0
            return num / (da * db)

        scored = sorted(((cos(vec, r["vec"]), r) for r in cand), key=lambda t: -t[0])
        return [r for _, r in scored[:k]]

    def evidence_for(self, family: str, vec: Optional[List[float]]) -> List[Dict[str, Any]]:
        if self.config == "none":
            return []
        if self.config == "recent":
            return [r for r in self.recent() if r["family"] == family][:4]
        return self.retrieve(family, vec)

    # ------------------------------------------------------------------ #
    def op_stats(self, family: str) -> Dict[str, Dict[str, float]]:
        """Aggregate per-op verified rate and mean cost for a family."""
        stats: Dict[str, Dict[str, float]] = {}
        for r in self.records:
            if r["family"] != family or not r["root_op"]:
                continue
            op = r["root_op"]
            s = stats.setdefault(op, {"n": 0, "verified": 0, "cost": 0.0})
            s["n"] += 1
            s["verified"] += 1 if r["outcome"] == "verified" else 0
            s["cost"] += r["wall_s"] or 0.0
        for s in stats.values():
            s["rate"] = s["verified"] / s["n"]
            s["mean_cost"] = s["cost"] / s["n"]
        return stats

    # ------------------------------------------------------------------ #
    def save(self, path: str) -> None:
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path, "w") as f:
            json.dump([dict(r) for r in self.records], f)

    def __len__(self) -> int:
        return len(self.records)
