"""High-precision reference check, independent of lasd.verify (no lasd imports).

A claimed derivative (diff family) or antiderivative (int family) is compared with the
exact symbolic derivative of the claim / integrand, evaluated with mpmath at 400 digits
at a set of exact rational points. Nothing here uses the verifier's double-precision AD
or its tolerances.
"""
from fractions import Fraction
import sympy
import mpmath

X = sympy.Symbol("x")
DPS = 400
mpmath.mp.dps = DPS
LOCAL = {"x": X, "ln": sympy.log, "log": sympy.log, "E": sympy.E, "pi": sympy.pi}
REL_TOL = mpmath.mpf("1e-100")
EXTRA_POINTS = [Fraction(k, 6) for k in range(-30, 31)]  # -5 .. 5 in sixths


def parse(s, var="x"):
    loc = dict(LOCAL)
    loc[var] = sympy.Symbol(var)
    return sympy.parse_expr(s, local_dict=loc)


def to_fraction(p):
    if isinstance(p, Fraction):
        return p
    return Fraction(p).limit_denominator(1000)


def _eval(expr_fn, q):
    x0 = mpmath.mpf(q.numerator) / q.denominator
    return expr_fn(x0)


def check(family, goal, answer, extra_points=None, var="x"):
    """Return dict with keys: parsed, correct (bool or None), n_points, worst_rel_err, detail.

    family 'diff': answer should equal d/dx goal.
    family 'int' : d/dx answer should equal goal (goal is the integrand).
    """
    try:
        g_expr = parse(goal, var)
        a_expr = parse(answer, var)
    except Exception as ex:
        return {"parsed": False, "correct": None, "detail": f"parse error: {ex}"}
    try:
        v = sympy.Symbol(var)
        if family == "diff":
            target = sympy.diff(g_expr, v)     # exact symbolic derivative of the goal
            cand = a_expr
        elif family == "int":
            target = g_expr                    # integrand
            cand = sympy.diff(a_expr, v)       # derivative of the claimed primitive
        else:
            return {"parsed": True, "correct": None, "detail": f"family {family} not handled"}
        f_t = sympy.lambdify(v, target, "mpmath")
        f_c = sympy.lambdify(v, cand, "mpmath")
    except Exception as ex:
        return {"parsed": True, "correct": None, "detail": f"lambdify/diff error: {ex}"}
    pts = list(extra_points or []) + EXTRA_POINTS
    worst = mpmath.mpf(0)
    n_ok = 0
    for q in pts:
        try:
            t = _eval(f_t, q)
            c = _eval(f_c, q)
        except Exception as ex:
            return {"parsed": True, "correct": None, "detail": f"eval error at {q}: {ex}"}
        if not (mpmath.isfinite(t) and mpmath.isfinite(c)):
            continue
        err = abs(c - t) / max(mpmath.mpf(1), abs(t))
        worst = max(worst, err)
        if err > REL_TOL:
            return {"parsed": True, "correct": False, "n_points": len(pts),
                    "worst_rel_err": mpmath.nstr(err, 5), "at": str(q),
                    "detail": f"mismatch at {q}: claimed {mpmath.nstr(c, 8)} vs true {mpmath.nstr(t, 8)}"}
        n_ok += 1
    if n_ok < 5:
        return {"parsed": True, "correct": None, "n_points": n_ok, "detail": "too few finite points"}
    return {"parsed": True, "correct": True, "n_points": n_ok,
            "worst_rel_err": mpmath.nstr(worst, 5), "detail": "agrees at all finite points"}
