#!/usr/bin/env python3
"""Fill <!--TABLE:id--> markers in the manuscript draft with live results.

Repeatable: re-run after each analysis update; markers whose data is
not yet available are replaced with an honest "not yet recorded" note.

Usage:  python3 scripts/fill_manuscript.py
Reads :  results/analysis_summary.json, results/verifier_audit.json,
         results/sweeps/*.jsonl (statuses), results/retention.json
Reads :  docs/templates/manuscript_v4_draft*.md (markers preserved)
Writes:  docs/manuscript_v4_draft.md, docs/manuscript_v4_draft_part2.md
"""
from __future__ import annotations

import glob
import importlib.util
import json
import os
import re
import statistics as stats
from collections import Counter, defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

ar = _load("ar", os.path.join(ROOT, "scripts", "analyze_results.py"))

ARMS = ["direct", "fixed_linearity", "train_selected", "random", "ucb1",
        "linucb", "contextual_ts", "llm_only", "llm_retrieval",
        "llm_bandit", "bandit_only", "repair_ladder", "sd_analogue",
        "oracle_retro"]
SPLITS = ["val", "iid", "ood", "stress"]
LLM_ARMS = ["llm_only", "llm_retrieval", "llm_bandit", "sd_analogue"]
REFS = ["direct", "repair_ladder", "ucb1", "train_selected"]


def pct(x, d=1):
    return f"{100.0 * x:.{d}f}"


def fmt_rate(cell):
    if not cell:
        return "—"
    r, (lo, hi) = cell["rate"], cell["ci95"]
    return f"{pct(r)} [{pct(lo)}, {pct(hi)}]"


def md_table(header, rows):
    out = ["| " + " | ".join(header) + " |",
           "|" + "|".join(["---"] * len(header)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(c) for c in r) + " |")
    return "\n".join(out)


def load_analysis():
    p = os.path.join(ROOT, "results", "analysis_summary.json")
    if not os.path.exists(p):
        return None
    return json.load(open(p))


def load_statuses():
    """arm -> split -> Counter(status) from sweep jsonl (ignores meta lines)."""
    out = defaultdict(lambda: defaultdict(Counter))
    for path in glob.glob(os.path.join(ROOT, "results", "sweeps", "*.jsonl")):
        base = os.path.basename(path)[:-6]
        parts = base.split("__")
        if len(parts) >= 3:
            arm, split = parts[0], parts[1]
        elif len(parts) == 2:
            arm, split = parts
        else:
            continue
        with open(path) as f:
            for line in f:
                if line.startswith("#"):
                    continue
                try:
                    r = json.loads(line)
                except Exception:  # noqa: BLE001
                    continue
                out[arm][split][r.get("status", "?")] += 1
    return out


def load_walls():
    """arm -> split -> list of wall_s."""
    out = defaultdict(lambda: defaultdict(list))
    for path in glob.glob(os.path.join(ROOT, "results", "sweeps", "*.jsonl")):
        base = os.path.basename(path)[:-6]
        parts = base.split("__")
        arm, split = (parts[0], parts[1]) if len(parts) >= 2 else (None, None)
        if not arm:
            continue
        with open(path) as f:
            for line in f:
                if line.startswith("#"):
                    continue
                try:
                    r = json.loads(line)
                except Exception:  # noqa: BLE001
                    continue
                if r.get("status") == "verified" and r.get("wall_s") is not None:
                    out[arm][split].append(float(r["wall_s"]))
    return out


def t_abstract(A):
    if not A:
        return "_not yet recorded_"
    rates = A.get("rates", {})
    best, br = None, -1.0
    for arm in ARMS:
        c = rates.get(arm, {}).get("val", {}).get("all")
        if c and c["rate"] > br and arm != "oracle_retro":
            best, br = arm, c["rate"]
    line = f"On the validation split, the strongest deployable arm is " \
           f"`{best}` at {pct(br)}% verified success"
    comp = A.get("comparisons", {})
    sig = [k for k, v in comp.items()
           if k.startswith("val:") and v.get("mcnemar_holm") is not None
           and v["mcnemar_holm"] < 0.05]
    line += f"; {len(sig)} paired comparisons reach Holm-adjusted " \
            f"significance at α = 0.05"
    return line


