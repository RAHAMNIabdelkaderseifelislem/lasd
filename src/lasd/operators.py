"""Typed decomposition operators for the four LASD task families.

Each operator defines:
  - name, family, one-line description + precondition text (shown to the LLM)
  - applicability check (executable precondition)
  - plan(): construct child subgoals + a reconstruction recipe
  - leaf flag: direct solve without children

Solver-side execution uses SymPy (this is the *solver layer*); the independent
verifier re-checks every transformation, child answer and reconstruction with
lasd.expr only. Operators whose plan-time detection fails simply report
not-applicable; they are never forced onto an instance where invalid.
"""
from __future__ import annotations

import signal
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Tuple

import sympy
from sympy.parsing.sympy_parser import (
    parse_expr, standard_transformations, implicit_multiplication_application,
)

from . import expr as E
from .recipes import apply_recipe  # re-exported for the engine


class Unsupported(Exception):
    """The solver cannot produce a usable answer for this goal."""


class PreconditionError(Exception):
    """Operator not applicable to this node."""


class Timeout(Exception):
    """Solver exceeded its wall-time slice."""


# --------------------------------------------------------------------------- #
# sympy bridge
# --------------------------------------------------------------------------- #
_TRANSFORMS = standard_transformations + (implicit_multiplication_application,)


def to_sympy(s: str, var: str = "x") -> sympy.Expr:
    return parse_expr(s, local_dict={var: sympy.Symbol(var), "y": sympy.Symbol("y"),
                                     "u": sympy.Symbol("u"), "t": sympy.Symbol("t")},
                      transformations=_TRANSFORMS, evaluate=True)


def to_str(e: sympy.Expr) -> str:
    return sympy.sstr(e, order=None)


class _Alarm:
    def __init__(self, seconds: float):
        self.seconds = seconds
        self._old = None

    def __enter__(self):
        if self.seconds and self.seconds > 0:
            self._old = signal.signal(signal.SIGALRM, self._handler)
            # Re-arm every 1 s: if a Timeout is swallowed inside a finalizer
            # (e.g. llama LlamaSampler.__del__ during GC), the next tick still
            # interrupts the running sympy call instead of leaving it unbounded.
            signal.setitimer(signal.ITIMER_REAL, self.seconds, 1.0)
        return self

    def __exit__(self, *a):
        if self._old is not None:
            signal.setitimer(signal.ITIMER_REAL, 0)
            signal.signal(signal.SIGALRM, self._old)
        return False

    @staticmethod
    def _handler(signum, frame):
        raise Timeout("sympy operation timed out")


def guarded(seconds: float, fn: Callable[[], object]) -> object:
    with _Alarm(seconds):
        return fn()


# --------------------------------------------------------------------------- #
# data structures
# --------------------------------------------------------------------------- #
@dataclass
class Subgoal:
    family: str
    goal: str                 # may contain {{k}} placeholders referencing child k
    rhs: Optional[str] = None
    var: str = "x"
    role: str = ""
    depends_on: List[int] = field(default_factory=list)


@dataclass
class Plan:
    op: str
    children: List[Subgoal]
    recipe: Dict
    notes: str = ""
    est_seconds: float = 0.5


@dataclass
class OpSpec:
    name: str
    family: str
    description: str       # one-line semantics for prompts
    precondition_text: str # human-readable precondition for prompts
    leaf: bool
    applicable: Callable[[str, Optional[str], str], bool]   # (goal, rhs, var) -> bool
    plan: Callable[[str, Optional[str], str], Plan]


REGISTRY: Dict[str, OpSpec] = {}


def register(spec: OpSpec) -> OpSpec:
    REGISTRY[spec.name] = spec
    return spec


def ops_for_family(family: str) -> List[OpSpec]:
    return [s for s in REGISTRY.values() if s.family == family]


def applicable_ops(family: str, goal: str, rhs: Optional[str], var: str) -> List[str]:
    out = []
    for s in ops_for_family(family):
        try:
            if s.applicable(goal, rhs, var):
                out.append(s.name)
        except Exception:
            continue
    return out


# --------------------------------------------------------------------------- #
# helpers (solver-side; SymPy allowed here)
# --------------------------------------------------------------------------- #
def _P(goal: str, var: str) -> sympy.Poly:
    return sympy.Poly(to_sympy(goal, var), sympy.Symbol(var))


def _is_add(goal: str, rhs: Optional[str] = None, var: Optional[str] = None) -> bool:
    e = E.parse(goal)
    return isinstance(e, E.Add) and len(e.args) >= 2


def _nonconst_mul_factors(goal: str) -> List[E.Expr]:
    e = E.parse(goal)
    if not isinstance(e, E.Mul):
        return []
    nc = [a for a in e.args if not isinstance(a, E.Num)]
    return nc if len(nc) >= 2 else []


