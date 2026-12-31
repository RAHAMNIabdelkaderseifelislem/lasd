# NOTE (manuscript figure numbering, checked against jair_submission/body.tex
# on 30 Dec 2026): LaTeX numbers figures by first appearance, so the printed
# numbers are: Fig1=fig00_architecture (scripts/make_architecture_figure.py),
# Fig2=fig02_success_by_family, Fig3=fig01_success_rates, Fig4=fig04_paired_forest,
# Fig5=fig03_status_stack, Fig6=fig05_cost_pareto, Fig7=fig10_op_complementarity,
# Fig8=fig06_learning_curves, Fig9=fig07_cumulative_regret.
# fig08, fig09, fig11, fig12 are generated here but are not in the manuscript.
# Captions live in jair_submission/body.tex; change both together.
#!/usr/bin/env python3
"""Programmatic figures for the LASD manuscript (>= 10).

Reads completed sweep cells (results/sweeps/*.summary.json present),
results/analysis_summary.json, results/verifier_audit.json,
results/op_audit_summary.json, and prequential/ablation outputs.

Each figure writes figures/figNN_<name>.png (300 dpi). Missing inputs are
skipped with a message (never fabricated).
"""
from __future__ import annotations

import glob
import json
import os
import sys
from collections import defaultdict

import os as _os
_os.environ.setdefault("MPLCONFIGDIR", "/tmp/mplcache")
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np  # noqa: E402

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SWEEPS = os.path.join(_ROOT, "results", "sweeps")
FIGS = os.path.join(_ROOT, "figures")
os.makedirs(FIGS, exist_ok=True)

plt.rcParams.update({
    "font.size": 9, "axes.titlesize": 10, "axes.labelsize": 9,
    "legend.fontsize": 8, "figure.dpi": 120, "savefig.dpi": 300,
    "axes.spines.top": False, "axes.spines.right": False,
})

ARMS_ORDER = ["direct", "fixed_linearity", "train_selected", "random",
              "ucb1", "linucb", "contextual_ts", "bandit_only",
              "repair_ladder", "llm_only", "llm_retrieval", "llm_bandit",
              "sd_analogue"]
COLORS = plt.cm.tab20(np.linspace(0, 1, 20))


def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return 0.0, 0.0, 0.0
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    m = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5)
    return p, max(0.0, (c - m) / d), min(1.0, (c + m) / d)


def completed_cells():
    """{arm: {split: records}} for cells with a summary file."""
    out = defaultdict(dict)
    for path in sorted(glob.glob(os.path.join(SWEEPS, "*__*.jsonl"))):
        if not os.path.exists(path + ".summary.json"):
            continue
        base = os.path.basename(path)[:-6]
        arm, split = base.split("__", 1)
        recs = []
        with open(path) as f:
            for line in f:
                if line.startswith("#META"):
                    continue
                try:
                    recs.append(json.loads(line))
                except json.JSONDecodeError:
                    pass
        recs = [r for r in recs if r.get("phase") == "test"]
        if recs:
            out[arm][split] = recs
    return out


def success_rate(recs, supported_only=False):
    pool = [r for r in recs if (r.get("supported", True) or not supported_only)]
    if not pool:
        return 0.0, 0, 0
    k = sum(1 for r in pool if r.get("status") == "verified")
    return k / len(pool), k, len(pool)


def fig01_success_rates(cells):
    splits = ["val", "iid", "ood", "stress"]
    arms = [a for a in ARMS_ORDER if any(s in cells.get(a, {}) for s in splits)]
    if not arms:
        print("fig01: no cells"); return
    fig, axes = plt.subplots(1, len(splits), figsize=(11, 3.2), sharey=True)
    for ax, split in zip(axes, splits):
        xs, ys, los, his, cols = [], [], [], [], []
        for i, arm in enumerate(arms):
            if split not in cells.get(arm, {}):
                continue
            p, k, n = success_rate(cells[arm][split])
            _, lo, hi = wilson(k, n)
            xs.append(i); ys.append(p)
            los.append(max(0.0, p - lo)); his.append(max(0.0, hi - p))
            cols.append(COLORS[ARMS_ORDER.index(arm) % 20])
        ax.bar(xs, ys, color=cols, width=0.75)
        ax.errorbar(xs, ys, yerr=[los, his], fmt="none", ecolor="black",
                    elinewidth=0.7, capsize=2)
        ax.set_title(split)
        ax.set_xticks(range(len(arms)))
        ax.set_xticklabels(arms, rotation=75, ha="right", fontsize=7)
        ax.set_ylim(0, 1.05)
    axes[0].set_ylabel("verified-success rate")
    fig.suptitle("Verified success per arm and split (Wilson 95% CI)",
                 fontsize=10)
    fig.tight_layout()
    fig.savefig(os.path.join(FIGS, "fig01_success_rates.png"))
    plt.close(fig)
    print("fig01 written")


