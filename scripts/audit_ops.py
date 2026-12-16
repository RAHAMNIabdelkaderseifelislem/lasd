"""Op-level complementarity audit: which operators succeed, at what cost,
and where direct-only fails but a decomposition succeeds (and vice versa).

For each sampled instance every applicable root operator is forced once
(children are solved by the direct ladder), with a tight per-run budget.

Output: results/op_audit.jsonl (one line per instance x op) and a printed
summary; results/op_audit_summary.json.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from collections import defaultdict

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(_ROOT, "src"))

from lasd.dag import Engine, BudgetConfig
from lasd.operators import applicable_ops
from lasd.policies import DIRECT
from lasd.policies import BasePolicy, FixedPolicy
from lasd.problems import Problem


class ForceRootThenDirect(BasePolicy):
    """At the root, force `op`; deeper nodes take the direct ladder."""
    def __init__(self, op: str):
        self.op = op
        self.name = f"force_{op}"

    def select(self, ctx):
        if ctx["node_id"] == "root" and self.op in ctx["applicable"]:
            return self.op
        d = DIRECT[ctx["family"]]
        if d in ctx["applicable"]:
            return d
        return ctx["applicable"][0]


def load_split(path, n_per_family, seed):
    import random
    rng = random.Random(seed)
    by_fam = defaultdict(list)
    with open(path) as f:
        for line in f:
            inst = json.loads(line)
            by_fam[inst["family"]].append(inst)
    out = []
    for fam in sorted(by_fam):
        pool = by_fam[fam]
        rng.shuffle(pool)
        out.extend(pool[:n_per_family])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default=os.path.join(_ROOT, "benchmark", "val.jsonl"))
    ap.add_argument("--n-per-family", type=int, default=100)
    ap.add_argument("--wall", type=float, default=3.0)
    ap.add_argument("--seed", type=int, default=4242)
    ap.add_argument("--out", default=os.path.join(_ROOT, "results", "op_audit.jsonl"))
    args = ap.parse_args()

    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    insts = load_split(args.split, args.n_per_family, args.seed)
    print(f"auditing {len(insts)} instances...", flush=True)

    rows = []
    t_start = time.time()
    with open(args.out, "w") as f:
        for idx, inst in enumerate(insts):
            prob = Problem(pid=inst["pid"], family=inst["family"],
                           goal=inst["goal"], rhs=inst.get("rhs"),
                           var=inst.get("var") or "x",
                           strata=inst.get("strata"),
                           supported=inst.get("supported", True))
            ops = applicable_ops(prob.family, prob.goal, prob.rhs, prob.var)
            budget = BudgetConfig(wall_s=args.wall, max_depth=3,
                                  max_subgoals=40, max_solver_s=min(3.0, args.wall),
                                  max_node_attempts=2)
            for op in ops:
                eng = Engine(ForceRootThenDirect(op), budget)
                t0 = time.time()
                res = eng.run_episode(prob)
                rows.append({
                    "pid": prob.pid, "family": prob.family, "op": op,
                    "status": res.status,
                    "verified": res.status == "verified",
                    "wall_s": round(time.time() - t0, 4),
                    "nodes": res.counters.get("subgoals", 0),
                    "supported": prob.supported,
                })
                f.write(json.dumps(rows[-1]) + "\n")
            if (idx + 1) % 50 == 0:
                f.flush()
                print(f"  {idx+1}/{len(insts)} ({time.time()-t_start:.0f}s)", flush=True)

    # summary
    summary = {"n_instances": len(insts), "wall_cap": args.wall, "families": {}}
    for fam in sorted({r["family"] for r in rows}):
        frows = [r for r in rows if r["family"] == fam]
        pids = sorted({r["pid"] for r in frows})
        direct = {r["pid"]: r for r in frows if r["op"] == DIRECT[fam]}
        per_op = {}
        for op in sorted({r["op"] for r in frows}):
            orows = [r for r in frows if r["op"] == op]
            ok = [r for r in orows if r["verified"]]
            walls = sorted(r["wall_s"] for r in orows)
            per_op[op] = {
                "n": len(orows),
                "verified": len(ok),
                "rate": round(len(ok) / max(1, len(orows)), 4),
                "median_wall": walls[len(walls) // 2],
            }
        d_fail = [p for p in pids if p in direct and not direct[p]["verified"]]
        comp = {}
        for p in d_fail:
            for r in frows:
                if r["pid"] == p and r["verified"]:
                    comp.setdefault(r["op"], 0)
                    comp[r["op"]] += 1
        # instances where direct succeeds but forced decomposition fails
        d_ok = [p for p in pids if p in direct and direct[p]["verified"]]
        d_only = 0
        for p in d_ok:
            ops_ok = any(r["pid"] == p and r["verified"] for r in frows)
            if not ops_ok:
                d_only += 1
        summary["families"][fam] = {
            "n": len(pids),
            "direct_rate": per_op.get(DIRECT[fam], {}).get("rate"),
            "per_op": per_op,
            "direct_fails_n": len(d_fail),
            "rescued_by": comp,
            "direct_ok_but_no_decomp_ok": d_only,
        }
    out = os.path.join(os.path.dirname(args.out), "op_audit_summary.json")
    with open(out, "w") as f:
        json.dump(summary, f, indent=1, sort_keys=True)
    print(json.dumps(summary, indent=1)[:4000])
    print(f"wrote {args.out} and {out}")


if __name__ == "__main__":
    main()
