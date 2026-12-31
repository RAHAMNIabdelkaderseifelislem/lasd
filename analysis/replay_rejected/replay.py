"""Replay the 57 'rejected' test/OOD/prequential records with the solver only.

Read-only with respect to results/: no record, status, or summary file is written.
Output goes to analysis/replay_rejected/.

Method
- The engine is run unchanged (lasd.dag.Engine), with a ReplayPolicy that returns,
  at each select() call, the next operator from the record's op_trace. The
  engine's memo is checked before select(), so memo hits follow the original path.
- No LLM is used. The replay budget is generous (wall 60 s) so that budget stops
  do not hide the answer; solver timeouts (5 s per leaf) still apply.
- The replayed root answer is then checked by two methods that do not use the
  verifier code: (i) SymPy symbolic equivalence (claimed == d/dx goal), and
  (ii) mpmath high-precision numerical differentiation of the goal at fixed points.
- Ground truth is read only for reporting, never for classification of the verifier
  decision.
"""
import glob, json, os, sys, collections, random

sys.path.insert(0, "/home/user/lasd/src")
import sympy
import mpmath
from lasd.dag import Engine, BudgetConfig
from lasd.problems import Problem

OUT = "/home/user/lasd/analysis/replay_rejected"
BENCH = "/home/user/lasd/benchmark"


class ReplayPolicy:
    name = "replay"

    def __init__(self, ops):
        self.ops = list(ops)
        self.i = 0
        self.mismatch = None

    def select(self, ctx):
        if self.i >= len(self.ops):
            self.mismatch = f"recorded ops exhausted at node {ctx.get('node_id')}"
            return None
        op = self.ops[self.i]
        if op not in ctx["applicable"]:
            self.mismatch = f"recorded op {op} not applicable at node {ctx.get('node_id')}"
            return None
        self.i += 1
        return op

    def finish_episode(self, pid):
        return {}


def load_bench():
    bench = {}
    for p in glob.glob(os.path.join(BENCH, "*.jsonl")):
        split = os.path.basename(p)[:-6]
        with open(p) as f:
            for line in f:
                r = json.loads(line)
                bench[(split, r["pid"])] = r
    return bench


def to_problem(inst):
    # mirrors scripts/run_policy.py to_problem(): ground_truth is NOT passed to the engine
    return Problem(pid=inst["pid"], family=inst["family"], goal=inst["goal"],
                   rhs=inst.get("rhs"), var=inst.get("var") or "x",
                   strata=inst.get("strata"), supported=inst.get("supported", True))


X = sympy.Symbol("x")
PTS = [sympy.Rational(k, 7) for k in range(-10, 11)]  # points in [-10/7, 10/7]


def sym_check(goal, claimed):
    """Method A: SymPy symbolic equivalence of claimed with d/dx goal (no verifier code)."""
    f = sympy.parse_expr(goal, local_dict={"x": X})
    try:
        c = sympy.parse_expr(claimed, local_dict={"x": X})
    except Exception as ex:
        return {"ok": None, "detail": f"claimed not parseable by SymPy: {ex}"}
    d = sympy.simplify(c - sympy.diff(f, X))
    if d == 0:
        return {"ok": True, "detail": "simplify(claimed - d/dx goal) == 0"}
    # equivalence not proven symbolically; test numerically before concluding
    return {"ok": False if d.free_symbols == set() or d.is_number is False else None,
            "detail": f"simplify(difference) = {sympy.srepr(d)[:160]}"}


def mp_check(goal, claimed, dps=60):
    """Method B: mpmath high-precision numerical differentiation of goal vs claimed."""
    mpmath.mp.dps = dps
    f = sympy.lambdify(X, sympy.parse_expr(goal, local_dict={"x": X}), "mpmath")
    g = sympy.lambdify(X, sympy.parse_expr(claimed, local_dict={"x": X}), "mpmath")
    worst = mpmath.mpf(0)
    worst_at = None
    for p in PTS:
        x0 = mpmath.mpf(p.p) / p.q
        try:
            num = mpmath.diff(f, x0)
            ans = g(x0)
        except Exception as ex:
            return {"ok": None, "detail": f"evaluation failed at {p}: {ex}"}
        err = abs(num - ans) / max(1, abs(num))
        if err > worst:
            worst, worst_at = err, p
    ok = worst < mpmath.mpf("1e-30")
    return {"ok": bool(ok), "max_rel_err": mpmath.nstr(worst, 5),
            "at": str(worst_at), "points": len(PTS)}


def main():
    recs = json.load(open(os.path.join(OUT, "rejected_records.json")))
    bench = load_bench()
    budget = BudgetConfig(wall_s=60.0)  # replay only: generous wall so that budget stops do not hide the answer
    results = []
    for r in recs:
        inst = bench[(r["split"], r["pid"])]
        prob = to_problem(inst)
        pol = ReplayPolicy(r["op_trace"] or [])
        eng = Engine(pol, budget, record=True)
        res = eng.run_episode(prob, memory=None)
        l4 = res.verify.get("L4", {})
        row = {
            "file": r["file"], "line": r["line"], "arm": r["arm"], "split": r["split"],
            "pid": r["pid"], "goal": inst["goal"], "ground_truth": inst.get("ground_truth"),
            "orig_status": "rejected", "orig_op_trace": r["op_trace"],
            "replay_status": res.status, "replay_error": res.error,
            "replay_answer": res.answer, "replay_L4_ok": l4.get("ok"),
            "replay_L4_reason": l4.get("reason"), "replay_mismatch": pol.mismatch,
            "replay_ops_used": pol.i, "replay_ops_recorded": len(r["op_trace"] or []),
            "layer_verdicts": {k: v for k, v in res.verify.items()},
        }
        if res.answer is not None:
            row["sym"] = sym_check(inst["goal"], res.answer)
            row["mp"] = mp_check(inst["goal"], res.answer)
        results.append(row)
        print(r["arm"], r["split"], r["pid"], "replay:", res.status, "L4:", l4.get("ok"),
              "|", (res.answer or "")[:70], "| mismatch:", pol.mismatch, flush=True)
    json.dump(results, open(os.path.join(OUT, "replay_results.json"), "w"), indent=1, default=str)
    print("wrote", len(results))


if __name__ == "__main__":
    main()
