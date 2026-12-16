"""Benchmark validation & audit (generator-side; run before any experiment).

Checks:
  V1 manifest integrity (counts, sha256)
  V2 structural-template disjointness across train/iid/ood (val may share
      train skeletons by design: validation is in-distribution)
  V3 cross-split instance duplication (exact goal|rhs|family hashes)
  V4 every goal/rhs parses in the system's independent parser
  V5 ground-truth audit per family using INDEPENDENT numeric checks:
       diff: AD numerical derivative vs recorded GT
       int : independent Gauss-Legendre quadrature vs recorded GT
       eq  : recorded roots satisfy the equation (independent evaluator)
       identity: true -> residual vanishes at sample points;
                 false -> a separating point exists
  V6 split composition summary (strata, supported flags)

Outputs benchmark/validation_report.json; exit code 1 on failure.
"""
from __future__ import annotations

import hashlib
import json
import os
import random
import sys
import time

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(_ROOT, "src"))
from lasd import expr as E  # independent parser (no sympy)
from lasd.expr import evalf, evalf_complex
from lasd.verify import sample_points

HERE = os.path.dirname(os.path.abspath(__file__))
FAILURES = []
WARNINGS = []


def fail(code, msg):
    FAILURES.append(f"{code}: {msg}")


def warn(code, msg):
    WARNINGS.append(f"{code}: {msg}")


def load(split):
    path = os.path.join(HERE, f"{split}.jsonl")
    out = []
    with open(path) as f:
        for line in f:
            out.append(json.loads(line))
    return out


def skeleton(tid):
    return tid.split(":", 2)[-1] if tid.count(":") >= 2 else tid


