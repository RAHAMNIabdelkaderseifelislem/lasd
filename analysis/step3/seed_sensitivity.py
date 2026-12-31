"""Read-only: L2 verdict for stored direct-solver answers across verifier seeds.
Shows whether the 'flagged' L2 rejections depend on the sample seed."""
import json, sys, collections
sys.path.insert(0, "/home/user/lasd/src")
from lasd import verify as V

recs = {r["pid"]: r for r in json.load(open("/home/user/lasd/analysis/accept_check/direct_exposure_records.json"))}
PIDS = ["ood-diff-00162", "ood-diff-00174", "ood-diff-00246", "ood-diff-00252", "ood-diff-00312",
        "train-diff-00994", "preq-01474", "ood-diff-00030", "ood-diff-00408"]
N = 200
out = {}
for pid in PIDS:
    r = recs[pid]
    c = collections.Counter()
    for s in range(N):
        res = V.check_answer("diff", r["goal"], None, "x", r["answer"], s, "L2")
        c["ok" if res.ok else "reject"] += 1
    out[pid] = dict(c)
    print(f"{pid:18s} L2 over {N} seeds:", dict(c), "| stored L2_ok:", r["L2_ok"], "| L4 stored:", r["L4_ok"])
json.dump(out, open("/home/user/lasd/analysis/step3/seed_sensitivity.json", "w"), indent=1)
