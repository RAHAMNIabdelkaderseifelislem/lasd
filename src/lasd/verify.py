"""Independent verifier for LASD (NO SymPy imports).

Four layers (applied by the engine, recorded separately):
  L1 transformation validity : structural preconditions + plan sanity
  L2 child-solution correctness: each child answer satisfies its own goal
  L3 reconstruction correctness: the reconstructed answer satisfies the node goal
  L4 final answer correctness  : the top-level answer satisfies the original problem

Checkers by family:
  diff     : forward-AD derivative agreement at sampled rational points
  int      : derivative of the claimed primitive equals the integrand (AD) and
             fundamental-theorem quadrature cross-check (adaptive Gauss-Legendre)
  identity : exact rational-polynomial comparison (fractions only)
  eq       : exact degree/multiplicity accounting + high-precision numeric
             residuals of every claimed root (complex-safe)

Trusted computing base: lasd.expr (parser, evaluator, AD, exact Poly, Sturm,
quadrature), IEEE-754 doubles with documented tolerances, and the JSON answer
schema. Tolerances are fixed in this module and never tuned per instance.
"""
from __future__ import annotations

import json
import math
import random
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from . import expr as E

# ---- fixed tolerances (documented; calibrated once on validation, frozen) ----
TOL_RESIDUAL = 1e-6      # relative tolerance for derivative/value agreement
TOL_QUAD = 1e-6          # relative tolerance for quadrature cross-check
MIN_POINTS = 5           # minimum common-domain sample points for diff/int
MAX_RESAMPLE = 40        # attempts to find valid sample points


@dataclass
class CheckResult:
    ok: bool
    layer: str            # L1 | L2 | L3 | L4
    reason: str = ""
    detail: Dict[str, Any] = field(default_factory=dict)


# --------------------------------------------------------------------------- #
# sample points (deterministic per node, from a seed)
# --------------------------------------------------------------------------- #
# fixed anchor points guarantee coverage of both signs and |x|>1 regions
# (some antiderivatives are only real on a subset of the goal's domain, e.g.
# sympy's ln-based answers for rational integrands with poles)
_ANCHORS = [1.5, -1.5, 2.5, -2.5, 3.5, -3.5, 0.5, -0.5, 0.75, -0.75,
            1.25, -1.25, 2.0, -2.0, 4.5, -4.5]


def sample_points(seed: int, n: int = 16) -> List[float]:
    rng = random.Random(seed)
    pool = list(_ANCHORS)
    for _ in range(n * 4):
        num = rng.randint(-36, 36)
        den = rng.choice([2, 3, 4, 5, 6, 7, 8, 10, 12])
        p = num / den
        if abs(p) < 0.05:
            continue
        pool.append(p)
    seen, pts = set(), []
    for p in pool:
        if p in seen:
            continue
        seen.add(p)
        pts.append(p)
        if len(pts) >= max(n, len(_ANCHORS) + 4):
            break
    return pts


def _close(a: float, b: float, tol: float = TOL_RESIDUAL) -> bool:
    return abs(a - b) <= tol * max(1.0, abs(a), abs(b))


def domain_points(seed: int, n: int = 16) -> List[float]:
    """Sample points plus shifted ranges so answers whose real domain lies
    outside [-3.6, 3.6] (e.g. log(x-4)) still get enough valid points.
    Deterministic given seed."""
    pts = list(sample_points(seed, n))
    for k, (lo, hi) in enumerate(((3.5, 15.0), (-15.0, -3.5))):
        rng = random.Random(seed + 7919 * (k + 1))
        for _ in range(n * 3):
            num = rng.randint(int(lo * 12), int(hi * 12))
            den = rng.choice([2, 3, 4, 5, 6, 8, 10, 12])
            p = num / den / 12.0 * 12.0  # keep simple rational
            p = num / den
            if lo <= p <= hi and abs(p - lo) > 0.05:
                pts.append(p)
    seen, out = set(), []
    for p in pts:
        if p not in seen:
            seen.add(p)
            out.append(p)
    return out


