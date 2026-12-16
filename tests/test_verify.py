"""Verifier tests: acceptance of valid answers, rejection of mutations.

Measures false accepts (mutations wrongly accepted) and false rejects
(valid answers wrongly rejected) on a fixed battery.
"""
import json
import random
from fractions import Fraction

import pytest

from lasd import expr as E
from lasd import verify as V


def chk(family, goal, rhs, answer, layer="L4", seed=12345):
    return V.check_answer(family, goal, rhs, "x", answer, seed, layer)


# --------------------------------------------------------------------------- #
# valid answers must be accepted
# --------------------------------------------------------------------------- #
VALID = [
    ("diff", "x**3 + 2*x + 1", None, "3*x**2 + 2"),
    ("diff", "(x**2+1)*sin(3*x)", None, "2*x*sin(3*x) + 3*(x**2 + 1)*cos(3*x)"),
    ("diff", "sin(3*x**2)", None, "6*x*cos(3*x**2)"),
    ("diff", "x**3/(x**2+2)", None, "(3*x**2*(x**2+2) - 2*x**3*x)/((x**2+2)*(x**2+2))"),
    ("int", "x**3 + 2*x + 1", None, "x**4/4 + x**2 + x"),
    ("int", "x*exp(x)", None, "x*exp(x) - exp(x)"),
    ("int", "2*x*exp(x**2)", None, "exp(x**2)"),
    ("int", "1/(x**2-1)", None, "log(x-1)/2 - log(x+1)/2"),
    ("int", "x**2*sin(x)", None, "-x**2*cos(x) + 2*x*sin(x) + 2*cos(x)"),
    ("identity", "x**3+3*x**2+3*x+1", "(x+1)**3", "true"),
    ("identity", "x**2+1", "x**2+2", "false"),
    ("identity", "x**4-1", "(x**2-1)*(x**2+1)", "true"),
    ("eq", "x**2-2", "0", json.dumps({"roots": [{"root": "sqrt(2)", "mult": 1},
                                                 {"root": "-sqrt(2)", "mult": 1}]})),
    ("eq", "x**3-3*x+2", "0", json.dumps({"roots": [{"root": "1", "mult": 2},
                                                     {"root": "-2", "mult": 1}]})),
    ("eq", "x**4-5*x**2+4", "0",
     json.dumps({"roots": [{"root": "1", "mult": 1}, {"root": "-1", "mult": 1},
                           {"root": "2", "mult": 1}, {"root": "-2", "mult": 1}]})),
]


@pytest.mark.parametrize("fam,g,r,a", VALID)
def test_valid_accepted(fam, g, r, a):
    res = chk(fam, g, r, a)
    assert res.ok, f"false reject: {fam} {g} -> {res.reason}"


def test_int_constant_shift_accepted():
    # F and F + C are both valid primitives
    assert chk("int", "x**3", None, "x**4/4").ok
    assert chk("int", "x**3", None, "x**4/4 + 17").ok


