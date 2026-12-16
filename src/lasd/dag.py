"""Subproblem-DAG execution engine with resource budgets and bounded recovery.

Execution model
---------------
* An episode starts at the root node (the original problem).
* At every node a policy selects an applicable decomposition operator (or a
  direct leaf solve).  The operator plans children + a reconstruction recipe
  (L1 checked).  Children are executed in dependency order (recursive), each
  answer is verified against its own goal (L2), the reconstruction is verified
  against the node goal (L3), and the root answer is independently re-checked
  against the original problem with a different sample seed (L4).
* Failures trigger bounded retries with alternative operators (backtracking);
  when nothing works the engine returns an explicit abstention/unsupported/
  budget status -- never a silent wrong answer.
* Duplicate subgoals inside one episode are detected by (family, goal, rhs,
  var) hashing and their stored result is reused.
* Feedback (node events) is emitted to the policy ONLY after the episode's
  verification completes, so no outcome can influence its own decisions.
"""
from __future__ import annotations

import hashlib
import json
import time
import traceback
from dataclasses import dataclass, field, asdict
from typing import Any, Dict, List, Optional, Tuple

from . import expr as E
from . import operators as O
from . import recipes as R
from . import verify as V


class BudgetExceeded(Exception):
    def __init__(self, kind: str):
        super().__init__(kind)
        self.kind = kind


@dataclass
class BudgetConfig:
    wall_s: float = 8.0               # per-episode wall time
    max_depth: int = 4                # recursion depth
    max_subgoals: int = 64            # total nodes per episode
    max_node_attempts: int = 3        # alternative operators per node
    max_solver_s: float = 5.0         # per leaf solve
    max_llm_calls: int = 4            # per episode
    max_llm_tokens: int = 4000        # per episode (prompt+completion)


