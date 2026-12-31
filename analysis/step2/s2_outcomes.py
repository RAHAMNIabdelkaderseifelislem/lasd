"""Post hoc: outcomes by root type vs direct arm on the same instances; position
effects vs uniform expectation; structure-class breakdown; 2x2 (memory x bandit
statistics line) at the root, on the 500 val diff instances. Latency-free root
decisions; outcomes include the wall budget and are reported as such."""
import sys, os, collections, hashlib
sys.path.insert(0, "/home/user/lasd/analysis/step2")
from s1_selection import (BM, SW, load, test_only, pct, wilson, prescribed,
                          applicable, root_type, arm_records, feats)

def root_op(r):
    return (r.get("op_trace") or [None])[0]

def direct_map(split):
    _, recs = load(os.path.join(SW, f"direct__{split}.jsonl"))
    return {r["pid"]: r["status"] for r in test_only(recs)}

# ---- F. structure class x arm: share of rule-prescribed op chosen -------------
print("== F. structure class: how often the root choice is the rule-prescribed op ==")
print("arm            fam  class                 n    prescr_chosen%  direct%  other%")
CLASS = {
    "diff": [("sum", lambda f: f.get("is_sum")),
             ("product", lambda f: f.get("is_product") and not f.get("is_sum")),
             ("composition", lambda f: f.get("_chain_applicable") and not f.get("is_sum") and not f.get("is_product")),
             ("other", lambda f: not (f.get("is_sum") or f.get("is_product") or f.get("_chain_applicable")))],
    "int": [("sum", lambda f: f.get("is_sum")),
            ("ln/trig/exp product", lambda f: (f.get("has_ln") or (f.get("is_product") and (f.get("has_trig") or f.get("has_exp")))) and not f.get("is_sum")),
            ("quotient", lambda f: f.get("is_quotient") and not f.get("is_sum")),
            ("composition", lambda f: f.get("composition") and not f.get("is_sum") and not f.get("is_quotient")),
            ("other", lambda f: True)],
}
def classify(fam, f):
    for name, pred in CLASS[fam]:
        try:
            if pred(f):
                return name
        except Exception:
            pass
    return "other"
for arm in ["llm_only", "llm_retrieval", "llm_bandit", "sd_analogue"]:
    for fam in ["diff", "int"]:
        agg = collections.defaultdict(collections.Counter)
        for split in ["val", "iid", "ood", "stress"]:
            for r in arm_records(arm, split):
                if r["family"] != fam:
                    continue
                inst = BM.get(r["pid"])
                if inst is None:
                    continue
                f = dict(feats(inst))
                f["_chain_applicable"] = "chain_rule_diff" in applicable(inst)
                c = classify(fam, f)
                P = prescribed(inst)
                op = root_op(r)
                agg[c]["n"] += 1
                agg[c]["presc"] += int(bool(P) and op in P)
                agg[c]["direct"] += int(bool(op) and op.startswith("direct_"))
                agg[c]["other"] += int(bool(op) and not op.startswith("direct_") and not (P and op in P))
        for c, v in agg.items():
            n = v["n"]
            print(f"{arm:14s} {fam:4s} {c:20s} {n:4d}   {pct(v['presc'],n):8.1f}      {pct(v['direct'],n):6.1f}  {pct(v['other'],n):6.1f}")

# ---- G. outcomes by root type vs direct arm on the same pids -------------------
print()
print("== G. outcome by root type, vs direct arm on the same instances (test phase; outcome includes wall budget) ==")
print("arm            fam  split  root_type         n   verified%  budget%  direct_arm_verified%(same pids)")
for arm in ["llm_only", "llm_retrieval", "llm_bandit", "sd_analogue"]:
    for fam in ["diff", "int"]:
        for split in ["val", "iid", "ood"]:
            dm = direct_map(split)
            groups = collections.defaultdict(list)
            for r in arm_records(arm, split):
                if r["family"] != fam or r["pid"] not in BM:
                    continue
                P = prescribed(BM[r["pid"]])
                rt = root_type(root_op(r), P, fam)
                groups[rt].append(r)
            for rt in ["direct", "prescribed_decomp", "other_decomp"]:
                rs = groups.get(rt, [])
                n = len(rs)
                if n == 0:
                    continue
                ver = sum(1 for r in rs if r["status"] == "verified")
                bud = sum(1 for r in rs if r["status"] == "budget")
                dv = sum(1 for r in rs if dm.get(r["pid"]) == "verified")
                print(f"{arm:14s} {fam:4s} {split:5s} {rt:17s} {n:4d}   {pct(ver,n):7.1f}   {pct(bud,n):6.1f}   {pct(dv,n):6.1f}")

