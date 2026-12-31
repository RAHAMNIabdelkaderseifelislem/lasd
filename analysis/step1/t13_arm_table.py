import sys, json, collections, glob, os
sys.path.insert(0, "/home/user/lasd/analysis/step1")
from load import *
import statistics as st

SPLITS = ["val", "iid", "ood", "stress", "prequential"]
print("arm           split       eps   calls  parse_fail(calls)  guard_fb_eps  budget_eps  tok_per_call(in+out)")
for arm in ["llm_only", "llm_retrieval", "llm_bandit", "sd_analogue"]:
    T = dict(eps=0, calls=0, malf=0, gfb=0, bud=0, tok=0, tin=0, tout=0)
    for sp in SPLITS:
        p = SW + f"/{arm}__{sp}.jsonl"
        _, recs = load(p)
        t = test_only(recs)
        eps = len(t)
        calls = sum((r.get("llm_info") or {}).get("llm_calls", 0) for r in t)
        malf = sum((r.get("llm_info") or {}).get("malformed", 0) for r in t)
        gfb = sum(1 for r in t if isinstance((r.get("llm_info") or {}).get("fallback"), str))
        bud = sum(1 for r in t if r["status"] == "budget")
        tin = sum((r.get("llm_info") or {}).get("tokens_in", 0) for r in t)
        tout = sum((r.get("llm_info") or {}).get("tokens_out", 0) for r in t)
        print(f"{arm:13s} {sp:11s} {eps:5d} {calls:6d}  {malf:5d} ({100*malf/calls:5.2f}%)   "
              f"{gfb:5d} ({100*gfb/eps:5.1f}%)  {bud:5d} ({100*bud/eps:5.1f}%)  "
              f"{(tin+tout)/calls:7.1f}  calls/ep={calls/eps:.2f}")
        for k, v in dict(eps=eps, calls=calls, malf=malf, gfb=gfb, bud=bud, tin=tin, tout=tout).items():
            T[k] += v
    print(f"{arm:13s} ALL         {T['eps']:5d} {T['calls']:6d}  {T['malf']:5d} ({100*T['malf']/T['calls']:5.2f}%)   "
          f"{T['gfb']:5d} ({100*T['gfb']/T['eps']:5.1f}%)  {T['bud']:5d} ({100*T['bud']/T['eps']:5.1f}%)  "
          f"{(T['tin']+T['tout'])/T['calls']:7.1f}")
    print()

# sd truncation (trace reconciles exactly for sd)
tr = [json.loads(l) for l in open(SW + "/llm_trace.jsonl") if l.strip()]
sd = [r for r in tr if "confidence" in r["content"]]
cap = [r for r in sd if r["finish"] == "length"]
badj = []
for r in cap:
    try:
        json.loads(r["content"])
    except Exception:
        badj.append(r)
print(f"sd trace calls={len(sd)} at_16_cap={len(cap)} ({100*len(cap)/len(sd):.1f}%) "
      f"cut_mid_JSON={len(badj)} ({100*len(badj)/len(sd):.2f}%) complete_at_cap={len(cap)-len(badj)}")
other = [r for r in tr if "confidence" not in r["content"]]
print(f"non-sd trace calls={len(other)} max completion_tokens={max(r['usage']['completion_tokens'] for r in other)} "
      f"finish!=stop: {sum(1 for r in other if r['finish']!='stop')}")

# val-only llm_only numbers
_, v = load(SW + "/llm_only__val.jsonl")
v = test_only(v)
calls = sum(r["llm_info"]["llm_calls"] for r in v)
tot = sum(r["llm_info"]["tokens_in"] + r["llm_info"]["tokens_out"] for r in v)
lastcall = st.mean(r.get("llm_tokens", 0) for r in v)
print(f"llm_only val: calls={calls} calls/ep={calls/len(v):.2f} tokens(in+out)={tot} per_call={tot/calls:.1f} "
      f"record_llm_tokens_mean={lastcall:.1f}")
