"""Post hoc selection-quality analysis of the LLM strategist, from existing records.

Unit: the ROOT decision (first operator in each episode's op_trace). The root
choice is made before any wall-clock budget is consumed, so it is free of the
latency confound that dominates episode outcomes.

Rule (post hoc, written here from the SYSTEM_PROMPT examples in
src/lasd/strategist.py; NOT from any outcome data):
  diff: sum -> linearity_diff ; product -> product_rule_diff ; composition -> chain_rule_diff
  int : sum -> linearity_int ; ln or (product with trig/exp) -> parts_int ;
        quotient -> partial_fractions_int ; composition -> substitution_int
  otherwise the prescribed set is {direct_<family>}.
Families eq and identity have no rule here and are reported as unclassified.
"""
import sys, json, os, glob, hashlib, collections, math
sys.path.insert(0, "/home/user/lasd/analysis/step1")
sys.path.insert(0, "/home/user/lasd/src")
from load import SW, load, test_only, pct
from lasd import operators as O
from lasd.problems import features_from

BENCH = "/home/user/lasd/benchmark"
SPLITS = ["val", "iid", "ood", "stress", "prequential"]


def wilson(k, n, z=1.96):
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (100 * (c - h), 100 * (c + h))


def bench_map():
    m = {}
    for s in SPLITS:
        p = os.path.join(BENCH, f"{s}.jsonl")
        if not os.path.exists(p):
            continue
        for line in open(p):
            d = json.loads(line)
            m[d["pid"]] = d
    return m


BM = bench_map()
_fcache = {}


def feats(inst):
    key = (inst["family"], inst["goal"], inst.get("rhs"), inst.get("var") or "x")
    if key not in _fcache:
        try:
            _fcache[key] = features_from(*key)
        except Exception:
            _fcache[key] = {}
    return _fcache[key]


def prescribed(inst):
    fam = inst["family"]
    f = feats(inst)
    P = set()
    if fam == "diff":
        if f.get("is_sum"): P.add("linearity_diff")
        if f.get("is_product"): P.add("product_rule_diff")
        if f.get("composition"): P.add("chain_rule_diff")
    elif fam == "int":
        if f.get("is_sum"): P.add("linearity_int")
        if f.get("has_ln") or (f.get("is_product") and (f.get("has_trig") or f.get("has_exp"))):
            P.add("parts_int")
        if f.get("is_quotient"): P.add("partial_fractions_int")
        if f.get("composition"): P.add("substitution_int")
    else:
        return None  # unclassified families
    # restrict the rule to operators that are actually applicable (uses the operator's own precondition, not the feature flag)
    return P & set(applicable(inst))


_acache = {}


def applicable(inst):
    key = (inst["family"], inst["goal"], inst.get("rhs"), inst.get("var") or "x")
    if key not in _acache:
        _acache[key] = O.applicable_ops(*key)
    return list(_acache[key])


def root_type(op, P, fam):
    if op is None:
        return "none"
    if op.startswith("direct_"):
        return "direct"
    if P is not None and op in P:
        return "prescribed_decomp"
    return "other_decomp"


def arm_records(arm, split):
    p = os.path.join(SW, f"{arm}__{split}.jsonl")
    if not os.path.exists(p):
        return []
    _, recs = load(p)
    return test_only(recs)