# --------------------------------------------------------------------------- #
# mutations must be rejected
# --------------------------------------------------------------------------- #
MUTATIONS = [
    # (family, goal, rhs, corrupted answer)
    ("diff", "x**3 + 2*x + 1", None, "3*x**2 + 3"),          # wrong coeff
    ("diff", "x**3 + 2*x + 1", None, "3*x**2"),              # missing term
    ("diff", "(x**2+1)*sin(3*x)", None, "2*x*sin(3*x) + 3*(x**2 + 1)*cos(3*x) + 1"),
    ("diff", "sin(3*x**2)", None, "-6*x*cos(3*x**2)"),       # wrong sign
    ("diff", "x**3/(x**2+2)", None, "3*x**2/(x**2+2)"),      # forgot quotient
    ("int", "x**3 + 2*x + 1", None, "x**4/3 + x**2 + x"),    # wrong coeff
    ("int", "x**3 + 2*x + 1", None, "x**4/4 + x**2"),        # missing term
    ("int", "x*exp(x)", None, "x*exp(x) + exp(x)"),          # wrong sign
    ("int", "2*x*exp(x**2)", None, "exp(x)"),                # wrong arg
    ("int", "x**2*sin(x)", None, "-x**2*cos(x) + 2*x*sin(x)"),  # incomplete
    ("identity", "x**3+3*x**2+3*x+1", "(x+1)**3", "false"),  # wrong truth
    ("identity", "x**2+1", "x**2+2", "true"),
    ("eq", "x**2-2", "0", json.dumps({"roots": [{"root": "sqrt(2)", "mult": 1}]})),  # lost root
    ("eq", "x**2-2", "0", json.dumps({"roots": [{"root": "sqrt(2)", "mult": 1},
                                                 {"root": "-sqrt(2)", "mult": 1},
                                                 {"root": "5", "mult": 1}]})),         # extraneous
    ("eq", "x**3-3*x+2", "0", json.dumps({"roots": [{"root": "1", "mult": 1},
                                                     {"root": "-2", "mult": 1}]})),   # lost multiplicity
    ("eq", "x**3-3*x+2", "0", json.dumps({"roots": [{"root": "1", "mult": 3},
                                                     {"root": "-2", "mult": 1}]})),   # sum != deg
    ("eq", "x**4-5*x**2+4", "0", json.dumps({"roots": [{"root": "1", "mult": 1},
                                                        {"root": "-1", "mult": 1},
                                                        {"root": "2", "mult": 1}]})),  # lost root
]


@pytest.mark.parametrize("fam,g,r,a", MUTATIONS)
def test_mutations_rejected(fam, g, r, a):
    res = chk(fam, g, r, a)
    assert not res.ok, f"false ACCEPT: {fam} {g} accepted {a!r}"


def test_random_corruption_battery():
    """Randomized mutation battery: inject errors into valid answers."""
    rng = random.Random(7)
    false_accepts = 0
    total = 0
    for fam, g, r, a in VALID:
        for _ in range(4):
            bad = _corrupt(a, fam, rng)
            if bad == a:
                continue
            total += 1
            if chk(fam, g, r, bad).ok:
                false_accepts += 1
    assert total > 30, f"battery too small: {total}"
    assert false_accepts == 0, f"{false_accepts}/{total} mutations falsely accepted"


def _corrupt(answer: str, fam: str, rng) -> str:
    if fam == "identity":
        return "false" if answer == "true" else "true"
    if fam == "eq":
        data = json.loads(answer)
        roots = data["roots"]
        mode = rng.randint(0, 3)
        if mode == 0 and len(roots) > 1:
            roots = roots[:-1]                     # drop a root
        elif mode == 1:
            roots = roots + [{"root": str(rng.randint(3, 9)), "mult": 1}]  # extraneous
        elif mode == 2:
            roots = [dict(roots[0], mult=roots[0]["mult"] + 1)] + roots[1:]  # wrong mult
        else:
            roots = roots[::-1]
            if roots:
                roots[0] = dict(roots[0], root=str(rng.randint(-9, 9)))
        return json.dumps({"roots": roots})
    # expression answers: perturb a numeric literal; for integrals never append
    # a constant (F + c is a VALID primitive, not a corruption)
    import re
    nums = re.findall(r"\d+", answer)
    if nums:
        n = rng.choice(nums)
        new = str(int(n) + rng.choice([1, 2, -1]))
        return answer.replace(n, new, 1)
    # no digits: swap a function name (breaks the derivative identity)
    for a, b in (("exp", "sin"), ("sin", "exp"), ("log", "exp"), ("cos", "sin")):
        if a in answer:
            return answer.replace(a, b, 1)
    return "2*(" + answer + ")"


def test_insufficient_points_rejected_conservatively():
    # answer undefined on most of the goal domain (constant 0 has full domain,
    # so craft an answer with tiny domain: log(x - 100))
    res = chk("diff", "x", None, "log(x - 100)")
    # valid derivative? d/dx log(x-100) = 1/(x-100) != 1 -> must reject anyway
    assert not res.ok
