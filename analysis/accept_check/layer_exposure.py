"""Layer-level exposure (L1-L4) for the sin/cos-of-exp family, by replay with FixedPolicy.

For each family instance and each applicable diff operator (and direct), the unchanged engine
runs with FixedPolicy(op) (no model). Every verifier call is logged by wrapping
lasd.verify.check_answer and lasd.verify.check_plan at module level (dag.py calls them
through the module, so the wrappers are used). Each logged answer claim is checked at high
precision (hp.py).

Two runs per (instance, op):
  orig      : verifier exactly as in the frozen code.
  corrected : sensitivity only. Any check that the verifier REJECTS but the high-precision
              reference CONFIRMS is accepted (L2, L3, L4). L1 is not changed.
Nothing is written to results/. Outputs: layer_exposure_records.json, layer_exposure_summary.json.
"""
import glob, json, os, re, sys, collections, time
sys.path.insert(0, "/home/user/lasd/src")
sys.path.insert(0, "/home/user/lasd/analysis/replay_rejected")
sys.path.insert(0, "/home/user/lasd/analysis/accept_check")
from fractions import Fraction
import hp
import replay as RP
from lasd import verify as V
from lasd import operators as O
from lasd.dag import Engine, BudgetConfig
from lasd.policies import FixedPolicy

PAT = re.compile(r"(sin|cos)\(exp\(")
OUT = "/home/user/lasd/analysis/accept_check"

_orig_check_answer = V.check_answer
_orig_check_plan = V.check_plan
LOG = []
MODE = {"name": "orig"}
_hp_cache = {}


def hp_verdict(family, goal, answer, var="x"):
    key = (family, goal, answer, var)
    if key not in _hp_cache:
        _hp_cache[key] = hp.check(family, goal, answer, var=var)
    return _hp_cache[key].get("correct")


def logged_check_answer(family, goal, rhs, var, answer, seed, layer):
    res = _orig_check_answer(family, goal, rhs, var, answer, seed, layer)
    hpc = hp_verdict(family, goal, answer, var or "x") if (family == "diff" and isinstance(answer, str)) else None
    LOG.append({"call": "check_answer", "layer": layer, "family": family, "goal": goal, "var": var,
                "answer": answer, "ok": res.ok, "reason": res.reason, "hp_correct": hpc})
    if MODE["name"] == "corrected" and (not res.ok) and hpc is True:
        return V.CheckResult(True, layer, "SENSITIVITY: rejected but high-precision correct")
    return res


def logged_check_plan(family, goal, rhs, var, op, children, recipe):
    res = _orig_check_plan(family, goal, rhs, var, op, children, recipe)
    LOG.append({"call": "check_plan", "layer": "L1", "family": family, "goal": goal,
                "op": op, "ok": res.ok, "reason": res.reason})
    return res


V.check_answer = logged_check_answer
V.check_plan = logged_check_plan


def run_one(inst, op, mode):
    MODE["name"] = mode
    LOG.clear()
    prob = RP.to_problem(inst)
    eng = Engine(FixedPolicy(op), BudgetConfig(wall_s=60.0), record=True)
    res = eng.run_episode(prob, memory=None)
    calls = list(LOG)
    return {"status": res.status, "error": res.error, "answer": res.answer,
            "n_calls": len(calls), "calls": calls,
            "op_trace": [t.get("op") for t in res.op_trace]}


def main():
    bench = RP.load_bench()
    insts = [v for (s, pid), v in bench.items()
             if v["family"] == "diff" and PAT.search(v["goal"])]
    insts.sort(key=lambda v: (v["pid"]))
    print("instances", len(insts), flush=True)
    rows = []
    t0 = time.time()
    for k, inst in enumerate(insts):
        var = inst.get("var") or "x"
        try:
            ops = O.applicable_ops("diff", inst["goal"], None, var)
        except Exception as ex:
            ops = ["direct_diff"]
        for op in ops:
            o = run_one(inst, op, "orig")
            c = run_one(inst, op, "corrected")
            rows.append({"pid": inst["pid"], "split": inst.get("split") or "", "goal": inst["goal"],
                         "op": op, "orig": {k2: v for k2, v in o.items() if k2 != "calls"},
                         "orig_calls": o["calls"], "corrected_status": c["status"],
                         "corrected_error": c["error"], "corrected_answer": c["answer"]})
        if (k + 1) % 10 == 0:
            print(f"{k+1}/{len(insts)} {time.time()-t0:.0f}s", flush=True)
    json.dump(rows, open(os.path.join(OUT, "layer_exposure_records.json"), "w"), indent=1, default=str)

    summ = collections.Counter()
    per_layer = collections.Counter()
    status_change = collections.Counter()
    for r in rows:
        summ["episodes"] += 1
        summ[f"orig_status:{r['orig']['status']}"] += 1
        summ[f"corrected_status:{r['corrected_status']}"] += 1
        if r["orig"]["status"] != r["corrected_status"]:
            status_change[f"{r['orig']['status']}->{r['corrected_status']}"] += 1
        for call in r["orig_calls"]:
            if call["call"] != "check_answer":
                per_layer[("L1", "accept" if call["ok"] else "reject")] += 1
                continue
            L = call["layer"]
            v = "accept" if call["ok"] else "reject"
            hpc = {True: "hp_correct", False: "hp_wrong", None: "hp_undetermined"}[call["hp_correct"]]
            per_layer[(L, v, hpc)] += 1
    out = {"episodes": summ, "status_changes_under_corrected_verifier": dict(status_change),
           "per_layer_calls": {"|".join(map(str, k)): v for k, v in sorted(per_layer.items())}}
    json.dump({k: (dict(v) if isinstance(v, collections.Counter) else v) for k, v in out.items()},
              open(os.path.join(OUT, "layer_exposure_summary.json"), "w"), indent=1)
    print(json.dumps({k: (dict(v) if isinstance(v, collections.Counter) else v) for k, v in out.items()}, indent=1))
    print("done", round(time.time() - t0, 1), "s")


if __name__ == "__main__":
    main()
