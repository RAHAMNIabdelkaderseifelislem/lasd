import sys
sys.path.insert(0, "/home/user/lasd/analysis/step1")
from load import *
import statistics as st

for p in sorted(glob.glob(SW + "/sd_analogue__*.jsonl")):
    name = os.path.basename(p)[:-6]
    meta, recs = load(p)
    t = test_only(recs)
    keys = collections.Counter(tuple(sorted(r.keys())) for r in recs)
    print(name, "n_test", len(t), "record key sets:", len(keys))
    c = collections.Counter(r.get("status", "NO_STATUS") for r in t)
    print("   statuses", dict(c))
    if t and "llm_info" in t[0]:
        print("   llm_info keys ex:", sorted(t[0]["llm_info"].keys()))
    print("   sample record:", str(t[0])[:400])
    print()