if __name__ == "__main__":
    ARMS = ["llm_only", "llm_retrieval", "llm_bandit", "sd_analogue"]
    print("== A. root-choice match to structural rule (diff, int); chance = expected match if choosing uniformly from applicable ops ==")
    print("arm            fam   split      n   direct%  prescr%  other%  match%[95%CI]  chance%")
    rows_all = []
    for arm in ARMS:
        for fam in ["diff", "int"]:
            agg = collections.Counter(); chance_sum = 0.0; chance_n = 0
            for split in ["val", "iid", "ood", "stress"]:
                recs = arm_records(arm, split)
                for r in recs:
                    if r["family"] != fam:
                        continue
                    inst = BM.get(r["pid"])
                    if inst is None:
                        continue
                    P = prescribed(inst)
                    A = applicable(inst)
                    Peff = P if P else {f"direct_{fam}"}
                    chance = len(Peff & set(A)) / len(A) if A else 0.0
                    chance_sum += chance; chance_n += 1
                    op = (r.get("op_trace") or [None])[0]
                    rt = root_type(op, P, fam)
                    agg["n"] += 1
                    agg[rt] += 1
                    match = (op in Peff) if op else False
                    agg["match"] += int(match)
                    rows_all.append((arm, fam, split, r["pid"], op, rt, match, chance))
            n = agg["n"]
            if n == 0:
                continue
            lo, hi = wilson(agg["match"], n)
            print(f"{arm:14s} {fam:5s} {'all':9s} {n:4d} {pct(agg['direct'],n):7.1f} {pct(agg['prescribed_decomp'],n):8.1f} "
                  f"{pct(agg['other_decomp'],n):7.1f}  {pct(agg['match'],n):5.1f} [{lo:4.1f},{hi:4.1f}]  {100*chance_sum/chance_n:6.1f}")
    # unclassified families: root distribution only
    print()
    print("== B. root-op distribution by family (all splits, test phase); eq/identity not rule-classified ==")
    for arm in ARMS:
        for fam in ["diff", "int", "eq", "identity"]:
            c = collections.Counter()
            for split in SPLITS:
                for r in arm_records(arm, split):
                    if r["family"] == fam:
                        c[(r.get("op_trace") or ["NONE"])[0]] += 1
            tot = sum(c.values())
            if tot:
                top = ", ".join(f"{k}:{v}" for k, v in c.most_common(5))
                print(f"{arm:14s} {fam:9s} n={tot:5d}  top: {top}")

    print()
    print("== C. variation across instances: same instance, different arm (root agreement) ==")
    trip = ["llm_only", "llm_retrieval", "llm_bandit"]
    for fam in ["diff", "int"]:
        per = collections.defaultdict(dict)
        for arm in trip:
            for split in ["val", "iid", "ood", "stress"]:
                for r in arm_records(arm, split):
                    if r["family"] == fam:
                        per[r["pid"]][arm] = (r.get("op_trace") or [None])[0]
        pairs = [("llm_only", "llm_bandit"), ("llm_retrieval", "llm_bandit"), ("llm_only", "llm_retrieval")]
        for a, b in pairs:
            both = [p for p in per if a in per[p] and b in per[p]]
            agree = sum(1 for p in both if per[p][a] == per[p][b])
            # chance agreement if each picks uniformly from applicable ops
            ch = 0.0
            for p in both:
                inst = BM.get(p)
                if inst:
                    A = applicable(inst)
                    ch += 1.0 / len(A) if A else 0.0
            ch /= max(1, len(both))
            lo, hi = wilson(agree, len(both))
            print(f"{fam:5s} {a:14s} vs {b:14s} n={len(both):5d} agree={pct(agree,len(both)):5.1f}% [{lo:4.1f},{hi:4.1f}] chance~{100*ch:5.1f}%")
        # within-template consistency for llm_bandit
        tmpl = collections.defaultdict(list)
        for p, d in per.items():
            if "llm_bandit" in d and p in BM:
                tmpl[BM[p].get("template_id")].append(d["llm_bandit"])
        cons = [collections.Counter(v).most_common(1)[0][1] / len(v) for v in tmpl.values() if len(v) >= 3]
        if cons:
            print(f"{fam:5s} llm_bandit within-template modal-choice share: mean={100*sum(cons)/len(cons):.1f}% over {len(cons)} templates with >=3 instances")

    print()
    print("== D. position effect (main arms: shuffled order reconstructed from code, sha256(pid|root|op)) ==")
    for arm in ["llm_only", "llm_retrieval", "llm_bandit"]:
        for split in ["val", "iid", "ood"]:
            obs = collections.Counter(); exp = collections.Counter(); direct_pos = collections.Counter()
            for r in arm_records(arm, split):
                if r["family"] != "diff" or not r.get("op_trace"):
                    continue
                inst = BM.get(r["pid"])
                if inst is None:
                    continue
                A = applicable(inst)
                L = sorted(A, key=lambda a: hashlib.sha256(f"{r['pid']}|root|{a}".encode()).hexdigest())
                op = r["op_trace"][0]
                for k in range(len(L)):
                    exp[k] += 1.0 / len(L)
                if op in L:
                    obs[L.index(op)] += 1
                    if op.startswith("direct_"):
                        direct_pos[L.index(op)] += 1
            n = sum(obs.values())
            if n == 0:
                continue
            print(f"{arm:14s} {split:4s} diff root n={n}  " + "  ".join(
                f"pos{k}: chosen {100*obs[k]/n:5.1f}% (direct {direct_pos[k]})" for k in range(4)))
    # natural order (A4) on the first 500 val diff records
    p = os.path.join(SW, "llm_bandit__val__A4_no_shuffle.jsonl")
    _, rs = load(p)
    rs = test_only(rs)
    pos = collections.Counter(); n = 0
    for r in rs:
        inst = BM.get(r["pid"])
        if inst is None or not r.get("op_trace"):
            continue
        A = applicable(inst)  # engine order when shuffle is off = REGISTRY order
        L = [s for s in O.REGISTRY.keys() if s in A]
        op = r["op_trace"][0]
        if op in L:
            pos[L.index(op)] += 1; n += 1
    print(f"A4 natural order (no shuffle; registry order), n={n}: " + "  ".join(f"pos{k}: {100*pos[k]/n:5.1f}%" for k in sorted(pos)))

    print()
    print("== E. evidence and bandit-statistics contrasts (root choice, latency-free) ==")
    def rootmap(arm, split, fam="diff"):
        return {r["pid"]: (r.get("op_trace") or [None])[0] for r in arm_records(arm, split) if r["family"] == fam}
    for split in ["val", "iid", "ood"]:
        m = {a: rootmap(a, split) for a in trip}
        for a in trip:
            ok = [p for p in m[a] if p in BM]
            dec = sum(1 for p in ok if m[a][p] and not m[a][p].startswith("direct_"))
            match = sum(1 for p in ok if (m[a][p] in (prescribed(BM[p]) or {"direct_diff"})))
            print(f"diff {split:4s} {a:14s} n={len(ok)} decomposition={pct(dec,len(ok)):5.1f}%  match={pct(match,len(ok)):5.1f}%")
        # bandit vs retrieval differ ONLY by the STATISTICAL SUGGESTION line (verified in strategist.select)
        both = [p for p in m["llm_bandit"] if p in m["llm_retrieval"] and p in BM]
        diff_root = [p for p in both if m["llm_bandit"][p] != m["llm_retrieval"][p]]
        to_match = sum(1 for p in diff_root if m["llm_bandit"][p] in (prescribed(BM[p]) or {"direct_diff"}))
        from_match = sum(1 for p in diff_root if m["llm_retrieval"][p] in (prescribed(BM[p]) or {"direct_diff"}))
        print(f"   bandit vs retrieval: root differs on {len(diff_root)}/{len(both)}; bandit-choice matches rule on {to_match}, retrieval-choice matches on {from_match}")
    # A3 (no memory) vs main on the same first 500 val diff pids
    _, a3 = load(os.path.join(SW, "llm_bandit__val__A3_no_memory.jsonl"))
    a3 = {r["pid"]: (r.get("op_trace") or [None])[0] for r in test_only(a3)}
    main = rootmap("llm_bandit", "val")
    pids = list(a3.keys())
    dec_main = sum(1 for p in pids if main.get(p) and not main[p].startswith("direct_"))
    dec_a3 = sum(1 for p in pids if a3.get(p) and not a3[p].startswith("direct_"))
    mt_main = sum(1 for p in pids if main.get(p) in (prescribed(BM[p]) or {"direct_diff"}))
    mt_a3 = sum(1 for p in pids if a3.get(p) in (prescribed(BM[p]) or {"direct_diff"}))
    print(f"A3 vs main on the first 500 val diff pids (n={len(pids)}): decomposition main {dec_main} vs no-memory {dec_a3}; rule-match main {mt_main} vs no-memory {mt_a3}")