# ---- H. position effects -------------------------------------------------------
print()
print("== H. position effect on shuffled lists (diff, val+iid+ood): observed vs uniform-choice expectation ==")
for arm in ["llm_only", "llm_retrieval", "llm_bandit"]:
    obs = collections.Counter(); exp = collections.Counter(); N = 0
    pres_at = collections.defaultdict(lambda: [0, 0])  # position -> [episodes with prescribed op at pos, chose it]
    for split in ["val", "iid", "ood"]:
        for r in arm_records(arm, split):
            if r["family"] != "diff" or not r.get("op_trace") or r["pid"] not in BM:
                continue
            inst = BM[r["pid"]]
            A = applicable(inst)
            L = sorted(A, key=lambda a: hashlib.sha256(f"{r['pid']}|root|{a}".encode()).hexdigest())
            op = root_op(r)
            N += 1
            for k in range(len(L)):
                exp[k] += 1.0 / len(L)
            if op in L:
                obs[L.index(op)] += 1
            P = prescribed(inst) or {"direct_diff"}
            for p_op in P:
                if p_op in L:
                    k = L.index(p_op)
                    pres_at[k][0] += 1
                    pres_at[k][1] += int(op == p_op)
                    break
    print(f"{arm}: episodes={N}")
    for k in range(3):
        e = 100 * exp[k] / N
        print(f"   pos{k}: chosen {pct(obs[k], N):5.1f}% vs uniform-expected {e:5.1f}%   | prescribed op at pos{k}: n={pres_at[k][0]}, chosen {pct(pres_at[k][1], pres_at[k][0]):5.1f}%")

# ---- I. 2x2 on the 500 val diff instances (root level) -------------------------
print()
print("== I. 2x2 on the same 500 val diff instances: memory x bandit-statistics line (root decomposition / rule match) ==")
def rootmap(arm):
    return {r["pid"]: root_op(r) for r in arm_records(arm, "val") if r["family"] == "diff"}
cells = {"no memory, no stats (llm_only)": rootmap("llm_only"),
         "memory, no stats (llm_retrieval)": rootmap("llm_retrieval"),
         "memory, stats (llm_bandit)": rootmap("llm_bandit")}
_, a3 = load(os.path.join(SW, "llm_bandit__val__A3_no_memory.jsonl"))
cells["no memory, stats (A3)"] = {r["pid"]: root_op(r) for r in test_only(a3)}
pids = sorted(set(cells["memory, stats (llm_bandit)"]) & set(cells["no memory, stats (A3)"]) & set(cells["no memory, no stats (llm_only)"]) & set(cells["memory, no stats (llm_retrieval)"]))
print(f"common pids: {len(pids)}")
for name, m in cells.items():
    dec = sum(1 for p in pids if m.get(p) and not m[p].startswith("direct_"))
    match = sum(1 for p in pids if m.get(p) in (prescribed(BM[p]) or {"direct_diff"}))
    print(f"   {name:36s} decomposition={pct(dec,len(pids)):5.1f}%  rule-match={pct(match,len(pids)):5.1f}%")

