"""Selection policies for LASD: fixed, random, UCB1, LinUCB, linear Thompson
sampling, verifier-retry ladder, and retrospective-oracle helpers.

Every policy implements:
    select(ctx)  -> operator name (or "abstain")
    observe(event, memory)  -> update AFTER episode verification

ctx keys: family, goal, rhs, var, depth, applicable, all_applicable,
          failed_ops, remaining_wall_s, node_id
"""
from __future__ import annotations

import math
import random
from typing import Any, Dict, List, Optional

import numpy as np

from . import operators as O
from .problems import features_from, feature_vector, FEATURE_DIM

DIRECT = {"diff": "direct_diff", "int": "direct_int",
          "identity": "direct_identity", "eq": "direct_eq"}


def _ctx_vec(ctx: Dict[str, Any]) -> np.ndarray:
    try:
        f = features_from(ctx["family"], ctx["goal"], ctx.get("rhs"), ctx.get("var", "x"))
        return np.asarray(feature_vector(f), dtype=float)
    except Exception:
        v = np.zeros(FEATURE_DIM)
        v[{"diff": 0, "int": 1, "identity": 2, "eq": 3}.get(ctx["family"], 0)] = 1.0
        return v


class BasePolicy:
    name = "base"

    def select(self, ctx: Dict[str, Any]) -> str:
        raise NotImplementedError

    def observe(self, event: Dict[str, Any], memory=None) -> None:
        pass

    def finish_episode(self, pid: str) -> Dict[str, Any]:
        return {}


# --------------------------------------------------------------------------- #
class FixedPolicy(BasePolicy):
    """Fixed strategy: one operator; falls back to direct when inapplicable."""

    def __init__(self, op: Optional[str]):
        self.op = op  # None => fixed direct
        self.name = "fixed_direct" if op is None else f"fixed_{op}"

    def select(self, ctx):
        if self.op and self.op in ctx["applicable"]:
            return self.op
        d = DIRECT[ctx["family"]]
        return d if d in ctx["applicable"] else ctx["applicable"][0]


class RandomPolicy(BasePolicy):
    def __init__(self, seed: int = 0):
        self.rng = random.Random(seed)
        self.name = "random"

    def select(self, ctx):
        return self.rng.choice(ctx["applicable"])


class RetryLadderPolicy(BasePolicy):
    """Verifier-guided repair: deterministic preference order; the engine's
    retry loop moves down the ladder after each verification failure."""

    def __init__(self, order: Optional[List[str]] = None):
        self.order = order  # optional explicit preference list
        self.name = "repair_ladder"

    def select(self, ctx):
        failed = set(ctx["failed_ops"])
        cand = [a for a in ctx["applicable"] if a not in failed]
        if not cand:
            return ctx["applicable"][0]
        if self.order:
            for a in self.order:
                if a in cand:
                    return a
        # default ladder: direct first, then decomposition ops by name
        d = DIRECT[ctx["family"]]
        if d in cand:
            return d
        return sorted(cand)[0]


# --------------------------------------------------------------------------- #
class UCB1Policy(BasePolicy):
    """Noncontextual UCB1 over applicable operators (masked)."""

    def __init__(self, seed: int = 0, c: float = math.sqrt(2)):
        self.stats: Dict[str, Dict[str, float]] = {}
        self.rng = random.Random(seed)
        self.c = c
        self.name = "ucb1"

    def _arm(self, op):
        return self.stats.setdefault(op, {"n": 0, "mean": 0.0})

    def select(self, ctx):
        arms = ctx["applicable"]
        unplayed = [a for a in arms if self._arm(a)["n"] == 0]
        if unplayed:
            return self.rng.choice(unplayed)
        N = max(1, sum(self._arm(a)["n"] for a in arms))
        best, bestv = None, -1e18
        for a in arms:
            s = self._arm(a)
            v = s["mean"] + self.c * math.sqrt(math.log(N + 1) / s["n"])
            v += self.rng.uniform(0, 1e-9)
            if v > bestv:
                best, bestv = a, v
        return best

    def observe(self, event, memory=None):
        # per-node reward from op_trace outcome: node verified iff episode
        # verified (nodes only survive when their verification passed)
        ok = 1.0 if event.get("outcome") == "verified" else 0.0
        lam = 0.01
        t = float(event.get("wall_s") or 0.0)
        r = (1.0 - lam * min(t, 2.0)) if ok else (-1.0 - lam * min(t, 2.0))
        seen = set()
        for tr in event.get("op_trace") or []:
            op = tr.get("op")
            if not op or op in seen:
                continue
            seen.add(op)
            s = self._arm(op)
            s["n"] += 1
            s["mean"] += (r - s["mean"]) / s["n"]


