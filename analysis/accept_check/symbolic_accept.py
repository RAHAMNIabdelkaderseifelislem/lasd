"""Method A (symbolic) for the unique accepted answers of the sin/cos-of-exp family.
simplify(claimed - d/dx goal) == 0 with SymPy. Reads accept_check_records.json (no writes to results/)."""
import json, sympy, collections
X = sympy.Symbol("x")
rows = json.load(open("accept_check_records.json"))
pairs = {(r["goal"], r["answer"]) for r in rows if r["orig_status"] == "verified" and r["answer"]}
res = collections.Counter(); bad = []
for g, a in sorted(pairs):
    f = sympy.parse_expr(g, local_dict={"x": X}); c = sympy.parse_expr(a, local_dict={"x": X})
    d = sympy.simplify(c - sympy.diff(f, X))
    res["symbolic_zero" if d == 0 else "not_zero"] += 1
    if d != 0: bad.append((g, a, str(d)[:120]))
print("unique accepted (goal,answer) pairs:", len(pairs), dict(res))
for b in bad[:5]: print(b)
json.dump({"unique_pairs": len(pairs), "result": dict(res), "not_zero": bad}, open("symbolic_accept_summary.json", "w"), indent=1)