# --------------------------------------------------------------------------- #
# family checkers: answer satisfies goal?
# --------------------------------------------------------------------------- #
def check_answer(family: str, goal: str, rhs: Optional[str], var: str,
                 answer: str, seed: int, layer: str) -> CheckResult:
    try:
        if family == "diff":
            return _check_diff(goal, var, answer, seed, layer)
        if family == "int":
            return _check_int(goal, var, answer, seed, layer)
        if family == "identity":
            return _check_identity(goal, rhs, var, answer, layer)
        if family == "eq":
            return _check_eq(goal, rhs, var, answer, layer)
        return CheckResult(False, layer, f"unknown family {family}")
    except _Unparseable as ex:
        return CheckResult(False, layer, f"unparseable answer: {ex}")
    except ZeroDivisionError:
        return CheckResult(False, layer, "division by zero during check")
    except Exception as ex:  # conservative: checker failure => not accepted
        return CheckResult(False, layer, f"checker error: {type(ex).__name__}: {ex}")


class _Unparseable(Exception):
    pass


def _parse(s: str) -> E.Expr:
    try:
        return E.parse(s)
    except Exception as ex:
        raise _Unparseable(str(ex))


def _check_diff(goal: str, var: str, answer: str, seed: int, layer: str) -> CheckResult:
    f = _parse(goal)
    g = _parse(answer)
    pts = domain_points(seed)
    checked, failed = 0, 0
    for p in pts:
        env = {var: p}
        try:
            fv, fd = E.evald(f, env, var)
            gv = E.evalf(g, env)
        except (ValueError, ZeroDivisionError, OverflowError):
            continue
        if not (math.isfinite(gv) and math.isfinite(fd)):
            continue  # overflowed evaluation: not a usable check point
        checked += 1
        if not _close(gv, fd):
            failed += 1
            if failed >= 1:
                return CheckResult(False, layer,
                                   f"derivative mismatch at {p}: claimed {gv} vs AD {fd}",
                                   {"point": p, "claimed": gv, "true": fd})
        if checked >= MAX_RESAMPLE:
            break
    if checked < MIN_POINTS:
        return CheckResult(False, layer, f"insufficient domain points ({checked})",
                           {"checked": checked})
    return CheckResult(True, layer, f"{checked} AD points agree", {"checked": checked})


def _check_int(goal: str, var: str, answer: str, seed: int, layer: str) -> CheckResult:
    f = _parse(goal)
    F = _parse(answer)
    pts = domain_points(seed)
    checked = 0
    for p in pts:
        env = {var: p}
        try:
            fv = E.evalf(f, env)
            Fv, Fd = E.evald(F, env, var)
            if not (math.isfinite(Fd) and math.isfinite(fv)):
                raise ValueError("non-finite")
        except (ValueError, ZeroDivisionError, OverflowError):
            # complex fallback: antiderivatives like log(-x^2-...) are
            # complex-valued on R with a REAL derivative (constant i*pi
            # drops out) -- check F' against f in C
            try:
                fvc = complex(E.evalf_complex(f, env))
                h = 1e-6
                Fa = complex(E.evalf_complex(F, {var: p - h}))
                Fb = complex(E.evalf_complex(F, {var: p + h}))
                Fdc = (Fb - Fa) / (2 * h)
            except Exception:
                continue
            if not (math.isfinite(Fdc.real) and math.isfinite(Fdc.imag)
                    and math.isfinite(fvc.real) and math.isfinite(fvc.imag)):
                continue
            checked += 1
            if abs(Fdc - fvc) > TOL_RESIDUAL * max(1.0, abs(fvc), abs(Fdc)):
                return CheckResult(False, layer,
                                   f"F'(x) != f(x) at {p} (complex): "
                                   f"{Fdc} vs {fvc}",
                                   {"point": p, "Fprime": str(Fdc),
                                    "integrand": str(fvc)})
            if checked >= MAX_RESAMPLE:
                break
            continue
        checked += 1
        if not _close(Fd, fv):
            return CheckResult(False, layer,
                               f"F'(x) != f(x) at {p}: {Fd} vs {fv}",
                               {"point": p, "Fprime": Fd, "integrand": fv})
        if checked >= MAX_RESAMPLE:
            break
    if checked < MIN_POINTS:
        return CheckResult(False, layer, f"insufficient domain points ({checked})")
    # quadrature cross-check on random intervals where both sides are defined
    rng = random.Random(seed + 991)
    q_ok = 0
    for _ in range(6):
        a = rng.uniform(0.3, 1.2)
        b = a + rng.uniform(0.4, 1.5)
        try:
            fa, Fb_, Fa_ = E.evalf(f, {var: a}), E.evalf(F, {var: b}), E.evalf(F, {var: a})
            # probe for poles inside
            pole = False
            for k in range(8):
                t = a + (b - a) * k / 7.0
                try:
                    v = E.evalf(f, {var: t})
                    if abs(v) > 1e9:
                        pole = True
                        break
                except (ValueError, ZeroDivisionError):
                    pole = True
                    break
            if pole:
                continue
            # bounded-cost convergence guard: estimate at two depths; an
            # unconverged or ill-conditioned interval (pole inside, huge
            # values) is SKIPPED, never used to reject -- the pointwise
            # F'=f stage above remains the rejecting test.
            fn_ = (lambda t: E.evalf(f, {var: t}))
            I1 = E.quad(fn_, a, b, tol=1e-7, max_depth=14)
            I0 = E.quad(fn_, a, b, tol=1e-5, max_depth=10)
            if abs(I1) > 1e9 or abs(Fb_ - Fa_) > 1e9:
                continue
            if abs(I1 - I0) > 1e-3 * max(1.0, abs(I1)):
                continue  # not converged on this interval
            if not _close(Fb_ - Fa_, I1, TOL_QUAD):
                return CheckResult(False, layer,
                                   f"quadrature mismatch on [{a:.3f},{b:.3f}]: "
                                   f"F(b)-F(a)={Fb_ - Fa_} vs int={I1}",
                                   {"a": a, "b": b, "FTC": Fb_ - Fa_, "quad": I1})
            q_ok += 1
        except (ValueError, ZeroDivisionError, OverflowError, RecursionError):
            continue
    return CheckResult(True, layer, f"{checked} AD points, {q_ok} quadrature intervals",
                       {"checked": checked, "quad_checked": q_ok})


