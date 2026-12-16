"""Reconstruction recipes: declarative, JSON-serializable composition rules.

Recipes are the *reconstruction obligations* of the LASD formalism. They are
applied by the execution engine (to produce the parent answer from child
answers) AND by the independent verifier (to re-check that composition).
This module uses only lasd.expr (no sympy).

Recipe kinds (JSON "kind" field):
  leaf               : no children; parent answer is the direct solve
  sum                : sum of child expression answers
  sum_factors        : sum over terms of (child_answer * static factor)
  chain              : outer(child_inner) * child_inner     [diff chain rule]
  quotient           : (n' * d - n * d') / d^2 with children n', d'   [diff quotient]
  substitute_back    : child_answer with var -> expr        [u-substitution]
  parts              : u * v_child - rest_child             [integration by parts]
  and                : all children answers are "true"
  union_roots        : merge child root-set answers
  quad_formula       : closed-form roots of a*x^2+b*x+c     [no children]
  biquadratic_back   : from y-roots, produce x-roots of x^2=y
  identity_from_roots: deg/lead/root-multiset agreement -> identity truth
"""
from __future__ import annotations

import json
from typing import Dict, List, Tuple

from . import expr as E

TRUE, FALSE = "true", "false"


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #
def _ans_expr(answer: str) -> E.Expr:
    """Parse a child expression answer with the independent parser.
    Raises ValueError for unparseable (unsupported) answers."""
    return E.parse(answer)


def _num(x: E.Expr) -> complex:
    return E.evalf_complex(x, {})


def _roots_json(answer: str) -> List[Tuple[str, int]]:
    """Parse a root-set answer -> list of (expr_string, multiplicity)."""
    data = json.loads(answer)
    return [(r["root"], int(r["mult"])) for r in data["roots"]]


def _roots_str(pairs: List[Tuple[str, int]]) -> str:
    # tolerance merge for identical algebraic roots written differently
    merged: List[Tuple[str, int, complex]] = []
    for s, m in pairs:
        v = E.evalf_complex(E.parse(s), {})
        hit = None
        for i, (ms, mm, mv) in enumerate(merged):
            scale = max(1.0, abs(v), abs(mv))
            if abs(v - mv) < 1e-10 * scale:
                hit = i
                break
        if hit is None:
            merged.append((s, m, v))
        else:
            ms, mm, mv = merged[hit]
            merged[hit] = (ms, mm + m, mv)
    roots = [{"root": s, "mult": m} for s, m, _ in merged]
    return json.dumps({"roots": roots}, sort_keys=True)


def _simplify_sqrt(x: complex) -> E.Expr:
    """Build sqrt(x) exactly when possible; else numeric fallback expression."""
    if x.imag == 0.0 and x.real >= 0:
        fr = E.Fraction(x.real).limit_denominator(10**12)
        # perfect square of a rational?
        num, den = fr.numerator, fr.denominator
        rn, rd = _isqrt(num), _isqrt(den)
        if rn * rn == num and rd * rd == den:
            return E.Num(E.Fraction(rn, rd))
        return E.Call("sqrt", (E.Num(fr),))
    # negative or complex: use complex sqrt via |x| and I
    import cmath
    s = cmath.sqrt(x)
    # represent as numeric complex constant when not a nice radical
    return _cnum(s)


def _isqrt(n: int) -> int:
    if n < 0:
        raise ValueError
    x = int(n ** 0.5)
    while x * x > n:
        x -= 1
    while (x + 1) * (x + 1) <= n:
        x += 1
    return x


def _cnum(z: complex) -> E.Expr:
    """Exact complex constant from floats when rational-friendly, else I-form."""
    re = E.Fraction(z.real).limit_denominator(10**12)
    im = E.Fraction(z.imag).limit_denominator(10**12)
    if im == 0:
        return E.Num(re)
    parts = []
    if re != 0:
        parts.append(E.Num(re))
    parts.append(E.Mul((E.Num(im), E.IMAG)))
    return parts[0] if len(parts) == 1 else E.Add(tuple(parts))


