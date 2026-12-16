"""LASD benchmark generator: template-level splits before parameter variation.

Design (frozen before confirmatory runs; see EXPERIMENTAL_PROTOCOL.md):
  * Every structural template belongs to EXACTLY one split.  Parameter
    variations of a template never straddle splits.
  * train / val / iid draw skeletons from overlapping meta-families;
    ood draws skeletons from meta-families or complexity regimes absent
    in train (deeper nesting, higher degree, adverse conditioning).
  * Ground truth is recorded for generator validation and verifier auditing
    ONLY -- never exposed to any policy.
  * Stress strata (unsupported / adversarial) are generated into a separate
    split and scored separately.

Outputs: benchmark/{train,val,iid,ood,stress,prequential}.jsonl + manifest.
"""
from __future__ import annotations

import hashlib
import json
import os
import random
import sys
from typing import Dict, List, Tuple

import sympy
from sympy.parsing.sympy_parser import (parse_expr, standard_transformations,
                                        implicit_multiplication_application)

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

TRANSFORMS = standard_transformations + (implicit_multiplication_application,)
X = sympy.Symbol("x")


def sp(s: str):
    return parse_expr(s, transformations=TRANSFORMS, local_dict={"x": X}, evaluate=True)


def st(e) -> str:
    return sympy.sstr(sympy.expand(sympy.together(e)), order=None)


def gs(e) -> str:
    """Structure-preserving stringifier (no expand/together): keeps factored,
    product and quotient forms intact -- the structure policies act on."""
    if isinstance(e, str):
        return e
    return sympy.sstr(e, order=None)


SEED_MASTER = 20261215


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #
def _poly(rng, deg, coef_rng=(-6, 6), monomials=None) -> sympy.Expr:
    terms = []
    if monomials is None:
        monomials = list(range(deg + 1))
    for d in monomials:
        c = rng.randint(*coef_rng)
        if c == 0:
            c = 1
        terms.append(c * X ** d)
    e = sum(terms)
    if e == 0:
        e = X + 1
    return sympy.expand(e)


def _int_roots_poly(rng, deg, root_range=(-5, 5)) -> Tuple[sympy.Expr, List[int]]:
    roots = []
    while len(roots) < deg:
        r = rng.randint(*root_range)
        if r not in roots:
            roots.append(r)
    e = 1
    for r in roots:
        e *= (X - r)
    return sympy.expand(e), roots


# --------------------------------------------------------------------------- #
# DIFFERENTIATION templates: (rng) -> (goal, strata)
# --------------------------------------------------------------------------- #
def d_poly_sum(rng):
    k = rng.randint(3, 6)
    terms = []
    for _ in range(k):
        d = rng.randint(1, 7)
        c = rng.choice([c for c in range(-9, 10) if c != 0])
        terms.append(c * X ** d)
    return sympy.expand(sum(terms)), ["poly"]


def d_poly_prod(rng):
    d1, d2 = rng.randint(2, 5), rng.randint(2, 5)
    return _poly(rng, d1) * _poly(rng, d2), ["poly", "prod"]


def d_quotient(rng):
    num = _poly(rng, rng.randint(2, 5))
    den = _poly(rng, rng.randint(1, 3))
    if sympy.Poly(den, X).degree() < 1:
        den = X + rng.randint(1, 5)
    return sympy.together(num / den), ["rational", "quotient"]


def d_chain_sin(rng):
    a = rng.choice([2, 3, 4, 5, 7])
    b = rng.randint(-6, 6)
    inner = a * X ** 2 + b * X + rng.randint(-5, 5)
    fn = rng.choice(["sin", "cos"])
    return sp(f"{fn}({inner})"), ["chain", "trig"]


def d_chain_exp(rng):
    inner = _poly(rng, rng.randint(1, 4))
    a = rng.choice([1, 2, 3])
    return sp(f"exp({a}*({inner}))"), ["chain", "exp"]


def d_prod_poly_trig(rng):
    p = _poly(rng, rng.randint(1, 3))
    a = rng.randint(1, 5)
    fn = rng.choice(["sin", "cos"])
    return p * sp(f"{fn}({a}*x)"), ["prod", "trig"]


def d_sum_mixed(rng):
    parts = [d_poly_sum(rng)[0], d_chain_sin(rng)[0], d_chain_exp(rng)[0]]
    rng.shuffle(parts)
    # power_exp=False: expand() must NOT distribute exp(a+b) into exp(a)*exp(b)
    return sympy.expand(sum(parts[: rng.randint(2, 3)]), power_exp=False), ["mixed", "sum"]


def d_chain_log(rng):
    inner = _poly(rng, rng.randint(1, 3))
    return sp(f"log(({inner})**2 + 1)"), ["chain", "log"]


def d_pow_composite(rng):
    inner = _poly(rng, rng.randint(1, 3))
    n = rng.randint(2, 5)
    return sp(f"({inner})**{n}"), ["chain", "power"]


def d_prod3(rng):
    a = _poly(rng, rng.randint(1, 2))
    b = sp(f"{rng.randint(2,4)}*x + {rng.randint(-5,5)}")
    fn = rng.choice(["sin", "cos", "exp"])
    c = sp(f"{fn}({rng.randint(2,5)}*x)")
    return a * b * c, ["prod3", "mixed"]


# --- IID siblings (same meta-families, disjoint skeletons) ------------------ #
def d_iid_poly_cubicsum(rng):
    terms = [rng.randint(-9, 9) * X ** d for d in (5, 4, 3, 2, 1)]
    rng.shuffle(terms)
    return sympy.expand(sum(terms)), ["poly"]


def d_iid_prod_exp_poly(rng):
    return (_poly(rng, rng.randint(2, 4)) * sp(f"exp({rng.randint(2,4)}*x)"),
            ["prod", "exp"])


def d_iid_quotient_chain(rng):
    num = d_chain_sin(rng)[0]
    den = _poly(rng, rng.randint(1, 2))
    return sympy.together(num / den), ["rational", "chain"]


