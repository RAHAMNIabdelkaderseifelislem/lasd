"""LASD: independent expression foundation.

This module is the *trusted base* of the independent verification layer.
It intentionally contains NO SymPy imports: a custom AST, parser, printer,
numeric evaluator, forward-mode automatic differentiation (dual numbers),
exact rational polynomial arithmetic (fractions.Fraction), Sturm-sequence
real-root counting, and Gauss-Legendre quadrature (numpy only).

Trusted computing boundary: correctness claims of the verifier rest on the
correctness of this module (small, testable) plus IEEE-754 double precision
evaluations with explicitly documented tolerances.
"""
from __future__ import annotations

import math
import cmath
import random
from dataclasses import dataclass
from fractions import Fraction
from typing import Callable, Dict, List, Optional, Sequence, Tuple, Union

Number = Union[int, Fraction, float, complex]

__all__ = [
    "Expr", "Num", "Var", "Add", "Mul", "Pow", "Div", "Call",
    "parse", "to_str", "evalf", "evald", "node_count", "vars_of",
    "poly_eval", "poly_derivative", "poly_sturm_count", "Poly",
    "expr_to_poly", "is_poly_expr", "quad", "dual", "simplify_const",
]


# --------------------------------------------------------------------------- #
# AST
# --------------------------------------------------------------------------- #
class Expr:
    __slots__ = ()

    def __add__(self, other):
        return Add((self, _coerce(other)))

    def __radd__(self, other):
        return Add((_coerce(other), self))

    def __sub__(self, other):
        return Add((self, Mul((Num(-1), _coerce(other)))))

    def __mul__(self, other):
        return Mul((self, _coerce(other)))

    def __rmul__(self, other):
        return Mul((_coerce(other), self))

    def __truediv__(self, other):
        return Div(self, _coerce(other))

    def __pow__(self, other):
        return Pow(self, _coerce(other))

    def __neg__(self):
        return Mul((Num(-1), self))


def _coerce(x) -> Expr:
    if isinstance(x, Expr):
        return x
    if isinstance(x, int):
        return Num(Fraction(x))
    if isinstance(x, Fraction):
        return Num(x)
    if isinstance(x, float):
        return Num(Fraction(x).limit_denominator(10**12))
    raise TypeError(f"cannot coerce {type(x)}")


@dataclass(frozen=True, slots=True)
class Num(Expr):
    value: Fraction

    def __post_init__(self):
        if not isinstance(self.value, Fraction):
            object.__setattr__(self, "value", Fraction(self.value))


@dataclass(frozen=True, slots=True)
class Var(Expr):
    name: str


@dataclass(frozen=True, slots=True)
class Add(Expr):
    args: Tuple[Expr, ...]


@dataclass(frozen=True, slots=True)
class Mul(Expr):
    args: Tuple[Expr, ...]


@dataclass(frozen=True, slots=True)
class Pow(Expr):
    base: Expr
    exp: Expr


@dataclass(frozen=True, slots=True)
class Div(Expr):
    num: Expr
    den: Expr


@dataclass(frozen=True, slots=True)
class Call(Expr):
    fn: str  # sin cos tan exp ln log sqrt abs sinh cosh tanh asin acos atan
    args: Tuple[Expr, ...]


# --------------------------------------------------------------------------- #
# Parser (recursive descent, independent of any CAS)
# --------------------------------------------------------------------------- #
_TOKEN_RE = __import__("re").compile(
    r"\s*(?:(\d+\.\d+|\d+)|([A-Za-z_][A-Za-z_0-9]*)|(\*\*|\^|[()+\-*/,]))"
)

FUNCS = {"sin", "cos", "tan", "exp", "ln", "log", "sqrt", "abs", "Abs",
         "sinh", "cosh", "tanh", "asin", "acos", "atan", "atanh"}
_ALIAS = {"Abs": "abs", "log": "ln"}


