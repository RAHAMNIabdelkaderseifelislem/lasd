"""Build the LaTeX table of the 18 flagged direct-solver instances (read-only inputs)."""
import json, collections
from pathlib import Path
R = Path("/home/user/lasd")
exp = {r["pid"]: r for r in json.load(open(R / "analysis/accept_check/direct_exposure_records.json"))}
seed = json.load(open(R / "analysis/step3/seed_sensitivity.json"))
sw = json.load(open(R / "analysis/step3/flagged_sweep_effects.json"))
flag = sw["flagged"]
cnt = collections.defaultdict(collections.Counter)
for r in sw["records"]:
    if r.get("phase") in ("test", None):
        pid = r["pid"]
        key = pid
        cnt[key][r["status"]] += 1
# preq ids are stored as 'preq-01420' in the sweep records (checked earlier)
def sweep_cell(pid):
    c = cnt.get(pid) or cnt.get({"preq-01420": "prequential-01420"}.get(pid, pid))
    if not c:
        return "no sweep records"
    order = ["rejected", "unsupported", "verified", "budget"]
    return ", ".join(f"{k} {c[k]}" for k in order if c.get(k))
def yn(x):
    return "ok" if str(x) == "True" else "rej"
rows = []
order = ["ood-diff-00030","ood-diff-00084","ood-diff-00096","ood-diff-00120","ood-diff-00300","ood-diff-00408",
         "preq-01420","ood-diff-00162","ood-diff-00174","ood-diff-00246","ood-diff-00252","ood-diff-00312",
         "train-diff-00994","preq-01474","train-int-00141","train-int-00498","train-int-00621","train-int-01104"]
assert set(order) == set(flag), set(order) ^ set(flag)
for pid in order:
    e = exp.get(pid)
    assert e is not None, pid
    split, fam = e["split"], e["family"]
    s = seed.get(pid)
    s_cell = f"{s['reject']}/200" if s else "not run"
    rows.append((pid, f"{split}, {fam}", yn(e["L2_ok"]), yn(e["L4_ok"]), s_cell, sweep_cell(pid)))
lines = []
lines.append(r"\begin{table}[t]")
lines.append(r"\centering")
lines.append(r"\footnotesize")
lines.append(r"\caption{The 18 correct direct-solver answers that at least one layer rejected at the audit seed. L2 and L4: verdicts from \texttt{direct\_exposure.py} (ok = accepted, rej = rejected). L2 rejects: rejections over 200 verifier seeds, where measured. Sweep: status counts over the test-phase records of the instance in the flagged-sweep file (155 records, 151 test; all arms in that file). Train-split instances have no sweep records.}")
lines.append(r"\label{tab:52}")
lines.append(r"\setlength{\tabcolsep}{3pt}")
lines.append(r"\begin{tabular}{>{\raggedright\arraybackslash}p{0.19\linewidth}>{\raggedright\arraybackslash}p{0.13\linewidth}cc>{\raggedright\arraybackslash}p{0.12\linewidth}>{\raggedright\arraybackslash}p{0.36\linewidth}}")
lines.append(r"\toprule")
lines.append(r"Instance & split, family & L2 & L4 & L2 rejects (of 200 seeds) & sweep records (status counts) \\")
lines.append(r"\midrule")
for pid, sf, l2, l4, sc, sw_ in rows:
    pid_tex = pid.replace("_", r"\_")
    lines.append(f"\\texttt{{{pid_tex}}} & {sf} & {l2} & {l4} & {sc} & {sw_.replace('_', chr(92)+'_')} \\\\")
lines.append(r"\bottomrule")
lines.append(r"\end{tabular}")
lines.append(r"\end{table}")
out = "\n".join(lines) + "\n"
Path("/home/user/lasd/analysis/step4/table52.tex").write_text(out)
print(out)
