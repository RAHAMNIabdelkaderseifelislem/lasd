"""Method C: high-precision check at the verifier's own failing sample points.

For each replayed rejection, parse the failing point from the L4 reason, convert it
to an exact rational, and compare (i) the claimed answer and (ii) the exact symbolic
derivative of the goal, both evaluated at 400 significant digits. Independent of the
verifier's double-precision AD. Output: highprec_results.json.
"""
import json, re, sys
from fractions import Fraction
import sympy, mpmath
X = sympy.Symbol("x")
mpmath.mp.dps = 400
R = json.load(open("replay_results.json"))
out = []
seen = {}
for r in R:
    m = re.search(r"derivative mismatch at ([-0-9.e+]+):", r["replay_L4_reason"] or "")
    if not m:
        continue
    xf = float(m.group(1))
    xq = Fraction(xf).limit_denominator(1000)
    key = (r["pid"], str(xq))
    if key in seen:
        continue
    f = sympy.parse_expr(r["goal"], local_dict={"x": X})
    dtrue = sympy.diff(f, X)
    claimed = sympy.parse_expr(r["replay_answer"], local_dict={"x": X})
    xv = sympy.Rational(xq.numerator, xq.denominator)
    t = sympy.N(dtrue.subs(X, xv), 400)
    c = sympy.N(claimed.subs(X, xv), 400)
    rel = abs(sympy.N(c - t, 50)) / max(1, abs(sympy.N(t, 50)))
    row = {"pid": r["pid"], "x": str(xq), "x_float_in_reason": xf,
           "verifier_reason": r["replay_L4_reason"],
           "true_derivative_400dps": mpmath.nstr(mpmath.mpf(str(t)), 12),
           "claimed_400dps": mpmath.nstr(mpmath.mpf(str(c)), 12),
           "rel_diff_claimed_vs_true": mpmath.nstr(mpmath.mpf(str(rel)), 5),
           "claimed_correct_at_point": bool(sympy.N(rel, 50) < sympy.Float("1e-100"))}
    seen[key] = row
    out.append(row)
    print(row["pid"], row["x"], "true", row["true_derivative_400dps"], "claimed", row["claimed_400dps"], "rel", row["rel_diff_claimed_vs_true"], "correct:", row["claimed_correct_at_point"], flush=True)
json.dump(out, open("highprec_results.json", "w"), indent=1)
print("points", len(out), "all correct:", all(o["claimed_correct_at_point"] for o in out))
