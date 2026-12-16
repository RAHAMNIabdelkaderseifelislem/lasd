"""Operator portfolio tests: applicability, planning, execution, reconstruction.
Every registered operator must be exercised end-to-end at least once."""
import json

import pytest

from lasd import operators as O
from lasd import recipes as R
from lasd import verify as V


def execute(family, goal, rhs, op, var="x", timeout=10.0):
    spec = O.REGISTRY[op]
    assert spec.applicable(goal, rhs, var), f"{op} should be applicable"
    plan = spec.plan(goal, rhs, var)
    answers = []
    for ch in plan.children:
        g = R.resolve_goal_template(ch.goal, answers) if "{{" in ch.goal else ch.goal
        answers.append(O.solve_leaf(ch.family, g, ch.rhs, ch.var, timeout_s=timeout))
    if plan.recipe["kind"] == "leaf":
        return O.solve_leaf(family, goal, rhs, var, timeout_s=timeout), plan
    return R.apply_recipe(plan.recipe, answers, var), plan


CASES = [
    # (family, goal, rhs, op)
    ("diff", "x**3 + 2*x + 1", None, "direct_diff"),
    ("diff", "x**3 + 2*x + 1", None, "linearity_diff"),
    ("diff", "(x**2+1)*sin(3*x)", None, "product_rule_diff"),
    ("diff", "sin(3*x**2)", None, "chain_rule_diff"),
    ("diff", "exp(x)*cos(x)", None, "product_rule_diff"),
    ("diff", "x**4/(x+1)", None, "expr_tree_diff"),
    ("diff", "ln(x**2+1)", None, "chain_rule_diff"),
    ("int", "x**3 + 2*x + 1", None, "direct_int"),
    ("int", "x**3 + 2*x + 1", None, "linearity_int"),
    ("int", "2*x*exp(x**2)", None, "substitution_int"),
    ("int", "x*exp(x)", None, "parts_int"),
    ("int", "ln(x)", None, "parts_int"),
    ("int", "x**2*sin(x)", None, "parts_int"),
    ("int", "1/(x**2-1)", None, "partial_fractions_int"),
    ("int", "1/((x-1)**2*(x+2))", None, "partial_fractions_int"),
    ("int", "(x**4+3*x**2+1)/(x**2+1)", None, "recursive_int"),
    ("int", "exp(-x**2)", None, "direct_int"),  # may be unsupported -> handled below
    ("identity", "x**2-1", "(x-1)*(x+1)", "direct_identity"),
    ("identity", "x**4-1", "(x**2-1)*(x**2+1)", "coeff_compare_identity"),
    ("identity", "x**4-1", "(x**2-1)*(x**2+1)", "point_check_identity"),
    ("identity", "x**2-1", "(x-1)*(x+1)", "factor_compare_identity"),
    ("identity", "x**2+1", "x**2+2", "direct_identity"),
    ("eq", "x**2-2", "0", "direct_eq"),
    ("eq", "x**2-2", "0", "quadratic_isolate_eq"),
    ("eq", "x**3-3*x+2", "0", "factor_eq"),
    ("eq", "x**4-5*x**2+4", "0", "substitution_eq"),
    ("eq", "x**3-x", "0", "factor_eq"),
]


@pytest.mark.parametrize("fam,g,r,op", CASES)
def test_operator_end_to_end(fam, g, r, op):
    try:
        ans, plan = execute(fam, g, r, op)
    except O.Unsupported:
        if op == "direct_int" and g == "exp(-x**2)":
            pytest.approx(0)  # expected unsupported path
            return
        raise
    # independent verification of the produced answer
    res = V.check_answer(fam, g, r, "x", ans, seed=999, layer="L4")
    assert res.ok, f"{op} on {g}: produced unverifiable answer {ans!r} ({res.reason})"


def test_preconditions_reject_inapplicable():
    assert not O.REGISTRY["product_rule_diff"].applicable("x**3 + 1", None, "x")
    assert not O.REGISTRY["linearity_diff"].applicable("x*sin(x)", None, "x")
    assert not O.REGISTRY["chain_rule_diff"].applicable("x**2 + x", None, "x")
    assert not O.REGISTRY["partial_fractions_int"].applicable("x**2", None, "x")
    assert not O.REGISTRY["substitution_int"].applicable("x**2", None, "x")
    assert not O.REGISTRY["quadratic_isolate_eq"].applicable("x**3-1", "0", "x")
    assert not O.REGISTRY["substitution_eq"].applicable("x**3-x", "0", "x")
    assert not O.REGISTRY["substitution_eq"].applicable("x**4+x**3+1", "0", "x")


def test_all_registered_ops_have_metadata():
    assert len(O.REGISTRY) >= 19
    families = {}
    for name, spec in O.REGISTRY.items():
        assert spec.description and spec.precondition_text, name
        families.setdefault(spec.family, []).append(name)
    for fam in ("diff", "int", "identity", "eq"):
        assert len(families[fam]) >= 4, f"{fam} needs >=4 operators"


def test_applicable_ops_masking():
    app = O.applicable_ops("diff", "x**3 + 2*x + 1", None, "x")
    assert "direct_diff" in app and "linearity_diff" in app
    assert "product_rule_diff" not in app
    app2 = O.applicable_ops("eq", "x**4-5*x**2+4", "0", "x")
    assert "substitution_eq" in app2 and "quadratic_isolate_eq" not in app2
