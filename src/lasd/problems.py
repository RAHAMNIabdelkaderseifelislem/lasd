"""Problem/task representation and structural feature extraction for LASD."""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field, asdict
from typing import Any, Dict, List, Optional

from . import expr as E

FAMILIES = ("diff", "int", "identity", "eq")


@dataclass
class Problem:
    pid: str
    family: str                 # diff | int | identity | eq
    goal: str                   # expression string (object to differentiate/integrate)
    rhs: Optional[str] = None   # identity: right side; eq: right side (goal == rhs, default 0)
    var: str = "x"
    template_id: str = ""
    split: str = ""
    strata: List[str] = field(default_factory=list)   # e.g. ["hard","adversarial"]
    supported: bool = True      # generator knowledge; NEVER shown to policies
    ground_truth: Optional[str] = None  # for evaluation/verifier-audit only
    params: Dict[str, Any] = field(default_factory=dict)

    @property
    def rhs_or_zero(self) -> str:
        return self.rhs if self.rhs is not None else "0"

    def residual(self) -> str:
        """For identity/eq: goal - rhs as a single expression string."""
        return f"({self.goal}) - ({self.rhs_or_zero})"

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @staticmethod
    def from_dict(d: Dict[str, Any]) -> "Problem":
        return Problem(**d)

    @staticmethod
    def load(path: str) -> List["Problem"]:
        with open(path) as f:
            data = json.load(f)
        return [Problem.from_dict(d) for d in data]

    @staticmethod
    def save(problems: List["Problem"], path: str) -> None:
        with open(path, "w") as f:
            json.dump([p.to_dict() for p in problems], f, indent=1, sort_keys=True)


# --------------------------------------------------------------------------- #
# Feature extraction (computed from the goal expression; used by policies,
# memory retrieval and the LLM prompt). Uses lasd.expr only (no sympy).
# --------------------------------------------------------------------------- #
def _walk(e: E.Expr):
    yield e
    if isinstance(e, (E.Add, E.Mul)):
        for a in e.args:
            yield from _walk(a)
    elif isinstance(e, E.Pow):
        yield from _walk(e.base)
        yield from _walk(e.exp)
    elif isinstance(e, E.Div):
        yield from _walk(e.num)
        yield from _walk(e.den)
    elif isinstance(e, E.Call):
        for a in e.args:
            yield from _walk(a)


def extract_features(problem: Problem) -> Dict[str, Any]:
    g = E.parse(problem.goal)
    return extract_features_expr(problem.family, g, problem.rhs, problem.var)


def features_from(family: str, goal: str, rhs: Optional[str], var: str) -> Dict[str, Any]:
    """Feature extraction without a Problem object (used by policies on ctx)."""
    g = E.parse(goal)
    return extract_features_expr(family, g, rhs, var)


def extract_features_expr(fam: str, g: E.Expr, rhs: Optional[str],
                          var: str) -> Dict[str, Any]:
    problem_var = var
    problem_family = fam
    f: Dict[str, Any] = {"family": fam}
    nodes = list(_walk(g))
    f["node_count"] = E.node_count(g)
    f["is_sum"] = isinstance(g, E.Add)
    f["n_terms"] = len(g.args) if isinstance(g, E.Add) else 1
    f["is_product"] = isinstance(g, E.Mul)
    f["n_factors"] = len(g.args) if isinstance(g, E.Mul) else 1
    f["is_quotient"] = isinstance(g, E.Div)
    f["has_transcendental"] = any(isinstance(n, E.Call) for n in nodes)
    f["trans_funcs"] = sorted({n.fn for n in nodes if isinstance(n, E.Call)})
    f["has_trig"] = any(n.fn in ("sin", "cos", "tan") for n in nodes if isinstance(n, E.Call))
    f["has_exp"] = any(n.fn == "exp" for n in nodes if isinstance(n, E.Call))
    f["has_ln"] = any(n.fn in ("ln", "log") for n in nodes if isinstance(n, E.Call))
    f["has_sqrt"] = any(n.fn == "sqrt" for n in nodes if isinstance(n, E.Call))
    # composition: a Call whose argument contains the variable, or Pow with
    # variable base and constant exponent != 1
    comp = False
    for n in nodes:
        if isinstance(n, E.Call) and (E.vars_of(n.args[0]) & {var}):
            comp = True
        if isinstance(n, E.Pow) and isinstance(n.exp, E.Num) and (E.vars_of(n.base) & {var}):
            comp = True
    f["composition"] = comp
    f["max_exp"] = max([int(n.exp.value) for n in nodes
                        if isinstance(n, E.Pow) and isinstance(n.exp, E.Num)
                        and n.exp.value.denominator == 1 and n.exp.value >= 0] or [0])
    try:
        p = E.expr_to_poly(g, var)
        f["degree"] = p.deg
        f["is_poly"] = True
    except Exception:
        f["degree"] = -1
        f["is_poly"] = False
    if isinstance(g, E.Div):
        try:
            f["den_degree"] = E.expr_to_poly(g.den, var).deg
        except Exception:
            f["den_degree"] = -1
        try:
            f["num_degree"] = E.expr_to_poly(g.num, var).deg
        except Exception:
            f["num_degree"] = -1
    else:
        f["den_degree"] = -1
        f["num_degree"] = f["degree"]
    if fam == "identity":
        try:
            r = E.parse(rhs if rhs is not None else "0")
            f["rhs_is_poly"] = True
            f["rhs_degree"] = E.expr_to_poly(r, var).deg
        except Exception:
            f["rhs_is_poly"] = False
            f["rhs_degree"] = -1
    if fam == "eq":
        f["rhs_is_zero"] = ((rhs if rhs is not None else "0").strip() in ("0", "0.0"))
    f["n_vars"] = len(E.vars_of(g))
    return f


def feature_vector(f: Dict[str, Any]) -> List[float]:
    """Numeric feature vector for bandits (fixed order, documented)."""
    fam = f["family"]
    onehot = [1.0 if fam == k else 0.0 for k in FAMILIES]
    return onehot + [
        float(f["node_count"]) / 50.0,
        1.0 if f["is_sum"] else 0.0,
        float(f["n_terms"]) / 10.0,
        1.0 if f["is_product"] else 0.0,
        float(f["n_factors"]) / 6.0,
        1.0 if f["is_quotient"] else 0.0,
        1.0 if f["has_transcendental"] else 0.0,
        1.0 if f["has_trig"] else 0.0,
        1.0 if f["has_exp"] else 0.0,
        1.0 if f["has_ln"] else 0.0,
        1.0 if f["has_sqrt"] else 0.0,
        1.0 if f["composition"] else 0.0,
        float(f["max_exp"]) / 10.0,
        float(f["degree"]) / 40.0 if f["degree"] >= 0 else -0.1,
        1.0 if f["is_poly"] else 0.0,
        float(f["den_degree"]) / 40.0 if f["den_degree"] >= 0 else -0.1,
        float(f["num_degree"]) / 40.0 if f["num_degree"] >= 0 else -0.1,
        float(f["n_vars"]) / 3.0,
    ]


FEATURE_DIM = 4 + 18  # onehot(4) + 18 feature entries in feature_vector()


def problem_hash(p: Problem) -> str:
    payload = json.dumps({"g": p.goal, "r": p.rhs, "v": p.var, "f": p.family},
                         sort_keys=True).encode()
    return hashlib.sha256(payload).hexdigest()[:16]