def d_iid_sum_trig4(rng):
    parts = [sp(f"{rng.randint(-6,6)}*{fn}({rng.randint(2,5)}*x)")
             for fn in rng.sample(["sin", "cos"], 2)]
    parts.append(_poly(rng, rng.randint(2, 4)))
    return sympy.expand(sum(parts)), ["mixed", "sum"]


def d_iid_pow3sum(rng):
    inner = _poly(rng, rng.randint(1, 3))
    return (sp(f"({inner})**{rng.randint(2,4)}") + _poly(rng, rng.randint(1, 3)),
            ["chain", "power", "sum"])


def d_iid_logprod(rng):
    return (_poly(rng, rng.randint(1, 3)) * sp(f"log(x**2 + {rng.randint(2,9)})"),
            ["prod", "log"])


# --- OOD skeletons (regimes absent from train) ------------------------------ #
def d_ood_nested_chain(rng):
    inner = sp(f"exp({_poly(rng, 2)})")
    fn = rng.choice(["sin", "cos"])
    return sp(f"{fn}({inner})"), ["ood", "nested-chain"]


def d_ood_highdeg_prod(rng):
    a = _poly(rng, rng.randint(5, 7))
    b = _poly(rng, rng.randint(4, 6))
    return sympy.expand(a * b), ["ood", "highdeg", "prod"]


def d_ood_triple_comp(rng):
    a, b = rng.randint(2, 5), rng.randint(-4, 4)
    c = rng.randint(1, 3)
    d, e = rng.randint(1, 4), rng.randint(-6, 6)
    return (sp(f"cos({a}*(x**2 + {b}))") * sp(f"exp({c}*x)") * (d * X + e),
            ["ood", "nested-chain", "prod3"])


def d_ood_quotient_high(rng):
    num = _poly(rng, rng.randint(4, 7))
    den = _poly(rng, rng.randint(3, 5))
    return sympy.together(num / den), ["ood", "rational", "highdeg"]


def d_ood_sum_compositions(rng):
    parts = [sp(f"sin({rng.randint(2,4)}*x**3 + {rng.randint(-5,5)})"),
             sp(f"exp({rng.randint(2,3)}*x**2)"),
             _poly(rng, rng.randint(4, 6))]
    return sympy.expand(sum(parts), power_exp=False), ["ood", "mixed", "nested-chain"]


def d_ood_deep_pow(rng):
    inner = sp(f"x**3 + {rng.randint(-6,6)}*x**2 + {rng.randint(-6,6)}*x + {rng.randint(-6,6)}")
    return sp(f"({inner})**{rng.randint(4,6)}"), ["ood", "power", "highdeg"]


# --------------------------------------------------------------------------- #
# INTEGRATION templates: (rng) -> (goal, ground_truth, strata)
# --------------------------------------------------------------------------- #
def i_poly_sum(rng):
    k = rng.randint(3, 6)
    F = sympy.expand(sum(rng.randint(-7, 7) * X ** (rng.randint(1, 7)) for _ in range(k)))
    return sympy.diff(F, X), F, ["poly"]


def i_poly_exp(rng):
    p = _poly(rng, rng.randint(1, 4))
    a = rng.choice([1, 2, 3])
    F = sympy.expand(p * sp(f"exp({a}*x)"))
    return sympy.diff(F, X), F, ["prod", "exp"]


def i_poly_sin(rng):
    p = _poly(rng, rng.randint(1, 3))
    a = rng.choice([1, 2, 3, 4])
    fn = rng.choice(["sin", "cos"])
    F = sympy.expand(p * sp(f"{fn}({a}*x)"))
    return sympy.diff(F, X), F, ["prod", "trig"]


def i_sub_fgf(rng):
    kind = rng.randint(0, 3)
    if kind == 0:
        F = sp(f"sin(x**{rng.randint(2,3)})")
    elif kind == 1:
        F = sp("exp(sin(x))")
    elif kind == 2:
        F = sp(f"log(x**2 + {rng.randint(1,6)})")
    else:
        u = _poly(rng, rng.randint(1, 2))
        n = rng.randint(2, 4)
        F = sp(f"({u})**{n}")
    return sympy.diff(F, X), F, ["subst"]


def i_pf_distinct(rng):
    roots = []
    while len(roots) < rng.randint(2, 4):
        r = rng.randint(-5, 5)
        if r not in roots:
            roots.append(r)
    F = sum(rng.randint(1, 5) * sympy.log(X - r) for r in roots)
    f = sympy.cancel(sympy.diff(F, X))
    num, den = sympy.fraction(f)
    if sympy.Poly(num, X).degree() >= sympy.Poly(den, X).degree():
        return i_pf_distinct(rng)
    return sympy.together(f), F, ["pf", "rational"]


def i_pf_repeated(rng):
    r = rng.randint(-4, 4)
    m = rng.randint(2, 3)
    r2 = rng.choice([q for q in range(-4, 5) if q != r])
    if m == 1:
        F = rng.randint(1, 4) * sympy.log(X - r)
    else:
        F = -rng.randint(1, 4) / ((m - 1) * (X - r) ** (m - 1))
    F = F + rng.randint(1, 4) * sympy.log(X - r2)
    f = sympy.diff(F, X)
    num, den = sympy.fraction(sympy.cancel(f))
    if sympy.Poly(num, X).degree() >= sympy.Poly(den, X).degree():
        return i_pf_repeated(rng)
    return sympy.together(f), F, ["pf", "rational", "repeated"]


def i_log_poly(rng):
    p = _poly(rng, rng.randint(1, 3))
    F = sympy.expand(p * sympy.log(X))
    return sympy.diff(F, X), F, ["parts", "log"]


def i_exp_sin(rng):
    a, b = rng.randint(1, 4), rng.randint(1, 5)
    F = sp(f"exp({a}*x)*{rng.choice(['sin','cos'])}({b}*x)")
    return sympy.diff(F, X), F, ["parts", "mixed"]