def _tokenize(s: str) -> List[str]:
    toks, pos = [], 0
    while pos < len(s):
        m = _TOKEN_RE.match(s, pos)
        if not m:
            if s[pos:].strip() == "":
                break
            raise ValueError(f"bad token at {pos}: {s[pos:pos+20]!r}")
        pos = m.end()
        toks.append(next(g for g in m.groups() if g is not None))
    return toks


class _Parser:
    def __init__(self, toks: List[str]):
        self.toks = toks
        self.i = 0

    def peek(self) -> Optional[str]:
        return self.toks[self.i] if self.i < len(self.toks) else None

    def next(self) -> str:
        t = self.peek()
        if t is None:
            raise ValueError("unexpected end of expression")
        self.i += 1
        return t

    def expect(self, t: str):
        got = self.next()
        if got != t:
            raise ValueError(f"expected {t!r} got {got!r}")

    def parse(self) -> Expr:
        e = self.expr()
        if self.peek() is not None:
            raise ValueError(f"trailing tokens: {self.toks[self.i:]}")
        return e

    def expr(self) -> Expr:
        e = self.term()
        while self.peek() in ("+", "-"):
            op = self.next()
            rhs = self.term()
            if op == "+":
                e = Add(e.args + (rhs,) if isinstance(e, Add) else (e, rhs))
            else:
                neg = Mul((Num(Fraction(-1)), rhs))
                e = Add(e.args + (neg,) if isinstance(e, Add) else (e, neg))
        return e

    def term(self) -> Expr:
        e = self.unary()
        while self.peek() in ("*", "/"):
            op = self.next()
            rhs = self.unary()
            if op == "*":
                e = Mul(e.args + (rhs,) if isinstance(e, Mul) else (e, rhs))
            else:
                e = Div(e, rhs)
        return e

    def unary(self) -> Expr:
        if self.peek() == "-":
            self.next()
            return Mul((Num(Fraction(-1)), self.unary()))
        if self.peek() == "+":
            self.next()
            return self.unary()
        return self.power()

    def power(self) -> Expr:
        base = self.atom()
        if self.peek() in ("**", "^"):
            self.next()
            # right associative, allow unary minus in exponent
            if self.peek() == "-":
                self.next()
                exp = Mul((Num(Fraction(-1)), self.unary()))
            else:
                exp = self.unary() if self.peek() in ("-", "+") else self.atom()
            return Pow(base, exp)
        return base

    def atom(self) -> Expr:
        t = self.next()
        if t == "(":
            e = self.expr()
            self.expect(")")
            return e
        if t[0].isdigit() or (t[0] == "." and len(t) > 1):
            if "." in t:
                return Num(Fraction(t).limit_denominator(10**12))
            return Num(Fraction(int(t)))
        if t.isidentifier():
            if self.peek() == "(":
                if t not in FUNCS:
                    raise ValueError(f"unknown function {t!r}")
                self.next()
                args = [self.expr()]
                while self.peek() == ",":
                    self.next()
                    args.append(self.expr())
                self.expect(")")
                return Call(_ALIAS.get(t, t), tuple(args))
            return Var(t)
        raise ValueError(f"unexpected token {t!r}")


def parse(s: str) -> Expr:
    return _Parser(_tokenize(s)).parse()


# --------------------------------------------------------------------------- #
# Printer (canonical, round-trippable)
# --------------------------------------------------------------------------- #
_PREC = {"Add": 1, "Mul": 2, "Div": 2, "Pow": 3, "Call": 4, "Atom": 5}