def _mul_split(goal: str) -> Tuple[str, str]:
    """Split a flattened product into A * B with >=2 non-constant factors.
    Constants are kept on the A side so A*B equals the original expression."""
    e = E.parse(goal)
    if not isinstance(e, E.Mul):
        raise PreconditionError("not a product")
    args = e.args
    # move last non-constant factor to B; everything else (incl. constants) to A
    idx = None
    for i in range(len(args) - 1, -1, -1):
        if not isinstance(args[i], E.Num):
            idx = i
            break
    if idx is None:
        raise PreconditionError("no non-constant factor")
    rest = args[:idx] + args[idx + 1:]
    if sum(1 for a in args if not isinstance(a, E.Num)) < 2:
        raise PreconditionError("need >=2 non-constant factors")
    A = E.to_str(E.Mul(tuple(rest)) if rest else Num1())
    B = E.to_str(args[idx])
    return A, B


def Num1():
    return E.Num(E.Fraction(1))


def _is_composition(goal: str, var: str) -> bool:
    """Non-trivial composition F(g(x)) where g is not the identity on var.
    (Power rules with base exactly var are handled by direct/leaf solves;
    decomposing them via chain would create an isomorphic subgoal.)"""
    e = E.parse(goal)
    if isinstance(e, E.Call) and (E.vars_of(e.args[0]) & {var}):
        return True
    if isinstance(e, E.Pow) and isinstance(e.exp, E.Num):
        if (E.vars_of(e.base) & {var}) and e.base != E.Var(var):
            return True
    return False


def _top_terms(goal: str) -> List[str]:
    e = E.parse(goal)
    if not isinstance(e, E.Add):
        return [goal]
    return [E.to_str(a) for a in e.args]


# --------------------------------------------------------------------------- #
# DIFFERENTIATION
# --------------------------------------------------------------------------- #
def _diff_leaf(goal: str, rhs: Optional[str], var: str) -> Plan:
    return Plan("direct_diff", [], {"kind": "leaf"}, "direct symbolic differentiation", 0.05)


register(OpSpec(
    name="direct_diff", family="diff",
    description="Differentiate the whole expression directly (no decomposition).",
    precondition_text="always applicable",
    leaf=True, applicable=lambda g, r, v: True, plan=_diff_leaf,
))


def _diff_linearity(goal: str, rhs: Optional[str], var: str) -> Plan:
    terms = _top_terms(goal)
    return Plan("linearity_diff",
                [Subgoal("diff", t, None, var, role=f"term{i}") for i, t in enumerate(terms)],
                {"kind": "sum"},
                "sum rule: differentiate each additive term and add the results",
                0.1 * len(terms))


register(OpSpec(
    name="linearity_diff", family="diff",
    description="Split a sum into additive terms; differentiate each; sum results.",
    precondition_text="expression is a sum of >=2 terms",
    leaf=False, applicable=_is_add, plan=_diff_linearity,
))


def _diff_product(goal: str, rhs: Optional[str], var: str) -> Plan:
    A, B = _mul_split(goal)
    # parent = A'*B + A*B'
    return Plan("product_rule_diff",
                [Subgoal("diff", A, None, var, role="dA"),
                 Subgoal("diff", B, None, var, role="dB")],
                {"kind": "sum_factors",
                 "terms": [{"slot": 0, "factor": B}, {"slot": 1, "factor": A}]},
                "product rule: (A*B)' = A'*B + A*B'",
                0.2)


register(OpSpec(
    name="product_rule_diff", family="diff",
    description="Split a product A*B; differentiate each factor; recombine A'*B + A*B'.",
    precondition_text="expression is a product of >=2 non-constant factors",
    leaf=False,
    applicable=lambda g, r, v: isinstance(E.parse(g), E.Mul) and len(_nonconst_mul_factors(g)) >= 2,
    plan=_diff_product,
))


def _diff_chain(goal: str, rhs: Optional[str], var: str) -> Plan:
    e = E.parse(goal)
    if isinstance(e, E.Call):
        u_expr = E.to_str(e.args[0])
        # outer goal in variable u: replace inner expr by u
        outer = E.to_str(E.Call(e.fn, (E.Var("u"),)))
        u_var = "u"
    elif isinstance(e, E.Pow) and isinstance(e.exp, E.Num):
        u_expr = E.to_str(e.base)
        outer = E.to_str(E.Pow(E.Var("u"), e.exp))
        u_var = "u"
    else:
        raise PreconditionError("not a composition")
    return Plan("chain_rule_diff",
                [Subgoal("diff", u_expr, None, var, role="inner"),
                 Subgoal("diff", outer, None, u_var, role="outer")],
                {"kind": "chain", "inner_slot": 0, "outer_slot": 1,
                 "u_var": u_var, "u_expr": u_expr},
                "chain rule: F(g(x))' = F'(g(x)) * g'(x)",
                0.2)


register(OpSpec(
    name="chain_rule_diff", family="diff",
    description="Split a composition F(g(x)); differentiate inner g and outer F; multiply F'(g(x))*g'(x).",
    precondition_text="expression is a non-trivial composition F(g(x))",
    leaf=False, applicable=lambda g, r, v: _is_composition(g, v), plan=_diff_chain,
))


