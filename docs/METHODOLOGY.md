# LASD Methodology

Version 0.1 — 2026-12-15. This document is the authoritative description of
the implemented system for the manuscript. It is written from the code in
`src/lasd/` and is kept in sync with it; discrepancies are bugs.

## 1. Task

Given a symbolic problem instance *p* = (family, goal, rhs, var) over one of
four families — differentiation, integration, polynomial/rational identity,
polynomial equation — produce an answer that an **independent verifier**
accepts, under explicit resource budgets, or abstain. Families and answer
formats:

| family | goal form | answer format | success criterion |
|---|---|---|---|
| diff | f(x) | expression g | g′ ≡ f (independent AD + sampling) |
| int | f(x) | expression F | F′ ≡ f (AD) and/or quadrature match |
| identity | lhs, rhs | "true"/"false" | residual≡0 iff claimed true (point/cross-mult/coeff) |
| eq | p(x), q(x) | JSON roots w/ multiplicity | Σ mult = deg; residuals ≈0; multiplicity via derivatives |

## 2. Trusted computing boundary (TCB)

The verifier (`verify.py`) and its numeric base (`expr.py`) import **no
SymPy**. TCB components:

1. **Expression base (`expr.py`)**: custom AST; tokenizer/parser
   (round-trip printer; n-ary Add/Mul); `evalf` / `evalf_complex`
   (double precision, interval-safe domain errors → exceptions);
   dual-number forward AD `evald`; exact rational polynomial engine
   (`Poly` over `Fraction`, division, Sturm sequences);
   `expr_to_poly`; Gauss–Legendre quadrature `quad`; substitution
   `subst`; `simplify_const`.
2. **Verification layer (`verify.py`)**: family checkers with
   tolerances (relative/absolute 1e-6), minimum sample points (5),
   bounded resampling (40), deterministic seeds derived from
   SHA-256(instance ‖ layer) — L3 reconstruction and L4 final-answer
   checks use *different* seeds from each other and from the solver.
3. Everything else — SymPy, the operator library, the LLM, the policies —
   is **outside** the TCB: they propose; the verifier disposes.

Solver-side SymPy is used for plan validation *pre-checks* only; final
acceptance always passes through the independent layers.

## 3. Operators (19 total)

- **diff (5)**: `direct_diff`, `linearity_diff` (n-ary sum split),
  `product_rule_diff`, `chain_rule_diff`, `expr_tree_diff`
  (structural recursion over Add/Mul/Div/composite-Pow).
- **int (6)**: `direct_int`, `linearity_int`, `substitution_int`
  (u-substitution candidates du/f; identity u excluded),
  `parts_int`, `partial_fractions_int` (over ℚ via `factor_list`),
  `recursive_int` (repeated parts on improper quotients).
- **identity (4)**: `direct_identity` (residual → coeff compare),
  `coeff_compare` (exact `Poly` coefficient equality after expansion),
  `factor_compare` (rational cross-multiplication), `point_check`
  (deterministic sampling; false on any separating point).
- **eq (4)**: `direct_eq` (SymPy solve), `factor_eq` (factor over ℚ →
  roots + multiplicities), `quadratic_isolate_eq` (biquadratic/even
  substitution y=x^k), `substitution_eq` (structure-based y-reduction).

Each operator has: applicability predicate, precondition (raises
`PreconditionError`), recipe (child goals + reconstruction), and is
registered in a typed schema (family, inputs/outputs, roles). Precondition
failures are *not* failures — they mask the operator from the policy.

Design invariants (regression-tested):
- `chain_rule` excludes pure powers (base = var) — otherwise the child
  would be isomorphic to the parent (infinite recursion; found by tests).
- Structural templates never auto-expand `exp(a+b)` (sympy
  `expand(power_exp=False)` where needed) — the goal string is the problem.
- Depth is enforced (`max_depth`), so a broken policy cannot recurse
  unboundedly.

## 4. DAG executor (`dag.py`)

- `Engine.run_episode(problem, memory=None) → EpisodeResult`.
- At each node: policy selects an applicable op (engine applies a
  deterministic SHA-256 shuffle of `applicable` keyed
  `pid|node_id|op` before selection to neutralize list-order bias).
- Plan → precondition → children → solve (recursive) → reconstruct →
  **verify (L3)** → propagate.
- Verification layers: **L1** plan/schema/preconditions;
  **L2** child answers against child goals (independent);
  **L3** reconstruction identity against parent goal;
  **L4** final answer re-checked with an independent seed.
- Failure → black-list op for this node, retry (≤ `max_node_attempts`),
  then `rejected`/`unsupported`/`abstain`.
- Memoization: identical subgoals reuse verified child results
  (keyed by family|goal|rhs|var), recorded as `duplicates_reused`.
- Budgets (`BudgetConfig`): wall (8 s default), depth (4), subgoals (64),
  node attempts (3), solver seconds (5), LLM calls (4) / tokens (4000).
  Exhaustion ⇒ status `budget` — **distinct from mathematical failure**.
- Statuses: `verified | rejected | unsupported | budget | abstain | error`.
- Feedback: only AFTER final verification does the engine append an event
  to memory and call `policy.observe(event, memory)` (no self-leak;
  regression-tested).

