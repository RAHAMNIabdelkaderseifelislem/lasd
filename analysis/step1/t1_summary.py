import sys
sys.path.insert(0, "/home/user/lasd/analysis/step1")
from load import *
import statistics as st

files = sorted(glob.glob(SW + "/*.jsonl"))
for p in files:
    name = os.path.basename(p)[:-6]
    if not any(k in name for k in ["llm_", "sd_", "bandit_only", "ucb1"]):
        continue
    meta, recs = load(p)
    t = test_only(recs)
    c = collections.Counter(r["status"] for r in t)
    n = len(t)
    calls = [r.get("llm_calls", 0) or 0 for r in t]
    toks = [r.get("llm_tokens", 0) or 0 for r in t]
    walls = [r.get("wall_s", 0) for r in t]
    print(name, n, c.get("verified", 0), round(pct(c.get("verified", 0), n), 1),
          dict(c), "calls", round(st.mean(calls), 2), "tok", round(st.mean(toks), 1),
          "medwall", round(st.median(walls), 1))
