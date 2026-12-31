import sys, json, collections, glob, os
sys.path.insert(0, "/home/user/lasd/analysis/step1")
from load import *
import statistics as st

DIRECT_OPS = {"direct_diff", "direct_int", "direct_eq", "direct_identity"}

_, main_all = load(SW + "/llm_bandit__val.jsonl")
main_all_t = test_only(main_all)
main500 = main_all_t[:500]            # first 500 test records in file order
ids500 = [r["pid"] for r in main500]
print("main first-500 (file order) pid range:", ids500[0], "...", ids500[-1])

def opstats(name, rs):
    n = len(rs)
    c = collections.Counter(r["status"] for r in rs)
    first = collections.Counter((r.get("op_trace") or ["NONE"])[0] for r in rs)
    dec_per_ep = []
    for r in rs:
        ops = r.get("op_trace") or []
        dec_per_ep.append(sum(1 for o in ops if o not in DIRECT_OPS))
    pref = collections.Counter()
    for r in rs:
        for o in (r.get("op_trace") or [])[:1]:
            pref["direct" if o in DIRECT_OPS else ("none" if o == "NONE" else "decomp")] += 1
    pt = []
    for r in rs:
        li = r.get("llm_info") or {}
        if li.get("llm_calls"):
            pt.append((li["tokens_in"] / li["llm_calls"], li["tokens_out"] / li["llm_calls"]))
    p_in = st.mean([a for a, _ in pt]) if pt else float("nan")
    print(f"{name:16s} n={n} verified={c.get('verified',0)} ({pct(c.get('verified',0),n):.1f}%) "
          f"budget={c.get('budget',0)} unsup={c.get('unsupported',0)} | "
          f"first_op_direct={pref['direct']} first_op_decomp={pref['decomp']} "
          f"decomp_ops_per_ep={st.mean(dec_per_ep):.2f} prompt_tok_per_call={p_in:.1f} "
          f"top_first_ops={first.most_common(4)}")

opstats("main(first500)", main500)
for tag in ["A1_no_verify", "A2_no_repair", "A3_no_memory", "A4_no_shuffle", "A7_no_memo", "A8_tight_budget"]:
    _, rs = load(SW + f"/llm_bandit__val__{tag}.jsonl")
    rs = test_only(rs)
    got = {r["pid"]: r for r in rs}
    same = [got[k] for k in ids500 if k in got]
    print("   pid match:", len(same), "/", len(ids500))
    opstats(tag, same)

# the unique-ops frequency on the ablations: record how many ops are in applicable lists for A4
print()
print("== op choice concentration among non-direct first-ops (main vs A4 vs A3) ==")
for name, rs in [("main500", main500)]:
    pass
