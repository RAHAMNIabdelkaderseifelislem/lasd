"""Independent exact check (SymPy simplify of claimed - d/dx goal) for every direct-solver answer
flagged by direct_exposure.py as an L2 or L4 reject. Read-only on records."""
import json, sympy
X = sympy.Symbol("x")
recs = json.load(open("direct_exposure_records.json"))
flag = [r for r in recs if r.get("L2_ok") is False or r.get("L4_ok") is False]
out = []
for r in flag:
    f = sympy.parse_expr(r["goal"], local_dict={"x": X}); c = sympy.parse_expr(r["answer"], local_dict={"x": X})
    if "-int-" in r["pid"]:   # integration: derivative of claimed primitive vs integrand
        d = sympy.simplify(sympy.together(sympy.diff(c, X) - f))
    else:                     # differentiation: claimed derivative vs exact derivative of goal
        d = sympy.simplify(sympy.together(c - sympy.diff(f, X)))
    out.append({"split": r["split"], "pid": r["pid"], "L2_ok": r["L2_ok"], "L4_ok": r["L4_ok"],
                "symbolic_zero": d == 0})
    print(r["split"], r["pid"], "L2", r["L2_ok"], "L4", r["L4_ok"], "exact-correct", d == 0)
json.dump(out, open("flagged_symbolic_summary.json", "w"), indent=1)
print("flagged:", len(out), "exact-correct:", sum(o["symbolic_zero"] for o in out))
