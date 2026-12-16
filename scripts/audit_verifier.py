#!/usr/bin/env python3
"""Verifier false-accept / false-reject audit (protocol section 6).

For each family: take ground-truth answers from the benchmark (valid) and
genuinely-wrong mutations of them (corruptions, pre-filtered with sympy so
that only semantically wrong answers count). Measure lasd.verify.check_answer
decisions; Wilson 95% CIs.

Output: results/verifier_audit.json (+ printed table).
"""
from __future__ import annotations

import argparse
import json
import os
import random
import sys

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(_ROOT, "src"))

import sympy  # noqa: E402  (used only to pre-filter corruptions)
from lasd import verify as V  # noqa: E402

X = sympy.Symbol("x")
N_PER_FAMILY = 200


def wilson(k: int, n: int, z: float = 1.959963984540054):
    if n == 0:
        return (0.0, 0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    m = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5)
    return (p, max(0.0, (c - m) / d), min(1.0, (c + m) / d))


def load_pool(families=None, limit_per_family=4000):
    pool = {f: [] for f in (families or ["diff", "int", "identity", "eq"])}
    for split in ["train", "iid", "ood", "val"]:
        path = os.path.join(_ROOT, "benchmark", f"{split}.jsonl")
        if not os.path.exists(path):
            continue
        with open(path) as f:
            for line in f:
                d = json.loads(line)
                if not d.get("supported"):
                    continue
                fam = d["family"]
                if fam in pool and len(pool[fam]) < limit_per_family:
                    pool[fam].append(d)
    return pool


def perturb_expr(s: str, rng: random.Random):
    """Return a definitely-different expression string, or None."""
    import re
    cands = [f"({s}) + 1", f"2 * ({s})", f"({s}) - ({s}) + ({s})"]
    nums = re.findall(r"\d+", s)
    if nums:
        k = rng.choice(nums)
        new = str(int(k) + rng.choice([1, 2, -1]))
        cands.append(s.replace(k, new, 1))
    rng.shuffle(cands)
    return cands


def corruption_is_genuine(fam, goal, rhs, var, ans_new) -> bool:
    """sympy pre-filter: is ans_new genuinely WRONG (mathematically)?"""
    try:
        if fam == "diff":
            f = sympy.diff(sympy.sympify(goal), sympy.Symbol(var))
            return sympy.simplify(sympy.sympify(ans_new) - f) != 0
        if fam == "int":
            F = sympy.sympify(ans_new)
            f = sympy.sympify(goal)
            return sympy.simplify(sympy.diff(F, sympy.Symbol(var)) - f) != 0
        if fam == "identity":
            return True  # true/false flip is always wrong
        if fam == "eq":
            # numeric residual test (complex Horner) -- fast, no simplify
            data = json.loads(ans_new) if isinstance(ans_new, str) else ans_new
            roots = data["roots"] if isinstance(data, dict) else data
            f = sympy.sympify(f"({goal}) - ({rhs or 0})")
            poly = sympy.Poly(f, sympy.Symbol(var))
            coeffs = [complex(c) for c in poly.all_coeffs()]
            scale = max(abs(c) for c in coeffs) or 1.0
            deg = poly.degree()
            total = 0
            for r in roots:
                try:
                    rv = complex(sympy.sympify(str(r["root"])))
                except Exception:
                    return True
                val = 0j
                for c in coeffs:
                    val = val * rv + c
                bound = 1e-8 * scale * (1.0 + abs(rv)) ** max(deg, 1)
                if abs(val) > bound:
                    return True
                total += int(r["mult"])
            return total != deg
    except Exception:
        return True  # unparsable => wrong
    return True