def t_verifier(_A):
    p = os.path.join(ROOT, "results", "verifier_audit.json")
    if not os.path.exists(p):
        return "_not yet recorded_"
    V = json.load(open(p))
    fams = V.get("families", V)
    rows = []
    for fam in sorted(fams):
        d = fams[fam]
        fa_ci = d.get("false_accept_ci95", ["?", "?"])
        fr_ci = d.get("false_reject_ci95", ["?", "?"])
        rows.append([
            fam,
            f"{d['false_accepts']}/{d['n_corrupt']}",
            f"[{fa_ci[0]:.4f}, {fa_ci[1]:.4f}]",
            f"{d['false_rejects']}/{d['n_valid']}",
            f"[{fr_ci[0]:.4f}, {fr_ci[1]:.4f}]",
        ])
    return md_table(
        ["family", "false accepts / corrupted", "Wilson 95% CI",
         "false rejects / valid", "Wilson 95% CI"], rows)


def t_direct_iid(A):
    if not A:
        return md_table(["family", "direct-solve success %"], [])
    c = A["rates"].get("direct", {}).get("iid", {})
    rows = [[f, pct(c[f]["rate"])]
            for f in ["diff", "eq", "identity", "int"] if f in c]
    return md_table(["family", "direct-solve success %"], rows)


def t_main_rates(A):
    if not A:
        return "_not yet recorded_"
    rows = []
    for arm in ARMS:
        if arm not in A.get("rates", {}):
            continue
        row = [arm]
        for sp in SPLITS:
            c = A["rates"][arm].get(sp, {}).get("all")
            row.append(fmt_rate(c))
        rows.append(row)
    return md_table(["arm", "val", "IID", "OOD", "stress"], rows) + \
        "\n\nCells are verified-success % [Wilson 95% CI]; n = 2000 " \
        "(2000/1000 for LLM arms on IID/OOD), 400 (stress). " \
        "Success = status `verified` only."


def t_paired(A):
    if not A:
        return "_not yet recorded_"
    rows = []
    for key in sorted(A.get("comparisons", {})):
        if not key.startswith("val:"):
            continue
        v = A["comparisons"][key]
        label = key.split(":", 1)[1].replace("_vs_", " vs ")
        rd = v["risk_diff"]
        lo, hi = v["rd_ci95"]
        rows.append([
            label, f"{rd * 100:+.2f}",
            f"[{lo * 100:+.2f}, {hi * 100:+.2f}]",
            f"{v['mcnemar_p']:.3g}",
            f"{v['mcnemar_holm']:.3g}" if v.get("mcnemar_holm") is not None
            else "—",
            f"{v.get('cohens_h', float('nan')):.3f}",
            v.get("n_joint_verified", "—"),
        ])
    if not rows:
        return "_not yet recorded_"
    return md_table(
        ["comparison (val)", "Δ pp", "95% CI", "McNemar p", "Holm p",
         "Cohen's h", "n joint"], rows)


def t_cost(A):
    walls = load_walls()
    rows = []
    for arm in LLM_ARMS:
        # only completed cells: in-flight partial records must not appear
        if not os.path.exists(os.path.join(
                ROOT, "results", "sweeps",
                f"{arm}__val.jsonl.summary.json")):
            continue
        w = walls.get(arm, {}).get("val", [])
        if not w:
            continue
        med = stats.median(w)
        p95 = sorted(w)[max(0, int(0.95 * len(w)) - 1)]
        # llm calls/tokens from records
        calls, toks = [], []
        for path in glob.glob(os.path.join(
                ROOT, "results", "sweeps", f"{arm}__val.jsonl")):
            for line in open(path):
                if line.startswith("#"):
                    continue
                r = json.loads(line)
                calls.append(r.get("llm_calls", 0))
                toks.append(r.get("llm_tokens", 0))
        rows.append([arm, f"{med:.3f}", f"{p95:.3f}",
                     f"{stats.mean(calls):.2f}" if calls else "—",
                     f"{stats.mean(toks):.0f}" if toks else "—"])
    if not rows:
        return md_table(["arm", "median wall s", "p95 wall s",
                         "mean LLM calls", "mean tokens"], [])
    return md_table(["arm", "median wall s", "p95 wall s",
                     "mean LLM calls", "mean tokens"], rows)