def i_improper(rng, _depth=0):
    if _depth > 8:
        raise RuntimeError("improper regeneration limit")
    # denominator from DISTINCT INTEGER roots: partial fractions stay
    # elementary (random cubics yield RootSum -> unanswerable instances)
    ddeg = rng.randint(2, 3)
    rts = rng.sample(range(-5, 6), ddeg)
    den = sympy.expand(sympy.prod([X - r for r in rts]))
    num_deg = ddeg + rng.randint(1, 3)
    f = sympy.together(_poly(rng, num_deg) / den)
    try:
        F = sympy.integrate(f, X)
    except Exception:
        return i_improper(rng, _depth + 1)
    sF = str(F)
    if (isinstance(F, sympy.Integral) or F.has(sympy.Integral)
            or "RootSum" in sF or "Piecewise" in sF or "Integral" in sF):
        return i_improper(rng, _depth + 1)
    return sympy.together(f), sympy.expand(F), ["improper", "rational"]


def i_sum_mixed(rng):
    """Mixed rational+transcendental sum: hard for monolithic direct
    integration; term-wise (linearity) integration succeeds."""
    r = rng.randint(-3, 3)
    pieces = [sp(f"{rng.randint(1,4)}/(x - {r})")]
    kind = rng.randint(0, 2)
    if kind == 0:
        pieces.append(sp(f"{rng.randint(2,6)}*x*exp({rng.randint(1,3)}*x)"))
    elif kind == 1:
        pieces.append(sp(f"{rng.randint(1,5)}*sin({rng.randint(2,4)}*x)"))
    else:
        pieces.append(sp(f"exp({rng.randint(1,3)}*x)"))
    rng.shuffle(pieces)
    f = sympy.expand(sum(pieces))
    F = sum(sympy.integrate(p, X) for p in pieces)
    if isinstance(F, sympy.Integral) or F.has(sympy.Integral):
        return i_sum_mixed(rng)
    return sympy.together(f), sympy.expand(F), ["mixed", "sum", "hard-direct"]


# --- IID siblings ----------------------------------------------------------- #
def i_iid_poly_sin_exp(rng):
    p = _poly(rng, rng.randint(2, 5))
    a = rng.choice([2, 3])
    F = sympy.expand(p * sp(f"exp({a}*x)"))
    return sympy.diff(F, X), F, ["prod", "exp"]


def i_iid_sub_log(rng):
    u = _poly(rng, rng.randint(1, 2))
    F = sp(f"log(({u})**2 + {rng.randint(1,5)})")
    f = sympy.diff(F, X)
    return sympy.together(f), sympy.expand(F), ["subst"]


def i_iid_pf2(rng):
    return i_pf_distinct(rng)


def i_iid_sum4(rng):
    pieces = []
    for _ in range(rng.randint(3, 5)):
        k = rng.randint(0, 2)
        if k == 0:
            pieces.append(_poly(rng, rng.randint(1, 4)))
        elif k == 1:
            pieces.append(sp(f"{rng.randint(1,5)}*{rng.choice(['sin','cos'])}({rng.randint(2,4)}*x)"))
        else:
            pieces.append(sp(f"{rng.randint(1,3)}*exp({rng.randint(1,3)}*x)"))
    f = sympy.expand(sum(pieces))
    F = sum(sympy.integrate(p, X) for p in pieces)
    return f, sympy.expand(F), ["mixed", "sum"]


def i_iid_parts_high(rng):
    n = rng.randint(3, 5)
    fn = rng.choice(["sin", "cos"])
    F = sympy.expand(X ** n * sp(f"{fn}({rng.randint(2,3)}*x)"))
    return sympy.diff(F, X), F, ["parts", "trig", "highdeg"]


def i_iid_rational_linear(rng):
    a, b = rng.randint(1, 5), rng.randint(-5, 5)
    c, d, e = rng.randint(1, 3), rng.randint(-4, 4), rng.randint(1, 6)
    if d * d - 4 * c * e >= 0 and rng.random() < 0.5:
        return i_pf_distinct(rng)
    F = sp(f"{a}*log({c}*x**2 + {d}*x + {e})")
    f = sympy.diff(F, X)
    return sympy.together(f), sympy.expand(F), ["rational", "subst"]


# --- OOD -------------------------------------------------------------------- #
def i_ood_nested_sub(rng):
    kind = rng.randint(0, 2)
    if kind == 0:
        F = sp(f"exp(sin(x**{rng.randint(2,3)}))")
    elif kind == 1:
        F = sp(f"cos({rng.randint(2,3)}*x**2)*exp(sin({rng.randint(2,3)}*x**2))")
    else:
        F = sp(f"log(sin(x**2) + {rng.randint(2,5)})")
    f = sympy.diff(F, X)
    return sympy.together(f), sympy.expand(F), ["ood", "subst", "nested"]


def i_ood_parts_high(rng):
    n = rng.randint(5, 7)
    fn = rng.choice(["sin", "cos", "exp"])
    F = sympy.expand(X ** n * sp(f"{fn}({rng.randint(2,4)}*x)"))
    return sympy.diff(F, X), F, ["ood", "parts", "highdeg"]


def i_ood_pf_quadratic(rng):
    q = X ** 2 + rng.randint(1, 6)
    r = rng.randint(-4, 4)
    F = sympy.log(q) + rng.randint(1, 4) * sympy.log(X - r)
    f = sympy.diff(F, X)
    return sympy.together(f), sympy.expand(F), ["ood", "rational"]


def i_ood_sum_hard(rng):
    return i_sum_mixed(rng)


def i_ood_quotient_comp(rng):
    # rational integrand built from F = poly + log(quadratic): GT elementary
    q = _poly(rng, 2)
    F = _poly(rng, rng.randint(1, 3)) + sympy.log(q)
    f = sympy.diff(F, X)
    return sympy.together(f), F, ["ood", "rational", "improper-ish"]