def to_str(e: Expr, parent_prec: int = 0) -> str:
    if isinstance(e, Num):
        v = e.value
        return str(v.numerator) if v.denominator == 1 else f"{v.numerator}/{v.denominator}"
    if isinstance(e, Var):
        return e.name
    if isinstance(e, Add):
        prec = _PREC["Add"]
        parts = []
        for i, a in enumerate(e.args):
            s = to_str(a, prec)
            if i > 0 and not s.startswith("-"):
                s = "+ " + s
            parts.append(s)
        out = " ".join(parts)
        return f"({out})" if prec < parent_prec else out
    if isinstance(e, Mul):
        prec = _PREC["Mul"]
        # detect leading -1 for cleaner output
        args = list(e.args)
        sign = ""
        if args and isinstance(args[0], Num) and args[0].value == -1 and len(args) > 1:
            sign, args = "-", args[1:]
        out = sign + " * ".join(to_str(a, prec) for a in args)
        return f"({out})" if prec < parent_prec else out
    if isinstance(e, Div):
        prec = _PREC["Div"]
        out = f"{to_str(e.num, prec)}/{to_str(e.den, prec+1)}"
        return f"({out})" if prec < parent_prec else out
    if isinstance(e, Pow):
        prec = _PREC["Pow"]
        out = f"{to_str(e.base, prec+1)}**{to_str(e.exp, prec)}"
        return f"({out})" if prec < parent_prec else out
    if isinstance(e, Call):
        return f"{e.fn}(" + ", ".join(to_str(a, 0) for a in e.args) + ")"
    raise TypeError(type(e))


# --------------------------------------------------------------------------- #
# Structural utilities
# --------------------------------------------------------------------------- #
def node_count(e: Expr) -> int:
    if isinstance(e, (Num, Var)):
        return 1
    if isinstance(e, Add):
        return 1 + sum(node_count(a) for a in e.args)
    if isinstance(e, Mul):
        return 1 + sum(node_count(a) for a in e.args)
    if isinstance(e, Pow):
        return 1 + node_count(e.base) + node_count(e.exp)
    if isinstance(e, Div):
        return 1 + node_count(e.num) + node_count(e.den)
    if isinstance(e, Call):
        return 1 + sum(node_count(a) for a in e.args)
    raise TypeError(type(e))


def vars_of(e: Expr) -> set:
    if isinstance(e, Num):
        return set()
    if isinstance(e, Var):
        return {e.name}
    if isinstance(e, (Add, Mul)):
        out = set()
        for a in e.args:
            out |= vars_of(a)
        return out
    if isinstance(e, Pow):
        return vars_of(e.base) | vars_of(e.exp)
    if isinstance(e, Div):
        return vars_of(e.num) | vars_of(e.den)
    if isinstance(e, Call):
        out = set()
        for a in e.args:
            out |= vars_of(a)
        return out
    raise TypeError(type(e))


def subst(e: Expr, var: str, repl: Expr) -> Expr:
    """Simultaneous substitution of `var` by `repl` (capture-free: repl vars are
    assumed not to collide with bound names -- expressions have no binders)."""
    if isinstance(e, Num):
        return e
    if isinstance(e, Var):
        return repl if e.name == var else e
    if isinstance(e, Add):
        return Add(tuple(subst(a, var, repl) for a in e.args))
    if isinstance(e, Mul):
        return Mul(tuple(subst(a, var, repl) for a in e.args))
    if isinstance(e, Pow):
        return Pow(subst(e.base, var, repl), subst(e.exp, var, repl))
    if isinstance(e, Div):
        return Div(subst(e.num, var, repl), subst(e.den, var, repl))
    if isinstance(e, Call):
        return Call(e.fn, tuple(subst(a, var, repl) for a in e.args))
    raise TypeError(type(e))


IMAG = Var("I")  # imaginary unit; parsed as a variable, evaluated as 1j in complex mode


