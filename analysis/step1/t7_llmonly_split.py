import sys, json, collections, glob, os, datetime
sys.path.insert(0, "/home/user/lasd/analysis/step1")
from load import *
import statistics as st

print("== llm_only by split x family (test phase) ==")
for split in ["val", "iid", "ood", "stress"]:
    _, recs = load(SW + f"/llm_only__{split}.jsonl")
    t = test_only(recs)
    fams = collections.defaultdict(list)
    for r in t:
        fams[r["family"]].append(r)
    for f in sorted(fams):
        rs = fams[f]
        c = collections.Counter(r["status"] for r in rs)
        n = len(rs)
        walls = [r["wall_s"] for r in rs]
        lls = [r["llm_info"]["llm_s"] / r["llm_info"]["llm_calls"] for r in rs
               if r.get("llm_info") and r["llm_info"].get("llm_calls")]
        print(f"{split:6s} {f:9s} n={n:4d} verified={c.get('verified',0):4d} "
              f"({pct(c.get('verified',0),n):5.1f}%) budget={c.get('budget',0):4d} "
              f"unsup={c.get('unsupported',0):3d} rej={c.get('rejected',0):2d} "
              f"med_wall={st.median(walls):5.1f} mean_llm_s_per_call={st.mean(lls) if lls else float('nan'):5.2f}")

print()
print("== wall-clock timing: start times and summed elapsed per LLM cell ==")
for p in sorted(glob.glob(SW + "/*__*.jsonl")):
    name = os.path.basename(p)
    if "__val__A" in name or name.endswith(".jsonl.bak") or "trace" in name:
        continue
    if not any(name.startswith(k) for k in ["llm_", "sd_"]):
        continue
    meta, recs = load(p)
    summ = p + ".summary.json"
    el = json.load(open(summ))["elapsed_s"] if os.path.exists(summ) else None
    print(f"{name:40s} started={meta.get('started_utc')} elapsed_s={el}")

print()
print("== llm call latency (llm_s/calls) by split, all families, test phase ==")
for split in ["val", "iid", "ood", "stress", "prequential"]:
    lat = []
    for arm in ["llm_only", "llm_retrieval", "llm_bandit", "sd_analogue"]:
        p = SW + f"/{arm}__{split}.jsonl"
        if not os.path.exists(p):
            continue
        _, recs = load(p)
        for r in test_only(recs):
            li = r.get("llm_info") or {}
            if li.get("llm_calls"):
                lat.append(li["llm_s"] / li["llm_calls"])
    if lat:
        print(f"  {split:12s} n_eps={len(lat)} median_s_per_call={st.median(lat):.2f} mean={st.mean(lat):.2f}")

print()
print("== trace: per-call latency field 'dt' by 1-hour UTC window (llm_only val started 2026-12-16T14:59Z) ==")
tr = [json.loads(l) for l in open(SW + "/llm_trace.jsonl") if l.strip()]
print("first trace t:", datetime.datetime.utcfromtimestamp(tr[0]["t"]).isoformat(),
      "last:", datetime.datetime.utcfromtimestamp(tr[-1]["t"]).isoformat())
bins = collections.defaultdict(list)
for r in tr:
    h = datetime.datetime.utcfromtimestamp(r["t"]).strftime("%Y-%m-%d %H")
    bins[h].append(r["dt"])
for h in sorted(bins):
    v = bins[h]
    print(f"  {h}  calls={len(v):6d} median_dt={st.median(v):6.2f}s")
