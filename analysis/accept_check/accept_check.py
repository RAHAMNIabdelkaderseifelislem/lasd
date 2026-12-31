"""Check every sin/cos-of-exp record (all arms, ood + prequential) with the high-precision method.

Read-only: no record is changed. Answers are not stored in the records, so each record is
replayed with the unchanged engine and the recorded operator sequence (no model calls).
Outputs: accept_check_records.json, accept_check_summary.json.
"""
import glob, json, os, re, sys, collections, time
sys.path.insert(0, "/home/user/lasd/src")
sys.path.insert(0, "/home/user/lasd/analysis/replay_rejected")
sys.path.insert(0, "/home/user/lasd/analysis/accept_check")
from fractions import Fraction
import hp
import replay as RP
from lasd import verify as V
from lasd.dag import Engine, BudgetConfig

PAT = re.compile(r"(sin|cos)\(exp\(")
OUT = "/home/user/lasd/analysis/accept_check"


def main():
    bench = RP.load_bench()
    rows = []
    cache = {}
    t0 = time.time()
    for p in sorted(glob.glob("/home/user/lasd/results/sweeps/*.jsonl")):
        b = os.path.basename(p)
        if "llm_trace" in b or ".bak" in b:
            continue
        arm = b.split("__")[0]
        split = b.split("__")[1].split(".")[0]
        if split not in ("ood", "prequential"):
            continue
        with open(p) as f:
            f.readline()
            for i, line in enumerate(f):
                r = json.loads(line)
                if r.get("phase", "test") != "test":
                    continue
                inst = bench.get((split, r["pid"]))
                if inst is None or inst["family"] != "diff" or not PAT.search(inst["goal"]):
                    continue
                prob = RP.to_problem(inst)
                eng = Engine(RP.ReplayPolicy(r.get("op_trace") or []), BudgetConfig(wall_s=60.0), record=True)
                res = eng.run_episode(prob, memory=None)
                ans = res.answer
                key = (inst["goal"], ans)
                if ans is not None and key not in cache:
                    seed = V.seed_for(r["pid"], "L4", inst["goal"])
                    pts = [Fraction(v).limit_denominator(1000) for v in V.domain_points(seed)]
                    cache[key] = hp.check("diff", inst["goal"], ans, extra_points=pts)
                hpres = cache.get(key) if ans is not None else None
                rows.append({
                    "arm": arm, "split": split, "file": b, "line": i + 2, "pid": r["pid"],
                    "orig_status": r["status"], "orig_error": r.get("error", ""),
                    "replay_status": res.status, "replay_error": res.error,
                    "replay_L4": res.verify.get("L4", {}).get("ok"),
                    "replay_L4_reason": res.verify.get("L4", {}).get("reason"),
                    "replay_mismatch": eng.policy.mismatch if hasattr(eng, "policy") else None,
                    "answer": ans, "hp_correct": (hpres or {}).get("correct"),
                    "hp_detail": (hpres or {}).get("detail"),
                    "goal": inst["goal"],
                })
    json.dump(rows, open(os.path.join(OUT, "accept_check_records.json"), "w"), indent=1, default=str)
    summ = collections.defaultdict(collections.Counter)
    for r in rows:
        k = (r["arm"], r["split"])
        summ[k][f"orig:{r['orig_status']}"] += 1
        summ[k][f"replay:{r['replay_status']}"] += 1
        summ[k][f"hp_correct:{r['hp_correct']}"] += 1
        if r["orig_status"] == "verified" and r["hp_correct"] is False:
            summ[k]["FALSE_ACCEPT"] += 1
        if r["orig_status"] == "rejected" and r["hp_correct"] is True:
            summ[k]["FALSE_REJECT_confirmed"] += 1
        if r["orig_status"] == "verified" and r["replay_status"] != "verified":
            summ[k]["accept_not_reproduced"] += 1
        if r["orig_status"] != r["replay_status"]:
            summ[k]["status_not_reproduced"] += 1
    out = {f"{a}__{s}": dict(c) for (a, s), c in sorted(summ.items())}
    json.dump(out, open(os.path.join(OUT, "accept_check_summary.json"), "w"), indent=1)
    for k, v in out.items():
        print(k, v)
    print("records", len(rows), "time", round(time.time() - t0, 1))


if __name__ == "__main__":
    main()
