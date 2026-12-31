import sys, json, collections, glob, os
sys.path.insert(0, "/home/user/lasd/analysis/step1")
from load import *
import statistics as st

print("== budget error kinds (test phase) by cell ==")
for p in sorted(glob.glob(SW + "/*__*.jsonl")):
    name = os.path.basename(p)
    if not any(name.startswith(k) for k in ["llm_", "sd_", "direct", "ucb1", "linucb", "contextual", "bandit_only"]):
        continue
    if "trace" in name or ".bak" in name:
        continue
    _, recs = load(p)
    t = test_only(recs)
    kinds = collections.Counter(r.get("error", "") for r in t if r["status"] == "budget")
    if t:
        print(f"{name[:-6]:42s} budget={sum(kinds.values()):4d} kinds={dict(kinds.most_common(4))}")

print()
print("== IID diff: budget vs verified, mean LLM seconds per call (llm_only) ==")
_, recs = load(SW + "/llm_only__iid.jsonl")
for status in ["verified", "budget"]:
    rs = [r for r in test_only(recs) if r["family"] == "diff" and r["status"] == status]
    lat = [r["llm_info"]["llm_s"] / r["llm_info"]["llm_calls"] for r in rs if r.get("llm_info", {}).get("llm_calls")]
    calls = [r["llm_info"].get("llm_calls", 0) for r in rs if r.get("llm_info")]
    llm_total = [r["llm_info"].get("llm_s", 0) for r in rs if r.get("llm_info")]
    print(f"  {status:9s} n={len(rs)} mean_s_per_call={st.mean(lat):.2f} mean_calls={st.mean(calls):.2f} "
          f"mean_llm_total_s={st.mean(llm_total):.1f} med_wall={st.median([r['wall_s'] for r in rs]):.1f}")

print()
print("== per-cell LLM latency (median s/call, episodes with calls) ==")
for arm in ["llm_only", "llm_retrieval", "llm_bandit", "sd_analogue"]:
    for split in ["val", "iid", "ood", "stress", "prequential"]:
        p = SW + f"/{arm}__{split}.jsonl"
        if not os.path.exists(p):
            continue
        _, recs = load(p)
        lat = [r["llm_info"]["llm_s"] / r["llm_info"]["llm_calls"] for r in test_only(recs)
               if (r.get("llm_info") or {}).get("llm_calls")]
        print(f"  {arm:14s} {split:12s} median_s_per_call={st.median(lat):6.2f}")

print()
print("== ablations vs main llm_bandit val first 500 (test phase) ==")
_, main = load(SW + "/llm_bandit__val.jsonl")
main500 = [r for r in test_only(main) if int(r["pid"].split("-")[-1]) < 500]
def summarize(name, rs):
    c = collections.Counter(r["status"] for r in rs)
    n = len(rs)
    calls = [r.get("llm_info", {}).get("llm_calls", 0) or 0 for r in rs]
    nodes = [r.get("nodes", 0) for r in rs]
    tools = [r.get("tool_calls", 0) for r in rs]
    retr = [r.get("retries", 0) for r in rs]
    walls = [r["wall_s"] for r in rs]
    bud = collections.Counter(r.get("error", "") for r in rs if r["status"] == "budget")
    print(f"{name:20s} n={n} verified={c.get('verified',0)} ({pct(c.get('verified',0),n):.1f}%) "
          f"budget={c.get('budget',0)} rejected={c.get('rejected',0)} unsup={c.get('unsupported',0)} "
          f"timeout={c.get('timeout',0)} error={c.get('error',0)} | calls/ep={st.mean(calls):.2f} "
          f"nodes/ep={st.mean(nodes):.2f} tool_calls/ep={st.mean(tools):.2f} retries/ep={st.mean(retr):.2f} "
          f"med_wall={st.median(walls):.1f} budget_kinds={dict(bud)}")
summarize("main(first500)", main500)
for tag in ["A1_no_verify", "A2_no_repair", "A3_no_memory", "A4_no_shuffle", "A7_no_memo", "A8_tight_budget"]:
    _, rs = load(SW + f"/llm_bandit__val__{tag}.jsonl")
    summarize(tag, test_only(rs))