def _diff_tree(goal: str, rhs: Optional[str], var: str) -> Plan:
    e = E.parse(goal)
    if isinstance(e, E.Add):
        return _diff_linearity(goal, rhs, var)
    if isinstance(e, E.Mul):
        # expand-then-split: distribute over sums, capped
        expanded = sympy.expand(to_sympy(goal, var))
        if expanded.is_Add:
            terms = [to_str(t) for t in expanded.args]
            if len(terms) > 24:
                raise PreconditionError("expansion too large")
            return Plan("expr_tree_diff",
                        [Subgoal("diff", t, None, var, role=f"exp{i}") for i, t in enumerate(terms)],
                        {"kind": "sum"}, "expand product, differentiate terms", 0.4)
        raise PreconditionError("nothing to expand")
    if isinstance(e, E.Div):
        return Plan("expr_tree_diff",
                    [Subgoal("diff", E.to_str(e.num), None, var, role="num"),
                     Subgoal("diff", E.to_str(e.den), None, var, role="den")],
                    {"kind": "quotient", "num_slot": 0, "den_slot": 1,
                     "num": E.to_str(e.num), "den": E.to_str(e.den)},
                    "quotient rule: (n/d)' = (n'*d - n*d')/d^2", 0.3)
    if isinstance(e, E.Call):
        return _diff_chain(goal, rhs, var)
    if isinstance(e, E.Pow) and (E.vars_of(e.base) & {var}):
        if e.base == E.Var(var):
            raise PreconditionError("pure power rule: no structural split")
        return _diff_chain(goal, rhs, var)
    raise PreconditionError("not composite")


register(OpSpec(
    name="expr_tree_diff", family="diff",
    description="One structural step over the expression tree: sums->terms, products->expanded terms, quotients->quotient rule, compositions->chain rule.",
    precondition_text="expression is composite (sum, product, quotient, or composition)",
    leaf=False,
    applicable=lambda g, r, v: _safe(lambda: (
        isinstance(E.parse(g), (E.Add, E.Mul, E.Div, E.Call))
        or (isinstance(E.parse(g), E.Pow)
            and (E.vars_of(E.parse(g).base) & {v})
            and E.parse(g).base != E.Var(v)))),
    plan=_diff_tree,
))


# --------------------------------------------------------------------------- #
# INTEGRATION
# --------------------------------------------------------------------------- #
def _int_leaf(goal: str, rhs: Optional[str], var: str) -> Plan:
    return Plan("direct_int", [], {"kind": "leaf"}, "direct symbolic integration", 0.4)


register(OpSpec(
    name="direct_int", family="int",
    description="Integrate the whole integrand directly (no decomposition).",
    precondition_text="always applicable",
    leaf=True, applicable=lambda g, r, v: True, plan=_int_leaf,
))


def _int_linearity(goal: str, rhs: Optional[str], var: str) -> Plan:
    terms = _top_terms(goal)
    return Plan("linearity_int",
                [Subgoal("int", t, None, var, role=f"term{i}") for i, t in enumerate(terms)],
                {"kind": "sum"},
                "linearity: integrate each additive term and add", 0.2 * len(terms))


register(OpSpec(
    name="linearity_int", family="int",
    description="Split a sum of integrands; integrate each term; add results.",
    precondition_text="integrand is a sum of >=2 terms",
    leaf=False, applicable=_is_add, plan=_int_linearity,
))


def _find_usub(goal: str, var: str) -> Optional[Tuple[str, str, str, float]]:
    """Detect integrand = h(u) * u' * c. Returns (u_expr, h_in_y, const_mult, sign)."""
    x = sympy.Symbol(var)
    f = to_sympy(goal, var)
    candidates = set()
    for a in sympy.preorder_traversal(f):
        if isinstance(a, sympy.Function) or (a.is_Pow and not a.exp.is_number is False):
            if a.free_symbols and a.free_symbols <= {x}:
                candidates.add(a)
        if isinstance(a, sympy.Pow) and a.exp.is_number:
            candidates.add(a.base)
    candidates = [c for c in candidates if x in c.free_symbols]
    for u in candidates:
        if u == x:
            continue  # identity substitution is a no-op, not a strategy
        du = sympy.diff(u, x)
        if du == 0:
            continue
        try:
            h = sympy.simplify(f / du)
        except Exception:
            continue
        if x in h.free_symbols:
            # maybe h depends on u only: substitute u -> y and check
            y = sympy.Symbol("y")
            try:
                h_y = h.subs(u, y, simultaneous=True)
            except Exception:
                continue
            if x in h_y.free_symbols:
                continue
        else:
            h_y = h
        # verify f == h_y(u) * du * c with c=1 by construction of h
        check = sympy.simplify(h_y.subs(y if 'y' in dir() else u, u) * du - f)
        # simpler: rebuild
        try:
            h_sub = h_y.subs(sympy.Symbol("y"), u)
            check = sympy.simplify(h_sub * du - f)
        except Exception:
            check = sympy.simplify(h * du - f)
        if check == 0:
            return (to_str(u), sympy.sstr(h_y, order=None), 1.0)
    return None


def _int_substitution(goal: str, rhs: Optional[str], var: str) -> Plan:
    det = _find_usub(goal, var)
    if det is None:
        raise PreconditionError("no f(g(x))*g'(x) pattern")
    u_expr, h_y, _c = det
    return Plan("substitution_int",
                [Subgoal("int", h_y, None, "y", role="u-integral")],
                {"kind": "substitute_back", "slot": 0, "var": "y", "u_expr": u_expr},
                f"u-substitution u={u_expr}: integrate in y, substitute back",
                0.3)