@dataclass
class EpisodeResult:
    pid: str
    family: str
    policy: str
    status: str            # verified | rejected | unsupported | abstain | budget | error
    answer: Optional[str]
    op_trace: List[Dict] = field(default_factory=list)
    verify: Dict[str, Any] = field(default_factory=dict)   # layer -> {ok, reason}
    counters: Dict[str, int] = field(default_factory=dict)
    timings: Dict[str, float] = field(default_factory=dict)
    dag: Dict[str, int] = field(default_factory=dict)
    error: str = ""
    llm_info: Dict[str, Any] = field(default_factory=dict)
    strata: List[str] = field(default_factory=list)
    supported: bool = True   # ground truth from generator (scoring only)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class Engine:
    def __init__(self, policy, budget: Optional[BudgetConfig] = None,
                 record: bool = True, verify_enabled: bool = True,
                 shuffle_ops: bool = True, memo_enabled: bool = True):
        self.policy = policy
        self.budget = budget or BudgetConfig()
        self.record = record
        self.verify_enabled = verify_enabled  # ablation A1: disable checks
        self.shuffle_ops = shuffle_ops        # ablation A4: no position shuffle
        self.memo_enabled = memo_enabled      # ablation A7: no memoization

    # ------------------------------------------------------------------ #
    def run_episode(self, problem, memory=None) -> EpisodeResult:
        b = self.budget
        if memory is not None and hasattr(self.policy, "bind_memory"):
            try:
                self.policy.bind_memory(memory)
            except Exception:
                pass
        t0 = time.monotonic()
        deadline = t0 + b.wall_s
        res = EpisodeResult(pid=problem.pid, family=problem.family,
                            policy=getattr(self.policy, "name", "?"),
                            status="error", answer=None,
                            strata=list(problem.strata),
                            supported=problem.supported)
        counters = {"solver_calls": 0, "verifier_calls": 0, "tool_calls": 0,
                    "subgoals": 0, "retries": 0, "duplicates_reused": 0,
                    "llm_calls": 0, "llm_tokens_in": 0, "llm_tokens_out": 0,
                    "nodes_visited": 0}
        t_select = t_solve = t_verify = t_recon = 0.0
        node_events: List[Dict] = []
        node_ctx: Dict[str, List[float]] = {}
        memo: Dict[Tuple, str] = {}
        dag_depth_max = 0
        dag_width_max = 0
        depth_counts: Dict[int, int] = {}
        llm_info: Dict[str, Any] = {}

        def check_budget():
            if time.monotonic() > deadline:
                raise BudgetExceeded("wall")
            if counters["subgoals"] > b.max_subgoals:
                raise BudgetExceeded("subgoals")

        def verify(family, goal, rhs, var, answer, layer, key) -> V.CheckResult:
            check_budget()
            counters["verifier_calls"] += 1
            if not self.verify_enabled:
                return V.CheckResult(ok=True, layer=layer, reason="verification-disabled")
            seed = V.seed_for(problem.pid, layer, key)
            return V.check_answer(family, goal, rhs, var, answer, seed, layer)

        def execute_node(node: Dict, depth: int, node_id: str) -> str:
            nonlocal t_select, t_solve, t_verify, t_recon
            nonlocal dag_depth_max, dag_width_max
            if depth > b.max_depth:
                raise BudgetExceeded("depth")
            check_budget()
            counters["nodes_visited"] += 1
            counters["subgoals"] += 1
            depth_counts[depth] = depth_counts.get(depth, 0) + 1
            dag_depth_max = max(dag_depth_max, depth)
            dag_width_max = max(dag_width_max, depth_counts[depth])

            family, goal, rhs, var = node["family"], node["goal"], node.get("rhs"), node.get("var", "x")
            key = (family, goal, rhs, var)
            if self.memo_enabled and key in memo:
                counters["duplicates_reused"] += 1
                return memo[key]

            # applicable operators (policy may narrow further);
            # order is deterministically shuffled per node to neutralize
            # fixed list-position bias in prompts (reproducible via hash)
            try:
                applicable = O.applicable_ops(family, goal, rhs, var)
                if self.shuffle_ops:
                    applicable.sort(key=lambda a: hashlib.sha256(
                        f"{problem.pid}|{node_id}|{a}".encode()).hexdigest())
            except Exception:
                applicable = ["direct_" + family] if family in ("diff", "int") else []
            if not applicable:
                raise O.Unsupported("no applicable operator")
            try:
                from .problems import features_from, feature_vector
                node_ctx[node_id] = feature_vector(
                    features_from(family, goal, rhs, var))
            except Exception:
                pass

            failed_ops: List[str] = []
            last_reason = ""
            attempts = 0
            answer_out: Optional[str] = None
            while attempts < b.max_node_attempts and answer_out is None:
                check_budget()
                attempts += 1
                ctx = {
                    "pid": problem.pid,
                    "family": family,
                    "goal": goal,
                    "rhs": rhs,
                    "var": var,
                    "depth": depth,
                    "applicable": [a for a in applicable if a not in failed_ops],
                    "all_applicable": applicable,
                    "failed_ops": list(failed_ops),
                    "remaining_wall_s": max(0.0, deadline - time.monotonic()),
                    "node_id": node_id,
                }
                if not ctx["applicable"]:
                    break
                ta = time.monotonic()
                try:
                    choice = self.policy.select(ctx)
                except Exception as ex:
                    last_reason = f"policy error: {ex}"
                    break
                t_select += time.monotonic() - ta
                if choice in ("abstain", None):
                    node_events.append({"node": node_id, "op": "abstain",
                                        "depth": depth, "result": "abstain"})
                    raise O.Unsupported("policy abstained")
                if choice not in applicable or choice in failed_ops:
                    # invalid selection: record and retry with valid mask
                    failed_ops.append(choice if choice in applicable else f"invalid:{choice}")
                    counters["retries"] += 1
                    continue
                spec = O.REGISTRY[choice]
                counters["tool_calls"] += 1

                # ---- plan + L1 ----
                try:
                    ta = time.monotonic()
                    plan = spec.plan(goal, rhs, var)
                    t_solve += 0  # planning counted below
                    plan_s = time.monotonic() - ta
                except O.PreconditionError as ex:
                    failed_ops.append(choice)
                    last_reason = f"precondition: {ex}"
                    counters["retries"] += 1
                    continue
                except Exception as ex:
                    failed_ops.append(choice)
                    last_reason = f"plan error: {type(ex).__name__}: {ex}"
                    counters["retries"] += 1
                    continue

                counters["verifier_calls"] += 1
                l1 = V.check_plan(family, goal, rhs, var, choice,
                                  [asdict_ch(c) for c in plan.children], plan.recipe)
                if not l1.ok:
                    failed_ops.append(choice)
                    last_reason = f"L1 failed: {l1.reason}"
                    counters["retries"] += 1
                    continue
                res.op_trace.append({"node": node_id, "depth": depth, "op": choice,
                                     "attempts": attempts, "n_children": len(plan.children),
                                     "recipe": plan.recipe.get("kind"),
                                     "applicable": list(applicable)})
                node_events.append({"node": node_id, "op": choice, "depth": depth,
                                    "family": family, "applicable": list(applicable)})

                # ---- execute children / solve leaf ----
                try:
                    if plan.recipe["kind"] == "leaf":
                        ta = time.monotonic()
                        remaining = max(0.1, deadline - time.monotonic())
                        answer = O.solve_leaf(family, goal, rhs, var,
                                              timeout_s=min(b.max_solver_s, remaining))
                        t_solve += time.monotonic() - ta
                        counters["solver_calls"] += 1
                        # leaf answer verified at this node (counts as L2/L3 scope)
                        cr = verify(family, goal, rhs, var, answer, "L2", goal)
                        res.verify[f"L2:{node_id}"] = {"ok": cr.ok, "reason": cr.reason}
                        if not cr.ok:
                            failed_ops.append(choice)
                            last_reason = f"leaf rejected: {cr.reason}"
                            counters["retries"] += 1
                            continue
                        answer_out = answer
                    else:
                        child_answers: List[str] = []
                        for i, ch in enumerate(plan.children):
                            g = ch.goal
                            if "{{" in g:
                                g = R.resolve_goal_template(g, child_answers)
                            sub = {"family": ch.family, "goal": g, "rhs": ch.rhs,
                                   "var": ch.var}
                            child_id = f"{node_id}.{i}"
                            a = execute_node(sub, depth + 1, child_id)
                            child_answers.append(a)
                        ta = time.monotonic()
                        answer = R.apply_recipe(plan.recipe, child_answers, var)
                        t_recon += time.monotonic() - ta
                        # ---- L3: reconstruction satisfies node goal ----
                        cr = verify(family, goal, rhs, var, answer, "L3", goal + "|recon")
                        res.verify[f"L3:{node_id}"] = {"ok": cr.ok, "reason": cr.reason}
                        if not cr.ok:
                            failed_ops.append(choice)
                            last_reason = f"reconstruction rejected: {cr.reason}"
                            counters["retries"] += 1
                            continue
                        answer_out = answer
                except BudgetExceeded:
                    raise
                except O.Unsupported as ex:
                    failed_ops.append(choice)
                    last_reason = f"unsupported: {ex}"
                    counters["retries"] += 1
                    continue
                except O.Timeout:
                    failed_ops.append(choice)
                    last_reason = "solver timeout"
                    counters["retries"] += 1
                    continue
                except (V._Unparseable, ValueError, json.JSONDecodeError) as ex:
                    failed_ops.append(choice)
                    last_reason = f"bad answer: {ex}"
                    counters["retries"] += 1
                    continue
                except Exception as ex:
                    failed_ops.append(choice)
                    last_reason = f"exec error: {type(ex).__name__}: {ex}"
                    counters["retries"] += 1
                    continue

            if answer_out is None:
                raise O.Unsupported(last_reason or "no strategy succeeded")
            if self.memo_enabled:
                memo[key] = answer_out
            return answer_out

        # ------------------------------------------------------------------ #
        try:
            root = {"family": problem.family, "goal": problem.goal,
                    "rhs": problem.rhs if problem.family in ("identity", "eq") else None,
                    "var": problem.var}
            answer = execute_node(root, 0, "root")
            res.answer = answer
            # ---- L4: independent final check (different sample seed) ----
            counters["verifier_calls"] += 1
            cr = V.check_answer(problem.family, root["goal"], root["rhs"], problem.var,
                                answer, V.seed_for(problem.pid, "L4", problem.goal),
                                "L4")
            res.verify["L4"] = {"ok": cr.ok, "reason": cr.reason,
                                **({"detail": cr.detail} if cr.detail else {})}
            res.status = "verified" if cr.ok else "rejected"
        except BudgetExceeded as ex:
            res.status = "budget"
            res.error = ex.kind
        except O.Unsupported as ex:
            res.status = "unsupported"
            res.error = str(ex)[:500]
        except O.Timeout:
            res.status = "timeout"
            res.error = "solver timeout"
        except Exception as ex:
            res.status = "error"
            res.error = f"{type(ex).__name__}: {ex}"[:500]
            if self.record:
                res.error += " | " + traceback.format_exc(limit=2).replace("\n", " ")[:300]

        t_total = time.monotonic() - t0
        res.counters = counters
        res.timings = {"wall_s": t_total, "select_s": t_select, "solve_s": t_solve,
                       "verify_s": t_verify, "recon_s": t_recon}
        res.dag = {"depth": dag_depth_max, "width": dag_width_max,
                   "nodes": counters["subgoals"], "memo_hits": counters["duplicates_reused"]}
        try:
            res.llm_info = self.policy.finish_episode(problem.pid) or llm_info
        except Exception:
            res.llm_info = llm_info

        # ---- feedback AFTER verification (no self-leak) ----
        event = {
            "pid": problem.pid, "family": problem.family,
            "features": _safe_features(problem),
            "outcome": res.status, "wall_s": t_total,
            "node_events": node_events, "op_trace": res.op_trace,
            "node_ctx": node_ctx,
            "supported": problem.supported,
        }
        try:
            if memory is not None:
                memory.add(event)
            if hasattr(self.policy, "observe"):
                self.policy.observe(event, memory)
        except Exception:
            pass
        res.llm_info.update(getattr(self.policy, "last_llm_info", {}) or {})
        return res


def asdict_ch(ch: O.Subgoal) -> Dict:
    return {"family": ch.family, "goal": ch.goal, "rhs": ch.rhs, "var": ch.var,
            "role": ch.role, "depends_on": list(ch.depends_on)}


def _safe_features(problem) -> Dict:
    try:
        from .problems import extract_features, feature_vector
        f = extract_features(problem)
        f["_vec"] = feature_vector(f)
        return f
    except Exception:
        return {"family": problem.family}