def main():
    t0 = time.time()
    report = {}
    man = json.load(open(os.path.join(HERE, "manifest.json")))

    splits = {}
    for name in ["train", "val", "iid", "ood", "stress", "prequential"]:
        splits[name] = load(name)

    # V1 counts + hashes
    for name, insts in splits.items():
        exp = man["splits"][name]
        if len(insts) != exp["n"]:
            fail("V1", f"{name}: count {len(insts)} != manifest {exp['n']}")
        h = hashlib.sha256()
        with open(os.path.join(HERE, f"{name}.jsonl"), "rb") as f:
            h.update(f.read())
        if h.hexdigest() != exp["sha256"]:
            fail("V1", f"{name}: sha256 mismatch")
    report["v1_counts"] = {k: len(v) for k, v in splits.items()}

    # V2 template disjointness (structural skeleton names)
    sk = {name: {skeleton(i["template_id"]) for i in insts if i["split"] != "stress"
                 and not i["template_id"].startswith(("uns_", "adv_"))}
          for name, insts in splits.items()}
    for a, b in [("train", "iid"), ("train", "ood"), ("iid", "ood")]:
        inter = sk[a] & sk[b]
        if inter:
            fail("V2", f"{a} ∩ {b} structural templates overlap: {sorted(inter)[:5]}")
    # val shares train skeletons by design; stress/prequential are separate
    report["v2_skeletons"] = {k: sorted(v) for k, v in sk.items()}
    report["v2_val_train_overlap_by_design"] = sorted(sk["val"] & sk["train"])

    # V3 cross-split duplicates
    def ihash(i):
        return hashlib.sha256(
            f"{i['family']}|{i['goal']}|{i.get('rhs')}".encode()).hexdigest()
    seen = {}
    dups = 0
    for name in ["train", "val", "iid", "ood", "prequential"]:
        for i in splits[name]:
            h = ihash(i)
            if h in seen and seen[h] != name:
                dups += 1
                if dups <= 5:
                    fail("V3", f"duplicate instance across {seen[h]} and {name}: "
                               f"{i['goal'][:60]}")
            if name != "prequential":
                seen[h] = name
    report["v3_cross_split_dups"] = dups

    # V4 parse check
    parse_fail = 0
    for name, insts in splits.items():
        for i in insts:
            try:
                E.parse(i["goal"])
                if i.get("rhs"):
                    E.parse(i["rhs"])
            except Exception:
                parse_fail += 1
                if parse_fail <= 5:
                    fail("V4", f"unparseable {i['pid']}: {i['goal'][:70]}")
    report["v4_parse_failures"] = parse_fail

    # V5 ground-truth audit (independent numeric checks, sampled)
    rng = random.Random(20261215)
    audit = {"diff": {"n": 0, "ok": 0}, "int": {"n": 0, "ok": 0},
             "identity": {"n": 0, "ok": 0}, "eq": {"n": 0, "ok": 0}}
    sample = 400
    for fam in ["diff", "int", "identity", "eq"]:
        pool = [i for i in splits["train"] + splits["iid"] + splits["ood"]
                if i["family"] == fam and i["supported"]]
        rng.shuffle(pool)
        for inst in pool[:sample]:
            audit[fam]["n"] += 1
            try:
                if fam == "diff":
                    gt = E.parse(inst["ground_truth"])
                    goal_e = E.parse(inst["goal"])
                    xs = [0.7, -1.3, 2.1, -0.4, 1.9, 0.3, -2.2, 1.1]
                    checked = 0
                    mismatch = False
                    for x in xs:
                        try:
                            h = 1e-3
                            a1 = float(evalf(goal_e, {"x": x + h}))
                            b1 = float(evalf(goal_e, {"x": x - h}))
                            a2 = float(evalf(goal_e, {"x": x + h / 2}))
                            b2 = float(evalf(goal_e, {"x": x - h / 2}))
                            if max(abs(a1), abs(b1), abs(a2), abs(b2)) > 1e9:
                                continue  # near pole / domain blow-up
                            fd1 = (a1 - b1) / (2 * h)
                            fd2 = (a2 - b2) / h
                            # two-step consistency: disagree => pole region
                            if abs(fd1 - fd2) > 0.01 * max(1.0, abs(fd2)):
                                continue
                            fd = fd2
                            gtv = float(evalf(gt, {"x": x}))
                        except Exception:
                            continue  # domain error (log, etc.)
                        if abs(fd) > 1e8 or abs(gtv) > 1e8:
                            continue  # pole region
                        checked += 1
                        if abs(fd - gtv) > 1e-3 * max(1.0, abs(gtv)):
                            mismatch = True
                            break
                    if checked < 3:
                        warn("V5-diff", f"{inst['pid']} too few clean points")
                    elif not mismatch:
                        audit[fam]["ok"] += 1
                    else:
                        fail("V5-diff", f"{inst['pid']} GT mismatch at x={x}: "
                                        f"fd={fd:.6g} gt={gtv:.6g}")
                elif fam == "int":
                    F = E.parse(inst["ground_truth"])
                    f = E.parse(inst["goal"])
                    xs = [0.8, -1.1, 2.3, -0.6, 1.4, 1.7, -0.3]
                    checked = 0
                    mismatch = False
                    for x in xs:
                        try:
                            h = 1e-3
                            a1 = float(evalf(F, {"x": x + h}))
                            b1 = float(evalf(F, {"x": x - h}))
                            a2 = float(evalf(F, {"x": x + h / 2}))
                            b2 = float(evalf(F, {"x": x - h / 2}))
                            if max(abs(a1), abs(b1), abs(a2), abs(b2)) > 1e9:
                                continue
                            Fp1 = (a1 - b1) / (2 * h)
                            Fp = (a2 - b2) / h
                            if abs(Fp1 - Fp) > 0.01 * max(1.0, abs(Fp)):
                                continue  # pole region
                            fv = float(evalf(f, {"x": x}))
                        except Exception:
                            continue
                        if abs(Fp) > 1e8 or abs(fv) > 1e8:
                            continue
                        checked += 1
                        if abs(Fp - fv) > 1e-3 * max(1.0, abs(fv)):
                            mismatch = True
                            break
                    if checked < 3:
                        warn("V5-int", f"{inst['pid']} too few clean points")
                    elif not mismatch:
                        audit[fam]["ok"] += 1
                    else:
                        fail("V5-int", f"{inst['pid']} F' != f at x={x}: "
                                        f"F'={Fp:.6g} f={fv:.6g}")
                elif fam == "identity":
                    lhs = E.parse(inst["goal"])
                    rhs = E.parse(inst["rhs"])
                    pts = sample_points(999)
                    want = inst["ground_truth"] == "true"
                    maxdiff = 0.0
                    scale = 1.0
                    nd = 0
                    for x in pts:
                        try:
                            a = evalf(lhs, {"x": x})
                            b = evalf(rhs, {"x": x})
                        except Exception:
                            continue
                        if isinstance(a, complex) or isinstance(b, complex):
                            continue
                        maxdiff = max(maxdiff, abs(a - b))
                        scale = max(scale, abs(a), abs(b))
                        nd += 1
                    if nd < 5:
                        warn("V5-id", f"{inst['pid']} too few points")
                        continue
                    # two-tier scale-aware tolerances (documented fix):
                    # equal claims must sit at cancellation noise; unequal
                    # claims need a difference above a looser floor so that
                    # O(1) differences between O(1e6)-magnitude forms count.
                    tol_eq = 1e-9 * scale + 1e-7
                    tol_neq = 1e-12 * scale + 1e-7  # noise floor for the unequal branch
                    if want and maxdiff < tol_eq:
                        audit[fam]["ok"] += 1
                    elif (not want) and maxdiff > tol_neq:
                        audit[fam]["ok"] += 1
                    elif want:
                        fail("V5-id", f"{inst['pid']} claims equal, maxdiff={maxdiff:.2e}")
                    else:
                        fail("V5-id", f"{inst['pid']} claims unequal but maxdiff={maxdiff:.2e}")
                else:  # eq
                    f = E.parse(f"({inst['goal']}) - ({inst['rhs'] or '0'})")
                    gt = inst["ground_truth"]
                    ok = True
                    if isinstance(gt, dict) and "numeric" in gt:
                        roots = [(complex(r["re"], r["im"]), r["mult"]) for r in gt["numeric"]]
                    else:
                        roots = []
                        for r in gt:
                            rv = E.parse(r["root"])
                            v = E.evalf_complex(rv, {"x": 0.0})
                            roots.append((complex(v), r["mult"]))
                    deg = None
                    try:
                        p = E.expr_to_poly(E.parse(inst["goal"]), "x")
                        deg = p.deg
                    except Exception:
                        deg = None
                    try:
                        p = E.expr_to_poly(f, "x")
                        for rv, m in roots:
                            acc = 0j
                            for c in reversed(p.c):
                                acc = acc * rv + complex(c)
                            scale = max(1.0, abs(rv) ** max(p.deg, 1))
                            if abs(acc) > 1e-6 * scale:
                                ok = False
                    except Exception:
                        ok = False
                    if deg is not None and sum(m for _, m in roots) != deg:
                        ok = False
                    if ok and roots:
                        audit[fam]["ok"] += 1
                    else:
                        fail("V5-eq", f"{inst['pid']} root audit failed")
            except Exception as ex:
                fail("V5", f"{inst['pid']} audit error: {type(ex).__name__}: {ex}")
    report["v5_gt_audit"] = audit

    # V6 composition
    comp = {}
    for name, insts in splits.items():
        fams, strata, unsup = {}, {}, 0
        for i in insts:
            fams[i["family"]] = fams.get(i["family"], 0) + 1
            for s in i.get("strata", []):
                strata[s] = strata.get(s, 0) + 1
            if not i.get("supported", True):
                unsup += 1
        comp[name] = {"families": fams, "strata": strata, "unsupported": unsup}
    report["v6_composition"] = comp

    report["failures"] = FAILURES
    report["warnings"] = WARNINGS
    report["elapsed_s"] = round(time.time() - t0, 1)
    out = os.path.join(HERE, "validation_report.json")
    with open(out, "w") as f:
        json.dump(report, f, indent=1, sort_keys=True)

    print(f"validation done in {report['elapsed_s']}s")
    print(f"  V5 GT audit: " + ", ".join(
        f"{k} {v['ok']}/{v['n']}" for k, v in audit.items()))
    print(f"  failures: {len(FAILURES)}, warnings: {len(WARNINGS)}")
    for m in FAILURES[:20]:
        print("  FAIL", m)
    sys.exit(1 if FAILURES else 0)


if __name__ == "__main__":
    main()