# --------------------------------------------------------------------------- #
# IDENTITY templates: (rng) -> (goal, rhs, truth, strata)
# Equal pairs MUST differ as strings (factored-vs-expanded, distributed-vs-
# factored, rational-extension) -- sympy auto-simplifies numeric distribution
# and common-factor cancellation, so those patterns are built at STRING level.
# --------------------------------------------------------------------------- #
def id_eq_rearranged(rng):
    """Equal pair: expanded product vs its factored form."""
    d1, d2 = rng.randint(1, 3), rng.randint(1, 3)
    p1, p2 = _poly(rng, d1), _poly(rng, d2)
    return gs(sympy.expand(p1 * p2)), gs(p1 * p2), True, ["equal", "poly", "factored"]


def id_neq_coeff(rng):
    n = rng.randint(2, 7)
    p = _poly(rng, n, coef_rng=(-6, 6))
    q = p + rng.choice([c for c in range(-4, 5) if c != 0]) * X ** rng.randint(0, n)
    return gs(p), gs(sympy.expand(q)), False, ["unequal", "poly", "near-miss"]


def id_neq_degree(rng):
    p = _poly(rng, rng.randint(2, 5))
    q = p + rng.randint(1, 9) * X ** rng.randint(6, 9)
    return gs(p), gs(sympy.expand(q)), False, ["unequal", "poly", "degree"]


def id_pow_identity(rng):
    n = rng.randint(2, 6)
    a = rng.randint(-5, 5)
    return gs(sympy.expand((X + a) ** n)), gs((X + a) ** n), True, \
        ["equal", "poly", "binomial"]


def id_rat_equal(rng):
    """Equal pair: p/q vs (p*s)/(q*s) built as STRINGS (sympy would cancel)."""
    p = _poly(rng, rng.randint(1, 3))
    q = _poly(rng, rng.randint(1, 2))
    s = _poly(rng, rng.randint(1, 2))
    ps, qs, ss = gs(p), gs(q), gs(s)
    return f"({ps})/({qs})", f"(({ps})*({ss}))/(({qs})*({ss}))", True, \
        ["equal", "rational"]


def id_rat_unequal(rng):
    p = _poly(rng, rng.randint(1, 3))
    q = _poly(rng, rng.randint(1, 3))
    p2 = p + rng.randint(1, 5)
    return gs(sympy.together(p / q)), gs(sympy.together(p2 / q)), False, \
        ["unequal", "rational"]


def id_factored_both(rng):
    r1, r2 = rng.randint(-5, 5), rng.randint(-5, 5)
    a = rng.randint(1, 4)
    return gs(sympy.expand(a * (X - r1) * (X - r2))), gs(a * (X - r1) * (X - r2)), \
        True, ["equal", "poly", "factored"]


def id_linear_combo(rng):
    """Equal pair: distributed a*p vs string-level a*(p)."""
    p = _poly(rng, rng.randint(1, 4))
    a = rng.randint(2, 5)
    return gs(sympy.expand(a * p)), f"{a}*({gs(p)})", True, ["equal", "poly", "factored"]


# --- IID siblings (disjoint skeletons, same meta-families) ------------------ #
def id_iid_rearranged2(rng):
    """Equal pair: expanded triple product vs factored triple product."""
    p1 = _poly(rng, rng.randint(1, 2))
    p2 = _poly(rng, rng.randint(1, 2))
    p3 = _poly(rng, rng.randint(1, 2))
    return gs(sympy.expand(p1 * p2 * p3)), gs(p1 * p2 * p3), True, \
        ["equal", "poly", "factored"]


def id_iid_neq_single(rng):
    n = rng.randint(4, 8)
    p = _poly(rng, n, coef_rng=(-5, 5))
    q = p + rng.choice([1, -1, 2]) * X ** rng.randint(0, n)
    return gs(p), gs(sympy.expand(q)), False, ["unequal", "poly", "near-miss"]


def id_iid_rat_cancel(rng):
    """Equal pair: (p*common)/(q*common) vs p/q as STRINGS."""
    p = _poly(rng, rng.randint(2, 4))
    q = _poly(rng, rng.randint(1, 3))
    common = rng.randint(1, 4)
    cs = f"(x + {common})"
    ps, qs = gs(p), gs(q)
    return f"(({ps})*{cs})/(({qs})*{cs})", f"({ps})/({qs})", True, \
        ["equal", "rational"]


def id_iid_pow(rng):
    n = rng.randint(3, 7)
    a = rng.randint(-4, 4)
    b = rng.randint(-4, 4)
    m = rng.randint(1, 2)
    factored = (X + a) ** n * (X + b) ** m
    return gs(sympy.expand(factored)), gs(factored), True, ["equal", "poly", "factored"]


def id_iid_neq_mixed(rng):
    p = sympy.together(_poly(rng, rng.randint(1, 3)) / _poly(rng, rng.randint(1, 2)))
    q = sympy.together(p + X / (X ** 2 + rng.randint(1, 9)))
    return gs(p), gs(q), False, ["unequal", "rational"]


def id_iid_equal_multiterm(rng):
    """Equal pair: expanded sum of two products vs string-level unexpanded."""
    a = _poly(rng, rng.randint(1, 3))
    b = _poly(rng, rng.randint(1, 3))
    c = _poly(rng, rng.randint(1, 3))
    d = _poly(rng, rng.randint(1, 3))
    rhs = f"({gs(a)})*({gs(b)}) + ({gs(c)})*({gs(d)})"
    return gs(sympy.expand(a * b + c * d)), rhs, True, \
        ["equal", "poly", "sum-products"]


# --- OOD skeletons (regimes absent from train) ------------------------------ #
def id_ood_highdeg_eq(rng):
    """Equal pair at high degree: factored vs expanded (deg 8-12)."""
    d1 = rng.randint(4, 6)
    d2 = rng.randint(4, 6)
    p1 = _poly(rng, d1, coef_rng=(-9, 9))
    p2 = _poly(rng, d2, coef_rng=(-9, 9))
    return gs(sympy.expand(p1 * p2)), gs(p1 * p2), True, \
        ["ood", "equal", "highdeg", "factored"]


