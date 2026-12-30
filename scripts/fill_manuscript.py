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
    """percentage, round-half-even on the decimal repr of the fraction
    (so 1697/2000 = 0.8485 -> 84.8, matching the authoritative value)."""
    from decimal import Decimal, ROUND_HALF_EVEN
    q = Decimal(1).scaleb(-d)
    return str(Decimal(repr(float(x))).scaleb(2).quantize(q, rounding=ROUND_HALF_EVEN))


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
        # main cells only: ablation files "<arm>__<split>__A*.jsonl" are
        # reported separately (Table 10) and must not inflate the arm's counts
        if len(parts) != 2:
            continue
        arm, split = parts
        with open(path) as f:
            for line in f:
                if line.startswith("#"):
                    continue
                try:
                    r = json.loads(line)
                except Exception:  # noqa: BLE001
                    continue
                if r.get("phase", "test") != "test":
                    continue
                out[arm][split][r.get("status", "?")] += 1
    return out


def load_walls():
    """arm -> split -> list of wall_s."""
    out = defaultdict(lambda: defaultdict(list))
    for path in glob.glob(os.path.join(ROOT, "results", "sweeps", "*.jsonl")):
        base = os.path.basename(path)[:-6]
        parts = base.split("__")
        # only main cells "<arm>__<split>.jsonl"; ablation files
        # "<arm>__<split>__A*.jsonl" must not feed the main-arm walls
        if len(parts) != 2:
            continue
        arm, split = parts[0], parts[1]
        with open(path) as f:
            for line in f:
                if line.startswith("#"):
                    continue
                try:
                    r = json.loads(line)
                except Exception:  # noqa: BLE001
                    continue
                if r.get("phase") == "test" and r.get("status") == "verified" and r.get("wall_s") is not None:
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
        calls, toks, allw = [], [], []
        for path in glob.glob(os.path.join(
                ROOT, "results", "sweeps", f"{arm}__val.jsonl")):
            for line in open(path):
                if line.startswith("#"):
                    continue
                r = json.loads(line)
                if r.get("phase") != "test":
                    continue
                calls.append(r.get("llm_calls", 0))
                toks.append(r.get("llm_tokens", 0))
                allw.append(float(r.get("wall_s") or 0.0))
        rows.append([arm, f"{med:.3f}", f"{p95:.3f}",
                     f"{stats.mean(allw):.2f}" if allw else "—",
                     f"{stats.mean(calls):.2f}" if calls else "—",
                     f"{stats.mean(toks):.0f}" if toks else "—"])
    hdr = ["arm", "median wall s (verified episodes)",
           "p95 wall s (verified episodes)", "mean wall s (all episodes)",
           "mean LLM calls (all episodes)", "mean tokens (all episodes)"]
    if not rows:
        return md_table(hdr, [])
    return md_table(hdr, rows) + (
        "\n\nWall-time median and p95 are over verified episodes only (the "
        "successes whose time the arm is credited for); the mean wall, calls, "
        "and tokens are over all test episodes.")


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


def _wilson(k, n, z=1.959963984540054):
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / d
    return (max(0.0, c - h), min(1.0, c + h))


def _stress_supported(arm):
    """Verified count over test-phase, deduplicated, supported==True stress records."""
    path = os.path.join(ROOT, "results", "sweeps", f"{arm}__stress.jsonl")
    seen = {}
    if not os.path.exists(path):
        return None
    with open(path) as f:
        for line in f:
            if not line.strip() or line.startswith("#META"):
                continue
            r = json.loads(line)
            if r.get("phase") != "test" or not r.get("supported"):
                continue
            seen[r["pid"]] = r.get("status") == "verified"
    n = len(seen)
    k = sum(1 for v in seen.values() if v)
    return {"k": k, "n": n}


def t_stress(A):
    if not A:
        return "_not yet recorded_"
    rows = []
    for arm in ARMS:
        c = A.get("rates", {}).get(arm, {}).get("stress", {}).get("all")
        if not c:
            continue
        sup = _stress_supported(arm)
        if sup and sup["n"]:
            lo, hi = _wilson(sup["k"], sup["n"])
            sup_txt = f"{sup['k']}/{sup['n']} ({pct(sup['k']/sup['n'])} [{pct(lo)}, {pct(hi)}])"
        else:
            sup_txt = "—"
        rows.append([arm, f"{c['k']}/{c['n']}", fmt_rate(c), sup_txt])
    if not rows:
        return "_not yet recorded_"
    return md_table(["arm", "all 400: verified / n", "all 400: verified % [95% CI]",
                     "supported subset (133): verified / n (% [95% CI])"], rows)


