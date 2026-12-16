"""LASD: LLM-Guided Adaptive Symbolic Problem Decomposition with Verifier-Backed Tool Use.

Package layout:
  expr.py        - independent expression foundation (NO sympy): AST, parser,
                   evaluator, forward AD, exact rational polynomials, Sturm, quadrature
  problems.py    - problem/task representation, feature extraction, serialization
  operators.py   - typed decomposition operators (solver side; sympy execution)
  dag.py         - subproblem DAG + resource-bounded execution engine
  verify.py      - independent verifier (imports lasd.expr only; NO sympy)
  memory.py      - verified-experience store, retrieval, bandit statistics
  policies.py    - selection policies: fixed/random/UCB1/LinUCB/cTS/oracle
  strategist.py  - LLM strategist interface (local llama.cpp + openai-compatible)
  agent.py       - episode orchestration: select -> decompose -> execute -> verify -> record
  budget.py      - resource budgets and exhaustion accounting
"""
__version__ = "0.4.0"