def fig02_success_by_family(cells):
    fams = ["diff", "int", "identity", "eq"]
    arms = [a for a in ARMS_ORDER if "val" in cells.get(a, {})]
    if not arms:
        print("fig02: no cells"); return
    # small multiples: one panel per family, arms on the x-axis (no overlapping bars or legend)
    fig, axes = plt.subplots(1, len(fams), figsize=(9.5, 3.8), sharey=True)
    for k, fam in enumerate(fams):
        ax = axes[k]
        for j, arm in enumerate(arms):
            recs = [r for r in cells[arm]["val"] if r.get("family") == fam]
            rate = success_rate(recs)[0]
            ax.bar(j, rate, 0.8, color=COLORS[j % 20])
        ax.set_xticks(range(len(arms)))
        ax.set_xticklabels(arms, rotation=90, fontsize=6)
        ax.set_title(fam, fontsize=9)
        ax.set_ylim(0, 1.05)
    axes[0].set_ylabel("verified-success rate")
    fig.suptitle("Per-family verified success on validation (per arm)", fontsize=10)
    fig.tight_layout()
    fig.savefig(os.path.join(FIGS, "fig02_success_by_family.png"))
    plt.close(fig)
    print("fig02 written")


def fig03_status_stack(cells):
    statuses = ["verified", "rejected", "unsupported", "budget",
                "abstain", "error"]
    arms = [a for a in ARMS_ORDER if "val" in cells.get(a, {})]
    if not arms:
        print("fig03: no cells"); return
    fig, ax = plt.subplots(figsize=(8.5, 3.4))
    bottom = np.zeros(len(arms))
    cmap = {"verified": "#2ca02c", "rejected": "#d62728",
            "unsupported": "#7f7f7f", "budget": "#ff7f0e",
            "abstain": "#9467bd", "error": "#111111"}
    for st in statuses:
        vals = []
        for arm in arms:
            recs = cells[arm]["val"]
            vals.append(sum(1 for r in recs if r.get("status") == st) / len(recs))
        ax.bar(arms, vals, bottom=bottom, label=st, color=cmap[st],
               edgecolor="white", linewidth=0.4)
        bottom += np.array(vals)
    ax.set_ylabel("fraction of instances"); ax.set_ylim(0, 1)
    ax.set_title("Outcome status distribution (val)")
    ax.legend(ncol=6, frameon=False, fontsize=7)
    plt.setp(ax.get_xticklabels(), rotation=75, ha="right", fontsize=7)
    fig.tight_layout()
    fig.savefig(os.path.join(FIGS, "fig03_status_stack.png"))
    plt.close(fig)
    print("fig03 written")


def fig04_paired_forest():
    path = os.path.join(_ROOT, "results", "analysis_summary.json")
    if not os.path.exists(path):
        print("fig04: analysis_summary missing"); return
    A = json.load(open(path))
    comp = A.get("comparisons", {})
    if not comp:
        print("fig04: no comparisons"); return
    # schema: key = "{split}:{arm}_vs_{ref}"; fields risk_diff, rd_ci95,
    # mcnemar_holm, rate_arm, rate_ref
    rows = []
    for key, v in comp.items():
        if not key.startswith("val:"):
            continue
        if "oracle_retro" in key:
            continue
        label = key.split(":", 1)[1].replace("_vs_", " vs ")
        rows.append((label, v))
    rows.sort(key=lambda kv: -abs(kv[1].get("risk_diff", 0.0)))
    rows = rows[:24]
    if not rows:
        print("fig04: no val comparisons"); return
    fig, ax = plt.subplots(figsize=(7.5, 0.30 * len(rows) + 1.6))
    ys = np.arange(len(rows))[::-1]
    for y, (label, v) in zip(ys, rows):
        rd = v["risk_diff"]
        lo, hi = v["rd_ci95"]
        ax.plot([lo, hi], [y, y], color="black", lw=1.2)
        ax.plot([rd], [y], "o", color="#1f77b4", ms=5)
        ph = v.get("mcnemar_holm")
        ax.text(1.02, y, f"p={ph:.3g}" if ph is not None else "",
                va="center", fontsize=7, transform=ax.get_yaxis_transform())
    ax.axvline(0, color="grey", ls="--", lw=0.8)
    ax.set_yticks(ys)
    ax.set_yticklabels([label for label, _ in rows], fontsize=7)
    ax.set_xlabel("risk difference in verified success (95% bootstrap CI)")
    ax.set_title("Paired comparisons vs reference arms (val)")
    fig.tight_layout()
    fig.savefig(os.path.join(FIGS, "fig04_paired_forest.png"))
    plt.close(fig)
    print("fig04 written")


