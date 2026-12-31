"""Method D: mpmath numerical differentiation at 400 digits at the verifier's failing points.
Uses no symbolic differentiation. Output: highprec_mp_results.json."""
import json
from fractions import Fraction
import sympy, mpmath
X = sympy.Symbol("x")
mpmath.mp.dps = 400
H = json.load(open("highprec_results.json"))
out = []
for h in H:
    x0 = mpmath.mpf(Fraction(h["x"]).numerator) / Fraction(h["x"]).denominator
    goal = [r for r in json.load(open("replay_results.json")) if r["pid"] == h["pid"]][0]
    f = sympy.lambdify(X, sympy.parse_expr(goal["goal"], local_dict={"x": X}), "mpmath")
    g = sympy.lambdify(X, sympy.parse_expr(goal["replay_answer"], local_dict={"x": X}), "mpmath")
    num = mpmath.diff(f, x0)            # numerical derivative of the goal
    claim = g(x0)                       # claimed derivative
    rel = abs(num - claim) / max(1, abs(num))
    row = {"pid": h["pid"], "x": h["x"], "numdiff_goal_400dps": mpmath.nstr(num, 12),
           "claimed_400dps": mpmath.nstr(claim, 12), "rel_err": mpmath.nstr(rel, 5),
           "verifier_AD_value_from_reason": h["verifier_reason"]}
    out.append(row)
    print(row["pid"], row["x"], row["numdiff_goal_400dps"], row["claimed_400dps"], row["rel_err"], flush=True)
json.dump(out, open("highprec_mp_results.json", "w"), indent=1)
print("max rel err", max(float(o["rel_err"]) for o in out))
