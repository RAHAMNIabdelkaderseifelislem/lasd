import sys, json, collections, glob, os
sys.path.insert(0, "/home/user/lasd/analysis/step1")
from load import *

TR = "/home/user/lasd/results/sweeps/llm_trace.jsonl"
rows = [json.loads(l) for l in open(TR) if l.strip()]

def kind(r):
    c = r.get("content", "")
    return "sd(confidence)" if "confidence" in c else "no_confidence"

by = collections.defaultdict(lambda: collections.Counter())
maxc = collections.defaultdict(int)
for r in rows:
    k = kind(r)
    by[k][r.get("finish")] += 1
    maxc[k] = max(maxc[k], r["usage"]["completion_tokens"])
for k in by:
    print("trace", k, dict(by[k]), "max completion_tokens", maxc[k])

inv = []
for r in rows:
    try:
        json.loads(r["content"])
    except Exception:
        inv.append((kind(r), r.get("finish"), r["content"]))
print("invalid JSON in trace:", len(inv), collections.Counter((a, b) for a, b, _ in inv))
print("invalid examples:", inv[:3])

# Record-side: total LLM calls per policy (all phases) to compare with trace size
tot = collections.Counter(); rec_calls = 0
tok_tot = collections.Counter()
for p in sorted(glob.glob(SW + "/*.jsonl")):
    name = os.path.basename(p)
    if name == "llm_trace.jsonl" or ".bak" in name:
        continue
    meta, recs = load(p)
    for r in recs:
        li = r.get("llm_info") or {}
        if "llm_calls" in li:
            tot[r.get("policy")] += li.get("llm_calls", 0)
            tok_tot[r.get("policy")] += li.get("tokens_in", 0) + li.get("tokens_out", 0)
print("record-side LLM calls by policy (all phases, incl. ablations):", dict(tot))
print("record-side total:", sum(tot.values()), "trace lines:", len(rows))
print("record-side tokens (tokens_in+tokens_out) by policy:", dict(tok_tot))