def simplify_const(e: Expr) -> Expr:
    """Constant-fold and flatten (light, exact, independent)."""
    if isinstance(e, (Num, Var)):
        return e
    if isinstance(e, Add):
        args: List[Expr] = []
        const = Fraction(0)
        for a in e.args:
            a = simplify_const(a)
            if isinstance(a, Num):
                const += a.value
            elif isinstance(a, Add):
                for b in a.args:
                    if isinstance(b, Num):
                        const += b.value
                    else:
                        args.append(b)
            else:
                args.append(a)
        if const != 0 or not args:
            args.append(Num(const))
        return Add(tuple(args)) if len(args) > 1 else args[0]
    if isinstance(e, Mul):
        args, const = [], Fraction(1)
        for a in e.args:
            a = simplify_const(a)
            if isinstance(a, Num):
                const *= a.value
            elif isinstance(a, Mul):
                for b in a.args:
                    if isinstance(b, Num):
                        const *= b.value
                    else:
                        args.append(b)
            else:
                args.append(a)
        if const == 0:
            return Num(0)
        if const != 1 or not args:
            args.insert(0, Num(const))
        return Mul(tuple(args)) if len(args) > 1 else args[0]
    if isinstance(e, Div):
        n, d = simplify_const(e.num), simplify_const(e.den)
        if isinstance(n, Num) and isinstance(d, Num):
            return Num(n.value / d.value)
        if isinstance(d, Num) and d.value == 1:
            return n
        return Div(n, d)
    if isinstance(e, Pow):
        b, x = simplify_const(e.base), simplify_const(e.exp)
        if isinstance(x, Num) and x.value == 1:
            return b
        if isinstance(x, Num) and x.value == 0:
            return Num(1)
        if isinstance(b, Num) and isinstance(x, Num) and x.value.denominator == 1:
            if x.value >= 0 or b.value != 0:
                try:
                    return Num(Fraction(int(b.value) ** int(x.value))
                               if x.value.denominator == 1 and b.value.denominator == 1
                               else Fraction(b.value ** float(x.value)).limit_denominator(10**12))
                except (OverflowError, ValueError, ZeroDivisionError):
                    pass
        return Pow(b, x)
    if isinstance(e, Call):
        args = tuple(simplify_const(a) for a in e.args)
        if all(isinstance(a, Num) for a in args) and e.fn in ("exp", "sin", "cos", "ln", "sqrt"):
            pass  # keep transcendental exact-fold out of scope
        return Call(e.fn, args)
    raise TypeError(type(e))


# --------------------------------------------------------------------------- #
# Numeric evaluation (float / complex), independent of any CAS
# --------------------------------------------------------------------------- #
_FN_FLOAT = {
    "sin": math.sin, "cos": math.cos, "tan": math.tan,
    "exp": math.exp, "abs": abs, "sqrt": math.sqrt,
    "sinh": math.sinh, "cosh": math.cosh, "tanh": math.tanh,
    "asin": math.asin, "acos": math.acos, "atan": math.atan,
    "ln": math.log, "log": math.log, "atanh": math.atanh,
}
_FN_COMPLEX = {
    "sin": cmath.sin, "cos": cmath.cos, "tan": cmath.tan,
    "exp": cmath.exp, "abs": abs, "sqrt": cmath.sqrt,
    "sinh": cmath.sinh, "cosh": cmath.cosh, "tanh": cmath.tanh,
    "asin": cmath.asin, "acos": cmath.acos, "atan": cmath.atan,
    "ln": cmath.log, "log": cmath.log, "atanh": cmath.atanh,
}


def evalf(e: Expr, env: Dict[str, Number], complex_ok: bool = False) -> complex:
    """Evaluate expression at env. Returns float (or complex if complex_ok and needed)."""
    fn = evalf_complex if complex_ok else evalf_float
    return fn(e, env)