def _ok_by_pid(path):
    """{pid: 1/0} over test-phase records (verified == success)."""
    out = {}
    if not os.path.exists(path):
        return out
    with open(path) as f:
        for line in f:
            if not line.strip() or line.startswith("#META"):
                continue
            r = json.loads(line)
            if r.get("phase") != "test":
                continue
            out[r["pid"]] = 1 if r.get("status") == "verified" else 0
    return out


def _paired_boot(diffs, B=10000, seed=20261215):
    import random
    rng = random.Random(seed)
    n = len(diffs)
    means = []
    for _ in range(B):
        s = 0
        for _ in range(n):
            s += diffs[rng.randrange(n)]
        means.append(s / n)
    means.sort()
    return means[int(0.025 * B)], means[int(0.975 * B) - 1]


def _r1(x):
    """one-decimal percentage, round-half-even on the exact fraction."""
    return pct(x)


def t_ablations(A):
    """Paired ablation table: each ablation vs the main llm_bandit arm
    on the SAME 500 validation instances (protocol section 3)."""
    main = _ok_by_pid(os.path.join(ROOT, "results", "sweeps",
                                   "llm_bandit__val.jsonl"))
    if not main:
        return "_not yet recorded_"
    tags = ["A1_no_verify", "A2_no_repair", "A3_no_memory",
            "A4_no_shuffle", "A7_no_memo", "A8_tight_budget"]
    rows = []
    for tag in tags:
        ab = _ok_by_pid(os.path.join(ROOT, "results", "sweeps",
                                     f"llm_bandit__val__{tag}.jsonl"))
        common = sorted(set(ab) & set(main))
        if not common:
            continue
        n = len(common)
        k_ab = sum(ab[p] for p in common)
        k_m = sum(main[p] for p in common)
        diffs = [ab[p] - main[p] for p in common]
        d = (k_ab - k_m) / n
        lo, hi = _paired_boot(diffs)
        rows.append([tag, f"{k_ab}/{n} = {_r1(k_ab / n)}",
                     _r1(k_m / n),
                     f"{100*d:+.1f} [{100*lo:+.1f}, {100*hi:+.1f}]"])
    # A5 / A6 are contrasts between existing main sweep cells (protocol section 3).
    # Both cells cover the same 2,000 validation pids, so they are PAIRED.
    for label, a, b in [("A5 llm-only contrast", "llm_only", "llm_bandit"),
                        ("A6 features contrast", "linucb", "ucb1")]:
        ra = _ok_by_pid(os.path.join(ROOT, "results", "sweeps", f"{a}__val.jsonl"))
        rb = _ok_by_pid(os.path.join(ROOT, "results", "sweeps", f"{b}__val.jsonl"))
        common = sorted(set(ra) & set(rb))
        if not common:
            continue
        n = len(common)
        k_a = sum(ra[p] for p in common)
        k_b = sum(rb[p] for p in common)
        diffs = [ra[p] - rb[p] for p in common]
        d = (k_a - k_b) / n
        lo, hi = _paired_boot(diffs)
        rows.append([label, f"{k_a}/{n} = {100*k_a/n:.2f} vs {k_b}/{n} = {100*k_b/n:.2f}",
                     f"{a} vs {b}", f"{100*d:+.2f} [{100*lo:+.2f}, {100*hi:+.2f}] (paired)"])
    if not rows:
        return "_not yet recorded_"
    return md_table(["ablation", "success % (k/n)", "main arm %", "Δ pp [95% CI]"],
                    rows) + (
        "\n\nA1–A4, A7 and A8 are paired with the main `llm_bandit` arm on the "
        "same 500 instances (the pre-registered first 500 validation instances, all "
        "`diff` family; main arm 357/500 here, 90.85% over all 2,000 validation "
        "instances). Intervals use a seeded paired bootstrap (10,000 resamples). "
        "A5 (llm_only vs llm_bandit) and A6 (linucb vs ucb1) are contrasts between "
        "existing main-sweep cells on the same 2,000 validation instances, paired "
        "with the same bootstrap. A8 issued "
        "no LLM calls (all episodes executed `direct_diff`).")


