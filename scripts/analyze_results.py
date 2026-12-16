"""LASD statistics engine (EXPERIMENTAL_PROTOCOL.md §6).

Loads results/*.jsonl runs, builds paired success/cost tables, computes:
  - verified-success rates per arm x split x family (with Wilson CIs)
  - pairwise McNemar exact tests + bootstrap 95% CI of risk difference
  - Wilcoxon signed-rank on per-instance wall (jointly verified)
  - effect sizes: risk difference, odds ratio, Cohen's h, Cohen's d
  - Holm-Bonferroni across each comparison family
Outputs results/analysis_summary.json + tables/*.csv.
"""
from __future__ import annotations

import argparse
import csv
import glob
import json
import math
import os
import random
from collections import defaultdict

from scipy import stats

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOOT_N = 10000
BOOT_SEED = 987654
ALPHA = 0.05

REFERENCE_ARMS = ["direct", "repair_ladder", "ucb1", "train_selected"]


def load_runs(patterns):
    """returns {arm: {split: {pid: record}}} (test phase only).

    Arm/split are parsed from the FILENAME ({arm}__{split}[__{tag}].jsonl)
    so ablation-tagged cells do not collide with the main arm key; the
    #META line is kept for provenance.
    """
    runs = defaultdict(dict)
    meta = {}
    for pat in patterns:
        for path in sorted(glob.glob(pat)):
            base = os.path.basename(path)[:-6]  # strip .jsonl
            parts = base.split("__")
            if len(parts) >= 3:
                arm = f"{parts[0]}[{parts[2]}]"
                split = parts[1]
            elif len(parts) == 2:
                arm, split = parts
            else:
                arm, split = base, "val"
            with open(path) as f:
                for line in f:
                    if line.startswith("#META"):
                        m = json.loads(line[6:])
                        meta[(arm, split)] = m
                        continue
                    r = json.loads(line)
                    if r.get("phase") == "train":
                        continue
                    runs[arm].setdefault(split, {})[r["pid"]] = r
    return runs, meta


def wilson(k, n, z=1.959963985):
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    den = 1 + z * z / n
    ctr = (p + z * z / (2 * n)) / den
    rad = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, ctr - rad), min(1.0, ctr + rad))


def mcnemar_exact(b, c):
    """b = A ok B fail; c = A fail B ok; two-sided exact binomial."""
    n = b + c
    if n == 0:
        return 1.0
    p = stats.binomtest(min(b, c), n, 0.5, alternative="two-sided").pvalue
    return float(p)


def bootstrap_rd(pairs, n=BOOT_N, seed=BOOT_SEED):
    """pairs: list of (a_i, b_i) binary; returns rd CI + point."""
    rng = random.Random(seed)
    m = len(pairs)
    if m == 0:
        return (0.0, 0.0, 0.0)
    a_sum = sum(p[0] for p in pairs)
    b_sum = sum(p[1] for p in pairs)
    rd = (a_sum - b_sum) / m
    lows, highs = [], []
    for _ in range(n):
        s = 0
        for _ in range(m):
            i = rng.randrange(m)
            s += pairs[i][0] - pairs[i][1]
        lows.append(s / m)
    lows.sort()
    lo = lows[int(0.025 * n)]
    hi = lows[int(0.975 * n)]
    return (rd, lo, hi)


def cohens_h(p1, p2):
    def f(p):
        return 2 * math.asin(math.sqrt(p))
    return f(p1) - f(p2)


def cohens_d(x, y):
    nx, ny = len(x), len(y)
    if nx < 2 or ny < 2:
        return float("nan")
    vx = sum((v - sum(x) / nx) ** 2 for v in x) / (nx - 1)
    vy = sum((v - sum(y) / ny) ** 2 for v in y) / (ny - 1)
    sp = math.sqrt(((nx - 1) * vx + (ny - 1) * vy) / (nx + ny - 2))
    if sp == 0:
        return float("nan")
    return (sum(x) / nx - sum(y) / ny) / sp


def odds_ratio(b, c):
    # Haldane-Anscombe correction
    return ((b + 0.5) / (c + 0.5)) if (b + c) > 0 else float("nan")