# --------------------------------------------------------------------------- #
class LinUCBPolicy(BasePolicy):
    """Contextual LinUCB with a shared linear model across families
    (family one-hot + structural features), per-operator parameters."""

    def __init__(self, seed: int = 0, alpha: float = 0.5):
        self.d = FEATURE_DIM
        self.alpha = alpha
        self.A: Dict[str, np.ndarray] = {}
        self.b: Dict[str, np.ndarray] = {}
        self.Ainv: Dict[str, np.ndarray] = {}
        self.name = "linucb"
        self.rng = random.Random(seed)

    def _arm(self, op):
        if op not in self.A:
            self.A[op] = np.eye(self.d)
            self.b[op] = np.zeros(self.d)
            self.Ainv[op] = np.eye(self.d)
        return self.A[op], self.b[op], self.Ainv[op]

    def select(self, ctx):
        x = _ctx_vec(ctx)
        arms = ctx["applicable"]
        best, bestv = None, -1e18
        for a in arms:
            A, b, Ainv = self._arm(a)
            theta = Ainv @ b
            p = float(theta @ x) + self.alpha * math.sqrt(max(0.0, float(x @ Ainv @ x)))
            p += self.rng.uniform(0, 1e-9)
            if p > bestv:
                best, bestv = a, p
        return best

    def observe(self, event, memory=None):
        ok = 1.0 if event.get("outcome") == "verified" else 0.0
        lam = 0.01
        t = float(event.get("wall_s") or 0.0)
        r = (1.0 - lam * min(t, 2.0)) if ok else (-1.0 - lam * min(t, 2.0))
        seen = set()
        vecs = event.get("node_ctx") or {}
        for tr in event.get("op_trace") or []:
            op = tr.get("op")
            nid = tr.get("node")
            if not op or op in seen:
                continue
            seen.add(op)
            x = np.asarray(vecs.get(nid, event.get("features", {}).get("_vec")
                                    or np.zeros(self.d)), dtype=float)
            if x.shape[0] != self.d:
                x = np.zeros(self.d)
            A, b, _ = self._arm(op)
            A += np.outer(x, x)
            b += r * x
            self.Ainv[op] = np.linalg.inv(A + 1e-8 * np.eye(self.d))


class ThompsonPolicy(BasePolicy):
    """Contextual linear Thompson sampling (Gaussian posterior per operator)."""

    def __init__(self, seed: int = 0, sigma2: float = 0.5, ridge: float = 1.0):
        self.d = FEATURE_DIM
        self.sigma2 = sigma2
        self.ridge = ridge
        self.A: Dict[str, np.ndarray] = {}
        self.b: Dict[str, np.ndarray] = {}
        self.name = "tcontextual_ts"
        self.rng = np.random.default_rng(seed)

    def _arm(self, op):
        if op not in self.A:
            self.A[op] = np.eye(self.d) * self.ridge
            self.b[op] = np.zeros(self.d)
        return self.A[op], self.b[op]

    def select(self, ctx):
        x = _ctx_vec(ctx)
        arms = ctx["applicable"]
        best, bestv = None, -1e18
        for a in arms:
            A, b = self._arm(a)
            Ainv = np.linalg.inv(A)
            theta_hat = Ainv @ b
            cov = self.sigma2 * Ainv
            try:
                th = self.rng.multivariate_normal(theta_hat, cov + 1e-9 * np.eye(self.d))
            except Exception:
                th = theta_hat
            v = float(th @ x) + self.rng.uniform(0, 1e-9)
            if v > bestv:
                best, bestv = a, v
        return best

    def observe(self, event, memory=None):
        ok = 1.0 if event.get("outcome") == "verified" else 0.0
        lam = 0.01
        t = float(event.get("wall_s") or 0.0)
        r = (1.0 - lam * min(t, 2.0)) if ok else (-1.0 - lam * min(t, 2.0))
        seen = set()
        vecs = event.get("node_ctx") or {}
        for tr in event.get("op_trace") or []:
            op = tr.get("op")
            nid = tr.get("node")
            if not op or op in seen:
                continue
            seen.add(op)
            x = np.asarray(vecs.get(nid, event.get("features", {}).get("_vec")
                                    or np.zeros(self.d)), dtype=float)
            if x.shape[0] != self.d:
                x = np.zeros(self.d)
            A, b = self._arm(op)
            A += np.outer(x, x)
            b += r * x
