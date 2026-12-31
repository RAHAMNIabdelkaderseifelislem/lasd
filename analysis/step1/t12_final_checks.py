import sys, json, collections, glob, os
sys.path.insert(0, "/home/user/lasd/analysis/step1")
sys.path.insert(0, "/home/user/lasd/src")
sys.path.insert(0, "/home/user/lasd/scripts")
from load import *
import statistics as st

# ---------- (a) wall-budget rule: are budget stops exactly LLM-time-bound? ----------
print("== (a) budget vs LLM time per episode (all LLM cells, test phase) ==")
bud_llm, ver_llm = [], []
for p in sorted(glob.glob(SW + "/llm_*__*.jsonl")) + sorted(glob.glob(SW + "/sd_analogue__*.jsonl")):
    name = os.path.basename(p)
    if ".bak" in name or "trace" in name:
        continue
    _, recs = load(p)
    for r in test_only(recs):
        li = r.get("llm_info") or {}
        if not li.get("llm_calls"):
            continue
        if r["status"] == "budget":
            bud_llm.append(li["llm_s"])
        elif r["status"] == "verified":
            ver_llm.append(li["llm_s"])
print(f"budget episodes: n={len(bud_llm)} llm_s min={min(bud_llm):.1f} median={st.median(bud_llm):.1f}")
print(f"verified episodes: n={len(ver_llm)} llm_s median={st.median(ver_llm):.1f} max={max(ver_llm):.1f}")
print("budget eps with llm_s < 30:", sum(1 for x in bud_llm if x < 30), "  verified eps with llm_s >= 30:", sum(1 for x in ver_llm if x >= 30))
print("budget eps with llm_s < 25:", sum(1 for x in bud_llm if x < 25))

# ---------- (b) A8 guard ----------
print()
print("== (b) A8 tight budget: fallback and calls ==")
_, a8 = load(SW + "/llm_bandit__val__A8_tight_budget.jsonl")
a8 = test_only(a8)
print("episodes", len(a8), "llm_calls values", collections.Counter((r.get("llm_info") or {}).get("llm_calls", "NA") for r in a8))
print("llm_info.fallback values", collections.Counter(str((r.get("llm_info") or {}).get("fallback", "NA")) for r in a8))
print("op_trace first ops", collections.Counter((r["op_trace"] or ["NONE"])[0] for r in a8))

# ---------- (c) sd confidence gate ----------
print()
print("== (c) sd confidence gate (trace) ==")
tr = [json.loads(l) for l in open(SW + "/llm_trace.jsonl") if l.strip()]
confs = []
for r in tr:
    try:
        d = json.loads(r["content"])
        if "confidence" in d:
            confs.append(float(d["confidence"]))
    except Exception:
        pass
print("complete sd outputs:", len(confs), "min conf", min(confs), "count < 0.7:", sum(1 for c in confs if c < 0.7))

# ---------- (d) direct baseline on IID/OOD diff ----------
print()
print("== (d) direct and llm_only on diff, IID/OOD (test phase) ==")
for arm in ["direct", "llm_only", "llm_bandit"]:
    for split in ["val", "iid", "ood"]:
        p = SW + f"/{arm}__{split}.jsonl"
        if not os.path.exists(p):
            continue
        _, recs = load(p)
        d = [r for r in test_only(recs) if r["family"] == "diff"]
        v = sum(1 for r in d if r["status"] == "verified")
        print(f"  {arm:11s} {split:4s} diff n={len(d)} verified={v} ({pct(v, len(d)):.1f}%)")

# ---------- (e) reconstruct the llm_only root prompt for val-diff-00000 ----------
print()
print("== (e) root prompt reconstruction, llm_only, val-diff-00000 ==")
import run_policy as RP
from lasd import operators as O
from lasd.strategist import SYSTEM_PROMPT, build_user_prompt
inst = None
for l in open("/home/user/lasd/benchmark/val.jsonl"):
    d = json.loads(l)
    if d["pid"] == "val-diff-00000":
        inst = d
        break
prob = RP.to_problem(inst, 0)
appl = O.applicable_ops(prob.family, prob.goal, prob.rhs, prob.var)
import hashlib
appl_sorted = sorted(appl, key=lambda a: hashlib.sha256(f"{prob.pid}|root|{a}".encode()).hexdigest())
print("applicable (shuffled as in engine):", appl_sorted)
for wall in ["30.0", "29.9", "29.5"]:
    ctx = {"pid": prob.pid, "family": prob.family, "goal": prob.goal, "rhs": prob.rhs,
           "var": prob.var, "depth": 0, "applicable": appl_sorted, "failed_ops": [],
           "remaining_wall_s": float(wall), "node_id": "root"}
    user = build_user_prompt(ctx, [], None, None, evidence_kind="llm_only")
    print(f"remaining_wall={wall}: system_chars={len(SYSTEM_PROMPT)} user_chars={len(user)} total={len(SYSTEM_PROMPT)+len(user)}")
print("trace line 1 prompt_len (chars):", tr[0]["prompt_len"], "prompt_tokens:", tr[0]["usage"]["prompt_tokens"])
print("--- user prompt (wall=30.0) ---")
print(user)
