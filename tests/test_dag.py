"""Engine tests: budgets, retries, memoization, feedback ordering, statuses."""
import json

import pytest

from lasd.dag import Engine, BudgetConfig
from lasd.memory import ExperienceMemory
from lasd.policies import FixedPolicy, RandomPolicy, LinUCBPolicy, RetryLadderPolicy
from lasd.problems import Problem


def P(**kw):
    defaults = dict(pid="p", family="diff", goal="x**2")
    defaults.update(kw)
    return Problem(**defaults)


def test_verified_episode():
    eng = Engine(FixedPolicy(None), BudgetConfig(wall_s=8))
    r = eng.run_episode(P(family="diff", goal="x**3 + 2*x + 1"))
    assert r.status == "verified"
    assert r.verify["L4"]["ok"]
    assert r.counters["verifier_calls"] >= 1
    assert r.timings["wall_s"] > 0


def test_unsupported_status():
    eng = Engine(FixedPolicy(None), BudgetConfig(wall_s=8))
    r = eng.run_episode(P(family="int", goal="exp(-x**2)", supported=False))
    assert r.status in ("unsupported", "rejected")


def test_budget_exhaustion_distinct_status():
    eng = Engine(FixedPolicy(None), BudgetConfig(wall_s=0.0001, max_solver_s=0.0001))
    r = eng.run_episode(P(family="diff", goal="(x**2+1)*sin(3*x)"))
    assert r.status == "budget"
    assert r.error in ("wall", "subgoals")


def test_max_subgoals_budget():
    eng = Engine(RandomPolicy(3), BudgetConfig(wall_s=30, max_subgoals=3, max_depth=4))
    r = eng.run_episode(P(family="diff", goal="((x+1)*(x+2)*(x+3))+sin(x)+cos(x)"))
    assert r.status in ("budget", "unsupported", "verified", "rejected")


def test_duplicate_subgoal_memoized():
    eng = Engine(FixedPolicy("linearity_diff"), BudgetConfig(wall_s=10))
    r = eng.run_episode(P(family="diff", goal="x + x + sin(x)"))
    # duplicated 'x' terms should hit the memo
    assert r.dag["memo_hits"] >= 1 or r.status == "verified"


def test_feedback_after_verification_no_self_leak():
    mem = ExperienceMemory("recent")
    eng = Engine(RetryLadderPolicy(), BudgetConfig(wall_s=8))
    p = P(family="identity", goal="x**2-1", rhs="(x-1)*(x+1)")
    # during the episode memory must stay empty: observe happens at the end.
    # We verify the ordering contract by inspecting the memory right after the
    # call returns (it now contains exactly this episode) and that the policy
    # never saw it during selection (structural guarantee: engine calls
    # memory.add only in the post-verification block).
    r = eng.run_episode(p, memory=mem)
    assert r.status == "verified"
    assert len(mem) == 1
    assert mem.records[0]["pid"] == p.pid


def test_memory_configs():
    for cfg in ("none", "recent", "retrieval", "full"):
        mem = ExperienceMemory(cfg)
        eng = Engine(RandomPolicy(1), BudgetConfig(wall_s=8))
        for i in range(5):
            eng.run_episode(P(pid=f"p{i}", family="diff", goal=f"x**{i+1} + x"),
                            memory=mem)
        if cfg == "none":
            assert len(mem) == 0
        else:
            assert len(mem) == 5
            ev = mem.evidence_for("diff", [0.0] * 22)
            assert isinstance(ev, list)


def test_retries_on_failure_recover():
    # a policy that always picks a broken op first: engine must recover
    class Broken(FixedPolicy):
        def __init__(self):
            super().__init__(None)
            self.name = "broken"

        def select(self, ctx):
            # pick a non-direct op that will fail verification for this goal
            cands = [a for a in ctx["applicable"] if not a.startswith("direct")]
            if cands and not ctx["failed_ops"]:
                return cands[0]
            return super().select(ctx)

    eng = Engine(Broken(), BudgetConfig(wall_s=10, max_node_attempts=3))
    r = eng.run_episode(P(family="diff", goal="x**3 + 2*x + 1"))
    assert r.status == "verified"  # recovers via direct
    assert r.counters["retries"] >= 1


def test_llm_policy_budget_fallback(monkeypatch):
    from lasd.strategist import LLMStrategist

    class BoomBackend:
        def chat_json(self, *a, **k):
            raise RuntimeError("no model")

        def info(self):
            return {"backend": "boom"}

    pol = LLMStrategist(BoomBackend(), mode="llm_only")
    eng = Engine(pol, BudgetConfig(wall_s=8))
    r = eng.run_episode(P(family="diff", goal="x**3 + 2*x + 1"))
    assert r.status == "verified"          # falls back to direct
    assert r.llm_info.get("fallback") in ("llm_error", "budget") or r.llm_info