register(OpSpec(
    name="substitution_int", family="int",
    description="Detect h(u)*u'(x); integrate h in the new variable y; substitute u(x) back.",
    precondition_text="integrand contains a factor h(u(x)) * u'(x) (u-substitution pattern)",
    leaf=False, applicable=lambda g, r, v: _safe(lambda: _find_usub(g, v) is not None),
    plan=_int_substitution,
))


def _int_parts(goal: str, rhs: Optional[str], var: str) -> Plan:
    x = sympy.Symbol(var)
    f = to_sympy(goal, var)
    factors = list(sympy.Mul.make_args(f) if f.is_Mul else [f])
    # case 1: P(x) * ln(x)
    lnf = [a for a in factors if isinstance(a, sympy.log) and a.args[0] == x]
    polyf = [a for a in factors if a.is_polynomial(x) and a.as_poly(x).degree() >= 1]
    if lnf:
        rest = sympy.Mul(*[a for a in factors if a not in lnf])
        if rest.is_polynomial(x):
            u = sympy.log(x)
            dv = rest
            v = sympy.integrate(dv, x)
            du = sympy.diff(u, x)
            child0 = to_str(dv)
            child1_tpl = "{{0}} * (" + to_str(du) + ")"
            return Plan("parts_int",
                        [Subgoal("int", child0, None, var, role="dv"),
                         Subgoal("int", child1_tpl, None, var, role="vdu", depends_on=[0])],
                        {"kind": "parts", "u_expr": "ln(x)", "v_slot": 0, "rest_slot": 1},
                        "by parts with u=ln(x), dv=rest dx", 0.5)
    # case 2: P(x) * T(ax+b), T in sin/cos/exp
    trans = [a for a in factors if (a.func in (sympy.sin, sympy.cos, sympy.exp)
                                    and a.free_symbols <= {x})]
    polys = [a for a in factors if a.is_polynomial(x) and not a.is_number
             and a.as_poly(x).degree() >= 1]
    if trans and polys:
        u = sympy.Mul(*polys)
        T = sympy.Mul(*trans)
        rest = sympy.Mul(*[a for a in factors if a not in polys and a not in trans])
        dv = T * rest
        v = sympy.integrate(dv, x)
        du = sympy.diff(u, x)
        child0 = to_str(dv)
        child1_tpl = "{{0}} * (" + to_str(du) + ")"
        return Plan("parts_int",
                    [Subgoal("int", child0, None, var, role="dv"),
                     Subgoal("int", child1_tpl, None, var, role="vdu", depends_on=[0])],
                    {"kind": "parts", "u_expr": to_str(u), "v_slot": 0, "rest_slot": 1},
                    f"by parts with u={u}, dv={dv} dx", 0.5)
    raise PreconditionError("no by-parts structure")


register(OpSpec(
    name="parts_int", family="int",
    description="Integration by parts: split P(x)*T into u and dv; compute v and integrate v*u'.",
    precondition_text="integrand is polynomial * (sin|cos|exp) or contains ln(x) factor",
    leaf=False, applicable=lambda g, r, v: _safe(lambda: _parts_ok(g, v)),
    plan=_int_parts,
))


def _parts_ok(goal: str, var: str) -> bool:
    x = sympy.Symbol(var)
    try:
        f = to_sympy(goal, var)
    except Exception:
        return False
    factors = list(sympy.Mul.make_args(f) if f.is_Mul else [f])
    if any(isinstance(a, sympy.log) and a.args[0] == x for a in factors):
        return True
    trans = [a for a in factors if (a.func in (sympy.sin, sympy.cos, sympy.exp)
                                    and a.free_symbols <= {x})]
    polys = [a for a in factors if (not a.is_number and a.is_polynomial(x)
                                    and a.as_poly(x).degree() >= 1)]
    return bool(trans and polys)


def _find_pfracs(goal: str, var: str) -> Optional[List[Tuple[str, str]]]:
    """Return list of (coefficient_expr, factor_power_str) partial fractions."""
    x = sympy.Symbol(var)
    try:
        f = sympy.together(to_sympy(goal, var))
        num, den = sympy.fraction(f)
        if not (den.is_polynomial(x) and num.is_polynomial(x)):
            return None
        if sympy.Poly(num, x).degree() >= sympy.Poly(den, x).degree():
            return None
        if sympy.Poly(den, x).degree() < 1:
            return None
        pf = sympy.apart(f, x)
        if not pf.is_Add:
            # single term: need >=2 children for a meaningful decomposition
            return None
        terms = list(pf.args)
        out = []
        for t in terms:
            c, fac = sympy.fraction(sympy.cancel(t))
            out.append((to_str(c), to_str(fac)))
        if len(out) < 2:
            return None
        return out
    except Exception:
        return None