## 5. LLM strategist (`strategist.py`)

- **Backends**: `LocalLlamaBackend` (llama-cpp-python; model SHA-256
  recorded; temperature 0; seed 1234; n_ctx 2048; n_batch 256) and
  `OpenAICompatBackend` (untested; no keys in this environment).
- **Contract**: schema-constrained JSON function call — enum over the
  family's operator names (decoding constrained to valid tokens);
  system prompt with examples + prefer-decomposition guidance (frozen;
  prompt hash recorded); `max_tokens` 16.
- **Modes**: `llm_only`; `llm_retrieval` (top-k retrieved verified
  experiences appended); `llm_bandit` (LinUCB op-statistics evidence);
  `sd` (Select-Then-Decompose-style analogue: LLM picks a decomposition
  approach; LLM confidence ≥ threshold else staged fallback — labeled
  transparent non-reproduction; threshold recorded).
- **Guard rails**: never start a call with <2 s wall remaining; per-episode
  call cap; malformed output → direct fallback (logged); deterministic
  position shuffle of candidate list before the prompt.
- **Measured**: prompt ≈ 365–416 tokens; completion 6–9 tokens; idle
  latency 0.55–1.2 s/call (load symlib first, model from local disk —
  see Errors log for why JuiceFS mmap and sympy-after-load regress
  latency 20–45×).

## 6. Memory (`memory.py`)

- Configs: `none | recent | retrieval | full` (capacity 20 000,
  recent 40, kNN k=3 over 22-dim features).
- Records only post-verification events: features, family, outcome,
  op trace, wall, node events.
- `op_stats` feeds `llm_bandit` prompts; kNN retrieval feeds
  `llm_retrieval`.

## 7. Policies (`policies.py`)

- `FixedPolicy` (direct / single op), `RandomPolicy`, `RetryLadderPolicy`
  (deterministic preference order; engine's retry walks the ladder),
  `UCB1Policy`, `LinUCBPolicy` (22-dim features; clean rank-1 updates),
  `ThompsonPolicy` (contextual Thompson).
- All receive `observe(event, memory)` post-verification.

## 8. Independent verification methodology

- **Answer checks** (per family): see §1. All comparisons in double
  precision with explicit tolerances; exact rational path where possible
  (poly coefficients, cross-multiplication); numeric sampling as
  complement, with deterministic per-instance seeds.
- **Mutation testing**: handcrafted corruptions (dropped terms, wrong
  factors, sign flips, coefficient perturbations, root deletion,
  multiplicity changes, near-miss identities) + randomized corruption
  battery (≥60) — expected false-accepts = 0 (measured; reported with
  Wilson CIs in results).
- **False-reject measurement**: valid answers across strata accepted
  rate (target ≥99%; measured).

## 9. Benchmark (summary; protocol: docs/EXPERIMENTAL_PROTOCOL.md)

- Template-level splits: train 6000 / val 2000 / iid 2000 / ood 2000 +
  stress 400 (unsupported + adversarial) + prequential 1600.
- Ground truth recorded for audit only; never visible to policies.
- Validation: manifest hashes, template disjointness, dedup, parse
  checks, independent numeric GT audit (V5).

## 10. Known limitations (honest scope)

- Univariate real/complex expressions in a fixed grammar; no
  multivariate identities (numeric fallback would false-reject).
- The verifier is statistical-numeric + exact-rational, not a proof
  assistant; TCB assumptions stated (parser, evalf, tolerances).
- Unsupported strata (erf/Si/Ei-type integrals, RootOf quintics) are
  *by construction*; correct behavior is abstention, reported as such.
- Single local1.5B LLM; conclusions about LLM selection are scoped to
  this model (clearly identified), not frontier models.


## v0.2 addendum (2026-12-16): measured runtime environment
- LLM call latency (idle, model page-resident,2 threads): first call
  5.35 s (225-tok prefill @49.6 tok/s + decode @12 tok/s), cached
  prefix-hit call 0.60 s; experiment prompts340–410 prompt tokens
  (auto KV prefix reuse across same-family episodes in
  llama-cpp-python 0.3.38). Median observed per-call latency in runs:
  3.4–4.3 s. Protocol ADDENDUM A sets LLM episode wall to30 s on
  this basis (original8 s assumed0.55–1.2 s/call).
- Memory discipline: model working set1.04 GB on a1.98 GB host; one
  LLM cell at a time; non-LLM cells run with `--mem-limit-gb1.2`
  (RLIMIT_AS) so SymPy explosions become honest per-episode `error`
  instead of kernel SIGKILL; three OOD cells were OOM-killed during
  earlier concurrent-load incidents and were re-run clean (0
  cap-induced errors).
- Provenance instrumentation: `LASD_LLM_TRACE=<path>` appends one
  JSON line per strategist call (latency, token usage, finish reason,
  content prefix) for liveness monitoring; per-cell `.runner.log`
  streams harness output; `#META` + `.summary.json` unchanged.
- Record fields: top-level `llm_calls`/`llm_tokens` are backfilled
  from `llm_info` when engine counters are absent.