def t_status(_A):
    st = load_statuses()
    rows = []
    statuses = ["verified", "rejected", "budget", "unsupported",
                "abstain", "error"]
    for arm in ARMS:
        c = st.get(arm, {}).get("val")
        if not c:
            continue
        total = sum(c.values())
        rows.append([arm, total] + [c.get(s, 0) for s in statuses])
    if not rows:
        return "_not yet recorded_"
    return md_table(["arm", "n"] + statuses, rows) + \
        "\n\nCounts over validation-split episode records."


def t_stress(A):
    if not A:
        return "_not yet recorded_"
    rows = []
    for arm in ARMS:
        c = A.get("rates", {}).get(arm, {}).get("stress", {}).get("all")
        if c:
            rows.append([arm, f"{c['k']}/{c['n']}", fmt_rate(c)])
    if not rows:
        return "_not yet recorded_"
    return md_table(["arm", "k/n", "verified % [95% CI]"], rows)


def t_ablations(A):
    if not A:
        return "_not yet recorded_"
    # ablation cells are keyed with tag: llm_bandit[A1_no_verify] etc.
    rows = []
    main = A.get("rates", {}).get("llm_bandit", {}).get("val", {}).get("all")
    tags = ["A1_no_verify", "A2_no_repair", "A3_no_memory",
            "A4_no_shuffle", "A5_no_llm_evidence", "A6_no_context",
            "A7_no_memo", "A8_tight_budget"]
    # A5 = llm_only arm, A6 = ucb1 vs linucb contrast -> handled as arms
    for tag in tags:
        key = f"llm_bandit[{tag}]"
        c = A.get("rates", {}).get(key, {}).get("val", {}).get("all")
        if c:
            delta = (c["rate"] - main["rate"]) * 100 if main else float("nan")
            rows.append([tag, fmt_rate(c), f"{delta:+.2f}"])
    # contrasts A5/A6
    for label, a, b in [("A5_llm_evidence (llm_only − llm_bandit)",
                         "llm_only", "llm_bandit"),
                        ("A6_context (linucb − ucb1)", "linucb", "ucb1")]:
        ca = A.get("rates", {}).get(a, {}).get("val", {}).get("all")
        cb = A.get("rates", {}).get(b, {}).get("val", {}).get("all")
        if ca and cb:
            rows.append([label,
                         f"{pct(ca['rate'])} vs {pct(cb['rate'])}",
                         f"{(ca['rate'] - cb['rate']) * 100:+.2f}"])
    if not rows:
        return "_not yet recorded_"
    return md_table(["ablation", "success % [95% CI]", "Δ vs main (pp)"], rows)


def t_retention(_A):
    p = os.path.join(ROOT, "results", "retention.json")
    if not os.path.exists(p):
        return md_table(["memory config", "seen probe", "unseen probe",
                         "retention Δ", "interference Δ"], [])
    R = json.load(open(p))
    rows = []
    for cfg in ["none", "recent", "retrieval", "full"]:
        d = R.get("configs", R).get(cfg, {})
        rows.append([cfg,
                     d.get("probe_seen", "—"),
                     d.get("probe_unseen", "—"),
                     f"{d.get('retention_delta', float('nan')):+.4f}"
                     if d.get("retention_delta") is not None else "—",
                     f"{d.get('interference_delta', float('nan')):+.4f}"
                     if d.get("interference_delta") is not None else "—"])
    return md_table(
        ["memory config", "seen probe", "unseen probe",
         "retention Δ", "interference Δ"], rows) + \
        "\n\nDeltas are vs the fresh-memory baseline (protocol §7)."


def t_preq(_A):
    st = load_statuses()
    rows = []
    for arm in ["ucb1", "linucb", "contextual_ts", "bandit_only",
                "llm_only", "llm_retrieval", "llm_bandit", "sd_analogue"]:
        c = st.get(arm, {}).get("prequential")
        if not c:
            continue
        total = sum(c.values())
        k = c.get("verified", 0)
        rows.append([arm, total, k, pct(k / total if total else 0)])
    if not rows:
        return "_not yet recorded_"
    return md_table(["arm", "episodes", "verified", "%"], rows) + \
        "\n\nBlock-wise curves and regret: Figures 8–9 (non-LLM arms " \
        "complete; LLM arms added after the LLM wave)."



def _system_prompt():
    import sys
    sys.path.insert(0, os.path.join(ROOT, "src"))
    from lasd.strategist import SYSTEM_PROMPT  # noqa: E402
    return SYSTEM_PROMPT