def _int_partial_fractions(goal: str, rhs: Optional[str], var: str) -> Plan:
    fr = _find_pfracs(goal, var)
    if fr is None:
        raise PreconditionError("not a proper rational with >=2 partial fractions")
    children = [Subgoal("int", f"1/({fac})", None, var, role=f"pf{i}")
                for i, (c, fac) in enumerate(fr)]
    recipe = {"kind": "sum_factors",
              "terms": [{"slot": i, "factor": c} for i, (c, fac) in enumerate(fr)]}
    return Plan("partial_fractions_int", children, recipe,
                "partial fractions: integrate each simple fraction", 0.4 + 0.2 * len(fr))


register(OpSpec(
    name="partial_fractions_int", family="int",
    description="Decompose a proper rational integrand into partial fractions; integrate each piece; weight and sum.",
    precondition_text="integrand is a proper rational function whose denominator splits into >=2 partial fractions",
    leaf=False, applicable=lambda g, r, v: _safe(lambda: _find_pfracs(g, v) is not None),
    plan=_int_partial_fractions,
))


def _int_recursive(goal: str, rhs: Optional[str], var: str) -> Plan:
    e = E.parse(goal)
    if isinstance(e, E.Add):
        return _int_linearity(goal, rhs, var)
    if isinstance(e, E.Div):
        x = sympy.Symbol(var)
        num = to_sympy(E.to_str(e.num), var)
        den = to_sympy(E.to_str(e.den), var)
        if not (num.is_polynomial(x) and den.is_polynomial(x)):
            raise PreconditionError("not rational")
        if sympy.Poly(num, x).degree() < sympy.Poly(den, x).degree():
            raise PreconditionError("proper rational: use partial fractions")
        q, r = sympy.div(num, den, x)
        return Plan("recursive_int",
                    [Subgoal("int", to_str(q), None, var, role="quotient"),
                     Subgoal("int", to_str(sympy.fraction(sympy.cancel(r / den))[0] if False
                                           else r / den), None, var, role="remainder")],
                    {"kind": "sum"},
                    "polynomial long division: integrate quotient + remainder/denominator",
                    0.5)
    raise PreconditionError("no structural split available")


register(OpSpec(
    name="recursive_int", family="int",
    description="Structural step: split sums into terms, or divide out the polynomial part of an improper rational integrand and integrate quotient + remainder.",
    precondition_text="integrand is a sum, or an improper rational function (deg num >= deg den)",
    leaf=False,
    applicable=lambda g, r, v: _safe(lambda: (isinstance(E.parse(g), E.Add)
                                               or _is_improper_rational(g, v))),
    plan=_int_recursive,
))


def _is_improper_rational(goal: str, var: str) -> bool:
    e = E.parse(goal)
    if not isinstance(e, E.Div):
        return False
    x = sympy.Symbol(var)
    try:
        num = to_sympy(E.to_str(e.num), var)
        den = to_sympy(E.to_str(e.den), var)
        if not (num.is_polynomial(x) and den.is_polynomial(x)):
            return False
        return sympy.Poly(num, x).degree() >= sympy.Poly(den, x).degree() >= 1
    except Exception:
        return False


# --------------------------------------------------------------------------- #
# POLYNOMIAL IDENTITIES   (goal ?= rhs)
# --------------------------------------------------------------------------- #
def _identity_residual(goal: str, rhs: Optional[str]) -> str:
    return f"({goal}) - ({rhs if rhs is not None else '0'})"


def _residual_poly(goal: str, rhs: Optional[str], var: str):
    r = _identity_residual(goal, rhs)
    e = E.parse(r)
    try:
        return E.expr_to_poly(e, var)
    except Exception:
        return None


def _identity_leaf(goal: str, rhs: Optional[str], var: str) -> Plan:
    return Plan("direct_identity", [], {"kind": "leaf"}, "simplify residual and compare to zero", 0.1)


register(OpSpec(
    name="direct_identity", family="identity",
    description="Decide the identity by simplifying the residual (goal - rhs) and testing equality with 0.",
    precondition_text="always applicable",
    leaf=True, applicable=lambda g, r, v: True, plan=_identity_leaf,
))


def _identity_coeff(goal: str, rhs: Optional[str], var: str) -> Plan:
    p = _residual_poly(goal, rhs, var)
    if p is None:
        raise PreconditionError("residual not polynomial")
    if p.deg > 60:
        raise PreconditionError("degree too large")
    children = []
    for i in range(p.deg + 1):
        c = E.to_str(E.Num(p.c[i]))
        children.append(Subgoal("identity", c, "0", var, role=f"coeff{i}"))
    return Plan("coeff_compare_identity", children, {"kind": "and", "slots": list(range(len(children)))},
                "expand residual; check every coefficient vanishes", 0.3 + 0.05 * len(children))


register(OpSpec(
    name="coeff_compare_identity", family="identity",
    description="Expand the residual and check that each polynomial coefficient is zero (children: one per coefficient).",
    precondition_text="residual (goal - rhs) is polynomial of degree <= 60",
    leaf=False,
    applicable=lambda g, r, v: _safe(lambda: _residual_poly(g, r, v) is not None
                                    and _residual_poly(g, r, v).deg <= 60),
    plan=_identity_coeff,
))