def id_ood_highdeg_neq(rng):
    n = rng.randint(8, 12)
    p = _poly(rng, n, coef_rng=(-9, 9))
    q = p + rng.choice([1, -1]) * X ** rng.randint(0, n)
    return gs(p), gs(sympy.expand(q)), False, ["ood", "unequal", "highdeg", "near-miss"]


def id_ood_rat_high(rng):
    p = _poly(rng, rng.randint(4, 6))
    q = _poly(rng, rng.randint(3, 5))
    s = _poly(rng, rng.randint(2, 3))
    ps, qs, ss = gs(p), gs(q), gs(s)
    return f"({ps})/({qs})", f"(({ps})*({ss}))/(({qs})*({ss}))", True, \
        ["ood", "rational", "equal"]


def id_ood_nested_frac(rng):
    """Equal pair: 1/(p/q) vs q/p as STRINGS (no sympy cancellation)."""
    p = _poly(rng, rng.randint(1, 3))
    q = _poly(rng, rng.randint(1, 3))
    ps, qs = gs(p), gs(q)
    return f"1/(({ps})/({qs}))", f"({qs})/({ps})", True, \
        ["ood", "rational", "equal"]


# EQUATION templates: (rng) -> (goal, rhs, gt_roots, strata)
# --------------------------------------------------------------------------- #
def eq_int_roots(rng):
    deg = rng.randint(3, 6)
    p, roots = _int_roots_poly(rng, deg)
    return st(p), "0", None, ["poly", "integer-roots"]


def eq_quad_irr(rng):
    while True:
        b = rng.randint(-9, 9)
        c = rng.randint(-12, 12)
        disc = b * b - 4 * c
        if disc > 0 and int(disc ** 0.5) ** 2 != disc:
            break
    return st(X ** 2 + b * X + c), "0", None, ["poly", "irrational-roots"]


def eq_quad_complex(rng):
    while True:
        b = rng.randint(-8, 8)
        c = rng.randint(1, 12)
        disc = b * b - 4 * c
        if disc < 0:
            break
    return st(X ** 2 + b * X + c), "0", None, ["poly", "complex-roots"]


def eq_biquad(rng):
    a = rng.randint(1, 5)
    b = rng.randint(-9, 9)
    return st(X ** 4 + a * X ** 2 + b), "0", None, ["poly", "even", "substitution"]


def eq_factored(rng):
    r1, r2 = rng.randint(-6, 6), rng.randint(-6, 6)
    r3 = rng.choice([q for q in range(-6, 7) if q not in (r1, r2)])
    p = sympy.expand((X - r1) ** rng.randint(1, 2) * (X - r2) * (X - r3))
    return st(p), "0", None, ["poly", "factorable", "repeated"]


def eq_cubic_rational(rng):
    while True:
        a = rng.randint(-6, 6)
        b = rng.randint(-12, 12)
        c = rng.randint(-12, 12)
        divs = [d for d in range(-6, 7) if d != 0 and c % d == 0] or [1]
        if any(d ** 3 + a * d ** 2 + b * d + c == 0 for d in divs):
            break
    return st(X ** 3 + a * X ** 2 + b * X + c), "0", None, ["poly", "cubic"]


def eq_repeated(rng):
    r = rng.randint(-5, 5)
    m = rng.randint(2, 3)
    extra = rng.choice([q for q in range(-5, 6) if q != r])
    p = sympy.expand((X - r) ** m * (X - extra))
    return st(p), "0", None, ["poly", "repeated"]


def eq_even_high(rng):
    p = (X ** 8 + rng.randint(-8, 8) * X ** 6 + rng.randint(-8, 8) * X ** 4
         + rng.randint(-8, 8) * X ** 2 + rng.randint(-4, 4))
    return st(p), "0", None, ["poly", "even", "highdeg", "substitution"]


# --- IID/OOD ---------------------------------------------------------------- #
def eq_iid_int_roots5(rng):
    deg = rng.randint(5, 7)
    p, roots = _int_roots_poly(rng, deg, root_range=(-7, 7))
    return st(p), "0", None, ["poly", "integer-roots"]


def eq_iid_quad_family(rng):
    return eq_quad_irr(rng)


def eq_iid_biquad(rng):
    return eq_biquad(rng)


def eq_iid_product_forms(rng):
    r1, r2 = rng.randint(-8, 8), rng.randint(-8, 8)
    p = sympy.expand((X - r1) ** 2 * (X - r2) ** rng.randint(1, 2))
    return st(p), "0", None, ["poly", "repeated", "factorable"]


def eq_iid_mixed_even(rng):
    """Mixed odd/even powers, degree 4 only: quartics are always solvable
    in radicals (generic deg 5-6 return RootOf -> would be unsupported)."""
    deg = 4
    while True:
        p = _poly(rng, deg, coef_rng=(-6, 6))
        if any(p.coeff(X, k) != 0 for k in range(1, deg, 2)) and any(
                p.coeff(X, k) != 0 for k in range(2, deg + 1, 2)):
            break
    return gs(p), "0", None, ["poly", "mixed-powers"]


def eq_iid_cubic(rng):
    return eq_cubic_rational(rng)


def eq_ood_highdeg(rng):
    deg = rng.randint(8, 10)
    p, roots = _int_roots_poly(rng, deg, root_range=(-6, 6))
    return st(p), "0", None, ["ood", "poly", "highdeg", "integer-roots"]


def eq_ood_high_quad(rng):
    k = rng.randint(3, 4)
    p = 1
    for _ in range(k):
        while True:
            b, c = rng.randint(-7, 7), rng.randint(1, 10)
            disc = b * b - 4 * c
            if disc < 0:
                break
            if int(disc ** 0.5) ** 2 != disc:
                break
        p *= (X ** 2 + b * X + c)
    return st(sympy.expand(p)), "0", None, ["ood", "poly", "highdeg", "irrational-roots"]