def _residual_poly(goal: str, rhs: Optional[str], var: str) -> Optional[E.Poly]:
    r = f"({goal}) - ({rhs if rhs is not None else '0'})"
    try:
        e = E.parse(r)
    except Exception:
        return None
    try:
        return E.expr_to_poly(e, var)
    except Exception:
        return None


def _cross_numerator(goal: str, rhs: Optional[str], var: str) -> Optional[E.Poly]:
    """Numerator of the residual brought to a single fraction (rational case)."""
    r = f"({goal}) - ({rhs if rhs is not None else '0'})"
    try:
        e = E.parse(r)
        E.expr_to_poly(e, var)  # if polynomial, no cross-mult needed
        return None
    except Exception:
        pass
    # find denominator structure: residual = N/D form via our Div extraction
    try:
        n = _as_fraction(e)
        if n is None:
            return None
        num_e, den_e = n
        pn = E.expr_to_poly(num_e, var)
        pd = E.expr_to_poly(den_e, var)
        if pd.deg < 0:
            return None
        return pn
    except Exception:
        return None


def _as_fraction(e: E.Expr):
    """Express e as (num, den) polynomial pair when possible."""
    if isinstance(e, E.Div):
        return (e.num, e.den)
    if isinstance(e, E.Add):
        # sum of fractions -> common denominator (bounded effort)
        parts = []
        for a in e.args:
            r = _as_fraction(a)
            if r is None:
                return None
            parts.append(r)
        # common den = product of dens (fine for benchmark sizes)
        den = parts[0][1]
        for _, d in parts[1:]:
            den = E.Mul((den, d))
        num_terms = []
        for n, d in parts:
            factor = E.Mul(tuple(x for x in (den,) if True))
            # multiply n by den/d
            mult = E.Div(den, d)
            num_terms.append(E.Mul((n, mult)))
        num = E.Add(tuple(num_terms)) if len(num_terms) > 1 else num_terms[0]
        return (num, den)
    if isinstance(e, E.Mul):
        nums, dens = [], []
        for a in e.args:
            r = _as_fraction(a)
            if r is None:
                return None
            nums.append(r[0])
            dens.append(r[1])
        return (E.Mul(tuple(nums)), E.Mul(tuple(dens)))
    if isinstance(e, (E.Num, E.Var, E.Call, E.Pow)):
        if isinstance(e, E.Pow) and isinstance(e.exp, E.Num) and e.exp.value < 0:
            return (E.Num(1), E.Pow(e.base, E.Num(-e.exp.value)))
        return (e, E.Num(1))
    return None


