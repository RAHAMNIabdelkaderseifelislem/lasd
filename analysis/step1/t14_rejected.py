import sys, glob, os
sys.path.insert(0, "/home/user/lasd/analysis/step1")
from load import *
for p in sorted(glob.glob(SW + "/*.jsonl")):
    name = os.path.basename(p)
    if "trace" in name or ".bak" in name or "__val" not in name:
        continue
    _, recs = load(p)
    t = test_only(recs)
    rej = sum(1 for r in t if r.get("status") == "rejected")
    if rej:
        print(f"{name}: rejected={rej} of {len(t)}")
print("val-split rejected counts printed above (none means zero)")
_, r0 = load(SW + "/llm_bandit__val.jsonl")
print("record keys (llm_bandit val):", sorted(r0[1].keys()))
print("llm_info keys:", sorted(r0[1]["llm_info"].keys()))