def eq_ood_even8(rng):
    return eq_even_high(rng)


def eq_ood_twin(rng):
    r1 = rng.randint(100, 500)
    r2 = r1 + rng.randint(1, 3)
    r3 = rng.randint(-50, -10)
    p = sympy.expand((X - r1) * (X - r2) * (X - r3))
    return st(p), "0", None, ["ood", "poly", "twin-roots", "large-coeff"]


# --------------------------------------------------------------------------- #
# template registry and split assignment
# --------------------------------------------------------------------------- #
DIFF_T = {
    "train": [d_poly_sum, d_poly_prod, d_quotient, d_chain_sin, d_chain_exp,
              d_prod_poly_trig, d_sum_mixed, d_pow_composite, d_prod3, d_chain_log],
    "val":   [d_poly_sum, d_poly_prod, d_chain_sin, d_prod_poly_trig, d_sum_mixed],
    "iid":   [d_iid_poly_cubicsum, d_iid_prod_exp_poly, d_iid_quotient_chain,
              d_iid_sum_trig4, d_iid_pow3sum, d_iid_logprod],
    "ood":   [d_ood_nested_chain, d_ood_highdeg_prod, d_ood_triple_comp,
              d_ood_quotient_high, d_ood_sum_compositions, d_ood_deep_pow],
}
INT_T = {
    "train": [i_poly_sum, i_poly_exp, i_poly_sin, i_sub_fgf, i_pf_distinct,
              i_log_poly, i_exp_sin, i_sum_mixed, i_pf_repeated, i_improper],
    "val":   [i_poly_sum, i_poly_exp, i_sub_fgf, i_pf_distinct, i_sum_mixed],
    "iid":   [i_iid_poly_sin_exp, i_iid_sub_log, i_iid_pf2, i_iid_sum4,
              i_iid_parts_high, i_iid_rational_linear],
    "ood":   [i_ood_nested_sub, i_ood_parts_high, i_ood_pf_quadratic,
              i_ood_sum_hard, i_ood_quotient_comp],
}
ID_T = {
    "train": [id_eq_rearranged, id_neq_coeff, id_neq_degree, id_pow_identity,
              id_rat_equal, id_rat_unequal, id_factored_both, id_linear_combo],
    "val":   [id_eq_rearranged, id_neq_coeff, id_pow_identity, id_rat_equal],
    "iid":   [id_iid_rearranged2, id_iid_neq_single, id_iid_rat_cancel,
              id_iid_pow, id_iid_neq_mixed, id_iid_equal_multiterm],
    "ood":   [id_ood_highdeg_eq, id_ood_highdeg_neq, id_ood_rat_high,
              id_ood_nested_frac],
}
EQ_T = {
    "train": [eq_int_roots, eq_quad_irr, eq_quad_complex, eq_biquad,
              eq_factored, eq_cubic_rational, eq_repeated],
    "val":   [eq_int_roots, eq_quad_irr, eq_biquad, eq_cubic_rational],
    "iid":   [eq_iid_int_roots5, eq_iid_quad_family, eq_iid_biquad,
              eq_iid_product_forms, eq_iid_mixed_even, eq_iid_cubic],
    "ood":   [eq_ood_highdeg, eq_ood_high_quad, eq_ood_even8, eq_ood_twin],
}
REGISTRY = {"diff": DIFF_T, "int": INT_T, "identity": ID_T, "eq": EQ_T}


def gen_unsupported(rng, i):
    fam = rng.choice(["int", "eq"])
    if fam == "int":
        g = rng.choice([
            "exp(-x**2)", "sin(x)/x", "cos(x)/x", "1/log(x)", "exp(x)/x",
            "sqrt(x**4 + 1)", "1/(log(x)**2 + 1)",
        ])
        return {"family": "int", "goal": g, "rhs": None,
                "strata": ["unsupported"], "supported": False,
                "ground_truth": None, "template_id": f"uns_int_{i}"}
    g = rng.choice(["x**5 - x - 1", "x**5 - 2*x**4 + 3*x - 1",
                    "x**5 + 2*x**4 + 3*x**2 + 4*x + 5"])
    return {"family": "eq", "goal": g, "rhs": "0",
            "strata": ["unsupported"], "supported": False,
            "ground_truth": None, "template_id": f"uns_eq_{i}"}


def gen_adversarial(rng, i):
    kind = rng.choice(["near_miss", "twin", "mixed_unsupported"])
    if kind == "near_miss":
        n = rng.randint(5, 9)
        p = _poly(rng, n, coef_rng=(-7, 7))
        k = rng.randint(0, n)
        q = p + rng.choice([1, -1]) * X ** k
        return {"family": "identity", "goal": st(p), "rhs": st(sympy.expand(q)),
                "strata": ["adversarial", "near-miss"], "supported": True,
                "ground_truth": "false", "template_id": f"adv_near_{i}"}
    if kind == "twin":
        r1 = rng.randint(200, 900)
        r2 = r1 + 1
        p = sympy.expand((X - r1) * (X - r2) * (X - rng.randint(-30, -5)))
        return {"family": "eq", "goal": st(p), "rhs": "0",
                "strata": ["adversarial", "twin-roots"], "supported": True,
                "ground_truth": None, "template_id": f"adv_twin_{i}"}
    g = rng.choice([
        f"exp(-x**2) + {rng.randint(1,5)}*x",
        f"sin(x)/x + {rng.randint(1,5)}*x**2",
        f"1/log(x) + exp({rng.randint(1,3)}*x)",
    ])
    return {"family": "int", "goal": g, "rhs": None,
            "strata": ["adversarial", "unsupported-component"], "supported": False,
            "ground_truth": None, "template_id": f"adv_mix_{i}"}


# --------------------------------------------------------------------------- #
def _alarm(seconds, fn):
    import signal
    def handler(signum, frame):
        raise TimeoutError("gt timeout")
    old = signal.signal(signal.SIGALRM, handler)
    signal.setitimer(signal.ITIMER_REAL, seconds)
    try:
        return fn()
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, old)