def evalf_float(e: Expr, env: Dict[str, Number]) -> float:
    if isinstance(e, Num):
        return float(e.value)
    if isinstance(e, Var):
        if e.name == "I":
            raise ValueError("imaginary unit in real evaluation")
        v = env[e.name]
        if isinstance(v, Fraction):
            return float(v)
        return float(v)
    if isinstance(e, Add):
        return sum(evalf_float(a, env) for a in e.args)
    if isinstance(e, Mul):
        out = 1.0
        for a in e.args:
            out *= evalf_float(a, env)
        return out
    if isinstance(e, Pow):
        b = evalf_float(e.base, env)
        x = evalf_float(e.exp, env)
        if b < 0 and x != int(x):
            raise ValueError("complex power")
        return b ** x
    if isinstance(e, Div):
        d = evalf_float(e.den, env)
        if d == 0.0:
            raise ZeroDivisionError("division by zero in eval")
        return evalf_float(e.num, env) / d
    if isinstance(e, Call):
        f = _FN_FLOAT.get(e.fn)
        if f is None:
            raise ValueError(f"unknown fn {e.fn}")
        if e.fn in ("ln", "log", "sqrt", "asin", "acos"):
            v = evalf_float(e.args[0], env)
            if e.fn in ("ln", "log") and v <= 0:
                raise ValueError("log of non-positive")
            if e.fn == "sqrt" and v < 0:
                raise ValueError("sqrt of negative")
        return f(evalf_float(e.args[0], env)) if len(e.args) == 1 else f(*[evalf_float(a, env) for a in e.args])
    raise TypeError(type(e))


def evalf_complex(e: Expr, env: Dict[str, Number]) -> complex:
    if isinstance(e, Num):
        return complex(e.value)
    if isinstance(e, Var):
        if e.name == "I":
            return 1j
        v = env[e.name]
        return complex(v) if isinstance(v, (Fraction, int)) else complex(v)
    if isinstance(e, Add):
        return sum(evalf_complex(a, env) for a in e.args)
    if isinstance(e, Mul):
        out = 1 + 0j
        for a in e.args:
            out *= evalf_complex(a, env)
        return out
    if isinstance(e, Pow):
        return evalf_complex(e.base, env) ** evalf_complex(e.exp, env)
    if isinstance(e, Div):
        return evalf_complex(e.num, env) / evalf_complex(e.den, env)
    if isinstance(e, Call):
        f = _FN_COMPLEX.get(e.fn)
        if f is None:
            raise ValueError(f"unknown fn {e.fn}")
        return f(evalf_complex(e.args[0], env)) if len(e.args) == 1 else f(*[evalf_complex(a, env) for a in e.args])
    raise TypeError(type(e))


# --------------------------------------------------------------------------- #
# Forward-mode AD with dual numbers (value, derivative) -- for derivative checks
# --------------------------------------------------------------------------- #
@dataclass(frozen=True, slots=True)
class Dual:
    v: float
    d: float

    def __add__(self, o):
        o = _d(o)
        return Dual(self.v + o.v, self.d + o.d)

    __radd__ = __add__

    def __neg__(self):
        return Dual(-self.v, -self.d)

    def __sub__(self, o):
        return self + (-_d(o))

    def __rsub__(self, o):
        return _d(o) - self

    def __mul__(self, o):
        o = _d(o)
        return Dual(self.v * o.v, self.d * o.v + self.v * o.d)

    __rmul__ = __mul__

    def __truediv__(self, o):
        o = _d(o)
        return Dual(self.v / o.v, (self.d * o.v - self.v * o.d) / (o.v * o.v))

    def __rtruediv__(self, o):
        return _d(o) / self

    def __pow__(self, n):
        n = _d(n)
        if n.d != 0:
            raise ValueError("variable exponent in AD")
        if self.v == 0 and n.v < 0:
            raise ZeroDivisionError
        return Dual(self.v ** n.v, n.v * self.v ** (n.v - 1) * self.d)

    def __rpow__(self, base):
        raise ValueError("const ** dual not supported")


def _d(x) -> Dual:
    if isinstance(x, Dual):
        return x
    return Dual(float(x), 0.0)