def _identity_points(goal: str, rhs: Optional[str], var: str) -> Plan:
    r = _identity_residual(goal, rhs)
    e = E.parse(r)
    # degree bound: polynomial residual -> deg; rational -> deg of numerator after cross mult
    # degree bound d: polynomial residual -> deg; rational residual -> deg of
    # numerator after bringing to a single fraction (vanishing of R = vanishing
    # of numerator at points where the denominator is non-zero).
    try:
        p = E.expr_to_poly(e, var)
        d = p.deg
        den_ast = None
    except Exception:
        try:
            rf = sympy.cancel(to_sympy(r, var))
            num_s, den_s = sympy.fraction(rf)
            x = sympy.Symbol(var)
            if not (num_s.is_polynomial(x) and den_s.is_polynomial(x)):
                raise PreconditionError("not a rational residual")
            d = sympy.Poly(num_s, x).degree()
            den_ast = den_s
        except PreconditionError:
            raise
        except Exception as ex:
            raise PreconditionError(f"unsupported structure: {ex}")
    if d < 0:
        d = 0
    if d > 30:
        raise PreconditionError("degree bound too large for point checks")
    # choose d+1 distinct points where the rational residual is defined
    pts: List[int] = []
    pool = list(range(0, d + 12))
    for t in pool:
        if len(pts) > d:
            break
        try:
            E.evalf_complex(e, {var: complex(t)})
        except ZeroDivisionError:
            continue
        except ValueError:
            continue
        if den_ast is not None:
            if sympy.simplify(den_ast.subs(sympy.Symbol(var), t)) == 0:
                continue
        pts.append(t)
    if len(pts) <= d:
        raise PreconditionError("not enough defined points")
    pts = pts[: d + 1]
    children = [Subgoal("identity", E.to_str(E.simplify_const(E.subst(e, var, E.Num(t)))),
                        "0", var, role=f"pt{t}") for t in pts]
    return Plan("point_check_identity", children,
                {"kind": "and", "slots": list(range(len(children)))},
                f"evaluate residual at {len(pts)} distinct points (degree bound {d})",
                0.2 + 0.05 * len(pts))


register(OpSpec(
    name="point_check_identity", family="identity",
    description="Evaluate the residual at d+1 distinct points (d = degree bound); identity holds iff all vanish (univariate Schwartz-Zippel).",
    precondition_text="residual is rational or polynomial with degree bound <= 30",
    leaf=False,
    applicable=lambda g, r, v: _safe(lambda: _point_ok(g, r, v)),
    plan=_identity_points,
))


def _point_ok(goal: str, rhs: Optional[str], var: str) -> bool:
    try:
        _identity_points(goal, rhs, var)
        return True
    except Exception:
        return False


def _identity_roots(goal: str, rhs: Optional[str], var: str) -> Plan:
    try:
        p = E.expr_to_poly(E.parse(goal), var)
        q = E.expr_to_poly(E.parse(rhs if rhs is not None else "0"), var)
    except Exception:
        raise PreconditionError("both sides must be polynomial")
    if p.deg > 12 or q.deg > 12 or max(p.deg, q.deg) < 2:
        raise PreconditionError("degree outside [2,12]")
    children = [
        Subgoal("eq", E.to_str(E.simplify_const(_poly_to_expr(p))), "0", var, role="rootsP"),
        Subgoal("eq", E.to_str(E.simplify_const(_poly_to_expr(q))), "0", var, role="rootsQ"),
    ]
    recipe = {"kind": "identity_from_roots", "p_slot": 0, "q_slot": 1,
              "deg_p": p.deg, "deg_q": q.deg,
              "lead_p": E.to_str(E.Num(p.c[-1])), "lead_q": E.to_str(E.Num(q.c[-1]))}
    return Plan("factor_compare_identity", children, recipe,
                "compare degrees, leading coefficients and root multisets", 1.0)


register(OpSpec(
    name="factor_compare_identity", family="identity",
    description="Reduce identity to root-set equality: solve both sides as equations, compare degree, leading coefficient and root multisets.",
    precondition_text="both sides polynomial of degree in [2,12]",
    leaf=False, applicable=lambda g, r, v: _safe(lambda: _identity_roots(g, r, v) is not None),
    plan=_identity_roots,
))


# --------------------------------------------------------------------------- #
# POLYNOMIAL EQUATIONS   (goal = rhs  over C)
# --------------------------------------------------------------------------- #
def _eq_residual(goal: str, rhs: Optional[str], var: str) -> E.Expr:
    return E.parse(_identity_residual(goal, rhs))


def _eq_res_poly(goal: str, rhs: Optional[str], var: str) -> E.Poly:
    p = _residual_poly(goal, rhs, var)
    if p is None:
        raise PreconditionError("residual not polynomial")
    return p


def _eq_leaf(goal: str, rhs: Optional[str], var: str) -> Plan:
    return Plan("direct_eq", [], {"kind": "leaf"}, "solve the equation directly", 0.4)


register(OpSpec(
    name="direct_eq", family="eq",
    description="Solve the original equation directly.",
    precondition_text="always applicable",
    leaf=True, applicable=lambda g, r, v: True, plan=_eq_leaf,
))