def t_optable(_A):
    import sys
    sys.path.insert(0, os.path.join(ROOT, "src"))
    from lasd.operators import REGISTRY  # noqa: E402
    fam_order = {"diff": 0, "int": 1, "identity": 2, "eq": 3}
    rows = []
    for name, spec in REGISTRY.items():
        fam = getattr(spec, "family", "?")
        rows.append([name, fam,
                     spec.precondition_text.replace("|", " / ")])
    rows.sort(key=lambda r: (fam_order.get(r[1], 9), r[0]))
    # scrub square brackets so degree ranges like [2,12] are never
    # parsed as bracketed citations by the converter
    rows = [[a, b, c.replace("[", "(").replace("]", ")")]
            for a, b, c in rows]
    return ("**Table B1 \u2014 Operator portfolio with preconditions "
            "(the APPLICABLE TOOLS section of the prompt).**\n\n"
            + md_table(["operator", "family", "precondition"], rows))


def t_perfam(A, split, cnum, label):
    if not A:
        return md_table(["arm", "diff", "eq", "identity", "int", "all"], [])
    fams = ["diff", "eq", "identity", "int"]
    rows = []
    for arm in ARMS:
        d = A.get("rates", {}).get(arm, {}).get(split, {})
        if not d:
            continue
        row = [arm]
        for f in fams:
            c = d.get(f)
            row.append(pct(c["rate"]) if c else "—")
        c = d.get("all")
        row.append(pct(c["rate"]) if c else "—")
        rows.append(row)
    return (f"**Table C{cnum} — Per-family verified success % "
            f"({label}).**\n\n"
            + md_table(["arm", "diff", "eq", "identity", "int", "all"], rows))


def t_strata(_A):
    import collections
    fams = ["diff", "int", "identity", "eq"]
    rows = []
    for split in ["train", "val", "iid", "ood", "stress", "prequential"]:
        path = os.path.join(ROOT, "benchmark", split + ".jsonl")
        if not os.path.exists(path):
            continue
        n = 0
        fam_c = collections.Counter()
        tpls = set()
        unsup = 0
        for line in open(path):
            r = json.loads(line)
            n += 1
            fam_c[r.get("family", "?")] += 1
            tpls.add(r.get("template_id", "?"))
            if not r.get("supported", True):
                unsup += 1
        rows.append([split, n] + [fam_c.get(f, 0) for f in fams]
                    + [len(tpls), unsup])
    return md_table(["split", "n", "diff", "int", "identity", "eq",
                     "distinct templates", "unsupported"], rows)


FILLERS = {
    "abstract_headline": t_abstract,
    "verifier_audit": t_verifier,
    "direct_iid_family": t_direct_iid,
    "main_rates": t_main_rates,
    "paired": t_paired,
    "cost": t_cost,
    "status": t_status,
    "stress": t_stress,
    "ablations": t_ablations,
    "retention": t_retention,
    "preq_summary": t_preq,
    "optable": t_optable,
    "systemprompt": lambda _A: '"' + _system_prompt() + '"',
    "strata": t_strata,
    "perfam_val": lambda A: t_perfam(A, "val", 1, "validation split"),
    "perfam_iid": lambda A: t_perfam(A, "iid", 2, "IID split"),
    "perfam_ood": lambda A: t_perfam(A, "ood", 3, "OOD split"),
    "perfam_stress": lambda A: t_perfam(A, "stress", 4, "stress split"),
}


def main():
    A = load_analysis()
    for fname in ["manuscript_v4_draft.md",
                  "manuscript_v4_draft_part2.md"]:
        path = os.path.join(ROOT, "docs", "templates", fname)
        out = os.path.join(ROOT, "docs", fname)
        s = open(path).read()

        def repl(m):
            tid = m.group(1)
            fn = FILLERS.get(tid)
            if fn is None:
                return m.group(0)
            try:
                return fn(A)
            except Exception as e:  # noqa: BLE001
                return f"_fill error for {tid}: {e}_"

        s2 = re.sub(r"<!--TABLE:([a-z_]+)-->", repl, s)
        open(out, "w").write(s2)
        n = len(re.findall(r"<!--TABLE:", s2))
        print(f"{fname}: {len(re.findall(r'<!--TABLE:', s))} markers -> "
              f"{n} unfilled")
    print("fill complete")


if __name__ == "__main__":
    main()
