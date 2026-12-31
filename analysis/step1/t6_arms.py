import sys, json, collections, glob, os
sys.path.insert(0, "/home/user/lasd/analysis/step1")
from load import *
import statistics as st

ARMS = ["llm_only", "llm_retrieval", "llm_bandit", "sd_analogue"]
print("== per-arm LLM accounting (sweep records, all phases, main cells only) ==")
for arm in ARMS:
    recs_all = []
    for p in sorted(glob.glob(SW + f"/{arm}__*.jsonl")):
        if "__val__A" in p or ".bak" in p:
            continue
        _, recs = load(p)
        recs_all += recs
    eps = [r for r in recs_all if r.get("llm_info")]
    calls = sum(r["llm_info"].get("llm_calls", 0) for r in eps)
    tin = sum(r["llm_info"].get("tokens_in", 0) for r in eps)
    tout = sum(r["llm_info"].get("tokens_out", 0) for r in eps)
    malf = sum(r["llm_info"].get("malformed", 0) for r in eps)
    eps_malf = sum(1 for r in eps if r["llm_info"].get("malformed", 0) > 0)
    fb_int = sum(r["llm_info"].get("fallback", 0) for r in eps if isinstance(r["llm_info"].get("fallback", 0), int))
    fb_str = collections.Counter(r["llm_info"].get("fallback") for r in eps if isinstance(r["llm_info"].get("fallback", 0), str))
    last_tok_zero = sum(1 for r in eps if r["llm_info"].get("llm_calls", 0) > 0 and not r.get("llm_tokens"))
    lastcall_mean = st.mean([r.get("llm_tokens", 0) or 0 for r in eps])
    print(f"{arm:14s} episodes={len(eps)} calls={calls} calls/ep={calls/len(eps):.2f} "
          f"tokens_in+out={tin+tout} per_call={(tin+tout)/calls:.1f} "
          f"prompt_per_call={tin/calls:.1f} completion_per_call={tout/calls:.2f} "
          f"malformed_calls={malf} ({100*malf/calls:.2f}%) eps_with_malformed={eps_malf} "
          f"fallback_int_sum={fb_int} fallback_str={dict(fb_str)} "
          f"record_llm_tokens_mean(last-call bug)={lastcall_mean:.1f} eps_with_calls_but_llm_tokens0={last_tok_zero}")

print()
print("== bandit_only vs ucb1 (val, same pid order): identical outcomes? ==")
_, bo = load(SW + "/bandit_only__val.jsonl")
_, uc = load(SW + "/ucb1__val.jsonl")
bo = {r["pid"]: r for r in test_only(bo)}
uc = {r["pid"]: r for r in test_only(uc)}
common = set(bo) & set(uc)
same_status = sum(1 for k in common if bo[k]["status"] == uc[k]["status"])
same_ops = sum(1 for k in common if bo[k].get("op_trace") == uc[k].get("op_trace"))
print("common pids", len(common), "same status", same_status, "same op_trace", same_ops)
fam = collections.defaultdict(lambda: [0, 0, 0, 0])
for k in common:
    f = bo[k]["family"]
    fam[f][0] += 1
    fam[f][1] += bo[k]["status"] == "verified"
    fam[f][2] += uc[k]["status"] == "verified"
    fam[f][3] += bo[k].get("op_trace") == uc[k].get("op_trace")
for f, v in sorted(fam.items()):
    print(f"  {f:9s} n={v[0]} bandit_only_verified={v[1]} ucb1_verified={v[2]} identical_op_trace={v[3]}")
diffs = [k for k in common if bo[k].get("op_trace") != uc[k].get("op_trace")][:3]
for k in diffs:
    print("  example diff", k, bo[k].get("op_trace"), uc[k].get("op_trace"))
