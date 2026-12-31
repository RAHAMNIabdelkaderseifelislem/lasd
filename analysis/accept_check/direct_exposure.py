"""Exposure bound: double-precision verifier vs high-precision reference on ALL diff and int
benchmark instances (all splits), using the direct solver's answer (the same solve_leaf call the
direct arm makes). No records are read or written except the benchmark (read-only).

For each instance:
  - answer = O.solve_leaf(family, goal, None, var)            (solver, no model)
  - L2 verdict = V.check_answer(..., seed_for(pid,'L2',goal))  (leaf check, as in dag.py)
  - L4 verdict = V.check_answer(..., seed_for(pid,'L4',goal))  (root check, as in dag.py)
  - high-precision verdict (hp.py) at the union of the L2 and L4 sample points plus the extra grid.
Classification: verifier accept/reject x hp correct/wrong/undetermined.
Outputs: direct_exposure_records.json, direct_exposure_summary.json, progress in direct_exposure_log.txt.
"""
import glob, json, os, sys, time, collections
sys.path.insert(0, "/home/user/lasd/src")
sys.path.insert(0, "/home/user/lasd/analysis/accept_check")
from fractions import Fraction
import hp
from lasd import verify as V
from lasd import operators as O

OUT = "/home/user/lasd/analysis/accept_check"


def main():
    insts = []
    for p in sorted(glob.glob("/home/user/lasd/benchmark/*.jsonl")):
        split = os.path.basename(p)[:-6]
        with open(p) as f:
            for line in f:
                r = json.loads(line)
                if r["family"] in ("diff", "int"):
                    r["_split"] = split
                    insts.append(r)
    print("instances", len(insts), flush=True)
    rows = []
    t0 = time.time()
    for k, r in enumerate(insts):
        fam, goal, var, pid = r["family"], r["goal"], r.get("var") or "x", r["pid"]
        rec = {"split": r["_split"], "family": fam, "pid": pid, "goal": goal}
        try:
            ans = O.solve_leaf(fam, goal, None, var, timeout_s=5.0)
        except Exception as ex:
            rec.update({"solver": f"error: {type(ex).__name__}: {str(ex)[:100]}"})
            rows.append(rec)
            continue
        rec["answer"] = ans
        s2 = V.seed_for(pid, "L2", goal)
        s4 = V.seed_for(pid, "L4", goal)
        c2 = V.check_answer(fam, goal, None, var, ans, s2, "L2")
        c4 = V.check_answer(fam, goal, None, var, ans, s4, "L4")
        rec["L2_ok"], rec["L2_reason"] = c2.ok, c2.reason
        rec["L4_ok"], rec["L4_reason"] = c4.ok, c4.reason
        pts = sorted({Fraction(v).limit_denominator(1000) for v in V.domain_points(s2) + V.domain_points(s4)})
        h = hp.check(fam, goal, ans, extra_points=pts)
        rec["hp_correct"] = h.get("correct")
        rec["hp_detail"] = h.get("detail")
        rows.append(rec)
        if (k + 1) % 250 == 0:
            print(f"{k+1}/{len(insts)} elapsed {time.time()-t0:.0f}s", flush=True)
    json.dump(rows, open(os.path.join(OUT, "direct_exposure_records.json"), "w"), indent=1, default=str)
    summ = collections.defaultdict(collections.Counter)
    for rec in rows:
        key = f"{rec['family']}__{rec['split']}"
        if "solver" in rec:
            summ[key]["solver_error"] += 1
            continue
        hpc = {True: "hp_correct", False: "hp_wrong", None: "hp_undetermined"}[rec["hp_correct"]]
        for layer in ("L4", "L2"):
            v = "accept" if rec[f"{layer}_ok"] else "reject"
            summ[key][f"{layer}:{v}|{hpc}"] += 1
            if rec[f"{layer}_ok"] and rec["hp_correct"] is False:
                summ[key][f"{layer}_FALSE_ACCEPT"] += 1
            if (not rec[f"{layer}_ok"]) and rec["hp_correct"] is True:
                summ[key][f"{layer}_FALSE_REJECT"] += 1
        summ[key]["n"] += 1
    out = {k: dict(v) for k, v in sorted(summ.items())}
    json.dump(out, open(os.path.join(OUT, "direct_exposure_summary.json"), "w"), indent=1)
    for k, v in out.items():
        print(k, v, flush=True)
    print("done", round(time.time() - t0, 1), "s", flush=True)


if __name__ == "__main__":
    main()
