#!/usr/bin/env python3
"""Orchestrated arm x split sweeps with resume support.

Runs one run_policy.py subprocess per (arm, split) cell, sequentially.
A cell is skipped when its .summary.json already exists (resume).

Usage:
  python3 scripts/run_sweeps.py --phase nonllm --train-selected-op OP
  python3 scripts/run_sweeps.py --phase llm    --train-selected-op OP
  python3 scripts/run_sweeps.py --phase ablation --train-selected-op OP
  python3 scripts/run_sweeps.py --phase preq   --train-selected-op OP

Seeds: protocol arm index -> 1000 + idx (arms in protocol order).
Sizes: protocol section 8 (pre-hoc resource clarifications).
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUN = os.path.join(_ROOT, "scripts", "run_policy.py")
OUTDIR = os.path.join(_ROOT, "results", "sweeps")

# (arm_name, idx, extra_args, memory, is_llm)  -- protocol section 3 order
ARMS = [
    ("direct",           0,  [],                          "none",    False),
    ("fixed_linearity",  1,  [],                          "none",    False),
    ("train_selected",   2,  [],                          "none",    False),
    ("random",           3,  [],                          "none",    False),
    ("ucb1",             4,  [],                          "none",    False),
    ("linucb",           5,  [],                          "none",    False),
    ("contextual_ts",    6,  [],                          "none",    False),
    ("llm_only",         7,  [],                          "none",    True),
    ("llm_retrieval",    8,  [],                          "retrieval", True),
    ("llm_bandit",       9,  [],                          "retrieval", True),
    ("bandit_only",      10, [],                          "full",    False),
    ("repair_ladder",    11, [],                          "none",    False),
    ("sd_analogue",      12, [],                          "none",    True),
]

SPLITS_FULL = ["val", "iid", "ood", "stress"]


def cell_path(arm: str, split: str, tag: str = "") -> str:
    name = f"{arm}__{split}{tag}.jsonl"
    return os.path.join(OUTDIR, name)


def _merge_and_summarize(out, part1, resume_elapsed=None, note=None):
    """Merge preserved partial records with a resumed run's output and
    write an honest summary (counts recomputed from the records)."""
    from collections import Counter
    meta = None
    recs = []
    for path in (part1, out):
        if not os.path.exists(path):
            continue
        for line in open(path):
            line = line.strip()
            if not line:
                continue
            if line.startswith("#META"):
                if meta is None:
                    meta = line
                continue
            recs.append(line)
    counts = Counter()
    for line in recs:
        try:
            r = json.loads(line)
        except Exception:
            continue
        counts[f"{r.get('phase', 'test')}:{r.get('status', '?')}"] += 1
    with open(out, "w") as f:
        f.write((meta or "#META {}") + "\n")
        for line in recs:
            f.write(line + "\n")
    if os.path.exists(part1):
        os.remove(part1)
    summary = {"policy": None, "split": None, "counts": dict(counts),
               "elapsed_s": resume_elapsed, "out": out, "resumed": True}
    try:
        old = json.loads(meta.split(" ", 1)[1]) if meta else {}
        summary["policy"] = old.get("policy")
        summary["split"] = old.get("split")
    except Exception:
        pass
    if note:
        summary["note"] = note
    with open(out + ".summary.json", "w") as f:
        json.dump(summary, f, indent=1, sort_keys=True)
    print(f"MERGED {os.path.basename(out)}: {len(recs)} records "
          f"({sum(counts.values())} counted)", flush=True)


def run_cell(arm, split, seed, extra, memory, n, warmup, tag="",
             train_selected_op=None, timeout=14400):
    out = cell_path(arm, split, tag)
    summary = out + ".summary.json"
    if os.path.exists(summary):
        print(f"SKIP (done): {os.path.basename(out)}", flush=True)
        return 0
    # ---- resume: preserve records from a previously killed run ----
    part1 = out + ".part1"
    if os.path.exists(part1):
        if os.path.exists(out) and os.path.getsize(out) > 0:
            with open(part1, "a") as a:
                for line in open(out):
                    if line.strip() and not line.startswith("#META"):
                        a.write(line)
            os.remove(out)
    elif os.path.exists(out) and os.path.getsize(out) > 0:
        os.rename(out, part1)
    done = 0
    if os.path.exists(part1):
        # count TEST episodes only: prequential cells also carry
        # --warmup-train records (phase=train) in the same file, and
        # counting them made resume believe the cell was nearer done
        # than it was (llm_only preq incident 2026-12-24).
        done = sum(1 for l in open(part1)
                   if l.strip() and not l.startswith("#META")
                   and json.loads(l).get("phase") == "test")
    n_run = n - done
    if n_run <= 0:
        _merge_and_summarize(out, part1,
                             note="all episodes already recorded; "
                                  "summary rebuilt from records")
        return 0
    if done:
        print(f"RESUME: {os.path.basename(out)} from episode "
              f"{done}/{n}", flush=True)
    cmd = [sys.executable, RUN, "--policy", arm, "--split", split,
           "--offset", str(done), "--n", str(n_run),
           "--seed", str(seed), "--memory", memory,
           "--out", out]
    if warmup:
        cmd += ["--warmup-train", str(warmup)]
    if train_selected_op:
        cmd += ["--train-selected-op", train_selected_op]
    is_llm_arm = any(x in arm for x in ("llm", "sd_analogue"))
    if not is_llm_arm:
        cmd += ["--mem-limit-gb", "1.2"]
    else:
        # PRE-HOC AMENDMENT (ledger 2026-12-16): measured LLM call
        # latency 4.11 s median (idle, page-resident) vs protocol's
        # assumed 0.55-1.2 s/call; wall 8 s strangled multi-call
        # episodes (61% budget on first cell). LLM arms run wall 30 s
        # (fits 4 calls x 4.5 s + solve + verify); non-LLM arms keep
        # 8 s (never binds; max observed well below). Identical for
        # all LLM arms; reported in manuscript.
        cmd += ["--wall", "30"]
    cmd += extra
    t0 = time.time()
    print(f"RUN: {' '.join(cmd[-12:])} (n={n})", flush=True)
    # stream child output to a live per-cell log (no pipes: pipe buffer
    # / block-buffered stdout interactions stalled earlier runner cells)
    log_path = out + ".runner.log"
    with open(log_path, "w") as lf:
        r = subprocess.run(cmd, cwd=_ROOT, timeout=timeout,
                           stdout=lf, stderr=subprocess.STDOUT)
    tail = ""
    if r.returncode != 0 or not os.path.exists(summary):
        try:
            tail = open(log_path).read()[-400:]
        except OSError:
            pass
        print(f"FAIL rc={r.returncode}: {tail}", flush=True)
        return 1  # never negative (kept failures meaningful)
    if os.path.exists(part1):
        resume_elapsed = None
        try:
            resume_elapsed = json.loads(
                open(summary).read()).get("elapsed_s")
        except Exception:
            pass
        _merge_and_summarize(
            out, part1, resume_elapsed=resume_elapsed,
            note="cell resumed after external kill; elapsed_s covers "
                 "the resumed portion only; preserved part1 last "
                 "flushed at 15252s (runner.log)")
    print(f"  done in {time.time()-t0:.0f}s", flush=True)
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--phase", required=True,
                    choices=["nonllm", "llm", "ablation", "preq"])
    ap.add_argument("--train-selected-op", default=None)
    ap.add_argument("--split-filter", default=None,
                    help="run only this split (debug)")
    ap.add_argument("--only-non-llm", action="store_true",
                    help="skip LLM arms (for parallel runner)")
    ap.add_argument("--only-llm", action="store_true",
                    help="run only LLM arms")
    args = ap.parse_args()
    os.makedirs(OUTDIR, exist_ok=True)

    failures = 0
    if args.phase == "nonllm":
        for arm, idx, extra, mem, is_llm in ARMS:
            if is_llm:
                continue
            for split in SPLITS_FULL:
                if args.split_filter and split != args.split_filter:
                    continue
                n = {"val": 2000, "iid": 2000, "ood": 2000,
                     "stress": 400}[split]
                failures += run_cell(arm, split, 1000 + idx, extra, mem,
                                     n, 0, train_selected_op=args.train_selected_op)
    elif args.phase == "llm":
        for arm, idx, extra, mem, is_llm in ARMS:
            if not is_llm:
                continue
            for split in SPLITS_FULL:
                if args.split_filter and split != args.split_filter:
                    continue
                n = {"val": 2000, "iid": 1000, "ood": 1000,
                     "stress": 400}[split]
                failures += run_cell(arm, split, 1000 + idx, extra, mem,
                                     n, 0, train_selected_op=args.train_selected_op,
                                     timeout=86400)
    elif args.phase == "preq":
        # adaptive non-LLM arms: full stream + warmup; LLM arms: 800 + 400
        adaptive = [a for a in ARMS
                    if a[0] in ("ucb1", "linucb", "contextual_ts",
                                "bandit_only", "llm_only", "llm_retrieval",
                                "llm_bandit", "sd_analogue")]
        for arm, idx, extra, mem, is_llm in adaptive:
            if args.only_non_llm and is_llm:
                continue
            if args.only_llm and not is_llm:
                continue
            n, warmup = (800, 400) if is_llm else (1600, 1000)
            failures += run_cell(arm, "prequential", 1000 + idx, extra, mem,
                                 n, warmup,
                                 train_selected_op=args.train_selected_op,
                                 timeout=43200 if is_llm else 7200)
    elif args.phase == "ablation":
        # A1 no-verifier, A2 no-repair, A3 no-memory, A4 no-shuffle,
        # A7 no-memo, A8 tight budgets -- on val n=500 (positional subset)
        # A5/A6 are contrasts from the main sweeps (no separate run).
        base_llm = ["--memory", "retrieval"]
        abls = [
            ("A1_no_verify", "llm_bandit",
             base_llm + ["--no-verify"]),
            ("A2_no_repair", "llm_bandit",
             base_llm + ["--attempts", "1"]),
            ("A3_no_memory", "llm_bandit",
             ["--memory", "none"]),
            ("A4_no_shuffle", "llm_bandit",
             base_llm + ["--no-shuffle"]),
            ("A7_no_memo", "llm_bandit",
             base_llm + ["--no-memo"]),
            ("A8_tight_budget", "llm_bandit",
             base_llm + ["--wall", "2", "--depth", "2", "--llm-calls", "1"]),
        ]
        for tag, arm, extra in abls:
            idx = dict((a[0], a[1]) for a in ARMS)[arm]
            mem = "retrieval" if "--memory" not in extra else None
            # memory already in extra when specified
            failures += run_cell(arm, "val", 1000 + idx, extra,
                                 mem or "retrieval", 500, 0, tag="__" + tag,
                                 train_selected_op=args.train_selected_op,
                                 timeout=86400)
        # A3 differs from main llm_bandit run only by memory -> also
        # compare against main cell; A5/A6 contrasts use main sweep cells.

    print(f"PHASE {args.phase} finished, failures={failures}", flush=True)
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
