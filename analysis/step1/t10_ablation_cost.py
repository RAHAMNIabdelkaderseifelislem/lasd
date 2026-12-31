import sys, json, collections, glob, os
sys.path.insert(0, "/home/user/lasd/analysis/step1")
from load import *
import statistics as st

_, main_all = load(SW + "/llm_bandit__val.jsonl")
main500 = test_only(main_all)[:500]
ids500 = set(r["pid"] for r in main500)

def cost(name, rs):
    lat = [r["llm_info"]["llm_s"] / r["llm_info"]["llm_calls"] for r in rs
           if (r.get("llm_info") or {}).get("llm_calls")]
    calls = [(r.get("llm_info") or {}).get("llm_calls", 0) for r in rs]
    nodes = [r.get("nodes", 0) for r in rs]
    walls = [r["wall_s"] for r in rs]
    llm_tot = [(r.get("llm_info") or {}).get("llm_s", 0.0) for r in rs]
    print(f"{name:16s} n={len(rs)} med_llm_s_per_call={st.median(lat) if lat else float('nan'):6.2f} "
          f"calls/ep={st.mean(calls):.2f} nodes/ep={st.mean(nodes):.2f} "
          f"llm_s/ep={st.mean(llm_tot):6.1f} med_wall={st.median(walls):5.1f} mean_wall={st.mean(walls):5.1f}")

cost("main(first500)", main500)
for tag in ["A1_no_verify", "A2_no_repair", "A3_no_memory", "A4_no_shuffle", "A7_no_memo"]:
    p = SW + f"/llm_bandit__val__{tag}.jsonl"
    meta, rs = load(p)
    cost(tag, test_only(rs))
    print("    started:", meta.get("started_utc"))
print("main started:", _["started_utc"] if "started_utc" in _ else load(SW + "/llm_bandit__val.jsonl")[0].get("started_utc"))

print()
print("== registry order vs applicable_ops for diff goal (A4 'natural list order') ==")
import sys as _s
_s.path.insert(0, "/home/user/lasd/src")
from lasd import operators as O
names = list(O.REGISTRY.keys())
print("REGISTRY order:", names)
print("direct_diff index:", names.index("direct_diff"), "of", len(names))
