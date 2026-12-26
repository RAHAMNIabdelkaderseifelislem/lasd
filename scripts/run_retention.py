#!/usr/bin/env python3
"""Retention experiment (protocol section 7).

- Probe set: 500 previously-seen train instances (stream warmup uses the
  first 1000 train lines; probe-seen = first 500 of those) + 500 unseen
  train instances (lines 5500:6000). Positional selection only.
- Baseline probe: fresh memory (config none), same probe instances.
- Per memory config {none, recent, retrieval, full}: run the prequential
  stream (warmup 1000) with persistent memory state, then re-run the probe
  carrying that state; compute retention delta (seen) and interference
  delta (unseen) vs the shared baseline.

Arm: llm_bandit (the full system; the only arm family that consumes
memory evidence). Resume: skips stages whose outputs already exist.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUN = os.path.join(_ROOT, "scripts", "run_policy.py")
OUT = os.path.join(_ROOT, "results", "retention")
BENCH_TRAIN = os.path.join(_ROOT, "benchmark", "train.jsonl")
ARM = "llm_bandit"
SEED = 1009  # arm index 9 -> 1000+9 (protocol)
WALL = "30"  # ADDENDUM A: all LLM arms wall_s=30 (default 8.0 is retired)


def load_jsonl(path, lo=None, hi=None):
    with open(path) as f:
        rows = [json.loads(l) for l in f if not l.startswith("#META")]
    return rows[lo:hi]


def run(cmd, out):
    if os.path.exists(out + ".summary.json"):
        print("SKIP:", os.path.basename(out), flush=True)
        return 0
    print("RUN:", " ".join(cmd[-14:]), flush=True)
    log_path = out + ".runner.log" if (out := cmd[cmd.index("--out") + 1]) else None
    with open(log_path, "w") as lf:
        r = subprocess.run(cmd, cwd=_ROOT, timeout=86400,
                           stdout=lf, stderr=subprocess.STDOUT)
    if r.returncode != 0 or not os.path.exists(out + ".summary.json"):
        print("FAIL:", ("")[-400:], (r.stderr or "")[-400:],
              flush=True)
        return 1
    return 0


def main():
    os.makedirs(OUT, exist_ok=True)
    probe_path = os.path.join(OUT, "probe.jsonl")
    if not os.path.exists(probe_path):
        seen = load_jsonl(BENCH_TRAIN, 0, 500)
        unseen = load_jsonl(BENCH_TRAIN, 5500, 6000)
        with open(probe_path, "w") as f:
            for r in seen + unseen:
                r = dict(r)
                r["split"] = "retention_probe"
                f.write(json.dumps(r, sort_keys=True) + "\n")
        print(f"probe written: {len(seen)} seen + {len(unseen)} unseen",
              flush=True)

    fails = 0
    # baseline probe with fresh memory
    base_out = os.path.join(OUT, "probe_pre.jsonl")
    fails += run([sys.executable, RUN, "--policy", ARM, "--memory", "none",
                  "--split-file", probe_path, "--n", "1000",
                  "--seed", str(SEED), "--wall", WALL, "--out", base_out], base_out)

    for cfg in ["none", "recent", "retrieval", "full"]:
        state = os.path.join(OUT, f"mem_{cfg}.json")
        stream_out = os.path.join(OUT, f"stream_{cfg}.jsonl")
        post_out = os.path.join(OUT, f"probe_post_{cfg}.jsonl")
        fails += run([sys.executable, RUN, "--policy", ARM, "--memory", cfg,
                      "--split", "prequential", "--n", "1600",
                      "--warmup-train", "1000", "--seed", str(SEED), "--wall", WALL,
                      "--memory-state", state, "--out", stream_out],
                     stream_out)
        fails += run([sys.executable, RUN, "--policy", ARM, "--memory", cfg,
                      "--split-file", probe_path, "--n", "1000",
                      "--seed", str(SEED), "--wall", WALL, "--memory-state", state,
                      "--out", post_out], post_out)

    # analysis -> results/retention.json (fig12 input)
    def rates(path):
        if not os.path.exists(path):
            return None
        seen = {"k": 0, "n": 0, "k2": 0, "n2": 0}
        with open(path) as f:
            for line in f:
                if line.startswith("#META"):
                    continue
                try:
                    r = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if r.get("phase") != "test":
                    continue
                # seen probe = first 500 pids train-00000..00499
                pid = r.get("pid", "")
                idx = int(pid.split("-")[-1]) if pid.startswith("train-") else -1
                is_seen = 0 <= idx < 500
                key_n, key_k = ("n", "k") if is_seen else ("n2", "k2")
                seen[key_n] += 1
                if r.get("status") == "verified":
                    seen[key_k] += 1
        return seen

    report = {"arm": ARM, "seed": SEED, "configs": {}}
    pre = rates(base_out)
    for cfg in ["none", "recent", "retrieval", "full"]:
        post = rates(os.path.join(OUT, f"probe_post_{cfg}.jsonl"))
        if pre is None or post is None:
            continue
        pre_seen = pre["k"] / max(1, pre["n"])
        pre_unseen = pre["k2"] / max(1, pre["n2"])
        post_seen = post["k"] / max(1, post["n"])
        post_unseen = post["k2"] / max(1, post["n2"])
        report["configs"][cfg] = {
            "pre_probe": round(pre_seen, 4),
            "post_probe": round(post_seen, 4),
            "retention_delta": round(post_seen - pre_seen, 4),
            "pre_unseen": round(pre_unseen, 4),
            "post_unseen": round(post_unseen, 4),
            "interference_delta": round(post_unseen - pre_unseen, 4),
            "n_seen": post["n"], "n_unseen": post["n2"],
        }
    if report["configs"]:
        with open(os.path.join(_ROOT, "results", "retention.json"), "w") as f:
            json.dump(report, f, indent=1, sort_keys=True)
        print("wrote results/retention.json", flush=True)
    print(f"retention finished, fails={fails}", flush=True)
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
