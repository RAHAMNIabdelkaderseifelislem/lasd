"""Exact two-sided McNemar for llm_bandit vs ucb1, IID diff+int, test phase (read-only)."""
import json
from scipy import stats

def verified_map(arm):
    out = {}
    with open(f"/home/user/lasd/results/sweeps/{arm}__iid.jsonl") as f:
        for line in f:
            if line.startswith("#META") or not line.strip():
                continue
            r = json.loads(line)
            if r.get("phase") == "test" and r.get("family") in ("diff", "int"):
                out[r["pid"]] = (r.get("status") == "verified")
    return out

a = verified_map("llm_bandit"); u = verified_map("ucb1")
pids = sorted(set(a) & set(u))
b = sum(1 for p in pids if a[p] and not u[p])   # llm_bandit only
c = sum(1 for p in pids if u[p] and not a[p])   # ucb1 only
p = stats.binomtest(min(b, c), b + c, 0.5, alternative="two-sided").pvalue
print(f"n={len(pids)} llm_bandit-only={b} ucb1-only={c} exact two-sided McNemar p={p:.3g}")