def _check_identity(goal: str, rhs: Optional[str], var: str, answer: str,
                    layer: str) -> CheckResult:
    if answer not in ("true", "false"):
        return CheckResult(False, layer, f"identity answer must be true/false, got {answer[:40]!r}")
    p = _residual_poly(goal, rhs, var)
    truth: Optional[bool] = None
    how = ""
    if p is not None:
        truth = (p.deg < 0) or all(c == 0 for c in p.c)
        how = "exact polynomial coefficients"
    else:
        n = _cross_numerator(goal, rhs, var)
        if n is not None:
            truth = (n.deg < 0) or all(c == 0 for c in n.c)
            how = "exact cross-multiplied numerator"
        else:
            # fall back: numeric point agreement (rational functions with
            # non-polynomial pieces) -- conservative: needs many points
            truth = _numeric_identity(goal, rhs, var)
            how = "numeric point sampling (fallback)"
    if truth is None:
        return CheckResult(False, layer, "identity not decidable by checker")
    ok = (answer == "true") == truth
    return CheckResult(ok, layer, f"exact check via {how}: truth={truth}",
                       {"truth": truth, "claimed": answer, "method": how})


def _numeric_identity(goal: str, rhs: Optional[str], var: str) -> Optional[bool]:
    r = f"({goal}) - ({rhs if rhs is not None else '0'})"
    e = _parse(r)
    pts = sample_points(hash((goal, rhs)) & 0xFFFFFFFF, 20)
    checked = 0
    for p in pts:
        try:
            v = E.evalf(e, {var: p})
        except (ValueError, ZeroDivisionError):
            continue
        checked += 1
        if not _close(v, 0.0, 1e-9):
            return False
    if checked < 8:
        return None
    return True


def _check_eq(goal: str, rhs: Optional[str], var: str, answer: str,
              layer: str) -> CheckResult:
    p = _residual_poly(goal, rhs, var)
    if p is None:
        return CheckResult(False, layer, "residual not polynomial (verifier scope)")
    try:
        data = json.loads(answer)
        roots = [(r["root"], int(r["mult"])) for r in data["roots"]]
    except Exception as ex:
        return CheckResult(False, layer, f"answer is not a root-set JSON: {ex}")
    if any(m <= 0 for _, m in roots):
        return CheckResult(False, layer, "non-positive multiplicity")
    total = sum(m for _, m in roots)
    if total != p.deg:
        return CheckResult(False, layer,
                           f"multiplicity sum {total} != degree {p.deg}",
                           {"sum": total, "deg": p.deg})
    # each claimed root: numeric residual small at claimed multiplicity
    scale = max(abs(c) for c in p.c) or 1.0
    for s, m in roots:
        try:
            r = E.evalf_complex(E.parse(s), {})
        except Exception as ex:
            return CheckResult(False, layer, f"unparseable root {s!r}: {ex}")
        # residual bound: numeric-eval-error scale (NOT TOL_RESIDUAL —
        # a 1e-6 factor over (1+|r|)^deg admits wrong roots near true ones
        # and, conversely, made the multiplicity check reject simple roots)
        bound = 1e-10 * scale * (1.0 + abs(r)) ** max(p.deg, 1)
        # evaluate P at r numerically
        try:
            val = _poly_value_complex(p, r)
        except Exception as ex:
            return CheckResult(False, layer, f"root eval failed {s!r}: {ex}")
        if abs(val) > bound:
            return CheckResult(False, layer,
                               f"root {s} not a root: |P(r)|={abs(val):.3e} > {bound:.3e}",
                               {"root": s, "residual": abs(val), "bound": bound})
        # multiplicity: derivatives 0..m-1 vanish, m-th does not (numeric)
        d = p
        for k in range(m):
            if k > 0:
                d = d.derivative()
            vk = _poly_value_complex(d, r)
            bkk = 1e-9 * scale * (1.0 + abs(r)) ** max(d.deg, 1) if d.deg >= 0 else 1e-9 * scale
            if d.deg < 0:
                continue  # identically zero derivative: consistent with higher mult
            if abs(vk) > bkk * (10 ** k):
                return CheckResult(False, layer,
                                   f"multiplicity {m} too high for {s}: P^({k})(r)={vk:.3e}",
                                   {"root": s, "k": k})
        d = p
        for _ in range(m):
            d = d.derivative()
        if d.deg >= 0:
            vm = _poly_value_complex(d, r)
            bm = 1e-9 * scale * (1.0 + abs(r)) ** max(d.deg, 1)
            if abs(vm) <= bm:
                return CheckResult(False, layer,
                                   f"multiplicity too low for {s}: P^({m})(r) vanishes",
                                   {"root": s, "m": m})
    return CheckResult(True, layer, f"{len(roots)} roots, multiplicities sum to {p.deg}",
                       {"n_roots": len(roots), "deg": p.deg})