def evald(e: Expr, env: Dict[str, Number], diff_var: str) -> Tuple[float, float]:
    """Evaluate e with forward AD w.r.t. diff_var. Returns (value, d/d diff_var)."""
    if isinstance(e, Num):
        return float(e.value), 0.0
    if isinstance(e, Var):
        v = env[e.name]
        return float(v), 1.0 if e.name == diff_var else 0.0
    if isinstance(e, Add):
        vs = ds = 0.0
        for a in e.args:
            v, d = evald(a, env, diff_var)
            vs += v
            ds += d
        return vs, ds
    if isinstance(e, Mul):
        v, d = 1.0, 0.0
        for a in e.args:
            av, ad = evald(a, env, diff_var)
            d = d * av + v * ad
            v *= av
        return v, d
    if isinstance(e, Pow):
        bv, bd = evald(e.base, env, diff_var)
        if isinstance(e.exp, Num):
            n = float(e.exp.value)
            if bv == 0 and n < 0:
                raise ZeroDivisionError
            return bv ** n, n * bv ** (n - 1) * bd
        # a(x)^b(x): use logs (b must be constant-valued derivative 0)
        ev, ed = evald(e.exp, env, diff_var)
        if abs(ed) > 0:
            raise ValueError("variable exponent in AD")
        if bv <= 0:
            raise ValueError("non-positive base with variable exponent")
        v = math.exp(ev * math.log(bv))
        d = v * (ed * math.log(bv) + ev * bd / bv)
        return v, d
    if isinstance(e, Div):
        nv, nd = evald(e.num, env, diff_var)
        dv, dd = evald(e.den, env, diff_var)
        if dv == 0:
            raise ZeroDivisionError
        return nv / dv, (nd * dv - nv * dd) / (dv * dv)
    if isinstance(e, Call):
        if len(e.args) != 1:
            raise ValueError("only unary functions in AD")
        fv, fd = evald(e.args[0], env, diff_var)
        f = e.fn
        if f == "sin":
            return math.sin(fv), math.cos(fv) * fd
        if f == "cos":
            return math.cos(fv), -math.sin(fv) * fd
        if f == "tan":
            return math.tan(fv), fd / (math.cos(fv) ** 2)
        if f in ("exp",):
            v = math.exp(fv)
            return v, v * fd
        if f in ("ln", "log"):
            if fv <= 0:
                raise ValueError("log of non-positive")
            return math.log(fv), fd / fv
        if f == "sqrt":
            if fv < 0:
                raise ValueError("sqrt of negative")
            return math.sqrt(fv), fd / (2 * math.sqrt(fv))
        if f == "abs":
            if fv == 0:
                raise ValueError("abs nondifferentiable at 0")
            return abs(fv), (1 if fv > 0 else -1) * fd
        if f == "sinh":
            return math.sinh(fv), math.cosh(fv) * fd
        if f == "cosh":
            return math.cosh(fv), math.sinh(fv) * fd
        if f == "tanh":
            t = math.tanh(fv)
            return t, (1 - t * t) * fd
        if f == "atan":
            return math.atan(fv), fd / (1 + fv * fv)
        if f == "atanh":
            return math.atanh(fv), fd / (1 - fv * fv)
        if f == "asin":
            return math.asin(fv), fd / math.sqrt(1 - fv * fv)
        if f == "acos":
            return math.acos(fv), -fd / math.sqrt(1 - fv * fv)
        raise ValueError(f"AD unsupported fn {f}")
    raise TypeError(type(e))