def t_retention(_A):
    p = os.path.join(ROOT, "results", "retention.json")
    hdr = ["memory config", "seen probe pre→post", "unseen probe pre→post",
           "retention Δ (seen post−pre)", "interference Δ (unseen post−pre)",
           "retention Δ vs none-control", "interference Δ vs none-control"]
    if not os.path.exists(p):
        return md_table(hdr, [])
    R = json.load(open(p))
    C = R.get("configs", R)
    base = C.get("none", {})
    def f(x):
        return f"{x:.3f}" if isinstance(x, (int, float)) else "—"
    def sg(x):
        return f"{x:+.3f}" if isinstance(x, (int, float)) else "—"
    rows = []
    for cfg in ["none", "recent", "retrieval", "full"]:
        d = C.get(cfg, {})
        ret = d.get("retention_delta")
        itf = d.get("interference_delta")
        bret = (ret - base["retention_delta"]) if (ret is not None and base.get("retention_delta") is not None) else None
        bitf = (itf - base["interference_delta"]) if (itf is not None and base.get("interference_delta") is not None) else None
        rows.append([cfg,
                     f"{f(d.get('pre_probe'))}→{f(d.get('post_probe'))}",
                     f"{f(d.get('pre_unseen'))}→{f(d.get('post_unseen'))}",
                     sg(ret), sg(itf), sg(bret), sg(bitf)])
    return md_table(hdr, rows) + (
        "\n\nProbe success is the fraction of verified episodes on the 1000-instance revisit probe "
        "(500 previously seen train instances, 500 unseen), run before and after the 1600-episode "
        "prequential stream (1000 warm-up train episodes). Retention Δ and interference Δ follow "
        "protocol §7 (post minus pre on each probe half). The `none` row is the no-memory control: "
        "its nonzero Δ is probe re-run noise, and the last two columns subtract it from each config.")


def _preq_counts(arm):
    """Test-phase status counts and warm-up record count for an arm's
    prequential file. Warm-up (phase=='train') records are excluded from
    the prequential success rate; they are reported separately."""
    path = os.path.join(ROOT, "results", "sweeps", f"{arm}__prequential.jsonl")
    test, warm = Counter(), 0
    if not os.path.exists(path):
        return None, None
    with open(path) as f:
        for line in f:
            if not line.strip() or line.startswith("#"):
                continue
            r = json.loads(line)
            if r.get("phase") == "test":
                test[r.get("status", "?")] += 1
            elif r.get("phase") == "train":
                warm += 1
    return test, warm


def _warm_unique(arm):
    p = os.path.join(ROOT, "results", "sweeps", f"{arm}__prequential.jsonl")
    if not os.path.exists(p):
        return 0
    pids = set()
    for line in open(p):
        if line.startswith("#") or not line.strip():
            continue
        r = json.loads(line)
        if r.get("phase") == "train":
            pids.add(r.get("pid"))
    return len(pids)


def t_preq(_A):
    rows = []
    for arm in ["ucb1", "linucb", "contextual_ts", "bandit_only",
                "llm_only", "llm_retrieval", "llm_bandit", "sd_analogue"]:
        test, warm = _preq_counts(arm)
        if not test:
            continue
        total = sum(test.values())
        k = test.get("verified", 0)
        warm = _warm_unique(arm) or warm
        rows.append([arm, total, warm, k, pct(k / total if total else 0)])
    if not rows:
        return "_not yet recorded_"
    return md_table(["arm", "test episodes", "warm-up instances (unique, excluded)",
                     "verified (test)", "% verified (test)"], rows) + \
        "\n\nPrequential success counts test-phase episodes only. " \
        "`llm_only` has 900 raw warm-up lines for 400 unique warm-up " \
        "instances: the first, interrupted attempt (preserved as a part file " \
        "and merged by `run_sweeps.py`) and the resumed run both wrote warm-up " \
        "lines, and only unique instances are counted. Block-wise " \
        "curves and regret: Figures 8–9."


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
