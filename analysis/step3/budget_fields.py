"""Check which field records the budget-stop kind, and count budget stops by kind for
non-LLM arms on val and ood (test phase). Read-only."""
import json, glob, os, collections

ROOT = "/home/user/lasd"
LLM = {"llm_only", "llm_retrieval", "llm_bandit", "sd_analogue"}
for f in sorted(glob.glob(f"{ROOT}/results/sweeps/*__val.jsonl") + glob.glob(f"{ROOT}/results/sweeps/*__ood.jsonl")):
    arm = os.path.basename(f).split("__")[0]
    if arm in LLM:
        continue
    kinds = collections.Counter()
    samples = []
    with open(f, encoding="utf-8") as fh:
        for line in fh:
            if line.startswith("#META") or not line.strip():
                continue
            r = json.loads(line)
            if r.get("status") != "budget":
                continue
            kinds[(r.get("family"), r.get("error"))] += 1
            if len(samples) < 1:
                samples.append({k: r.get(k) for k in ("pid", "wall_s", "error", "depth", "llm_calls")})
    print(os.path.basename(f), dict(kinds), samples)