def _eq_quadratic(goal: str, rhs: Optional[str], var: str) -> Plan:
    p = _eq_res_poly(goal, rhs, var)
    if p.deg != 2:
        raise PreconditionError("degree != 2")
    a, b, c = p.c[2], p.c[1], p.c[0]
    return Plan("quadratic_isolate_eq", [],
                {"kind": "quad_formula",
                 "a": E.to_str(E.Num(a)), "b": E.to_str(E.Num(b)), "c": E.to_str(E.Num(c))},
                "isolate x with the exact quadratic formula", 0.05)


register(OpSpec(
    name="quadratic_isolate_eq", family="eq",
    description="For degree-2 equations, isolate x with the closed-form quadratic formula (exact radicals).",
    precondition_text="residual polynomial has degree exactly 2",
    leaf=False, applicable=lambda g, r, v: _safe(lambda: _eq_res_poly(g, r, v).deg == 2),
    plan=_eq_quadratic,
))


def _factor_list(goal: str, rhs: Optional[str], var: str):
    p = _eq_res_poly(goal, rhs, var)
    x = sympy.Symbol(var)
    f = to_sympy(E.to_str(_poly_to_expr(p, var)), var)
    return sympy.factor_list(f, x)


def _eq_factor(goal: str, rhs: Optional[str], var: str) -> Plan:
    factors = _factor_list(goal, rhs, var)
    _, flist = factors
    distinct = [(base, mult) for base, mult in flist if sympy.degree(base, sympy.Symbol(var)) >= 1]
    if len(distinct) < 2:
        raise PreconditionError("does not split into >=2 distinct rational factors")
    children = [Subgoal("eq", to_str(sympy.expand(base ** mult)), "0", var, role=f"fac{i}")
                for i, (base, mult) in enumerate(distinct)]
    return Plan("factor_eq", children, {"kind": "union_roots", "slots": list(range(len(children)))},
                "factor the polynomial; solve each factor; union the root sets",
                0.3 + 0.4 * len(children))


register(OpSpec(
    name="factor_eq", family="eq",
    description="Factor the polynomial into distinct rational factors; solve each factor as a subgoal; union the root sets.",
    precondition_text="residual factors over Q into >=2 distinct non-constant factors",
    leaf=False,
    applicable=lambda g, r, v: _safe(lambda: len([1 for b, m in _factor_list(g, r, v)[1]
                                                  if sympy.degree(b, sympy.Symbol(v)) >= 1]) >= 2),
    plan=_eq_factor,
))


def _eq_substitution(goal: str, rhs: Optional[str], var: str) -> Plan:
    p = _eq_res_poly(goal, rhs, var)
    if p.deg < 4 or p.deg % 2 != 0:
        raise PreconditionError("need even degree >= 4")
    # all exponents even?
    if any(p.c[i] != 0 for i in range(1, len(p.c), 2)):
        raise PreconditionError("odd-power coefficients present")
    # Q(y): coefficients of y^k = p.c[2k]
    qcoeffs = p.c[::2]
    Q = E.Poly(qcoeffs)
    if Q.deg < 2:
        raise PreconditionError("degenerate Q")
    y_expr = E.to_str(E.simplify_const(_poly_to_expr(Q, "y")))
    children = [Subgoal("eq", y_expr, "0", "y", role="in-y")]
    return Plan("substitution_eq", children,
                {"kind": "biquadratic_back", "y_slot": 0},
                "even-power substitution y=x^2; solve in y; take square roots back",
                0.5)


register(OpSpec(
    name="substitution_eq", family="eq",
    description="For even-power (biquadratic-type) equations, substitute y=x^2, solve the reduced equation, then take square roots back.",
    precondition_text="all odd-power coefficients vanish and degree >= 4",
    leaf=False,
    applicable=lambda g, r, v: _safe(lambda: _eq_res_poly(g, r, v).deg >= 4
                                     and _eq_res_poly(g, r, v).deg % 2 == 0
                                     and not any(_eq_res_poly(g, r, v).c[i] != 0
                                                 for i in range(1, len(_eq_res_poly(g, r, v).c), 2))),
    plan=_eq_substitution,
))


# --------------------------------------------------------------------------- #
# shared utilities
# --------------------------------------------------------------------------- #
def _safe(fn: Callable[[], bool]) -> bool:
    try:
        return bool(fn())
    except Exception:
        return False


def _safe_int(fn: Callable[[], int], default: int) -> int:
    try:
        return int(fn())
    except Exception:
        return default


def _poly_to_expr(p: E.Poly, var: str = "x") -> E.Expr:
    terms = []
    for i, c in enumerate(p.c):
        if c == 0:
            continue
        if i == 0:
            terms.append(E.Num(c))
        elif i == 1:
            terms.append(E.Mul((E.Num(c), E.Var(var))))
        else:
            terms.append(E.Mul((E.Num(c), E.Pow(E.Var(var), E.Num(i)))))
    if not terms:
        return E.Num(0)
    return E.Add(tuple(terms)) if len(terms) > 1 else terms[0]


def _has_div(e: E.Expr) -> bool:
    if isinstance(e, E.Div):
        return True
    if isinstance(e, (E.Add, E.Mul)):
        return any(_has_div(a) for a in e.args)
    if isinstance(e, E.Pow):
        return _has_div(e.base) or _has_div(e.exp)
    if isinstance(e, E.Call):
        return any(_has_div(a) for a in e.args)
    return False


