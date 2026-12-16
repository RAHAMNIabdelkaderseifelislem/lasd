"""Experiment harness: run one policy over an instance stream.

Examples:
  python3 scripts/run_policy.py --policy direct --split val --n 500 \
      --out results/direct_val.jsonl
  python3 scripts/run_policy.py --policy llm_only --split iid --n 500 \
      --out results/llm_only_iid.jsonl --wall 10

Policies (13 arms + variants):
  direct, fixed_linearity, random, repair_ladder, ucb1, linucb,
  contextual_ts, llm_only, llm_retrieval, llm_bandit, bandit_only,
  sd_analogue, train_selected
Adaptive policies keep state across the stream (prequential evaluation);
pass --warmup-train N to first stream N training instances (marked phase=train),
then the target split (phase=test).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from collections import Counter

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(_ROOT, "src"))

# NOTE: import sympy BEFORE loading any LLM model (init-order latency fix)
import sympy  # noqa: F401

from lasd.dag import Engine, BudgetConfig
from lasd.memory import ExperienceMemory
from lasd.policies import (FixedPolicy, RandomPolicy, RetryLadderPolicy,
                           UCB1Policy, LinUCBPolicy, ThompsonPolicy)
from lasd.problems import Problem


def build_policy(name: str, seed: int, train_selected_op: str | None):
    if name == "direct":
        return FixedPolicy(None)
    if name == "fixed_linearity":
        # per-family linearity/decomposition fixed op
        return _FixedPerFamily({"diff": "linearity_diff", "int": "linearity_int",
                                "identity": "coeff_compare",
                                "eq": "factor_eq"})
    if name == "random":
        return RandomPolicy(seed)
    if name == "repair_ladder":
        return RetryLadderPolicy()
    if name == "ucb1":
        return UCB1Policy(seed=seed)
    if name == "linucb":
        return LinUCBPolicy(seed=seed)
    if name == "contextual_ts":
        return ThompsonPolicy(seed=seed)
    if name == "bandit_only":
        return UCB1Policy(seed=seed)  # bandit without memory/LLM
    if name == "train_selected":
        if not train_selected_op:
            raise SystemExit("--train-selected-op required for train_selected")
        if ":" in train_selected_op:
            # per-family best op mapping from the train audit
            mapping = dict(kv.split(":", 1)
                           for kv in train_selected_op.split(","))
            return _FixedPerFamily(mapping, name="train_selected")
        return FixedPolicy(train_selected_op)
    if name in ("llm_only", "llm_retrieval", "llm_bandit", "sd_analogue"):
        from lasd.strategist import LLMStrategist, LocalLlamaBackend
        mode = {"llm_only": "llm_only", "llm_retrieval": "llm_retrieval",
                "llm_bandit": "llm_bandit", "sd_analogue": "sd"}[name]
        backend = LocalLlamaBackend(
            model_path=os.environ.get("LASD_MODEL", "/var/tmp/m.gguf"),
            n_ctx=2048, n_threads=2, temperature=0.0, seed=1234)
        return LLMStrategist(backend=backend, mode=mode)
    raise SystemExit(f"unknown policy {name}")


class _FixedPerFamily(FixedPolicy):
    def __init__(self, mapping, name="fixed_linearity"):
        super().__init__(None)
        self.mapping = mapping
        self.name = name

    def select(self, ctx):
        op = self.mapping.get(ctx["family"])
        if op and op in ctx["applicable"]:
            return op
        return super().select(ctx)


def load_jsonl(path):
    out = []
    with open(path) as f:
        for line in f:
            out.append(json.loads(line))
    return out


def to_problem(inst, idx):
    return Problem(pid=inst["pid"], family=inst["family"], goal=inst["goal"],
                   rhs=inst.get("rhs"), var=inst.get("var") or "x",
                   strata=inst.get("strata"),
                   supported=inst.get("supported", True))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--policy", required=True)
    ap.add_argument("--split", default="val")          # benchmark/<split>.jsonl
    ap.add_argument("--split-file", default=None)      # override path
    ap.add_argument("--n", type=int, default=500)
    ap.add_argument("--offset", type=int, default=0)
    ap.add_argument("--wall", type=float, default=8.0)
    ap.add_argument("--depth", type=int, default=4)
    ap.add_argument("--attempts", type=int, default=3)
    ap.add_argument("--mem-limit-gb", type=float, default=None,
                    help="RLIMIT_AS cap (GB): converts SymPy memory "
                         "explosions into MemoryError -> honest "
                         "per-episode failure instead of kernel OOM kill")
    ap.add_argument("--no-verify", action="store_true",
                    help="ablation A1: disable all verification layers")
    ap.add_argument("--no-shuffle", action="store_true",
                    help="ablation A4: keep natural operator list order")
    ap.add_argument("--no-memo", action="store_true",
                    help="ablation A7: disable subproblem memoization")
    ap.add_argument("--llm-calls", type=int, default=4)
    ap.add_argument("--memory-state", default=None,
                    help="load memory records from this path at start and "
                         "save at end (retention experiment)")
    ap.add_argument("--seed", type=int, default=1000)
    ap.add_argument("--memory", default="none",
                    choices=["none", "recent", "retrieval", "full"])
    ap.add_argument("--warmup-train", type=int, default=0,
                    help="stream N train instances first (phase=train)")
    ap.add_argument("--train-selected-op", default=None)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    if args.mem_limit_gb:
        import resource
        lim = int(args.mem_limit_gb * (1 << 30))
        resource.setrlimit(resource.RLIMIT_AS, (lim, lim))

    split_file = args.split_file or os.path.join(_ROOT, "benchmark",
                                                 f"{args.split}.jsonl")
    insts = load_jsonl(split_file)[args.offset:args.offset + args.n]

    warmup = []
    if args.warmup_train > 0:
        train_file = os.path.join(_ROOT, "benchmark", "train.jsonl")
        warmup = load_jsonl(train_file)[:args.warmup_train]

    policy = build_policy(args.policy, args.seed, args.train_selected_op)
    memory = ExperienceMemory(config=args.memory) if args.memory != "none" else None
    if memory is not None and args.memory_state and os.path.exists(args.memory_state):
        with open(args.memory_state) as f:
            for rec in json.load(f):
                memory.records.append(rec)
        memory._added = len(memory.records)
    budget = BudgetConfig(wall_s=args.wall, max_depth=args.depth,
                          max_node_attempts=args.attempts,
                          max_llm_calls=args.llm_calls)

    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    t_start = time.time()
    counts = Counter()
    with open(args.out, "w") as f:
        meta = {"policy": args.policy, "split": args.split, "seed": args.seed,
                "wall": args.wall, "memory": args.memory,
                "n": len(insts), "warmup": len(warmup),
                "started_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "budget": budget.__dict__}
        f.write("#META " + json.dumps(meta, sort_keys=True) + "\n")
        for phase, stream in (("train", warmup), ("test", insts)):
            for k, inst in enumerate(stream):
                prob = to_problem(inst, k)
                t0 = time.time()
                try:
                    res = policy and Engine(
                        policy, budget,
                        verify_enabled=not args.no_verify,
                        shuffle_ops=not args.no_shuffle,
                        memo_enabled=not args.no_memo).run_episode(
                        prob, memory=memory)
                except Exception as ex:
                    # engine-level crash: record honestly, continue stream
                    f.write(json.dumps({
                        "pid": prob.pid, "family": prob.family,
                        "status": "error", "error": f"harness: {type(ex).__name__}: {ex}"[:300],
                        "phase": phase, "policy": args.policy,
                        "wall_s": round(time.time() - t0, 4),
                    }) + "\n")
                    counts[f"{phase}:error"] += 1
                    continue
                rec = {
                    "pid": prob.pid, "family": prob.family,
                    "status": res.status, "phase": phase,
                    "policy": args.policy,
                    "wall_s": round(res.timings.get("wall_s", 0.0), 4),
                    "nodes": res.counters.get("subgoals", 0),
                    "tool_calls": res.counters.get("tool_calls", 0),
                    "retries": res.counters.get("retries", 0),
                    "llm_calls": res.counters.get("llm_calls", 0),
                    "llm_tokens": res.counters.get("llm_tokens_in", 0)
                    + res.counters.get("llm_tokens_out", 0),
                    "op_trace": [t.get("op") for t in res.op_trace],
                    "depth": (res.dag or {}).get("depth", 0),
                    "supported": prob.supported,
                    "error": (res.error or "")[:200],
                }
                if res.llm_info:
                    # engine counters miss LLM stats -> take from llm_info
                    if not rec.get("llm_calls"):
                        rec["llm_calls"] = res.llm_info.get("llm_calls", 0)
                    if not rec.get("llm_tokens"):
                        rec["llm_tokens"] = res.llm_info.get(
                            "usage", {}).get("total_tokens", 0)
                    rec["llm_info"] = {k: v for k, v in res.llm_info.items()
                                       if k != "trace"}
                f.write(json.dumps(rec) + "\n")
                counts[f"{phase}:{res.status}"] += 1
                if (k + 1) % 100 == 0:
                    f.flush()
                    print(f"  [{phase}] {k+1}/{len(stream)} "
                          f"{time.time()-t_start:.0f}s {dict(counts)}", flush=True)
    if memory is not None and args.memory_state:
        memory.save(args.memory_state)
    summary = {"policy": args.policy, "split": args.split,
               "counts": dict(counts), "elapsed_s": round(time.time() - t_start, 1),
               "out": args.out}
    print(json.dumps(summary, indent=1))
    with open(args.out + ".summary.json", "w") as f:
        json.dump(summary, f, indent=1, sort_keys=True)


if __name__ == "__main__":
    main()