def _poly_value_complex(p: E.Poly, z: complex) -> complex:
    out = 0j
    for c in reversed(p.c):
        out = out * z + complex(c)
    return out


# --------------------------------------------------------------------------- #
# L1: transformation / plan validity (structural, independent)
# --------------------------------------------------------------------------- #
def check_plan(family: str, goal: str, rhs: Optional[str], var: str, op: str,
               children: List[Dict], recipe: Dict) -> CheckResult:
    from .operators import REGISTRY
    spec = REGISTRY.get(op)
    if spec is None:
        return CheckResult(False, "L1", f"unknown operator {op}")
    if spec.family != family:
        return CheckResult(False, "L1", f"operator {op} not for family {family}")
    # precondition must hold on this node (re-checked independently of plan())
    try:
        if not spec.applicable(goal, rhs, var):
            return CheckResult(False, "L1", f"precondition of {op} violated at plan check")
    except Exception as ex:
        return CheckResult(False, "L1", f"precondition check error: {ex}")
    # recipe must be known
    from .recipes import apply_recipe  # noqa: F401  (registry existence check)
    if "kind" not in recipe:
        return CheckResult(False, "L1", "recipe missing kind")
    known = {"leaf", "sum", "sum_factors", "chain", "quotient", "substitute_back",
             "parts", "and", "union_roots", "quad_formula", "biquadratic_back",
             "identity_from_roots"}
    if recipe["kind"] not in known:
        return CheckResult(False, "L1", f"unknown recipe {recipe['kind']}")
    # dependency sanity: depends_on indices must reference earlier children
    for i, ch in enumerate(children):
        for d in ch.get("depends_on", []):
            if not (0 <= d < i):
                return CheckResult(False, "L1", f"child {i} depends on invalid slot {d}")
        # template placeholders must reference declared deps
        g = ch.get("goal", "")
        import re as _re
        for m in _re.finditer(r"\{\{(\d+)\}\}", g):
            k = int(m.group(1))
            if k >= len(children):
                return CheckResult(False, "L1", f"template ref {{{{{k}}}}} out of range")
            if k not in ch.get("depends_on", []) and k >= i:
                return CheckResult(False, "L1", f"template ref {k} not declared as dep")
    if recipe["kind"] != "leaf" and len(children) == 0 and recipe["kind"] != "and":
        return CheckResult(False, "L1", "non-leaf recipe with no children")
    # node must shrink: each child goal must be smaller than parent (termination)
    # (checked only when children are static goals without templates)
    parent_size = E.node_count(E.parse(goal)) if _parsable(goal) else None
    if parent_size is not None:
        for i, ch in enumerate(children):
            if "{{" in ch.get("goal", ""):
                continue
            if not _parsable(ch["goal"]):
                return CheckResult(False, "L1", f"child {i} goal unparseable")
            cs = E.node_count(E.parse(ch["goal"]))
            # allow equal size only for numeric/constant children (coeff/point checks)
            if cs > parent_size + 2:
                return CheckResult(False, "L1",
                                   f"child {i} larger than parent ({cs} > {parent_size})")
    return CheckResult(True, "L1", f"plan valid for {op}")


def _parsable(s: str) -> bool:
    try:
        E.parse(s)
        return True
    except Exception:
        return False


def seed_for(pid: str, layer: str, node_key: str) -> int:
    import hashlib
    h = hashlib.sha256(f"{pid}|{layer}|{node_key}".encode()).hexdigest()
    return int(h[:12], 16)
