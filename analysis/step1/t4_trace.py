"""Per-call analysis of results/sweeps/llm_trace.jsonl (written by strategist.py
when LASD_LLM_TRACE is set). Checks finish_reason, completion tokens, JSON validity
and whether the chosen tool exists in the operator registry."""
import sys, json, collections, statistics as st
sys.path.insert(0, "/home/user/lasd/src")
from lasd import operators as O

TR = "/home/user/lasd/results/sweeps/llm_trace.jsonl"
rows = []
with open(TR) as f:
    for line in f:
        line = line.strip()
        if line:
            rows.append(json.loads(line))
print("trace lines:", len(rows))
fin = collections.Counter(r.get("finish") for r in rows)
print("finish_reason:", dict(fin))
ct = [r["usage"].get("completion_tokens", 0) for r in rows if r.get("usage")]
pt = [r["usage"].get("prompt_tokens", 0) for r in rows if r.get("usage")]
print("completion_tokens: max", max(ct), "mean", round(st.mean(ct), 2),
      "count==16:", sum(1 for c in ct if c >= 16), "count>=15:", sum(1 for c in ct if c >= 15))
print("prompt_tokens: min", min(pt), "median", st.median(pt), "max", max(pt), "mean", round(st.mean(pt), 1))
print("usage missing:", sum(1 for r in rows if not r.get("usage")))

valid = 0; invalid = []; unknown_tool = []; tools = collections.Counter(); sd_conf = 0
for r in rows:
    c = r.get("content", "")
    try:
        d = json.loads(c)
        valid += 1
        t = d.get("tool")
        tools[t] += 1
        if t not in O.REGISTRY:
            unknown_tool.append(c)
        if "confidence" in d:
            sd_conf += 1
    except Exception:
        invalid.append(c)
print("valid JSON:", valid, "invalid JSON:", len(invalid))
print("invalid examples:", invalid[:8])
print("unknown tool name:", len(unknown_tool), unknown_tool[:5])
print("calls with confidence key:", sd_conf)
print("top tools:", tools.most_common(25))
# length-finish examples
L = [r for r in rows if r.get("finish") == "length"]
print("length-finish examples:", [(r.get("usage"), r.get("content")) for r in L[:5]])