# --------------------------------------------------------------------------- #
# recipe application (pure lasd.expr)
# --------------------------------------------------------------------------- #
def apply_recipe(recipe: Dict, child_answers: List[str], var: str = "x") -> str:
    kind = recipe["kind"]

    if kind == "leaf":
        if len(child_answers) != 1:
            raise ValueError("leaf recipe expects the single direct answer")
        return child_answers[0]

    if kind == "sum":
        terms = [_ans_expr(a) for a in child_answers]
        return E.to_str(E.simplify_const(E.Add(tuple(terms))))

    if kind == "sum_factors":
        acc = None
        for t in recipe["terms"]:
            a = _ans_expr(child_answers[t["slot"]])
            fac = E.parse(t["factor"])
            prod = E.Mul((a, fac))
            acc = prod if acc is None else E.Add((acc, prod))
        assert acc is not None
        return E.to_str(E.simplify_const(acc))

    if kind == "chain":
        # diff chain rule: F'(g(x)) * g'(x); u_expr (static) = g(x)
        inner = _ans_expr(child_answers[recipe["inner_slot"]])
        outer = _ans_expr(child_answers[recipe["outer_slot"]])
        composed = E.subst(outer, recipe["u_var"], E.parse(recipe["u_expr"]))
        return E.to_str(E.simplify_const(E.Mul((composed, inner))))

    if kind == "quotient":
        n_ans = _ans_expr(child_answers[recipe["num_slot"]])
        d_ans = _ans_expr(child_answers[recipe["den_slot"]])
        n = E.parse(recipe["num"])
        d = E.parse(recipe["den"])
        num = E.Add((E.Mul((n_ans, d)), E.Mul((E.Num(-1), n, d_ans))))
        den = E.Mul((d, d))
        return E.to_str(E.simplify_const(E.Div(num, den)))

    if kind == "substitute_back":
        ans = _ans_expr(child_answers[recipe["slot"]])
        u = E.parse(recipe["u_expr"])
        return E.to_str(E.simplify_const(E.subst(ans, recipe["var"], u)))

    if kind == "parts":
        v = _ans_expr(child_answers[recipe["v_slot"]])
        rest = _ans_expr(child_answers[recipe["rest_slot"]])
        u = E.parse(recipe["u_expr"])
        return E.to_str(E.simplify_const(E.Add((E.Mul((u, v)), E.Mul((E.Num(-1), rest))))))

    if kind == "and":
        vals = [child_answers[i] for i in recipe["slots"]]
        return TRUE if all(v == TRUE for v in vals) else FALSE

    if kind == "identity_from_roots":
        p_roots = _roots_json(child_answers[recipe["p_slot"]])
        q_roots = _roots_json(child_answers[recipe["q_slot"]])
        deg_ok = int(recipe["deg_p"]) == int(recipe["deg_q"])
        lead_ok = abs(_num(E.parse(recipe["lead_p"])) - _num(E.parse(recipe["lead_q"]))) < 1e-30
        # multiset equality with numeric matching (roots of small integer
        # polynomials are well separated; tolerance documented in the TCB)
        if len(p_roots) != len(q_roots):
            roots_ok = False
        else:
            used = [False] * len(q_roots)
            roots_ok = True
            for s, m in p_roots:
                v = E.evalf_complex(E.parse(s), {})
                found = False
                for j, (t, n) in enumerate(q_roots):
                    if used[j] or n != m:
                        continue
                    w = E.evalf_complex(E.parse(t), {})
                    if abs(v - w) < 1e-10 * max(1.0, abs(v), abs(w)):
                        used[j] = True
                        found = True
                        break
                if not found:
                    roots_ok = False
                    break
        return TRUE if (deg_ok and lead_ok and roots_ok) else FALSE

    if kind == "union_roots":
        pairs: List[Tuple[str, int]] = []
        for i in recipe["slots"]:
            pairs.extend(_roots_json(child_answers[i]))
        return _roots_str(pairs)

    if kind == "quad_formula":
        # exact closed form: roots of a x^2 + b x + c over C with multiplicities
        a = E.simplify_const(E.parse(recipe["a"]))
        b = E.simplify_const(E.parse(recipe["b"]))
        c = E.simplify_const(E.parse(recipe["c"]))
        av, bv, cv = _num(a), _num(b), _num(c)
        if av == 0:
            raise ValueError("quad_formula with a=0")
        two_a = E.Mul((E.Num(2), a))
        # discriminant as exact AST
        disc = E.simplify_const(E.Add((E.Mul((b, b)),
                                       E.Mul((E.Num(-4), a, c)))))
        disc_v = _num(disc)
        if abs(disc_v) < 1e-30:
            r = E.simplify_const(E.Div(E.Mul((E.Num(-1), b)), two_a))
            return _roots_str([(E.to_str(r), 2)])
        sq = _sqrt_ast(disc, disc_v)
        r1 = E.to_str(E.simplify_const(E.Div(E.Add((E.Mul((E.Num(-1), b)), sq)), two_a)))
        r2 = E.to_str(E.simplify_const(E.Div(E.Add((E.Mul((E.Num(-1), b)),
                                                    E.Mul((E.Num(-1), sq)))), two_a)))
        return _roots_str([(r1, 1), (r2, 1)])

    if kind == "biquadratic_back":
        y_pairs = _roots_json(child_answers[recipe["y_slot"]])
        out: List[Tuple[str, int]] = []
        for ys, m in y_pairs:
            y_ast = E.parse(ys)
            y_v = E.evalf_complex(y_ast, {})
            if abs(y_v) < 1e-30:
                out.append(("0", 2 * m))
            else:
                s = _sqrt_ast(y_ast, y_v)
                out.append((E.to_str(s), m))
                out.append((E.to_str(E.Mul((E.Num(-1), s))), m))
        return _roots_str(out)

    raise ValueError(f"unknown recipe kind {kind!r}")


def _sqrt_ast(x: E.Expr, x_v: complex) -> E.Expr:
    """sqrt of an exact AST, simplified when x is a rational perfect square."""
    if isinstance(x, E.Num) and x_v.imag == 0 and x_v.real > 0:
        fr = x.value
        rn, rd = _isqrt(fr.numerator), _isqrt(fr.denominator)
        if rn * rn == fr.numerator and rd * rd == fr.denominator:
            return E.Num(E.Fraction(rn, rd))
        return E.Call("sqrt", (x,))
    if isinstance(x, E.Num) and x_v.imag == 0 and x_v.real < 0:
        # sqrt(-q) = i*sqrt(q)
        pos = E.Num(-x.value)
        return E.Mul((_sqrt_ast(pos, complex(-x_v.real, 0)), E.IMAG))
    if isinstance(x, E.Num) and x_v.imag == 0 and x_v.real == 0:
        return E.Num(0)
    return E.Call("sqrt", (x,))


def resolve_goal_template(template: str, child_answers: List[str]) -> str:
    """Replace {{k}} placeholders with child answer k (dependency resolution)."""
    out = template
    for k, a in enumerate(child_answers):
        out = out.replace("{{%d}}" % k, f"({a})")
    if "{{" in out:
        raise ValueError(f"unresolved template: {out}")
    return out