def mutate_eq(roots, rng):
    import copy
    r2 = copy.deepcopy(roots)
    mode = rng.choice(["drop", "shift", "mult"])
    if mode == "drop" and len(r2) > 1:
        r2.pop()
    elif mode == "shift":
        r = rng.choice(r2)
        try:
            v = sympy.sympify(str(r["root"])) + rng.choice([1, 2, -1])
            r["root"] = sympy.sstr(v)
        except Exception:
            r["root"] = str(int(sympy.sympify(str(r["root"]))) + 1)
    else:
        r2[0]["mult"] = int(r2[0]["mult"]) + 1
    return json.dumps(r2)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=N_PER_FAMILY)
    ap.add_argument("--seed", type=int, default=20261215)
    args = ap.parse_args()
    rng = random.Random(args.seed)

    pool = load_pool()
    report = {"seed": args.seed, "n_per_family": args.n, "families": {}}

    for fam, insts in pool.items():
        rng.shuffle(insts)
        n_valid = n_fr = n_cor = n_fa = 0
        valid_rejected_examples = []
        corrupt_accepted_examples = []
        for inst in insts:
            if n_valid >= args.n and n_cor >= args.n:
                break
            goal, rhs, var = inst["goal"], inst.get("rhs"), inst.get("var", "x")
            truth = inst["ground_truth"]
            # ---- valid answers ----
            if n_valid < args.n:
                if fam == "identity":
                    ans = "true" if truth == "true" else "false"
                elif fam == "eq":
                    ans = _eq_answer(truth)
                else:
                    ans = truth
                seed = V.seed_for(inst["pid"], "L4", "audit-valid")
                cr = V.check_answer(fam, goal, rhs, var, ans, seed, "L4")
                n_valid += 1
                if not cr.ok:
                    n_fr += 1
                    if len(valid_rejected_examples) < 3:
                        valid_rejected_examples.append(
                            {"pid": inst["pid"], "reason": cr.reason})
            # ---- corruptions ----
            if n_cor < args.n:
                made = False
                for cand in _corruptions(fam, goal, rhs, var, truth, rng):
                    if not corruption_is_genuine(fam, goal, rhs, var, cand):
                        continue
                    seed = V.seed_for(inst["pid"], "L4", "audit-corrupt")
                    cr = V.check_answer(fam, goal, rhs, var, cand, seed, "L4")
                    n_cor += 1
                    if cr.ok:
                        n_fa += 1
                        if len(corrupt_accepted_examples) < 3:
                            corrupt_accepted_examples.append(
                                {"pid": inst["pid"], "answer": str(cand)[:80]})
                    made = True
                    break
                if not made:
                    continue
        far, far_lo, far_hi = wilson(n_fa, n_cor)
        frr, frr_lo, frr_hi = wilson(n_fr, n_valid)
        report["families"][fam] = {
            "n_valid": n_valid, "false_rejects": n_fr,
            "false_reject_rate": round(frr, 6),
            "false_reject_ci95": [round(frr_lo, 6), round(frr_hi, 6)],
            "n_corrupt": n_cor, "false_accepts": n_fa,
            "false_accept_rate": round(far, 6),
            "false_accept_ci95": [round(far_lo, 6), round(far_hi, 6)],
            "valid_rejected_examples": valid_rejected_examples,
            "corrupt_accepted_examples": corrupt_accepted_examples,
        }
        print(f"{fam}: FR {n_fr}/{n_valid}  FA {n_fa}/{n_cor}", flush=True)

    out = os.path.join(_ROOT, "results", "verifier_audit.json")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w") as f:
        json.dump(report, f, indent=1, sort_keys=True)
    print("wrote", out)


def _eq_answer(truth):
    """ground_truth -> verifier answer JSON: {"roots": [{"root","mult"}]}.
    Numeric GT roots (re, im) become 're + im*I' strings."""
    if isinstance(truth, str):
        truth = json.loads(truth)
    if isinstance(truth, dict) and "numeric" in truth:
        roots = []
        for r in truth["numeric"]:
            re, im, m = float(r["re"]), float(r["im"]), int(r["mult"])
            root = f"{re!r}" if im == 0 else f"({re!r} + {im!r}*I)"
            roots.append({"root": root, "mult": m})
        return json.dumps({"roots": roots})
    return json.dumps({"roots": truth})


def _corruptions(fam, goal, rhs, var, truth, rng):
    if fam in ("diff", "int"):
        return perturb_expr(str(truth), rng)
    if fam == "identity":
        return ["true" if str(truth) == "false" else "false"]
    if fam == "eq":
        if isinstance(truth, str):
            truth = json.loads(truth)
        if isinstance(truth, dict) and "numeric" in truth:
            truth = _eq_answer(truth)
            truth = json.loads(truth)["roots"]
        return [json.dumps({"roots": json.loads(mutate_eq(truth, rng))})]
    return []


if __name__ == "__main__":
    main()