def _numeric_roots(f):
    import numpy as np
    p = sympy.Poly(f, X)
    coeffs = [complex(c) for c in p.all_coeffs()]
    rts = np.roots(coeffs)
    # cluster roots to estimate multiplicities
    out = []
    used = [False] * len(rts)
    for i, r in enumerate(rts):
        if used[i]:
            continue
        group = [r]
        used[i] = True
        for j in range(i + 1, len(rts)):
            if not used[j] and abs(rts[j] - r) < 1e-6 * max(1.0, abs(r)):
                group.append(rts[j])
                used[j] = True
        out.append({"re": float(group[0].real), "im": float(group[0].imag),
                    "mult": len(group)})
    return out


def _even_exact_roots(f):
    """Exact roots for even polynomials via y = x^2 substitution."""
    p = sympy.Poly(f, X)
    deg = p.degree()
    coeffs = p.all_coeffs()  # index i <-> power (deg - i)
    if any(c != 0 for i, c in enumerate(coeffs) if (deg - i) % 2 == 1):
        return None
    y = sympy.Symbol("y")
    coeffs = p.all_coeffs()  # index i <-> power (deg - i)
    q = sum(coeffs[deg - 2 * k] * y ** k for k in range(deg // 2 + 1))
    try:
        ys = _alarm(1.5, lambda: sympy.solve(q, y))  # general quartics in y
    except Exception:
        return None
    if not ys:
        return None
    out = []
    qdeg = sympy.Poly(q, y).degree()
    for yv in ys:
        m = 1  # yv is a root of q
        for k in range(1, min(14, qdeg + 2)):
            if _zero_at(sympy.diff(q, y, k).subs(y, yv)):
                m += 1
            else:
                break
        if yv == 0:
            out.append({"root": "0", "mult": 2 * m})
        else:
            for sign in (1, -1):
                rv = sympy.simplify(sign * sympy.sqrt(yv))
                out.append({"root": sympy.sstr(rv, order=None), "mult": m})
    return out


def _mults_from_sols(f, sols):
    """Multiplicity of each root: fast derivative loop with expand-first
    (simplify only as fallback). solve() returns distinct roots."""
    out = []
    for sv in sols:
        m = 1  # sv is a root of f
        for k in range(1, 14):
            if _zero_at(sympy.diff(f, X, k).subs(X, sv)):
                m += 1
            else:
                break
        out.append({"root": sympy.sstr(sv, order=None), "mult": m})
    return out


def _zero_at(expr):
    """Fast zero test at an algebraic point: expand first, then high-precision
    evalf (simplify on nested radicals is prohibitively slow)."""
    val = sympy.expand(expr)
    if val == 0:
        return True
    try:
        return abs(complex(val.evalf(30))) < 1e-24
    except Exception:
        return False


def ground_truth(family, goal, rhs):
    try:
        if family == "diff":
            return sympy.sstr(sympy.diff(sp(goal), X), order=None)
        if family == "identity":
            r = sp(f"({goal}) - ({rhs})")
            return "true" if sympy.simplify(r) == 0 else "false"
        if family == "eq":
            f = sp(f"({goal}) - ({rhs})")
            f = sympy.expand(f)
            p = sympy.Poly(f, X)
            deg = p.degree()
            if deg <= 0:
                return []
            # fast path: even polynomials via y = x^2
            even = _even_exact_roots(f)
            if even is not None:
                return even
            # factor-first: multiplicities come from factor exponents
            try:
                _, facs = _alarm(1.5, lambda: sympy.factor_list(f, X))
            except Exception:
                facs = None
            if facs and all(sympy.Poly(g, X).degree() <= 4 for g, _ in facs):
                out = []
                ok = True
                for g, e in facs:
                    dg = sympy.Poly(g, X).degree()
                    if dg == 1:
                        # ax + b -> root -b/a
                        cc = sympy.Poly(g, X).all_coeffs()
                        out.append({"root": sympy.sstr(sympy.simplify(-cc[1] / cc[0]),
                                                       order=None), "mult": int(e)})
                    elif dg == 2:
                        try:
                            gs_ = sympy.solve(g, X)
                        except Exception:
                            ok = False
                            break
                        if any("RootOf" in sympy.sstr(t) for t in gs_):
                            ok = False
                            break
                        for t in gs_:
                            out.append({"root": sympy.sstr(sympy.simplify(t), order=None),
                                        "mult": int(e)})
                    else:
                        # deg 3-4 factor: solve with short alarm; roots simple
                        # within an irreducible factor, multiplicity = e
                        try:
                            gs_ = _alarm(1.5, lambda g=g: sympy.solve(g, X))
                        except Exception:
                            ok = False
                            break
                        if any("RootOf" in sympy.sstr(t) for t in gs_):
                            ok = False
                            break
                        for t in gs_:
                            out.append({"root": sympy.sstr(sympy.simplify(t), order=None),
                                        "mult": int(e)})
                if ok and out:
                    return out
            if deg <= 6:
                try:
                    sols = _alarm(2.0, lambda: sympy.solve(f, X))
                    if any("RootOf" in sympy.sstr(s) for s in sols):
                        return None  # not solvable in radicals
                    return _mults_from_sols(f, sols)
                except Exception:
                    return {"numeric": _numeric_roots(f)}
            return {"numeric": _numeric_roots(f)}
    except Exception:
        return None
    return None


def make_instance(family, tpl_fn, rng, split, idx) -> Dict:
    tpl_name = tpl_fn.__name__
    res = tpl_fn(rng)
    supported = True
    if family == "diff":
        goal, strata = res
        goal = gs(goal)
        gt = ground_truth("diff", goal, None)
        rhs = None
    elif family == "int":
        goal, F, strata = res
        goal = gs(goal)
        gt = gs(F)
        rhs = None
    elif family == "identity":
        goal, rhs, truth, strata = res
        goal, rhs = gs(goal), gs(rhs)
        try:
            z = sp(f"({goal}) - ({rhs})")
            z = sympy.expand(z)
            if z != 0:
                z = sympy.cancel(sympy.together(z))
            recomputed = (z == 0)
        except Exception:
            recomputed = bool(truth)
        gt = "true" if recomputed else "false"
    else:
        goal, rhs, _gt_roots, strata = res
        goal, rhs = gs(goal), gs(rhs)
        gt = ground_truth("eq", goal, rhs)
        if gt is None or len(gt) == 0:
            supported = False
    pid = f"{split}-{family}-{idx:05d}"
    return {
        "pid": pid, "family": family, "goal": goal, "rhs": rhs, "var": "x",
        "template_id": f"{split}:{family}:{tpl_name}", "split": split,
        "strata": strata, "supported": supported,
        "ground_truth": gt, "params": {"tpl": tpl_name, "idx": idx},
    }


def _ihash(i) -> str:
    return hashlib.sha256(
        f"{i['family']}|{i['goal']}|{i.get('rhs')}".encode()).hexdigest()


def build_split(family, split, n, rng, seen=None) -> List[Dict]:
    """Generate n unique instances (deduped within and against `seen`)."""
    tpls = REGISTRY[family][split]
    out = []
    i = 0
    cap = n * 20 + 1000
    while len(out) < n:
        if i > cap:
            raise RuntimeError(f"dedup cap reached for {family}/{split}")
        tpl = tpls[i % len(tpls)]
        try:
            inst = make_instance(family, tpl, rng, split, len(out))
            h = _ihash(inst)
            if seen is not None:
                if h in seen:
                    i += 1
                    continue
                seen.add(h)
            out.append(inst)
        except Exception as ex:
            if i > cap:
                raise RuntimeError(f"template {tpl} failing repeatedly: {ex}")
        i += 1
    return out[:n]


def build_prequential(rng, n=1600, seen=None) -> List[Dict]:
    blocks = [
        ("diff", "train", 200), ("int", "train", 200),
        ("identity", "train", 200), ("eq", "train", 200),
        ("int", "ood", 200), ("identity", "ood", 160),
        ("eq", "ood", 200), ("diff", "ood", 160),
        ("int", "train", 160), ("eq", "train", 120),
    ]
    out = []
    for fam, src, k in blocks:
        tpls = REGISTRY[fam][src]
        j = 0
        made = 0
        while made < k:
            if j > k * 20 + 500:
                break
            tpl = tpls[j % len(tpls)]
            try:
                inst = make_instance(fam, tpl, rng, f"preq:{src}", len(out))
                h = _ihash(inst)
                if seen is not None and h in seen:
                    j += 1
                    continue
                if seen is not None:
                    seen.add(h)
                inst["pid"] = f"preq-{len(out):05d}"
                inst["block"] = f"{fam}:{src}"
                out.append(inst)
                made += 1
            except Exception:
                pass
            j += 1
    return out[:n]


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(os.path.dirname(__file__), "..", "benchmark"))
    ap.add_argument("--scale", type=float, default=1.0)
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)

    sizes = {"train": int(6000 * args.scale), "val": int(2000 * args.scale),
             "iid": int(2000 * args.scale), "ood": int(2000 * args.scale)}
    manifest = {"seed_master": SEED_MASTER, "sizes": sizes, "splits": {},
                "generator": "generate_benchmark.py", "version": "1.1",  # v1.1: factor-first GT, alarms, rational-root i_improper
                "families": ["diff", "int", "identity", "eq"]}

    seen_global = set()
    for split, n_total in sizes.items():
        rng = random.Random(f"{SEED_MASTER}:{split}")
        all_inst = []
        n_fam = n_total // 4
        for fam in ["diff", "int", "identity", "eq"]:
            all_inst.extend(build_split(fam, split, n_fam, rng, seen_global))
        path = os.path.join(args.out, f"{split}.jsonl")
        with open(path, "w") as f:
            for inst in all_inst:
                f.write(json.dumps(inst, sort_keys=True) + "\n")
        tpls = sorted({i["template_id"] for i in all_inst})
        manifest["splits"][split] = {"n": len(all_inst), "templates": tpls,
                                     "sha256": sha256_file(path),
                                     "supported": sum(1 for i in all_inst if i["supported"])}
        print(f"{split}: {len(all_inst)} instances, {len(tpls)} templates")

    rng = random.Random(f"{SEED_MASTER}:stress")
    stress = [gen_unsupported(rng, i) for i in range(200)]
    stress += [gen_adversarial(rng, i) for i in range(200)]
    for k, inst in enumerate(stress):
        inst["pid"] = f"stress-{k:04d}"
        inst["split"] = "stress"
        inst["var"] = "x"
        inst["params"] = {"idx": k}
    path = os.path.join(args.out, "stress.jsonl")
    with open(path, "w") as f:
        for inst in stress:
            f.write(json.dumps(inst, sort_keys=True) + "\n")
    manifest["splits"]["stress"] = {"n": len(stress),
                                    "templates": sorted({i["template_id"] for i in stress}),
                                    "sha256": sha256_file(path),
                                    "supported": sum(1 for i in stress if i["supported"])}
    print(f"stress: {len(stress)} instances")

    rng = random.Random(f"{SEED_MASTER}:prequential")
    preq = build_prequential(rng, 1600, seen_global)
    path = os.path.join(args.out, "prequential.jsonl")
    with open(path, "w") as f:
        for inst in preq:
            f.write(json.dumps(inst, sort_keys=True) + "\n")
    manifest["splits"]["prequential"] = {
        "n": len(preq),
        "templates": sorted({i["template_id"] for i in preq}),
        "sha256": sha256_file(path),
        "supported": sum(1 for i in preq if i["supported"])}
    print(f"prequential: {len(preq)} instances")

    with open(os.path.join(args.out, "manifest.json"), "w") as f:
        json.dump(manifest, f, indent=1, sort_keys=True)
    print("manifest written")


if __name__ == "__main__":
    main()
