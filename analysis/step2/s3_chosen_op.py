"""(c) Success of the chosen root operator vs direct solving, paired records only.

Post hoc, read-only. For each LLM arm / split / family, every test episode is
grouped by its root operator (op_trace[0]) and paired with the direct arm's
episode on the same pid. The records do not store per-node outcomes
(`nodes` is an integer count), so "success of the chosen operator" is the
episode outcome conditioned on the root operator; it includes all later nodes.
Only pids present in both the LLM arm and the direct arm are used.
"""
import sys, json, collections, math
sys.path.insert(0, "/home/user/lasd/analysis/step1")
from load import SW, load, test_only, pct

ARMS = ["llm_only", "llm_retrieval", "llm_bandit", "sd_analogue"]
SPLITS = ["val", "iid", "ood"]
FAMS = ["diff", "int"]


def wilson(k, n, z=1.96):
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return 100 * (c - h), 100 * (c + h)


def index(recs):
    return {r["pid"]: r for r in test_only(recs)}


def is_verified(r):
    return r.get("status") == "verified"


def kind_of(r):
    if is_verified(r):
        return "verified"
    return "budget_" + str(r.get("error") or "other")


def main():
    for split in SPLITS:
        _, dr = load(f"{SW}/direct__{split}.jsonl")
        D = index(dr)
        for arm in ARMS:
            path = f"{SW}/{arm}__{split}.jsonl"
            try:
                _, lr = load(path)
            except FileNotFoundError:
                print(f"{arm} {split}: file missing")
                continue
            L = index(lr)
            for fam in FAMS:
                pids = [p for p in L if L[p]["family"] == fam and p in D]
                if not pids:
                    print(f"{arm:14s} {split:4s} {fam}: no paired records")
                    continue
                by_root = collections.defaultdict(list)
                for p in pids:
                    root = (L[p].get("op_trace") or ["none"])[0]
                    cls = "direct" if root.startswith("direct_") else "decomp"
                    by_root[cls].append(p)
                    by_root[root].append(p)
                print(f"\n== {arm} {split} {fam}: paired n={len(pids)} ==")
                for key in ["direct", "decomp"]:
                    ps = by_root.get(key, [])
                    if not ps:
                        continue
                    lv = sum(is_verified(L[p]) for p in ps)
                    dv = sum(is_verified(D[p]) for p in ps)
                    both = sum(is_verified(L[p]) and is_verified(D[p]) for p in ps)
                    l_only = sum(is_verified(L[p]) and not is_verified(D[p]) for p in ps)
                    d_only = sum((not is_verified(L[p])) and is_verified(D[p]) for p in ps)
                    kinds = collections.Counter(kind_of(L[p]) for p in ps if not is_verified(L[p]))
                    lo, hi = wilson(lv, len(ps))
                    print(f"  root={key:8s} n={len(ps):4d}  LLM verified {pct(lv,len(ps)):5.1f}% [{lo:4.1f},{hi:4.1f}]"
                          f"  direct same pid {pct(dv,len(ps)):5.1f}%  "
                          f"2x2 both={both} llm_only={l_only} direct_only={d_only} neither={len(ps)-both-l_only-d_only}"
                          f"  LLM failure kinds={dict(kinds)}")
                ops = sorted({k for k in by_root if k not in ("direct", "decomp")},
                             key=lambda k: -len(by_root[k]))
                for op in ops:
                    ps = by_root[op]
                    if len(ps) < 5:
                        continue
                    lv = sum(is_verified(L[p]) for p in ps)
                    dv = sum(is_verified(D[p]) for p in ps)
                    print(f"    op={op:24s} n={len(ps):4d}  LLM verified {pct(lv,len(ps)):5.1f}%  "
                          f"direct same pid {pct(dv,len(ps)):5.1f}%")


def completed_only():
    """Decomposition-root episodes that did NOT hit a budget stop (latency-free view)."""
    print("\n== COMPLETED-ONLY VIEW: decomposition-root episodes with no budget stop ==")
    for arm in ARMS:
        for split in SPLITS:
            _, lr = load(f"{SW}/{arm}__{split}.jsonl")
            L = index(lr)
            for fam in FAMS:
                per = collections.defaultdict(lambda: [0, 0, 0])  # n, verified, budget_stopped
                for p, r in L.items():
                    if r["family"] != fam:
                        continue
                    root = (r.get("op_trace") or ["none"])[0]
                    if root.startswith("direct_"):
                        continue
                    per[root][0] += 1
                    if is_verified(r):
                        per[root][1] += 1
                    elif r.get("status") == "budget":
                        per[root][2] += 1
                for op, (n, v, b) in sorted(per.items(), key=lambda kv: -kv[1][0]):
                    done = n - b
                    if n < 5:
                        continue
                    print(f"{arm:14s} {split:4s} {fam:4s} op={op:24s} n={n:4d} budget_stops={b:4d} "
                          f"completed={done:4d} verified_among_completed={v}/{done} "
                          f"({pct(v, done) if done else float('nan'):5.1f}%)")


if __name__ == "__main__":
    main()
    completed_only()
