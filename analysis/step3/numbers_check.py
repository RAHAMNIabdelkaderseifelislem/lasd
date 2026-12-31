"""Step 3 number check: recompute figures used in the revised manuscript from raw records.
Read-only with respect to results/ and benchmark/. Output: numbers_check_output.txt."""
import json, glob, os, collections, statistics as st

ROOT = "/home/user/lasd"
LLM = {"llm_only", "llm_retrieval", "llm_bandit", "sd_analogue"}


def load(path):
    rows = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            if line.startswith("#META"):
                continue
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except Exception:
                pass
    return rows


def arm_split(path):
    base = os.path.basename(path)[:-6]
    arm, rest = base.split("__", 1)
    return arm, rest


print("== 1. wall-budget stops (status budget, error == 'wall'), test phase, by arm and split")
tab = collections.defaultdict(lambda: [0, 0, 0])  # total, wall stops, non-LLM wall stops with wall_s >= 8
for f in sorted(glob.glob(f"{ROOT}/results/sweeps/*__*.jsonl")):
    arm, split = arm_split(f)
    if split not in ("val", "iid", "ood", "stress", "prequential"):
        continue
    for r in load(f):
        if r.get("phase") not in (None, "test"):
            continue
        k = (arm, split)
        tab[k][0] += 1
        if r.get("status") == "budget" and r.get("error") == "wall":
            tab[k][1] += 1
            if (r.get("wall_s") or 0) >= 8.0 and arm not in LLM:
                tab[k][2] += 1
for (arm, split), (n, w, w8) in sorted(tab.items()):
    if w:
        print(f"{arm:15s} {split:11s} n={n:5d} wall_stops={w:4d} nonLLM_wall_ge8s={w8:4d}")

print("\n== 2. llm_only val wall statistics (all episodes vs verified)")
rows = [r for r in load(f"{ROOT}/results/sweeps/llm_only__val.jsonl") if r.get("phase") in (None, "test")]
allw = [r["wall_s"] for r in rows]
ver = [r["wall_s"] for r in rows if r["status"] == "verified"]


def p95(x):
    x = sorted(x)
    return x[int(0.95 * (len(x) - 1))]


print(f"n={len(rows)} verified={len(ver)} mean_wall_all={st.mean(allw):.2f} "
      f"median_all={st.median(allw):.2f} p95_all={p95(allw):.2f}")
print(f"median_verified={st.median(ver):.3f} p95_verified={p95(ver):.3f} "
      f"mean_calls_all={st.mean(r['llm_calls'] for r in rows):.2f}")

print("\n== 3. IID equation family: status composition by arm")
for f in sorted(glob.glob(f"{ROOT}/results/sweeps/*__iid.jsonl")):
    arm, _ = arm_split(f)
    if arm in LLM:
        continue
    eq = [r for r in load(f) if r.get("family") == "eq" and r.get("phase") in (None, "test")]
    c = collections.Counter((r["status"], r.get("error", "") if r["status"] != "verified" else "")
                            for r in eq)
    print(f"{arm:14s} n={len(eq)} verified={sum(1 for r in eq if r['status'] == 'verified')} {dict(c)}")

print("\n== 4. IID joint outcomes, llm_bandit vs ucb1 (diff+int subset, test phase)")


def outcome_map(path):
    return {r["pid"]: r["status"] == "verified" for r in load(path) if r.get("phase") in (None, "test")}


a = outcome_map(f"{ROOT}/results/sweeps/llm_bandit__iid.jsonl")
b = outcome_map(f"{ROOT}/results/sweeps/ucb1__iid.jsonl")
common = [p for p in a if p in b]
a_only = sum(1 for p in common if a[p] and not b[p])
b_only = sum(1 for p in common if b[p] and not a[p])
print(f"joint n={len(common)} llm_bandit-only verified={a_only} ucb1-only verified={b_only}")

print("\n== 5. direct-exposure accepted rows (L4 ok) by high-precision label")
d = json.load(open(f"{ROOT}/analysis/accept_check/direct_exposure_records.json"))
tot = collections.Counter()
for r in d:
    if r.get("L4_ok") is True:
        tot[r.get("hp_correct")] += 1
print("accepted rows by hp label:", dict(tot))
rej = collections.Counter()
for r in d:
    if r.get("L4_ok") is False or r.get("L2_ok") is False:
        rej[r["split"]] += 1
print("rows with any L2/L4 reject, by split:", dict(rej))