def fig05_cost_pareto(cells):
    """Manuscript Figure 6. x = median wall time over verified validation
    episodes (log scale; the same statistic as Table 7), y = verified-success
    rate on validation. The nine non-LLM arms sit at 0.02-0.03 s, so their
    labels are listed in a column with leader lines instead of being placed
    on the points."""
    arms = [a for a in ARMS_ORDER if "val" in cells.get(a, {})]
    if not arms:
        print("fig05: no cells"); return
    pts = {}
    for arm in arms:
        recs = cells[arm]["val"]
        p, _, _ = success_rate(recs)
        walls = [float(r["wall_s"]) for r in recs
                 if r.get("status") == "verified" and r.get("wall_s") not in (None, "")]
        pts[arm] = (float(np.median(walls)), 100.0 * p)
    llm = [a for a in arms if a.startswith("llm_") or a == "sd_analogue"]
    non = [a for a in arms if a not in llm]
    fig, ax = plt.subplots(figsize=(6.6, 4.4))
    ax.set_xscale("log")
    for i, arm in enumerate(llm):
        x, y = pts[arm]
        ax.scatter(x, y, s=46, color=COLORS[(i + 12) % 20], zorder=3)
        ax.annotate(arm, (x, y), textcoords="offset points", xytext=(6, 4), fontsize=8)
    # non-LLM arms: group identical rounded success rates, one label row per group
    groups = {}
    for arm in non:
        groups.setdefault(round(pts[arm][1], 2), []).append(arm)
    rows = sorted(groups.items(), key=lambda kv: -kv[0])
    label_x = 0.075
    for j, (y, members) in enumerate(rows):
        x = float(np.median([pts[a][0] for a in members]))
        ly = 102.2 - 3.6 * j
        ax.scatter([pts[a][0] for a in members], [y] * len(members), s=46,
                   color=[COLORS[arms.index(a) % 20] for a in members], zorder=3)
        ax.plot([x, label_x], [y, ly], color="0.6", lw=0.6, zorder=2)
        ax.text(label_x * 1.06, ly, ", ".join(members) + f"  ({y:.2f}%)",
                fontsize=7.5, va="center")
    ax.set_xlim(0.012, 60)
    ax.set_ylim(55, 104)
    ax.set_xticks([0.01, 0.1, 1, 10])
    ax.set_xticklabels(["0.01", "0.1", "1", "10"])
    ax.set_xlabel("median wall time over verified validation episodes (s, log scale)")
    ax.set_ylabel("verified-success rate, validation (%)")
    ax.set_title("Success–cost view (validation split)")
    fig.tight_layout()
    fig.savefig(os.path.join(FIGS, "fig05_cost_pareto.png"))
    plt.close(fig)
    print("fig05 written")