# --------------------------------------------------------------------------- #
# Exact rational polynomial engine (fractions only)
# --------------------------------------------------------------------------- #
class Poly:
    """Univariate polynomial over Q; coeffs[i] = coefficient of x^i (low->high)."""
    __slots__ = ("c",)

    def __init__(self, coeffs: Sequence[Fraction]):
        c = [Fraction(x) for x in coeffs]
        while len(c) > 1 and c[-1] == 0:
            c.pop()
        if not c:
            c = [Fraction(0)]
        self.c = c

    @property
    def deg(self) -> int:
        if len(self.c) == 1 and self.c[0] == 0:
            return -1
        return len(self.c) - 1

    def __eq__(self, other):
        if not isinstance(other, Poly):
            return NotImplemented
        return self.normalized().c == other.normalized().c

    def normalized(self) -> "Poly":
        c = list(self.c)
        while len(c) > 1 and c[-1] == 0:
            c.pop()
        return Poly(c)

    def __repr__(self):
        return f"Poly(deg={self.deg})"

    def __add__(self, o: "Poly") -> "Poly":
        n = max(len(self.c), len(o.c))
        return Poly([ (self.c[i] if i < len(self.c) else 0)
                      + (o.c[i] if i < len(o.c) else 0) for i in range(n)])

    def __sub__(self, o: "Poly") -> "Poly":
        n = max(len(self.c), len(o.c))
        return Poly([ (self.c[i] if i < len(self.c) else 0)
                      - (o.c[i] if i < len(o.c) else 0) for i in range(n)])

    def __neg__(self):
        return Poly([-x for x in self.c])

    def __mul__(self, o: "Poly") -> "Poly":
        out = [Fraction(0)] * (len(self.c) + len(o.c) - 1)
        for i, a in enumerate(self.c):
            if a == 0:
                continue
            for j, b in enumerate(o.c):
                if b != 0:
                    out[i + j] += a * b
        return Poly(out)

    def scale(self, k: Fraction) -> "Poly":
        return Poly([x * k for x in self.c])

    def divmod(self, o: "Poly") -> Tuple["Poly", "Poly"]:
        assert o.deg >= 0 and not (o.deg == 0 and o.c[0] == 0), "division by zero poly"
        r = list(self.c)
        q = [Fraction(0)] * max(1, len(self.c) - len(o.c) + 1)
        oc = o.c
        while len(r) - 1 >= o.deg and any(r):
            if len(r) - 1 < o.deg:
                break
            d = len(r) - 1 - o.deg
            if r[-1] == 0:
                r.pop()
                continue
            coef = r[-1] / oc[-1]
            q[d] = coef
            for i, cv in enumerate(oc):
                r[d + i] -= coef * cv
            while len(r) > 1 and r[-1] == 0:
                r.pop()
        return Poly(q), Poly(r)

    def derivative(self) -> "Poly":
        if self.deg <= 0:
            return Poly([Fraction(0)])
        return Poly([self.c[i] * i for i in range(1, len(self.c))])

    def evaluate(self, x: Fraction) -> Fraction:
        out = Fraction(0)
        for a in reversed(self.c):
            out = out * x + a
        return out

    def sign_variations(self, x: Fraction) -> int:
        signs = []
        for a in reversed(self.c):
            v = self.evaluate(x) if False else None
            break
        # evaluate all at x
        vals = []
        out = Fraction(0)
        for a in reversed(self.c):
            out = out * x + a
            vals.append(out)
        vals.reverse()
        prev = 0
        var = 0
        for v in vals:
            s = (v > 0) - (v < 0)
            if s != 0:
                if prev != 0 and s != prev:
                    var += 1
                prev = s
        return var


def sturm_sequence(p: Poly) -> List[Poly]:
    seq = [p.normalized()]
    d = p.derivative()
    if d.deg <= 0:
        return seq
    seq.append(d.normalized())
    while True:
        _, r = seq[-2].divmod(seq[-1])
        r = r.normalized()
        if r.deg < 0 or (r.deg == 0 and r.c[0] == 0):
            break
        seq.append((-r).normalized())
        if len(seq) > 512:
            break
    return seq


