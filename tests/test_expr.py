"""Foundation tests: parsing, evaluation, AD, exact polynomials, Sturm."""
import math
import random
from fractions import Fraction

import pytest

from lasd import expr as E


ROUNDTRIP = [
    "x", "x**2", "-3*x**4/(x**2+2)", "exp(2*x)*ln(x+1)",
    "(x + 1)**3 * (2 * x - 5)**2", "sin(x)**2 + cos(x)**2 - 1",
    "sqrt(x**2 + 1)", "1/3 * x - 2/5", "x**4/4 + x**2 + x",
    "atan(x) + atan(1/x)", "-(x + 1)/(x - 1) + 4",
]


@pytest.mark.parametrize("s", ROUNDTRIP)
def test_roundtrip(s):
    e = E.parse(s)
    s2 = E.to_str(e)
    e2 = E.parse(s2)
    assert E.to_str(e2) == s2
    # numeric agreement
    for x in (0.3, -1.7, 2.2):
        try:
            v1 = E.evalf(e, {"x": x})
        except (ValueError, ZeroDivisionError):
            continue
        v2 = E.evalf(e2, {"x": x})
        assert abs(v1 - v2) <= 1e-9 * max(1.0, abs(v1))


def test_ad_matches_finite_differences():
    rng = random.Random(0)
    for _ in range(30):
        # random rational-coefficient expression
        def rnd(depth=0):
            k = rng.randint(0, 5)
            if k == 0 or depth > 2:
                return E.Num(Fraction(rng.randint(-4, 4), rng.randint(1, 4)))
            if k == 1:
                return E.Var("x")
            if k == 2:
                return E.Add((rnd(depth + 1), rnd(depth + 1)))
            if k == 3:
                return E.Mul((rnd(depth + 1), rnd(depth + 1)))
            if k == 4:
                return E.Call(rng.choice(["sin", "cos", "exp"]), (rnd(depth + 1),))
            return E.Pow(rnd(depth + 1), E.Num(rng.randint(1, 3)))
        e = rnd()
        x0 = rng.choice([0.37, -1.2, 0.83, 1.9])
        try:
            v, d = E.evald(e, {"x": x0}, "x")
        except (ValueError, ZeroDivisionError):
            continue
        h = 1e-5
        try:
            fd = (E.evalf(e, {"x": x0 + h}) - E.evalf(e, {"x": x0 - h})) / (2 * h)
        except (ValueError, ZeroDivisionError):
            continue
        assert abs(d - fd) <= 1e-4 * max(1.0, abs(d)), (E.to_str(e), d, fd)


def test_poly_ops_exact():
    p = E.expr_to_poly(E.parse("x**3 - 2*x + 1"), "x")
    assert p.deg == 3
    assert p.c == [Fraction(1), Fraction(-2), Fraction(0), Fraction(1)]
    q = E.expr_to_poly(E.parse("x - 1"), "x")
    prod = p * q
    assert prod.deg == 4
    quot, rem = prod.divmod(q)
    assert rem.deg < 0 or all(c == 0 for c in rem.c)
    assert quot == p


def test_sturm_counts():
    from fractions import Fraction as F
    # x^3 - 3x + 2 = (x-1)^2 (x+2): distinct real roots {-2, 1}
    p = E.expr_to_poly(E.parse("x**3 - 3*x + 2"), "x")
    assert E.poly_sturm_count(p, F(-10), F(10)) == 2
    # x^2 + 1: no real roots
    q = E.expr_to_poly(E.parse("x**2 + 1"), "x")
    assert E.poly_sturm_count(q, F(-10), F(10)) == 0
    # (x-1)(x-2)(x-3): three distinct
    r = E.expr_to_poly(E.parse("(x-1)*(x-2)*(x-3)"), "x")
    assert E.poly_sturm_count(r, F(-10), F(10)) == 3


def test_quadrature():
    assert abs(E.quad(math.sin, 0, math.pi) - 2.0) < 1e-9
    assert abs(E.quad(lambda t: t ** 3, 0, 2) - 4.0) < 1e-9
    # rational with pole outside interval
    assert abs(E.quad(lambda t: 1 / (t + 3), 0, 1) - math.log(4 / 3)) < 1e-8


def test_subst():
    e = E.parse("y**2 + 1")
    out = E.to_str(E.subst(e, "y", E.parse("sin(x) + 1")))
    assert out == "(sin(x) + 1)**2 + 1"


def test_complex_eval():
    e = E.parse("(1 + sqrt(3) * I)/2")
    v = E.evalf_complex(e, {})
    assert abs(v - complex(0.5, math.sqrt(3) / 2)) < 1e-12
    # sqrt of negative
    s = E.parse("sqrt(-2)")
    vs = E.evalf_complex(s, {})
    assert abs(abs(vs) - math.sqrt(2)) < 1e-12