def fig06_learning_curves():
    path = os.path.join(SWEEPS, "prequential__adaptive.jsonl")
    alt = glob.glob(os.path.join(SWEEPS, "*__prequential.jsonl"))
    if not alt:
        print("fig06: prequential cells missing"); return
    fig, ax = plt.subplots(figsize=(7.5, 3.6))
    for path in alt:
        if not os.path.exists(path + ".summary.json"):
            continue
        arm = os.path.basename(path).split("__")[0]
        recs = []
        with open(path) as f:
            for line in f:
                if line.startswith("#META"):
                    continue
                try:
                    r = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if r.get("phase") == "test":
                    recs.append(r)
        if not recs:
            continue
        B = 10
        size = max(1, len(recs) // B)
        rates = []
        for b in range(B):
            chunk = recs[b * size:(b + 1) * size]
            if chunk:
                rates.append(success_rate(chunk)[0])
        ax.plot(range(1, len(rates) + 1), rates, marker="o", ms=3, label=arm)
    ax.set_xlabel("prequential block (chronological)")
    ax.set_ylabel("verified-success rate")
    ax.set_title("Block-wise performance on the prequential stream")
    ax.legend(ncol=3, frameon=False)
    fig.tight_layout()
    fig.savefig(os.path.join(FIGS, "fig06_learning_curves.png"))
    plt.close(fig)
    print("fig06 written")


def fig07_cumulative_regret():
    alt = glob.glob(os.path.join(SWEEPS, "*__prequential.jsonl"))
    if not alt:
        print("fig07: prequential cells missing"); return
    fig, ax = plt.subplots(figsize=(7.5, 3.6))
    for path in alt:
        if not os.path.exists(path + ".summary.json"):
            continue
        arm = os.path.basename(path).split("__")[0]
        recs = []
        with open(path) as f:
            for line in f:
                if line.startswith("#META"):
                    continue
                try:
                    r = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if r.get("phase") == "test":
                    recs.append(r)
        if not recs:
            continue
        # cumulative regret vs per-instance best-arm oracle proxy:
        # regret_t = 1 - verified_t (0-1 loss); cumulative sum, normalized
        loss = np.cumsum([0.0 if r.get("status") == "verified" else 1.0
                          for r in recs])
        ax.plot(loss / np.arange(1, len(loss) + 1), label=arm, lw=1.4)
    ax.set_xlabel("instances seen (chronological)")
    ax.set_ylabel("cumulative 0-1 loss / t")
    ax.set_title("Prequential cumulative 0-1 loss (1 - verified; lower is better)")
    ax.legend(ncol=3, frameon=False)
    fig.tight_layout()
    fig.savefig(os.path.join(FIGS, "fig07_cumulative_regret.png"))
    plt.close(fig)
    print("fig07 written")


def fig08_ablations():
    cells = completed_cells()
    base = cells.get("llm_bandit", {}).get("val")
    abl = {k: v for k, v in cells.items() if k.startswith("A")}
    # ablation cells stored as arm llm_bandit with tag -> completed_cells
    # parses arm as 'llm_bandit' only for exact names; tags appear as
    # 'llm_bandit__A1_no_verify' style if named that way. Also check
    # dedicated files:
    tagged = {}
    for path in glob.glob(os.path.join(SWEEPS, "*__val__*.jsonl")):
        if os.path.exists(path + ".summary.json"):
            name = os.path.basename(path)[:-6]
            tagged[name] = path
    if base is None and not tagged:
        print("fig08: ablation cells missing"); return
    labels, rates = [], []
    if base is not None:
        labels.append("full (llm_bandit)")
        rates.append(success_rate(base)[0])
    for name in sorted(tagged):
        recs = []
        with open(tagged[name]) as f:
            for line in f:
                if line.startswith("#META"):
                    continue
                try:
                    r = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if r.get("phase") == "test":
                    recs.append(r)
        if recs:
            labels.append(name.split("__")[-1])
            rates.append(success_rate(recs)[0])
    fig, ax = plt.subplots(figsize=(6.5, 3.4))
    ax.bar(range(len(rates)), rates,
           color=["#2ca02c"] + ["#d62728"] * (len(rates) - 1))
    ax.set_xticks(range(len(rates)))
    ax.set_xticklabels(labels, rotation=40, ha="right", fontsize=7)
    ax.set_ylabel("verified-success rate (val, n=500)")
    ax.set_title("Ablations vs full system")
    ax.set_ylim(0, 1.05)
    fig.tight_layout()
    fig.savefig(os.path.join(FIGS, "fig08_ablations.png"))
    plt.close(fig)
    print("fig08 written")


def fig09_verifier_audit():
    path = os.path.join(_ROOT, "results", "verifier_audit.json")
    if not os.path.exists(path):
        print("fig09: verifier audit missing"); return
    A = json.load(open(path))
    fams = sorted(A["families"])
    fig, ax = plt.subplots(figsize=(6.0, 3.2))
    x = np.arange(len(fams))
    for j, key in enumerate(["false_accept_rate", "false_reject_rate"]):
        rates, los, his = [], [], []
        for fam in fams:
            f = A["families"][fam]
            k = f["false_accepts"] if key.startswith("false_a") else f["false_rejects"]
            n = f["n_corrupt"] if key.startswith("false_a") else f["n_valid"]
            p, lo, hi = wilson(k, n)
            rates.append(p)
            los.append(max(0.0, p - lo)); his.append(max(0.0, hi - p))
        ax.bar(x + (j - 0.5) * 0.35, rates, 0.35,
               label=key.replace("_", " "),
               color=["#d62728", "#1f77b4"][j])
        ax.errorbar(x + (j - 0.5) * 0.35, rates, yerr=[los, his],
                    fmt="none", ecolor="black", elinewidth=0.7, capsize=2)
    ax.set_xticks(x); ax.set_xticklabels(fams)
    ax.set_ylabel("rate (Wilson 95% CI)")
    ax.set_title("Verifier false-accept / false-reject audit (n=200/family)")
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(os.path.join(FIGS, "fig09_verifier_audit.png"))
    plt.close(fig)
    print("fig09 written")


def fig10_op_complementarity():
    path = os.path.join(_ROOT, "results", "op_audit_summary.json")
    if not os.path.exists(path):
        print("fig10: op audit missing"); return
    A = json.load(open(path))
    fams = sorted(A.get("families", {}))
    if not fams:
        print("fig10: no families"); return
    # 2x2 layout with staggered label offsets so operator names do not collide
    fig, axes = plt.subplots(2, 2, figsize=(7.2, 5.6), sharey=True)
    axes = list(axes.ravel())
    for ax, fam in zip(axes, fams):
        per = A["families"][fam].get("per_op", {})
        for i, (op, st) in enumerate(sorted(per.items(), key=lambda t: t[1]["n"])):
            ax.scatter(st["n"], st["rate"], s=30)
            dy = 6 if (i % 2 == 0 or st["rate"] < 0.6) else -14
            label = op.replace("_", " ")
            if len(label) > 14:
                label = label.replace(" ", "\n", 1)
            ax.annotate(label, (st["n"], st["rate"]),
                        fontsize=6, textcoords="offset points",
                        xytext=(4, dy), ha="left")
        ax.set_title(fam, fontsize=9)
        ax.set_xlabel("applicable samples (n)", fontsize=8)
        ax.set_ylim(0.45, 1.12)
    axes[0].set_ylabel("op success rate")
    axes[2].set_ylabel("op success rate")
    fig.suptitle("Operator coverage vs success (val audit)", fontsize=10)
    fig.tight_layout()
    fig.savefig(os.path.join(FIGS, "fig10_op_complementarity.png"))
    plt.close(fig)
    print("fig10 written")


def fig11_llm_latency_tokens():
    cells = completed_cells()
    llm_arms = [a for a in ("llm_only", "llm_retrieval", "llm_bandit",
                            "sd_analogue") if "val" in cells.get(a, {})]
    if not llm_arms:
        print("fig11: llm cells missing"); return
    fig, axes = plt.subplots(1, 2, figsize=(7.8, 3.2))
    for i, arm in enumerate(llm_arms):
        walls = [r.get("wall_s", 0.0) for r in cells[arm]["val"]]
        toks = [r.get("llm_tokens", 0)
                for r in cells[arm]["val"] if r.get("llm_tokens")]
        axes[0].hist(walls, bins=30, histtype="step", lw=1.2,
                     color=COLORS[i % 20], label=arm)
        if toks:
            axes[1].hist(toks, bins=30, histtype="step", lw=1.2,
                         color=COLORS[i % 20], label=arm)
    axes[0].set_xlabel("episode wall (s)"); axes[0].set_ylabel("count")
    axes[0].set_title("LLM arm episode latency (val)")
    axes[1].set_xlabel("LLM tokens (out)"); axes[1].set_title("token use")
    axes[0].legend(frameon=False); axes[1].legend(frameon=False)
    fig.tight_layout()
    fig.savefig(os.path.join(FIGS, "fig11_llm_latency_tokens.png"))
    plt.close(fig)
    print("fig11 written")


def fig12_retention():
    path = os.path.join(_ROOT, "results", "retention.json")
    if not os.path.exists(path):
        print("fig12: retention results missing"); return
    A = json.load(open(path))
    configs = sorted(A.get("configs", {}))
    fig, ax = plt.subplots(figsize=(6.0, 3.2))
    x = np.arange(len(configs))
    pre = [A["configs"][c].get("pre_probe", float("nan")) for c in configs]
    post = [A["configs"][c].get("post_probe", float("nan")) for c in configs]
    ax.bar(x - 0.18, pre, 0.36, label="before stream", color="#1f77b4")
    ax.bar(x + 0.18, post, 0.36, label="after revisit probe", color="#ff7f0e")
    ax.set_xticks(x); ax.set_xticklabels(configs)
    ax.set_ylabel("success on revisit probe")
    ax.set_title("Retention across memory configurations")
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(os.path.join(FIGS, "fig12_retention.png"))
    plt.close(fig)
    print("fig12 written")


def main():
    cells = completed_cells()
    print(f"completed cells: {sum(len(v) for v in cells.values())}")
    fig01_success_rates(cells)
    fig02_success_by_family(cells)
    fig03_status_stack(cells)
    fig04_paired_forest()
    fig05_cost_pareto(cells)
    fig06_learning_curves()
    fig07_cumulative_regret()
    fig08_ablations()
    fig09_verifier_audit()
    fig10_op_complementarity()
    fig11_llm_latency_tokens()
    fig12_retention()
    pngs = sorted(glob.glob(os.path.join(FIGS, "fig*.png")))
    print(f"total figures present: {len(pngs)}")


if __name__ == "__main__":
    main()