def poly_sturm_count(p: Poly, a: Fraction, b: Fraction) -> int:
    """Number of DISTINCT real roots of p in (a, b] via Sturm's theorem.
    Requires p(a) != 0 and p(b) != 0 (caller ensures by open endpoints)."""
    if p.deg <= 0:
        return 0
    if p.evaluate(a) == 0 or p.evaluate(b) == 0:
        raise ValueError("endpoint is a root; shift endpoints")
    seq = sturm_sequence(p)

    def variations(x: Fraction) -> int:
        prev, var = 0, 0
        for q in seq:
            s = (lambda v: (v > 0) - (v < 0))(q.evaluate(x))
            if s != 0:
                if prev != 0 and s != prev:
                    var += 1
                prev = s
        return var

    return variations(a) - variations(b)


def is_poly_expr(e: Expr, var: str) -> bool:
    try:
        expr_to_poly(e, var)
        return True
    except (ValueError, TypeError, KeyError):
        return False


def expr_to_poly(e: Expr, var: str) -> Poly:
    """Convert expression to exact Poly in `var`; raises ValueError if not polynomial."""
    if isinstance(e, Num):
        return Poly([e.value])
    if isinstance(e, Var):
        if e.name == var:
            return Poly([Fraction(0), Fraction(1)])
        raise ValueError(f"free symbol {e.name}")
    if isinstance(e, Add):
        out = Poly([Fraction(0)])
        for a in e.args:
            out = out + expr_to_poly(a, var)
        return out
    if isinstance(e, Mul):
        out = Poly([Fraction(1)])
        for a in e.args:
            out = out * expr_to_poly(a, var)
        return out
    if isinstance(e, Pow):
        if not isinstance(e.exp, Num) or e.exp.value.denominator != 1 or e.exp.value < 0:
            raise ValueError("non-polynomial exponent")
        base = expr_to_poly(e.base, var)
        n = int(e.exp.value)
        out = Poly([Fraction(1)])
        for _ in range(n):
            out = out * base
        return out
    if isinstance(e, Div):
        d = expr_to_poly(e.den, var)
        if d.deg != 0:
            raise ValueError("non-polynomial denominator")
        n = expr_to_poly(e.num, var)
        k = d.c[0]
        if k == 0:
            raise ZeroDivisionError
        return n.scale(Fraction(1) / k)
    raise ValueError(f"not polynomial: {type(e).__name__}")


def poly_eval(e: Expr, env: Dict[str, Number]) -> float:
    return evalf(e, env)


# --------------------------------------------------------------------------- #
# Quadrature: adaptive Gauss-Legendre (numpy only, independent of any CAS)
# --------------------------------------------------------------------------- #
_G_NODES, _G_WEIGHTS = None, None


def _gauss_legendre(n: int = 16):
    global _G_NODES, _G_WEIGHTS
    if _G_NODES is None or len(_G_NODES) != n:
        import numpy as np
        x, w = np.polynomial.legendre.leggauss(n)
        _G_NODES, _G_WEIGHTS = list(map(float, x)), list(map(float, w))
    return _G_NODES, _G_WEIGHTS


def quad(fn: Callable[[float], float], a: float, b: float, tol: float = 1e-10,
         max_depth: int = 40) -> float:
    """Adaptive Gauss-Legendre quadrature of fn over [a, b]."""
    if a == b:
        return 0.0
    nodes, weights = _gauss_legendre(16)

    def gl(lo: float, hi: float) -> float:
        mid, half = (lo + hi) / 2.0, (hi - lo) / 2.0
        return half * sum(w * fn(mid + half * x) for x, w in zip(nodes, weights))

    def rec(lo: float, hi: float, whole: float, depth: int) -> float:
        mid = (lo + hi) / 2.0
        left, right = gl(lo, mid), gl(mid, hi)
        if depth <= 0 or abs(left + right - whole) <= 15 * tol:
            return left + right
        return rec(lo, mid, left, depth - 1) + rec(mid, hi, right, depth - 1)

    whole = gl(a, b)
    return rec(a, b, whole, max_depth)


def dual(fn, x: float, h: float = 1e-6) -> float:
    """Complex-step-free tiny helper (unused in claims)."""
    return (fn(x + h) - fn(x - h)) / (2 * h)