# where stats line differs from memory-only: what does the bandit choose?
diffp = [p for p in pids if cells["memory, stats (llm_bandit)"].get(p) != cells["memory, no stats (llm_retrieval)"].get(p)]
bc = collections.Counter(cells["memory, stats (llm_bandit)"].get(p) for p in diffp)
rc = collections.Counter(cells["memory, no stats (llm_retrieval)"].get(p) for p in diffp)
print(f"stats line changed the root choice on {len(diffp)} instances (vs memory-only).")
print(f"   bandit choices there: {bc.most_common(6)}")
print(f"   memory-only choices there: {rc.most_common(6)}")

# ---- J. budget vs selection: outcome of non-budget episodes ---------------------
print()
print("== J. non-budget episodes: verified share (selection-quality signal free of the wall budget) ==")
print("arm            fam  split  episodes  budget%  non-budget_n  non-budget_verified%  budget_eps_with_decomp_root%")
for arm in ["llm_only", "llm_retrieval", "llm_bandit", "sd_analogue"]:
    for fam in ["diff", "int"]:
        for split in ["val", "iid", "ood"]:
            rs = [r for r in arm_records(arm, split) if r["family"] == fam]
            if not rs:
                continue
            nb = [r for r in rs if r["status"] != "budget"]
            bud = [r for r in rs if r["status"] == "budget"]
            nbv = sum(1 for r in nb if r["status"] == "verified")
            bd = sum(1 for r in bud if not (root_op(r) or "direct_").startswith("direct_"))
            print(f"{arm:14s} {fam:4s} {split:5s} {len(rs):7d}  {pct(len(bud),len(rs)):6.1f}  {len(nb):9d}  {pct(nbv,len(nb)):14.1f}  {pct(bd,len(bud)):12.1f}")

# ---- K. position x chosen, for the sum class (rule op = linearity_diff) -----------
print()
print("== K. diff sum instances (linearity_diff prescribed): chosen op by position of linearity_diff in the shuffled list ==")
for arm in ["llm_only", "llm_retrieval", "llm_bandit"]:
    tab = collections.defaultdict(collections.Counter)
    for split in ["val", "iid", "ood"]:
        for r in arm_records(arm, split):
            if r["family"] != "diff" or r["pid"] not in BM:
                continue
            inst = BM[r["pid"]]
            P = prescribed(inst) or set()
            if "linearity_diff" not in P or "product_rule_diff" in P or "chain_rule_diff" in P:
                continue
            A = applicable(inst)
            L = sorted(A, key=lambda a: hashlib.sha256(f"{r['pid']}|root|{a}".encode()).hexdigest())
            k = L.index("linearity_diff")
            op = root_op(r)
            tab[k]["n"] += 1
            tab[k]["linearity" if op == "linearity_diff" else ("direct" if (op or "").startswith("direct_") else "other")] += 1
    line = []
    for k in sorted(tab):
        v = tab[k]; n = v["n"]
        line.append(f"pos{k}: n={n} linearity={pct(v['linearity'],n):5.1f}% direct={pct(v['direct'],n):5.1f}% other={pct(v['other'],n):5.1f}%")
    print(f"{arm:14s} " + " | ".join(line))

# ---- L. the 'composition' feature vs the operator's own precondition --------------
print()
print("== L. feature 'composition' (used in the prompt STRUCTURE line and the bandit context) vs chain_rule_diff applicability ==")
for fam in ["diff", "int"]:
    tot = flag = app = both = 0
    flag_not_app = 0
    for split in ["val", "iid", "ood", "stress"]:
        for pid, inst in BM.items():
            if inst["split"] != split or inst["family"] != fam:
                continue
            tot += 1
            cflag = bool(feats(inst).get("composition"))
            flag += cflag
            if fam == "diff":
                ca = "chain_rule_diff" in applicable(inst)
                app += ca
                both += cflag and ca
                flag_not_app += cflag and not ca
    if fam == "diff":
        print(f"diff: n={tot} composition flag True={flag} ({pct(flag,tot):.1f}%); chain_rule applicable={app} ({pct(app,tot):.1f}%); flag True but not applicable={flag_not_app} ({pct(flag_not_app,tot):.1f}%)")
    else:
        print(f"int : n={tot} composition flag True={flag} ({pct(flag,tot):.1f}%) (no applicability cross-check for int)")