def holm(pvals):
    """pvals: dict key->p; returns dict key->adjusted."""
    items = sorted(pvals.items(), key=lambda kv: kv[1])
    m = len(items)
    out = {}
    running = 0.0
    for i, (k, p) in enumerate(items):
        adj = min(1.0, (m - i) * p)
        running = max(running, adj)
        out[k] = running
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--patterns", nargs="+",
                    default=[os.path.join(ROOT, "results", "sweeps", "*__val.jsonl"),
                             os.path.join(ROOT, "results", "sweeps", "*__iid.jsonl"),
                             os.path.join(ROOT, "results", "sweeps", "*__ood.jsonl"),
                             os.path.join(ROOT, "results", "sweeps", "*__stress.jsonl")])
    ap.add_argument("--out", default=os.path.join(ROOT, "results",
                                                  "analysis_summary.json"))
    args = ap.parse_args()

    runs, meta = load_runs(args.patterns)

    # retrospective oracle: per-instance min-cost successful op from the
    # op-level audit (protocol section 3, arm 14) -- labeled, not deployable
    op_audit = os.path.join(ROOT, "results", "op_audit.jsonl")
    if os.path.exists(op_audit):
        best = {}
        with open(op_audit) as f:
            for line in f:
                d = json.loads(line)
                pid = d.get("pid")
                ok = bool(d.get("verified") or d.get("status") == "verified")
                wl = float(d.get("wall_s", d.get("wall", 0.0)) or 0.0)
                cur = best.get(pid)
                if cur is None:
                    best[pid] = (ok, wl if ok else float("inf"))
                elif ok and (not cur[0] or wl < cur[1]):
                    best[pid] = (ok, wl)
        recs = {}
        fams = {}
        # need family per pid from any existing val run
        for arm in runs:
            for pid, r in runs[arm].get("val", {}).items():
                fams[pid] = r.get("family")
        for pid, (ok, wl) in best.items():
            recs[pid] = {"pid": pid, "family": fams.get(pid, "?"),
                         "status": "verified" if ok else "rejected",
                         "wall_s": (wl if ok else 0.0), "phase": "test",
                         "policy": "oracle_retro"}
        if recs:
            runs["oracle_retro"]["val"] = recs

    arms = sorted(runs)
    splits = sorted({s for a in arms for s in runs[a]})
    print(f"arms: {arms}\nsplits: {splits}")

    # ---------- rates ----------
    rates = {}
    for arm in arms:
        for split in splits:
            recs = runs[arm].get(split, {})
            if not recs:
                continue
            by_fam = defaultdict(list)
            for r in recs.values():
                by_fam[r["family"]].append(r)
            entry = {}
            for fam, rows in list(by_fam.items()) + [("all", list(recs.values()))]:
                k = sum(1 for r in rows if r["status"] == "verified")
                n = len(rows)
                entry[fam] = {"k": k, "n": n, "rate": k / n if n else 0.0,
                              "ci95": wilson(k, n)}
            rates.setdefault(arm, {})[split] = entry

    # ---------- paired comparisons vs references ----------
    comparisons = {}
    for split in splits:
        ref_ps = [a for a in REFERENCE_ARMS if a in runs and split in runs[a]]
        test_ps = [a for a in arms if a not in ref_ps and split in runs[a]]
        pv_family = defaultdict(dict)
        for arm in test_ps:
            for ref in ref_ps:
                A = runs[arm][split]
                B = runs[ref][split]
                common = sorted(set(A) & set(B))
                if len(common) < 30:
                    continue
                pairs = [(1 if A[p]["status"] == "verified" else 0,
                          1 if B[p]["status"] == "verified" else 0)
                         for p in common]
                b = sum(1 for a, bb in pairs if a == 1 and bb == 0)
                c = sum(1 for a, bb in pairs if a == 0 and bb == 1)
                p_mcn = mcnemar_exact(b, c)
                rd, lo, hi = bootstrap_rd(pairs)
                p1 = sum(p[0] for p in pairs) / len(pairs)
                p2 = sum(p[1] for p in pairs) / len(pairs)
                # cost: wall on jointly verified
                wa = [A[p]["wall_s"] for p in common
                      if A[p]["status"] == "verified" and B[p]["status"] == "verified"]
                wb = [B[p]["wall_s"] for p in common
                      if A[p]["status"] == "verified" and B[p]["status"] == "verified"]
                if len(wa) >= 10:
                    try:
                        w_p = float(stats.wilcoxon(wa, wb).pvalue)
                    except ValueError:
                        w_p = 1.0
                    w_d = cohens_d(wa, wb)
                else:
                    w_p, w_d = float("nan"), float("nan")
                key = f"{split}:{arm}_vs_{ref}"
                comparisons[key] = {
                    "n": len(common), "mcnemar_p": p_mcn,
                    "risk_diff": rd, "rd_ci95": [lo, hi],
                    "b_only_arm": b, "b_only_ref": c,
                    "odds_ratio": odds_ratio(b, c),
                    "cohens_h": cohens_h(p1, p2),
                    "rate_arm": p1, "rate_ref": p2,
                    "wilcoxon_wall_p": w_p, "cohens_d_wall": w_d,
                    "n_joint_verified": len(wa),
                }
                pv_family["mcnemar"][key] = p_mcn
                if not math.isnan(w_p):
                    pv_family["wilcoxon"][key] = w_p
        # Holm per metric per split
        adj = {}
        for metric, d in pv_family.items():
            for k, v in holm(d).items():
                adj[f"{metric}:{k}"] = v
        for k, v in comparisons.items():
            if k.startswith(f"{split}:"):
                v["mcnemar_holm"] = adj.get(f"mcnemar:{k}")
                v["wilcoxon_holm"] = adj.get(f"wilcoxon:{k}")

    summary = {"rates": rates, "comparisons": comparisons,
               "meta": {f"{a}/{s}": m for (a, s), m in meta.items()},
               "bootstrap": {"n": BOOT_N, "seed": BOOT_SEED},
               "alpha": ALPHA}
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, "w") as f:
        json.dump(summary, f, indent=1, sort_keys=True)

    # ---------- CSV tables ----------
    tdir = os.path.join(ROOT, "tables")
    os.makedirs(tdir, exist_ok=True)
    with open(os.path.join(tdir, "success_rates.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["arm", "split", "family", "k", "n", "rate", "ci_lo", "ci_hi"])
        for arm in sorted(rates):
            for split in sorted(rates[arm]):
                for fam in sorted(rates[arm][split]):
                    e = rates[arm][split][fam]
                    w.writerow([arm, split, fam, e["k"], e["n"],
                                f"{e['rate']:.4f}", f"{e['ci95'][0]:.4f}",
                                f"{e['ci95'][1]:.4f}"])
    with open(os.path.join(tdir, "paired_comparisons.csv"), "w", newline="") as f:
        cols = ["key", "n", "rate_arm", "rate_ref", "risk_diff", "rd_ci_lo",
                "rd_ci_hi", "mcnemar_p", "mcnemar_holm", "odds_ratio",
                "cohens_h", "b_only_arm", "b_only_ref", "wilcoxon_wall_p",
                "wilcoxon_holm", "cohens_d_wall", "n_joint_verified"]
        w = csv.writer(f)
        w.writerow(cols)
        for k in sorted(comparisons):
            v = comparisons[k]
            w.writerow([k, v["n"], f"{v['rate_arm']:.4f}", f"{v['rate_ref']:.4f}",
                        f"{v['risk_diff']:.4f}", f"{v['rd_ci95'][0]:.4f}",
                        f"{v['rd_ci95'][1]:.4f}", f"{v['mcnemar_p']:.2e}",
                        f"{(v.get('mcnemar_holm') or float('nan')):.2e}",
                        f"{v['odds_ratio']:.3f}", f"{v['cohens_h']:.3f}",
                        v["b_only_arm"], v["b_only_ref"],
                        f"{v['wilcoxon_wall_p']:.2e}",
                        f"{(v.get('wilcoxon_holm') or float('nan')):.2e}",
                        f"{v['cohens_d_wall']:.3f}", v["n_joint_verified"]])
    print(f"wrote {args.out} and tables/*.csv")
    # quick console digest
    for split in splits:
        print(f"\n== {split} ==")
        for arm in sorted(rates):
            if split in rates[arm] and "all" in rates[arm][split]:
                e = rates[arm][split]["all"]
                print(f"  {arm:16s} {e['k']:5d}/{e['n']:5d} = {e['rate']:.3f}")


if __name__ == "__main__":
    main()