def _div_num(e: E.Expr) -> E.Expr:
    if isinstance(e, E.Div):
        return e.num
    if isinstance(e, E.Mul):
        nums = [a for a in e.args if not (isinstance(a, E.Pow) and isinstance(a.exp, E.Num)
                                          and a.exp.value < 0)]
        dens = [a for a in e.args if isinstance(a, E.Pow) and isinstance(a.exp, E.Num)
                and a.exp.value < 0]
        # represent denominator powers back as Div form
        d_terms = [E.Pow(a.base, E.Num(-a.exp.value)) if isinstance(a, E.Pow) else a for a in dens]
        n = E.Mul(tuple(nums)) if nums else E.Num(1)
        if not d_terms:
            return n
        d = E.Mul(tuple(d_terms))
        return E.Div(n, d)
    raise ValueError("no division")


def _div_den(e: E.Expr) -> E.Expr:
    if isinstance(e, E.Div):
        return e.den
    if isinstance(e, E.Mul):
        _ = _div_num(e)
        # extract denominator from division representation
        dens = [a for a in e.args if isinstance(a, E.Pow) and isinstance(a.exp, E.Num)
                and a.exp.value < 0]
        d_terms = [E.Pow(a.base, E.Num(-a.exp.value)) for a in dens]
        if not d_terms:
            return E.Num(1)
        return E.Mul(tuple(d_terms)) if len(d_terms) > 1 else d_terms[0]
    return E.Num(1)


# --------------------------------------------------------------------------- #
# LEAF SOLVERS (SymPy layer)
# --------------------------------------------------------------------------- #
def solve_leaf(family: str, goal: str, rhs: Optional[str], var: str,
               timeout_s: float = 5.0) -> str:
    """Execute a leaf goal with SymPy and return a canonical answer string.
    Raises Unsupported when SymPy cannot produce a parseable exact answer."""
    if family == "diff":
        def _do():
            return to_str(sympy.diff(to_sympy(goal, var), sympy.Symbol(var)))
        out = guarded(timeout_s, _do)
        return _check_answer(out)

    if family == "int":
        def _do():
            F = sympy.integrate(to_sympy(goal, var), sympy.Symbol(var))
            if isinstance(F, sympy.Integral) or F.has(sympy.Integral):
                raise Unsupported("indefinite integral not found")
            return to_str(F)
        out = guarded(timeout_s, _do)
        return _check_answer(out)

    if family == "identity":
        def _do():
            r = to_sympy(_identity_residual(goal, rhs), var)
            z = sympy.simplify(r)
            return "true" if z == 0 else "false"
        return guarded(timeout_s, _do)

    if family == "eq":
        def _do():
            x = sympy.Symbol(var)
            f = to_sympy(_identity_residual(goal, rhs), var)
            sols = sympy.solve(f, x)
            if sols is None:
                raise Unsupported("no solution list")
            if not isinstance(sols, list):
                sols = [sols]
            pairs = []
            for s in sols:
                s = sympy.simplify(s)
                mult = _multiplicity(f, s, x)
                pairs.append((to_str(s), mult))
            # multiplicity sanity: sum(mult) must equal degree
            deg = sympy.degree(f, x)
            if sum(m for _, m in pairs) != deg:
                raise Unsupported("multiplicity sum mismatch (incomplete solve)")
            import json as _json
            return _json.dumps({"roots": [{"root": r, "mult": m} for r, m in pairs]},
                               sort_keys=True)
        out = guarded(timeout_s, _do)
        return _check_answer(out, eq=True)

    raise ValueError(family)


def _multiplicity(f: sympy.Expr, root: sympy.Expr, x) -> int:
    if not root.is_number:
        # algebraic radical root
        pass
    m = 0
    g = sympy.Poly(f, x)
    for k in range(0, g.degree() + 1):
        val = sympy.simplify(sympy.diff(f, x, k).subs(x, root))
        if val == 0:
            m += 1
        else:
            break
    if m == 0:
        raise Unsupported("claimed root is not a root")
    return m


_FORBIDDEN_SUBSTR = ("RootOf", "CRootOf", "Piecewise", "Integral(", "Interval",
                     "Union(", "Lambda", "Max(", "Min(", "conjugate",
                     "DiracDelta", "Periodic")
_FORBIDDEN_WORD = ("oo", "nan", "zoo")


def _check_answer(out: str, eq: bool = False) -> str:
    if out is None:
        raise Unsupported("None answer")
    out = str(out)
    import re as _re
    for bad in _FORBIDDEN_SUBSTR:
        if bad in out:
            raise Unsupported(f"answer contains {bad}")
    for bad in _FORBIDDEN_WORD:
        if _re.search(r"\b" + bad + r"\b", out):
            raise Unsupported(f"answer contains {bad}")
    if not eq:
        try:
            E.parse(out)
        except Exception as e:
            raise Unsupported(f"unparseable answer: {e}")
    else:
        import json
        try:
            data = json.loads(out)
            for r in data["roots"]:
                E.parse(r["root"])
        except Exception as e:
            raise Unsupported(f"unparseable root set: {e}")
    return out
