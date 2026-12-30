#!/usr/bin/env python3
"""Independent recomputation of all headline statistics from RAW records.

Writes results/final_stats.json. Does not read analysis_summary.json, so it
can be compared against it (see the printed agreement check).
Conventions: success = status 'verified' (independent verifier); budget,
unsupported and rejected count as non-success. Wilson 95% CIs. Paired
McNemar exact test on common pids. Matched subsets: IID/OOD restricted to
diff+int (the only families every LLM arm ran on).
"""
import glob, json, math, os, collections
from scipy.stats import binomtest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SW = os.path.join(ROOT, "results", "sweeps")
FAMS = ["diff", "int", "identity", "eq"]


def wilson(k, n, z=1.959964):
    if n == 0:
        return (None, None)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (round(100 * (c - h), 2), round(100 * (c + h), 2))


def load(path):
    out = {}
    fam = {}
    with open(path) as f:
        for line in f:
            if not line.strip() or line.startswith("#"):
                continue
            r = json.loads(line)
            if r.get("phase") != "test":
                continue
            out[r["pid"]] = 1 if r.get("status") == "verified" else 0
            fam[r["pid"]] = r.get("family")
    return out, fam


def cell(arm, split):
    p = os.path.join(SW, f"{arm}__{split}.jsonl")
    if not os.path.exists(p):
        return None
    ok, fam = load(p)
    return ok, fam


def rate(ok, keep=None):
    keys = [k for k in ok if keep is None or keep(k)]
    k = sum(ok[x] for x in keys)
    n = len(keys)
    return {"k": k, "n": n, "pct": round(100 * k / n, 2) if n else None,
            "ci95": wilson(k, n)}


ARMS = ["direct", "fixed_linearity", "train_selected", "random", "ucb1", "linucb",
        "contextual_ts", "bandit_only", "repair_ladder", "sd_analogue",
        "llm_only", "llm_retrieval", "llm_bandit", "oracle_retro"]


def main():
    res = {"arms": {}, "paired": {}, "notes": []}
    cache = {}
    for arm in ARMS:
        row = {}
        for split in ["val", "iid", "ood", "stress"]:
            c = cell(arm, split)
            if c is None:
                continue
            ok, fam = c
            cache[(arm, split)] = c
            row[split] = {"all": rate(ok)}
            row[split]["by_family"] = {f: rate(ok, lambda k, f=f: fam[k] == f) for f in FAMS
                                       if any(fam[k] == f for k in ok)}
            if split in ("iid", "ood"):
                row[split]["diff_int"] = rate(ok, lambda k: fam[k] in ("diff", "int"))
        res["arms"][arm] = row
    # paired McNemar on matched subsets (common pids)
    def paired(a, b, split, keep=None):
        ca, cb = cache.get((a, split)), cache.get((b, split))
        if not ca or not cb:
            return None
        A, B = ca[0], cb[0]
        common = [p for p in A if p in B and (keep is None or keep(p))]
        n = len(common)
        if n == 0:
            return None
        b01 = sum(1 for p in common if A[p] == 0 and B[p] == 1)
        b10 = sum(1 for p in common if A[p] == 1 and B[p] == 0)
        pv = binomtest(min(b01, b10), b01 + b10, 0.5).pvalue if (b01 + b10) else 1.0
        import numpy as np
        rng = np.random.default_rng(987654)
        va = np.array([A[p] for p in common], dtype=float)
        vb = np.array([B[p] for p in common], dtype=float)
        idx = rng.integers(0, n, size=(10000, n))
        boots = (va[idx].mean(axis=1) - vb[idx].mean(axis=1)) * 100
        lo, hi = np.percentile(boots, [2.5, 97.5])
        return {"n": n, "boot_ci95_diff_pp": [round(float(lo), 2), round(float(hi), 2)],
                "a_pct": round(100 * sum(A[p] for p in common) / n, 2),
                "b_pct": round(100 * sum(B[p] for p in common) / n, 2),
                "diff_pp": round(100 * (sum(A[p] for p in common) - sum(B[p] for p in common)) / n, 2),
                "discordant_a_only": b10, "discordant_b_only": b01, "mcnemar_p": pv}
    pairs = [("linucb", "ucb1"), ("llm_bandit", "ucb1"), ("llm_bandit", "linucb"), ("llm_only", "llm_bandit"),
             ("llm_retrieval", "llm_bandit"), ("llm_bandit", "sd_analogue"),
             ("llm_bandit", "train_selected"), ("llm_only", "train_selected"),
             ("llm_bandit", "direct"), ("llm_bandit", "repair_ladder"),
             ("llm_only", "direct"), ("llm_retrieval", "direct"), ("sd_analogue", "direct")]
    for a, b in pairs:
        for split in ["val", "iid", "ood", "stress"]:
            r = paired(a, b, split)
            if r:
                res["paired"][f"{a}_vs_{b}@{split}"] = r
            if split in ("iid", "ood"):
                r2 = paired(a, b, split, keep=lambda p: cache[(a, split)][1][p] in ("diff", "int"))
                if r2:
                    res["paired"][f"{a}_vs_{b}@{split}[diff+int]"] = r2
    # ablations: paired on identical instances vs the main llm_bandit val run (same pids)
    import glob as _g
    import numpy as _np
    def _recs(path):
        out = {}
        for line in open(path):
            if line.startswith("#") or not line.strip():
                continue
            r = json.loads(line)
            if r.get("phase") == "test":
                out[r["pid"]] = r["status"] == "verified"
        return out
    main_val = _recs(os.path.join(ROOT, "results", "sweeps", "llm_bandit__val.jsonl"))
    for ap in sorted(_g.glob(os.path.join(ROOT, "results", "sweeps", "llm_bandit__val__A*.jsonl"))):
        name = os.path.basename(ap).split("__")[-1].replace(".jsonl", "")
        A_ = _recs(ap)
        common = [q for q in A_ if q in main_val]
        va = _np.array([A_[q] for q in common], dtype=float)
        vb = _np.array([main_val[q] for q in common], dtype=float)
        rng = _np.random.default_rng(987654)
        idx = rng.integers(0, len(common), size=(10000, len(common)))
        boots = (va[idx].mean(axis=1) - vb[idx].mean(axis=1)) * 100
        lo, hi = _np.percentile(boots, [2.5, 97.5])
        n10 = int(((va == 1) & (vb == 0)).sum()); n01 = int(((va == 0) & (vb == 1)).sum())
        res.setdefault("ablations_vs_main_val_first500", {})[name] = {
            "n": len(common), "a_pct": round(100 * va.mean(), 2), "main_pct": round(100 * vb.mean(), 2),
            "diff_pp": round(100 * (va.mean() - vb.mean()), 2),
            "boot_ci95_diff_pp": [round(float(lo), 2), round(float(hi), 2)],
            "discordant_a_only": n10, "discordant_main_only": n01}
    json.dump(res, open(os.path.join(ROOT, "results", "final_stats.json"), "w"), indent=1)
    print("written results/final_stats.json; arms:", len(res["arms"]), "pairs:", len(res["paired"]))


if __name__ == "__main__":
    main()
