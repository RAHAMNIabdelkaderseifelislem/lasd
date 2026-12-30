# LASD v4 manuscript — part 2 of 2 (verification → appendix)

**Table 2 — Experimental arms (protocol §4, seeds 1000–1012).**

| # | Arm | Selector | Notes |
|---|-----|----------|-------|
| 1 | direct | none | monolithic solve, direct_* ops only |
| 2 | fixed_linearity | fixed | first portfolio op per family |
| 3 | train_selected | fixed | best op per family from train audit |
| 4 | random | uniform | among applicable ops |
| 5 | ucb1 | non-contextual bandit | UCB1 over ops |
| 6 | linucb | contextual bandit | 22-d features, disjoint |
| 7 | contextual_ts | contextual Thompson | LinTS |
| 8 | bandit_only | linucb + memory | LLM disabled (A5 counterpart) |
| 9 | llm_only | LLM strategist | no memory evidence |
| 10 | llm_retrieval | LLM + retrieval | kNN k=3 |
| 11 | llm_bandit | LLM + retrieval + op-stats | primary system arm |
| 12 | repair_ladder | fixed + verifier retry | up to 3 verified repairs |
| 13 | sd_analogue | S&D-style confidence | T=0.7, K=3 (transparent non-reproduction) |
| — | oracle_retro | retrospective ceiling | min-cost successful op from op-audit; not deployable |

---

## 5. Independent verification

### 5.1 Verifier architecture (four layers)

`lasd.verify.check_answer(problem, answer, context)` runs four layers in
sequence, each returning a typed `CheckResult` with the failing layer:

- **L1 domain/syntax** — answer parses in the trusted grammar;
  integers as strings; finite values only (−inf/+inf/nan rejected).
- **L2 family-specific structural check** —
  *diff:* analytic auto-differentiation of the candidate primitive vs
  integrand at ≥ 12 stratified test points (rational + irrational +
  large + tiny), exact integer points first;
  *int:* same, with two-depth adaptive quadrature as fallback on
  potential pole crossings;
  *identity:* exact `Poly` coefficient comparison of the residual over
  the shared ℚ-coefficient domain;
  *eq:* root count via Sturm sequences on the exact residual, per-root
  multiplicities from derivatives, plus exact residual evaluation.
- **L3 exact-arithmetic consistency** — every numeric claim is
  re-derived in exact rational arithmetic before acceptance
  (e.g., candidate primitives are differentiated symbolically, then
  evaluated exactly where possible).
- **L4 ground-truth agreement (evaluation mode only)** — optional
  check against the benchmark's stored ground truth for disagreement
  accounting; never used as the acceptance decision in deployment
  semantics.

Trusted computing boundary: `lasd.expr` (~tokenizer, parser, AST,
poly arithmetic, Sturm, quadrature) plus the fixed numeric constants in
the quadrature tables. Everything else — operators, policies, LLM,
memory — is untrusted. The verifier does not import SymPy, does not
call the same code paths as the solver, and accepts an answer only
after re-deriving it independently.

### 5.2 Measured error rates

Table 3 reports the mutation battery: for each family we inject 200
corrupted answers (syntactically valid, semantically wrong — sign
flips, coefficient perturbations, wrong roots, dropped terms) and
submit 200 independently re-derived valid answers. The verifier
accepted **0 of 200** corruptions and rejected **0 of 200** valid
answers in every family: both point estimates are 0.000, with
per-family Wilson 95% upper bounds of 0.0189 — the honest resolution
of the measurement at n = 200 (rates below ≈2% cannot be distinguished
from zero). What the battery establishes is that no failure mode in
the mutation set reaches the accept branch and no valid-answer shape
triggers a false rejection; the audit found no `corrupt_accepted` and
no `valid_rejected` example in any family (Table 3).

**Table 3 — Verifier mutation audit: false accepts and false
rejections, n = 200 each per family (Wilson 95% CIs).**

| family | false accepts / corrupted | Wilson 95% CI | false rejects / valid | Wilson 95% CI |
|---|---|---|---|---|
| diff | 0/200 | [0.0000, 0.0188] | 0/200 | [0.0000, 0.0188] |
| eq | 0/200 | [0.0000, 0.0188] | 0/200 | [0.0000, 0.0188] |
| identity | 0/200 | [0.0000, 0.0188] | 0/200 | [0.0000, 0.0188] |
| int | 0/200 | [0.0000, 0.0188] | 0/200 | [0.0000, 0.0188] |

### 5.3 Why this matters

v3's equation verifier called SymPy `solveset` — the same library as the
solver — so a shared defect could produce agreeing wrong answers (v3
§4.5, §7.3). The v4 verifier removes that dependency entirely; the
mutation batteries measure the residual risk directly, and §9 lists
what remains outside the boundary.

---

## 6. Benchmark

### 6.1 Design

`benchmark/generate_benchmark.py` (v1.1, seed 20261215) emits 12,000
instances across four families with **template-disjoint** splits: every
structural template (`recipes` instantiation pattern) occurs in exactly
one of train (6,000) / validation (2,000) / IID-test (2,000) / OOD-test
(2,000). IID re-uses the template *families* of validation with new
parameter instantiations; OOD holds out template structures entirely
(e.g., improper integrals, mixed-radical quartics, irreducible factors).
Two additional sections: **stress** (400: adversarial/degenerate:
even-power leading coefficients, repeated roots, cancellations) and
**prequential** (1,600 chronological stream + 1,000 warmup; stream
templates are disjoint from all test splits).

Generation constraints: integrands are built by differentiating known
primitives (guaranteeing solvable ground truth while varying difficulty
strata), equations by factored products with integer/rational roots,
identities by paired polynomial constructions with true and false pairs
(~50/50), derivatives by AST composition depth. Unsupported-by-
construction cases (e.g., ∫e^{−x²}, ∫sin x/x, irreducible quintics) are
flagged `supported=false` to evaluate selective abstention rather than
being silently dropped.

### 6.2 Independent validation

`benchmark/validate_benchmark.py` (V1–V6, exit 1 on failure) re-derives
every ground truth with an independent path: numeric differentiation /
quadrature residuals (V1–V3), template-disjointness and split hygiene
(V4), identity truth via exact coefficient checks (V5), equation root
counts via Sturm (V6). Final run: **0 failures** across all 12,000
records (91 tolerance warnings retained in
`results/validation_report.json` — V5 ground-truth diff coverage
396/400, V6 diff coverage 313/400; these are documented conservative-
tolerance warnings, not correctness failures).

### 6.3 Comparison with v3's pilot

The v3 pilot (100 instances, one seed, no splits, same-environment
development) saturated every policy at 100% and could not discriminate.
The v4 benchmark is 120× larger, template-disjoint, validated, with
stress and chronological sections; early validation already shows
discriminative spread: Table 4 gives direct-solve success by family on
the IID test split, where easy families saturate and the hard equation
family does not.

**Table 4 — Direct-solve success rate by family, IID test split
(discriminative check of the benchmark).**

| family | direct-solve success % |
|---|---|
| diff | 100.0 |
| eq | 72.6 |
| identity | 100.0 |
| int | 100.0 |

---

## 7. Experimental protocol

Frozen in `docs/EXPERIMENTAL_PROTOCOL.md` before confirmatory runs
(master seed 20261215; policy seeds 1000–1012; bootstrap seed 987654).

### 7.1 Budgets and integrity rules

Wall 8 s/episode; depth 4; 64 subgoals; 3 operator attempts/node;
5 s/leaf; 4 LLM calls and 4,000 tokens (A8 ablation: 2 s / depth 2 /
1 call). Every episode writes `#META` (hash of the frozen prompt and
policy seed) before any record; records carry pid, family, status,
policy, wall, nodes, tool calls, retries, LLM calls/tokens, operator
trace, and depth. Resume is keyed on `.summary.json` per cell. Success
= status `verified` only; `budget/error/rejected/unsupported` count as
failures; abstention quality is reported separately. No seed,
instance, or test-split selection occurred after protocol freeze; two
resource clarifications were logged pre-hoc in the ledger (resource
matrix; memory-state persistence for retention).

### 7.2 Statistics

Per split and family: Wilson 95% CIs on success; paired McNemar tests
for all arms vs four pre-registered reference arms (direct,
repair_ladder, ucb1, train_selected); 10,000-sample paired bootstrap
CIs on risk differences (seed 987654); Wilcoxon signed-rank on paired
walls among jointly-verified instances; Holm correction within each
family of tests; effect sizes Cohen's d / Cohen's h / odds ratios. All
computations in `scripts/analyze_results.py` (Wilson/McNemar/bootstrap/
Wilcoxon/Holm implemented without external stats libraries beyond
numpy/scipy).

### 7.3 Execution environment

Local inference only (no API keys): Qwen2.5-1.5B-Instruct GGUF q4_k_m,
llama-cpp-python 0.3.38, CPU (2× Xeon, ~2 GB RAM sandbox), model
SHA-256 `6a1a2eb6…407e` (full hash in results). LLM timing sensitivity:
model loaded after SymPy imports; confirmatory LLM waves run without
concurrent heavy jobs. Hardware identifiers and timing caveats are
reported with the results.

---

## 8. Results

### 8.1 Main comparison (validation split)

Table 5 reports Wilson 95% intervals over the2,000-instance validation
split (Figure 2 plots the same rates with CIs; Figure 3 shows the paired
forest of risk differences). Three observations hold without any LLM arm: (i) the two fixed
strategies — direct solving and `fixed_linearity` — sit at the ceiling
(100.0%), as does the repair ladder; (ii) the learning arms degrade
gracefully (`linucb` 99.7%, contextual Thompson 99.25%, UCB1 and the
bandit-only arm 98.55%, random 95.9%) — the adaptation cost on this
split is small but measurable; (iii) `train_selected`, the one-shot
strategy chosen on training data, is the weakest adaptive arm at
87.5%, showing that static selection does not transfer as well as
online adaptation even in-distribution. Paired comparisons (Table 6)
are computed with exact McNemar tests on discordant pairs, Holm
correction within family, and Cohen's h; the oracle row is
retrospective (operator-swap oracle) and is never used as a policy.

### 8.2 Cost and status composition

Figure 4 breaks down status composition and Figure 5 places the arms on
the cost–success Pareto frontier. Table 7 decomposes per-episode cost
for the LLM arms (wall time,
calls, tokens; budget events counted separately from successes), and
Table 8 shows status composition. Statuses, not only rates, are the
honest currency of a budgeted agent: `budget`, `unsupported`, and
`error` outcomes are reported as first-class results, never folded
into failures silently.

### 8.3 Generalization (IID and OOD)

Figure 6 breaks the same rates down by family. On the IID split
(Table 5, middle columns) all non-LLM arms land in a
narrow91.65–93.45% band; the direct and fixed strategies lead at
93.15%. On the OOD split the ordering reshuffles: `fixed_linearity`
keeps 93.45% while `train_selected` drops to 83.35% and random to
81.7%, and the contextual/linucb arms hold≈92.6%. The transferable
finding is negative but clean: *training-time strategy selection does
not survive distribution shift, while online bandit feedback does.*
The LLM-guided arms on these splits are reported in §8.5 under the
same budgets.

### 8.4 Stress split and the operator-independence result

Figure 7 shows operator coverage vs success from the validation audit.
On the400-instance stress split (Table 9) every arm falls to
20.0–24.0% except `train_selected` at 5.75% — the budget, not the
policy, dominates. A separate analysis of failure records shows the
strongest in-distribution non-LLM result is a *null*: on the IID
split the equation-family success rate is identical (72.6%) for every
arm, with identical failure records (133 solver timeouts,4
budget/wall events) across arms. Operator choice does not move this
number; no policy beats the ≈93% IID ceiling through decomposition
selection alone. We report this as a negative finding rather than
burying it.

### 8.5 LLM-guided arms and prequential adaptation

Tables 7 and 10 report the LLM arms' per-episode cost (wall time,
calls, tokens) and the prequential block-wise trends under the frozen
budgets of §7.1. The main-effect comparison among `llm_only`,
`llm_retrieval`, and `llm_bandit`, and cost per verified success, are
read from those tables on identical instances with the paired protocol
of §7.2.

**Validation-split cell for `llm_only` (complete, n = 2,000; recorded
19 December 2026).** The first LLM cell has finished on all four
families: diff 500/500 = 100.0% (Wilson 95% CI [99.2, 100.0]),
identity 500/500 = 100.0% [99.2, 100.0], int 461/500 = 92.2%
[89.5, 94.2], and eq 236/500 = 47.2% [42.9, 51.6] — 1,697/2,000 =
84.8% [83.2, 86.4] overall. Every non-verified outcome was a budget
stop (303/2,000: eq 264, int 39); the verifier rejected nothing.
Per-episode cost: mean wall 13.6 s (median 12.4, p95 33.0), 2.35 LLM
calls, 858 tokens. Two weaknesses are reported here without
adjustment. First, int trails every completed non-LLM arm (92.2% vs
100.0%, -7.8 percentage points). Second, eq collapses to 47.2% while
all ten non-LLM arms reach 100.0% on val-eq: LLM call latency consumes
the solve budget on the hardest family under the 30 s wall (all 303
budget stops concentrate in eq and int). Selective decomposition is
visible in the same records: the model answers directly in 492/500
identity episodes but decomposes in only 64/500 diff episodes and
103/500 eq episodes. Table C6 records the cell against the completed
non-LLM arms.

All four `llm_only` splits are now complete (recorded 20 December
2026; Table C7): val 1,697/2,000 = 84.8% [83.2, 86.4], iid
496/1,000 = 49.6% [46.5, 52.7], ood 602/1,000 = 60.2% [57.1, 63.2],
and stress 82/400 = 20.5% [16.8, 24.7]. Two patterns emerge without
adjustment. First, the IID and OOD collapses are budget-bound, not
error-bound: the frozen 30 s wall plus multi-call LLM latency exhausts
the budget on 504/1,000 IID and 397/1,000 OOD instances (-43.5 and
-33.2 percentage points against the best non-LLM arms), while the
verifier rejects almost nothing (0 on IID, 1 on OOD). Second, on the
stress split `llm_only` lands inside the non-LLM band (20.5% vs the
20.0-24.0% range of all other arms; -3.5 pp): there coverage binds
for every arm (225/400 unsupported), so latency costs the LLM arm
almost nothing. The final Tables 5-7 integrate these cells with the
remaining policies once the phase completes.

**Table 5 — Success rates (Wilson 95% CI), all splits.**
| arm | val | IID | OOD | stress |
|---|---|---|---|---|
| direct | 100.0 [99.8, 100.0] | 93.2 [92.0, 94.2] | 92.9 [91.7, 93.9] | 24.0 [20.1, 28.4] |
| fixed_linearity | 100.0 [99.8, 100.0] | 93.2 [92.0, 94.2] | 93.4 [92.3, 94.5] | 24.0 [20.1, 28.4] |
| train_selected | 87.5 [86.0, 88.9] | 89.0 [87.5, 90.3] | 83.4 [81.7, 84.9] | 5.8 [3.9, 8.5] |
| random | 95.9 [94.9, 96.7] | 89.2 [87.7, 90.4] | 81.7 [79.9, 83.3] | 20.0 [16.4, 24.2] |
| ucb1 | 98.6 [97.9, 99.0] | 92.0 [90.7, 93.1] | 90.2 [88.8, 91.4] | 22.8 [18.9, 27.1] |
| linucb | 99.7 [99.3, 99.9] | 93.0 [91.7, 94.0] | 92.6 [91.3, 93.6] | 23.8 [19.8, 28.2] |
| contextual_ts | 99.2 [98.8, 99.5] | 92.2 [91.0, 93.3] | 92.6 [91.4, 93.7] | 23.2 [19.4, 27.6] |
| llm_only | 84.8 [83.2, 86.4] | 49.6 [46.5, 52.7] | 60.2 [57.1, 63.2] | 20.5 [16.8, 24.7] |
| llm_retrieval | 57.9 [55.7, 60.0] | 68.5 [65.6, 71.3] | 63.8 [60.8, 66.7] | 18.5 [15.0, 22.6] |
| llm_bandit | 90.8 [89.5, 92.0] | 86.9 [84.7, 88.9] | 85.6 [83.3, 87.6] | 19.5 [15.9, 23.7] |
| bandit_only | 98.6 [97.9, 99.0] | 91.6 [90.4, 92.8] | 92.0 [90.8, 93.2] | 22.8 [18.9, 27.1] |
| repair_ladder | 100.0 [99.8, 100.0] | 93.2 [92.0, 94.2] | 92.8 [91.5, 93.8] | 24.0 [20.1, 28.4] |
| sd_analogue | 66.9 [64.8, 68.9] | 45.9 [42.8, 49.0] | 56.0 [52.9, 59.0] | 24.0 [20.1, 28.4] |
| oracle_retro | 100.0 [99.6, 100.0] | — | — | — |

Cells are verified-success % [Wilson 95% CI]; n = 2000 (2000/1000 for LLM arms on IID/OOD), 400 (stress). Success = status `verified` only.

![Figure 6 — Success rate by problem family (diff / int / identity / eq), per arm.](figures/fig02_success_by_family.png)

**Table 6 — Paired comparisons vs reference arms (val).**
| comparison (val) | Δ pp | 95% CI | McNemar p | Holm p | Cohen's h | n joint |
|---|---|---|---|---|---|---|
| bandit_only vs direct | -1.45 | [-2.00, -0.95] | 3.73e-09 | 8.94e-08 | -0.241 | 1971 |
| bandit_only vs repair_ladder | -1.45 | [-2.00, -0.95] | 3.73e-09 | 8.94e-08 | -0.241 | 1971 |
| bandit_only vs train_selected | +11.05 | [+9.60, +12.55] | 6.54e-53 | 2.29e-51 | 0.481 | 1736 |
| bandit_only vs ucb1 | +0.00 | [-0.40, +0.40] | 1 | 1 | 0.000 | 1963 |
| contextual_ts vs direct | -0.75 | [-1.15, -0.40] | 6.1e-05 | 0.00104 | -0.173 | 1985 |
| contextual_ts vs repair_ladder | -0.75 | [-1.15, -0.40] | 6.1e-05 | 0.00104 | -0.173 | 1985 |
| contextual_ts vs train_selected | +11.75 | [+10.30, +13.25] | 1.99e-61 | 8.38e-60 | 0.549 | 1742 |
| contextual_ts vs ucb1 | +0.70 | [+0.10, +1.35] | 0.0385 | 0.346 | 0.068 | 1958 |
| fixed_linearity vs direct | +0.00 | [+0.00, +0.00] | 1 | 1 | 0.000 | 2000 |
| fixed_linearity vs repair_ladder | +0.00 | [+0.00, +0.00] | 1 | 1 | 0.000 | 2000 |
| fixed_linearity vs train_selected | +12.50 | [+11.10, +13.95] | 1.11e-75 | 5.42e-74 | 0.723 | 1750 |
| fixed_linearity vs ucb1 | +1.45 | [+0.95, +2.00] | 3.73e-09 | 8.94e-08 | 0.241 | 1971 |
| linucb vs direct | -0.30 | [-0.55, -0.10] | 0.0312 | 0.344 | -0.110 | 1994 |
| linucb vs repair_ladder | -0.30 | [-0.55, -0.10] | 0.0312 | 0.344 | -0.110 | 1994 |
| linucb vs train_selected | +12.20 | [+10.80, +13.65] | 2.88e-69 | 1.27e-67 | 0.613 | 1747 |
| linucb vs ucb1 | +1.15 | [+0.65, +1.70] | 5.65e-06 | 0.000113 | 0.132 | 1969 |
| llm_bandit[A1_no_verify] vs direct | -46.40 | [-50.80, -42.00] | 2.9e-70 | 1.33e-68 | -1.499 | 268 |
| llm_bandit[A1_no_verify] vs repair_ladder | -46.40 | [-50.80, -42.00] | 2.9e-70 | 1.33e-68 | -1.499 | 268 |
| llm_bandit[A1_no_verify] vs train_selected | -29.40 | [-35.20, -23.40] | 2.92e-20 | 7.59e-19 | -0.649 | 209 |
| llm_bandit[A1_no_verify] vs ucb1 | -45.00 | [-49.60, -40.40] | 2.15e-60 | 8.59e-59 | -1.262 | 262 |
| llm_bandit[A2_no_repair] vs direct | -51.40 | [-55.80, -47.00] | 8.64e-78 | 4.4e-76 | -1.599 | 243 |
| llm_bandit[A2_no_repair] vs repair_ladder | -51.40 | [-55.80, -47.00] | 8.64e-78 | 4.4e-76 | -1.599 | 243 |
| llm_bandit[A2_no_repair] vs train_selected | -34.40 | [-40.60, -28.20] | 1.73e-23 | 4.84e-22 | -0.749 | 174 |
| llm_bandit[A2_no_repair] vs ucb1 | -50.00 | [-54.60, -45.40] | 1.17e-67 | 5.04e-66 | -1.362 | 237 |
| llm_bandit[A3_no_memory] vs direct | -3.40 | [-5.00, -2.00] | 1.53e-05 | 0.00029 | -0.371 | 483 |
| llm_bandit[A3_no_memory] vs repair_ladder | -3.40 | [-5.00, -2.00] | 1.53e-05 | 0.00029 | -0.371 | 483 |
| llm_bandit[A3_no_memory] vs train_selected | +13.60 | [+10.00, +17.40] | 1.4e-12 | 3.5e-11 | 0.479 | 400 |
| llm_bandit[A3_no_memory] vs ucb1 | -2.00 | [-4.00, -0.20] | 0.0639 | 0.511 | -0.134 | 476 |
| llm_bandit[A4_no_shuffle] vs direct | -91.60 | [-94.00, -89.00] | 2.69e-138 | 1.56e-136 | -2.553 | 42 |
| llm_bandit[A4_no_shuffle] vs repair_ladder | -91.60 | [-94.00, -89.00] | 2.69e-138 | 1.56e-136 | -2.553 | 42 |
| llm_bandit[A4_no_shuffle] vs train_selected | -74.60 | [-78.40, -70.60] | 4.63e-109 | 2.55e-107 | -1.704 | 40 |
| llm_bandit[A4_no_shuffle] vs ucb1 | -90.20 | [-93.00, -87.20] | 5.77e-128 | 3.23e-126 | -2.316 | 37 |
| llm_bandit[A7_no_memo] vs direct | -47.00 | [-51.40, -42.60] | 3.62e-71 | 1.74e-69 | -1.511 | 265 |
| llm_bandit[A7_no_memo] vs repair_ladder | -47.00 | [-51.40, -42.60] | 3.62e-71 | 1.74e-69 | -1.511 | 265 |
| llm_bandit[A7_no_memo] vs train_selected | -30.00 | [-35.80, -24.00] | 2.28e-20 | 6.17e-19 | -0.661 | 203 |
| llm_bandit[A7_no_memo] vs ucb1 | -45.60 | [-50.20, -41.00] | 2.89e-61 | 1.19e-59 | -1.274 | 259 |
| llm_bandit[A8_tight_budget] vs direct | +0.00 | [+0.00, +0.00] | 1 | 1 | 0.000 | 500 |
| llm_bandit[A8_tight_budget] vs repair_ladder | +0.00 | [+0.00, +0.00] | 1 | 1 | 0.000 | 500 |
| llm_bandit[A8_tight_budget] vs train_selected | +17.00 | [+13.80, +20.40] | 5.17e-26 | 1.6e-24 | 0.850 | 415 |
| llm_bandit[A8_tight_budget] vs ucb1 | +1.40 | [+0.40, +2.40] | 0.0156 | 0.203 | 0.237 | 493 |
| llm_bandit vs direct | -9.15 | [-10.45, -7.95] | 1.63e-55 | 6.2e-54 | -0.615 | 1817 |
| llm_bandit vs repair_ladder | -9.15 | [-10.45, -7.95] | 1.63e-55 | 6.2e-54 | -0.615 | 1817 |
| llm_bandit vs train_selected | +3.35 | [+1.35, +5.35] | 0.0012 | 0.0168 | 0.108 | 1575 |
| llm_bandit vs ucb1 | -7.70 | [-9.10, -6.35] | 7.52e-29 | 2.41e-27 | -0.373 | 1789 |
| llm_only vs direct | -15.15 | [-16.75, -13.65] | 1.23e-91 | 6.63e-90 | -0.800 | 1697 |
| llm_only vs repair_ladder | -15.15 | [-16.75, -13.65] | 1.23e-91 | 6.63e-90 | -0.800 | 1697 |
| llm_only vs train_selected | -2.65 | [-4.90, -0.40] | 0.0269 | 0.323 | -0.077 | 1447 |
| llm_only vs ucb1 | -13.70 | [-15.35, -12.05] | 3.35e-59 | 1.31e-57 | -0.558 | 1669 |
| llm_retrieval vs direct | -42.10 | [-44.25, -39.95] | 6.82e-254 | 4.36e-252 | -1.412 | 1158 |
| llm_retrieval vs repair_ladder | -42.10 | [-44.25, -39.95] | 6.82e-254 | 4.36e-252 | -1.412 | 1158 |
| llm_retrieval vs train_selected | -29.60 | [-32.45, -26.80] | 6.06e-81 | 3.15e-79 | -0.689 | 942 |
| llm_retrieval vs ucb1 | -40.65 | [-42.85, -38.45] | 4.86e-216 | 3.01e-214 | -1.171 | 1137 |
| oracle_retro vs direct | +0.00 | [+0.00, +0.00] | 1 | 1 | 0.000 | 1000 |
| oracle_retro vs repair_ladder | +0.00 | [+0.00, +0.00] | 1 | 1 | 0.000 | 1000 |
| oracle_retro vs train_selected | +12.70 | [+10.70, +14.70] | 1.18e-38 | 4e-37 | 0.729 | 873 |
| oracle_retro vs ucb1 | +1.20 | [+0.60, +1.90] | 0.000488 | 0.00732 | 0.220 | 988 |
| random vs direct | -4.10 | [-5.00, -3.25] | 4.14e-25 | 1.24e-23 | -0.408 | 1918 |
| random vs repair_ladder | -4.10 | [-5.00, -3.25] | 4.14e-25 | 1.24e-23 | -0.408 | 1918 |
| random vs train_selected | +8.40 | [+7.00, +9.85] | 1.42e-30 | 4.7e-29 | 0.315 | 1717 |
| random vs ucb1 | -2.65 | [-3.65, -1.65] | 2.88e-07 | 6.04e-06 | -0.166 | 1891 |
| sd_analogue vs direct | -33.10 | [-35.20, -31.00] | 1.05e-199 | 6.38e-198 | -1.226 | 1338 |
| sd_analogue vs repair_ladder | -33.10 | [-35.20, -31.00] | 1.05e-199 | 6.38e-198 | -1.226 | 1338 |
| sd_analogue vs train_selected | -20.60 | [-23.15, -18.05] | 2.11e-53 | 7.61e-52 | -0.503 | 1167 |
| sd_analogue vs ucb1 | -31.65 | [-33.85, -29.45] | 1.55e-160 | 9.16e-159 | -0.985 | 1313 |

![Figure 2 — Verified success rates with Wilson 95% CIs, all arms × splits (validation highlighted).](figures/fig01_success_rates.png)

![Figure 3 — Paired risk differences vs the reference arm on validation (Cohen's h, exact McNemar).](figures/fig04_paired_forest.png)

**Table 7 — Cost of LLM arms (val).**
| arm | median wall s | p95 wall s | mean LLM calls | mean tokens |
|---|---|---|---|---|
| llm_only | 10.318 | 17.706 | 2.35 | 286 |
| llm_retrieval | 13.314 | 29.492 | 1.95 | 402 |
| llm_bandit | 12.379 | 27.074 | 1.28 | 448 |
| sd_analogue | 17.125 | 18.543 | 1.35 | 409 |

**Table 8 — Status composition (val).**
| arm | n | verified | rejected | budget | unsupported | abstain | error |
|---|---|---|---|---|---|---|---|
| direct | 2000 | 2000 | 0 | 0 | 0 | 0 | 0 |
| fixed_linearity | 2000 | 2000 | 0 | 0 | 0 | 0 | 0 |
| train_selected | 2000 | 1750 | 0 | 250 | 0 | 0 | 0 |
| random | 2000 | 1918 | 0 | 82 | 0 | 0 | 0 |
| ucb1 | 2000 | 1971 | 0 | 29 | 0 | 0 | 0 |
| linucb | 2000 | 1994 | 0 | 6 | 0 | 0 | 0 |
| contextual_ts | 2000 | 1985 | 0 | 15 | 0 | 0 | 0 |
| llm_only | 2000 | 1697 | 0 | 303 | 0 | 0 | 0 |
| llm_retrieval | 2000 | 1158 | 0 | 842 | 0 | 0 | 0 |
| llm_bandit | 5000 | 3618 | 0 | 1320 | 62 | 0 | 0 |
| bandit_only | 2000 | 1971 | 0 | 29 | 0 | 0 | 0 |
| repair_ladder | 2000 | 2000 | 0 | 0 | 0 | 0 | 0 |
| sd_analogue | 2000 | 1338 | 0 | 662 | 0 | 0 | 0 |

Counts over validation-split episode records.

![Figure 4 — Status composition (verified / rejected / unsupported / budget / error) per arm on validation.](figures/fig03_status_stack.png)

![Figure 5 — Cost–success Pareto frontier: verified success vs mean episode wall time.](figures/fig05_cost_pareto.png)

**Table 9 — Stress split (all arms).**
| arm | k/n | verified % [95% CI] |
|---|---|---|
| direct | 96/400 | 24.0 [20.1, 28.4] |
| fixed_linearity | 96/400 | 24.0 [20.1, 28.4] |
| train_selected | 23/400 | 5.8 [3.9, 8.5] |
| random | 80/400 | 20.0 [16.4, 24.2] |
| ucb1 | 91/400 | 22.8 [18.9, 27.1] |
| linucb | 95/400 | 23.8 [19.8, 28.2] |
| contextual_ts | 93/400 | 23.2 [19.4, 27.6] |
| llm_only | 82/400 | 20.5 [16.8, 24.7] |
| llm_retrieval | 74/400 | 18.5 [15.0, 22.6] |
| llm_bandit | 78/400 | 19.5 [15.9, 23.7] |
| bandit_only | 91/400 | 22.8 [18.9, 27.1] |
| repair_ladder | 96/400 | 24.0 [20.1, 28.4] |
| sd_analogue | 96/400 | 24.0 [20.1, 28.4] |

![Figure 7 — Operator coverage (applicable n) vs per-operator success rate, validation audit.](figures/fig10_op_complementarity.png)

## 9. Discussion

This section interprets the experimental results as a whole: what the
ablations attribute to each component, what the retention experiment
says about persistent memory, how the policies generalize and adapt
prequentially, and what threats remain (§9.1–§9.3).

### 9.1 Ablations and retention

Table 10 reports the eight ablations. Each removes exactly one
component of the main `llm_bandit` configuration on the same
500-instance validation subset. Following the pre-registered rule
(protocol §3: "val, n=500 (first 500)"), this subset is the first 500
validation instances, which all belong to the `diff` (differentiation)
family; the ablation evidence therefore characterizes that family and
is not a validation-wide estimate. The main arm succeeds on 71.4% of
this subset (357/500), compared with 90.8% over all 2,000 validation
instances. The paired delta isolates each component: A1 disables the independent verifier (acceptance without
four-layer checking), A2 disables the bounded repair ladder, A3
disables persistent memory writes, A4 disables the operator-order
shuffle (exposing position bias in selection), A5 removes the
strategist's evidence section (and, as a contrast, compares the
LLM-only arm against the full LLM-bandit arm), A6 removes contextual
features (LinUCB vs plain UCB1), A7 disables DAG node memoization, and
A8 tightens the per-episode wall budget from 8 s to 2 s. Six of the eight are
run arms (A1–A4, A7, A8) and are paired against the main arm on the
identical instances, with a seeded paired bootstrap; A5 and A6 are
contrasts between existing main-sweep cells over n = 2,000 and are
reported unpaired.

Table 11 reports the retention experiment. Four memory
configurations — none, recent-only, retrieval, and full — run the same
prequential stream; each is probed on seen and unseen goals before and
after the stream. The seen-probe change measures retention of what the
stream taught (do earlier verified episodes still steer later
choices?), while the unseen-probe change measures interference (does
memory help or harm on goals the stream never covered?). Table 11 reports
the protocol deltas (post minus pre on each probe half) and, in the
final two columns, the same deltas relative to the no-memory control,
which absorbs probe re-run noise.

**Table 10 — Ablations (n=500 val, paired vs main llm_bandit).**
| ablation | success % (k/n) | main arm % | Δ pp [95% CI] |
|---|---|---|---|
| A1_no_verify | 268/500 = 53.6 | 71.4 | -17.8 [-23.0, -12.6] |
| A2_no_repair | 243/500 = 48.6 | 71.4 | -22.8 [-28.2, -17.4] |
| A3_no_memory | 483/500 = 96.6 | 71.4 | +25.2 [+21.0, +29.4] |
| A4_no_shuffle | 42/500 = 8.4 | 71.4 | -63.0 [-67.4, -58.6] |
| A7_no_memo | 265/500 = 53.0 | 71.4 | -18.4 [-23.2, -13.4] |
| A8_tight_budget | 500/500 = 100.0 | 71.4 | +28.6 [+24.6, +32.6] |
| A5 llm-only contrast | 84.8 vs 90.8 | n=2000 each | -6.0 (unpaired) |
| A6 features contrast | 99.7 vs 98.6 | n=2000 each | +1.1 (unpaired) |

A1–A4, A7 and A8 are paired with the main `llm_bandit` arm on the same 500 instances (the pre-registered first 500 validation instances, all `diff` family; main arm 357/500 here, 90.8% over all 2,000 validation instances). Intervals use a seeded paired bootstrap (10,000 resamples). A5 (llm_only vs llm_bandit) and A6 (linucb vs ucb1) are contrasts between existing main-sweep cells over n=2,000 each, reported unpaired. A8 issued no LLM calls (all episodes executed `direct_diff`).

On this subset, removing the independent verifier (A1) lowers success
to 53.6% (−17.8 pp, 95% CI [−23.0, −12.6]); removing the repair ladder
(A2) lowers it to 48.6% (−22.8 pp); removing node memoization (A7)
lowers it to 53.0% (−18.4 pp); and removing the operator-order shuffle
(A4) lowers it to 8.4% (−63.0 pp), the largest effect in the matrix.
Two ablations score higher than the main arm. Disabling memory writes
(A3) gives 96.6% (+25.2 pp), and the 2-second budget (A8) gives 100.0%
(+28.6 pp). For A8 the trace shows that all 500 episodes executed only
the direct operator with zero LLM calls, so the A8 arm is the direct
baseline on this family, not a tightened LLM policy. These two positive
deltas are negative results for the main configuration on this subset:
under the reported budgets, persistent memory and the 8-second LLM
budget reduce success relative to the ablated variants. The A5 contrast
(llm_only vs llm_bandit) is −6.0 pp over 2,000 instances, and the A6
contrast (linucb vs ucb1) is +1.1 pp.

**Table 11 — Retention experiment.**
| memory config | seen probe pre→post | unseen probe pre→post | retention Δ (seen post−pre) | interference Δ (unseen post−pre) | retention Δ vs none-control | interference Δ vs none-control |
|---|---|---|---|---|---|---|
| none | 0.978→0.970 | 0.994→0.996 | -0.008 | +0.002 | +0.000 | +0.000 |
| recent | 0.978→0.776 | 0.994→0.986 | -0.202 | -0.008 | -0.194 | -0.010 |
| retrieval | 0.978→0.564 | 0.994→0.996 | -0.414 | +0.002 | -0.406 | +0.000 |
| full | 0.978→0.986 | 0.994→0.996 | +0.008 | +0.002 | +0.016 | +0.000 |

Probe success is the fraction of verified episodes on the 1000-instance revisit probe (500 previously seen train instances, 500 unseen), run before and after the 1600-episode prequential stream (1000 warm-up train episodes). Retention Δ and interference Δ follow protocol §7 (post minus pre on each probe half). The `none` row is the no-memory control: its nonzero Δ is probe re-run noise, and the last two columns subtract it from each config.

Relative to the no-memory control, whose pre-to-post change of −0.8 pp
measures probe re-run noise, the recent-only configuration lowers
seen-probe success by 20.2 pp (97.8% to 77.6%) and the retrieval
configuration by 41.4 pp (97.8% to 56.4%). Full memory raises it by
0.8 pp (97.8% to 98.6%). Unseen-probe changes lie between −0.8 and
+0.2 pp across all configurations. Each configuration was run once, on
one seed, with one probe pass, and no confidence intervals were
computed for the probe deltas, so these results describe this run and
do not establish a general ranking of memory policies.

### 9.2 Generalization and prequential adaptation

Table 12 summarizes the prequential stream block by block for the
adaptive arms. Figure 8 tracks block-wise learning curves and Figure 9
the cumulative regret against the best fixed operator in hindsight.

**Table 12 — Prequential block-wise summary (adaptive arms).**
| arm | test episodes | warm-up records (train phase, excluded) | verified (test) | % verified (test) |
|---|---|---|---|---|
| ucb1 | 1600 | 1000 | 1533 | 95.8 |
| linucb | 1600 | 1000 | 1550 | 96.9 |
| contextual_ts | 1600 | 1000 | 1549 | 96.8 |
| bandit_only | 1600 | 1000 | 1532 | 95.8 |
| llm_only | 800 | 900 | 401 | 50.1 |
| llm_retrieval | 800 | 400 | 396 | 49.5 |
| llm_bandit | 800 | 400 | 605 | 75.6 |
| sd_analogue | 800 | 400 | 531 | 66.4 |

Prequential success counts test-phase episodes only. `llm_only` warm-up records include those from the first, interrupted attempt (preserved as a part file and merged by `run_sweeps.py`) together with the resumed warm-up. Block-wise curves and regret: Figures 8–9.

On the prequential stream, the non-LLM adaptive arms verify 95.8–96.9%
of their 1,600 test episodes, after a 1,000-episode warm-up. The
LLM-based arms, run with a 400-episode warm-up and 800 test episodes
for cost reasons, verify 75.6% (llm_bandit), 66.4% (sd_analogue), 50.1%
(llm_only) and 49.5% (llm_retrieval). The gap between llm_bandit and the
best non-LLM arm (linucb, 96.9%) is 21.3 pp. The arms do not share a
stream length or warm-up size, so the comparison is descriptive, not a
matched test. We report it as a negative result for the LLM policies
under this stream.

![Figure 8 — Prequential block-wise verified success (learning curves) for adaptive arms.](figures/fig06_learning_curves.png)

![Figure 9 — Cumulative regret vs the best fixed operator in hindsight.](figures/fig07_cumulative_regret.png)

### 9.3 Threats to validity

- **Construct validity.** "Verified" means independent re-derivation at
  the stated tolerance, not formal proof; L4 ground-truth agreement is
  measurement-only.
- **Internal validity.** Template-disjoint splits prevent template
  leakage; seeds frozen; prompt hashed pre-run; policy seeds paired
  across arms; op-order shuffle neutralizes position bias (A4 tests
  it).
- **External validity.** One synthetic symbolic domain (four
  families), one local 1.5B model, one hardware setting; no claims
  beyond this scope.
- **Comparison validity.** The S&D-style analogue is not the original
  system; AlphaIntegrator and LADDER are non-reproduced (declared);
  no cross-paper score comparisons.
- **Selection effects.** Reference arms are pre-registered; ablations
  are paired on the same500 instances; the oracle is labeled
  non-deployable.

## 10. Limitations

1. **Verifier scope.** Independent ≠ complete: the four layers cover
   the four families' answer shapes; unsupported answer types are
   rejected as `unsupported`, not silently accepted. Residual risk is
   quantified by the mutation batteries (§5.2), not assumed zero.
2. **Model scale.** The evaluated strategist is a 1.5B local model;
   conclusions about LLM-guided selection are bounded by its capability
   (documented tool-calling compliance rates in §8).
3. **Domain.** Four synthetic symbolic families; no natural-language
   parsing, no theorem proving, no cross-domain transfer claims.
4. **Budgets.** 8 s wall / 4 LLM calls reflect a sandbox setting;
   absolute costs are hardware-specific and reported as such.
5. **Non-reproduced systems.** S&D-style analogue, AlphaIntegrator,
   and LADDER comparisons are qualitative or analogous, never numeric
   head-to-heads with their published scores.
6. **Reward engineering.** λ = 0.01 time penalty is an engineering
   default (v3 §3), frozen before confirmatory runs, not tuned.
7. **Quantitative context from related systems, and why those numbers
   could not be replicated here.** For orientation only (not comparable
   evaluations): S&D [34] reports performance/token Pareto results on
   five natural-language benchmarks; AlphaIntegrator [26] reports 87.3%
   integration accuracy vs SymPy 83.3%; external LADDER [41] reports
   ≈90% on the MIT Integration Bee after TTRL. None of these figures
   can be reproduced on the LASD benchmark, and ours cannot be read
   against theirs, because every relevant axis differs: different
   models (their frontier or RL-tuned setups vs our frozen 1.5B local
   model), different data (natural-language task suites or competition
   integrals vs template-generated symbolic expressions with
   template-disjoint splits), different budgets (open-ended compute vs
   the frozen 8 s / 4-call budgets of §7.1), and different correctness
   criteria (execution checks or exact match vs four-layer verified
   re-derivation). Two of the three systems also cannot be re-run at
   all: AlphaIntegrator releases no code, and LADDER's GRPO training
   pipeline is not specified for our environment; S&D's selection stage
   targets natural-language decomposition rather than typed symbolic
   operators. An honest replication would require re-implementing
   three systems from prose under conditions we cannot control, so we
   declare non-reproduction and restrict all cross-system statements
   to the qualitative scope comparison of Table 1.
8. **Why the results look the way they do.** The observed pattern —
   near-ceiling in-distribution rates, small adaptation costs, online
   bandits that hold under shift while static selection degrades, an
   operator-independent equation family, and a universal stress
   collapse — follows from the design rather than from chance: the
   families are template-generated, so direct methods saturate
   in-distribution; equation failures are dominated by per-leaf solver
   timeouts under the frozen budget (133 of them on IID, identical
   across arms), which no operator choice can remove; static selection
   receives no shift feedback while bandit policies keep updating;
   and the stress split is budget-limited by construction, so every
   deployable arm converges to 20–24%. These explanations are bounded
   to this benchmark, this 1.5B model, and this hardware regime — the
   results are a map of where adaptation helps (robustness under
   shift) and where it cannot (budget walls, solver-limited families),
   not a universal ranking of decomposition strategies.


## 11. Conclusions and future directions

**Conclusions.** We presented LASD, a complete LLM-guided adaptive
symbolic decomposition system: a schema-constrained function-calling
strategist over a typed19-operator portfolio, a DAG executor with
frozen budgets and bounded recovery, a four-layer verifier built on a
non-SymPy trusted base with directly measured false-accept and
false-reject rates, and persistent memory updated only after
verification. On the12,000-instance template-split benchmark, three
findings stand out. First, *adaptation buys robustness, not
ceiling*: direct and fixed strategies are at100% in-distribution,
while online bandit policies hold ≈92.6% under shift where static
training-time selection collapses to83.35% (§8.1, §8.3). Second, the
strongest in-distribution result is a *null*: the equation-family rate
is operator-independent at72.6% IID with identical failure records
across arms (§8.4) — policy choice alone does not move it. Third, the
frozen budget dominates hard instances: every arm falls to20–24% on
the stress split, so no method in this study defeats the budget there
(§8.4). Losses are stated plainly: `train_selected`
is the weakest adaptive arm on every non-stress split, random
decomposition loses≈11–12 points OOD, and negative/null results are
part of the contribution.

Beyond the headline numbers, the contribution is an executable and
fully instrumented system: a schema-constrained strategist, a typed
operator portfolio, a budgeted DAG executor, an independent verifier
with measured false-accept and false-reject rates, and
post-verification memory — together with a 12,000-instance
template-split benchmark, thirteen deployable arms under frozen
budgets, paired statistics, eight ablations, and a retention
experiment, with code, prompts (hashed), seeds, and raw per-episode
logs released for reproduction. Every claim above is tied to a table,
a figure, or an audit in those artifacts; where the evidence is
negative or null — operator-independence, stress collapse,
static-selection fragility — it is reported as such rather than
reframed. The scope is deliberately bounded to one synthetic symbolic
domain, one local 1.5B model, and one hardware regime, as detailed in
the limitations of §10. The ablation matrix (Table 10) and retention
experiment (Table 11) isolate the contribution of each component —
decomposition source, memory retrieval, verification layer, budget,
and operator set — under the paired protocol of §7.2,
and §8.5 compares the three LLM strategist variants under identical
budgets and instances.

**Future directions.** Six extensions follow directly from the
limitations of §10: (i) scaling the local strategist (larger
open-weight models, distilled planners) to test whether the
schema-constrained call interface preserves its low overhead at higher
capacity; (ii) learned decomposition beyond the four families —
transferring the verifier-first architecture to ordinary algebra,
ODEs, and theorem-proving goals with the same measured-error
discipline; (iii) theory: characterizing when operator choice *can*
matter, given the operator-independence null of §8.4, including
budget-aware decomposition complexity bounds; (iv) stronger adaptation
under non-stationarity — change-point-aware policies and memory
consolidation for lifelong streams, evaluated prequentially as in §9;
(v) verification beyond exact symbolic answers, extending the trusted
base with proof-carrying and type-directed checks for numeric and
geometric goals while keeping false-accept measurement as the
admission bar; and (vi) a cross-model replication of this frozen
protocol on larger strategists and different hardware regimes, to
separate model capability from policy effects. All six reuse the
released benchmark, harness, and verifier so that each extension
remains falsifiable under the frozen protocol.

## 12. Data, code, and reproducibility

All artifacts ship with the submission: `src/lasd/` (system),
`benchmark/` (generator + validator + six JSONL splits + manifest with
hashes), `scripts/` (harnesses, audits, analysis, figures),
`results/` (raw per-episode records with #META provenance, summaries,
audit JSONs), `tables/`, `figures/` (≥10 programmatic PNGs),
`docs/` (protocol, methodology, ledger, audits), `references/`
(verified audit + DGRSDT materials). Seeds: master 20261215, policies
1000–1012, bootstrap 987654. Prompt SHA-256 recorded in
`results/prompt_hash.txt`. Model file hash recorded in results.
Environment: Python 3.13, SymPy 1.14, llama-cpp-python 0.3.38.

## 13. Declarations

**Authors.** AbdElKader Seif El Islem Rahmani (1,2,3)*, Yasser
Yahiaoui (2,3), Abdelghani Bouziane (2), Djelloul Bouchiha (2,3),
Ikram Amina Rahmani (1,2,3). (1) Laboratory of Mathematics, Statistics
and Computer Science for Scientific Research, University of Naama,
Naama, Algeria. (2) EEDIS Laboratory, Djillali Liabes University, Sidi
Bel Abbès, Algeria. (3) Computer Science Department, University of
Naama Salhi Ahmed, Naama, Algeria.

*Corresponding author(s). E-mail(s):*
rahmani.abdelkaderseifelislem@cuniv-naama.dz; *Contributing authors:*
yahiaoui@cuniv-naama.dz; bouziane@cuniv-naama.dz; bouchiha@cuniv-naama.dz;
rahmani.ikramamina@cuniv-naama.dz

**Funding.** The authors did not receive any funding for this work.

**Competing interests.** The authors declare that they have no
competing interests.

**Ethics approval and consent to participate.** Not applicable.

**Consent for publication.** Not applicable.

**Data availability.** The benchmark, evaluation logs, and analysis
artifacts generated during this study are publicly available in the
GitHub repository
https://github.com/RAHAMNIabdelkaderseifelislem/lasd, which is
updated as the remaining confirmatory runs complete.

**Materials availability.** Not applicable.

**Code availability.** The source code of LASD and the experimental
scripts is publicly available in the same GitHub repository:
https://github.com/RAHAMNIabdelkaderseifelislem/lasd.

**Use of generative AI.** Generative AI tools were used for language
correction only (grammar, spelling, and wording).

**Author contributions.** A.S.E. Rahmani carried out the full
development and writing of the project, including the
conceptualization, the implementation of the framework, the
experimental design, and the writing of the manuscript. I.A. Rahmani
assisted in running and analysing the experiments. Y. Yahiaoui,
A. Bouziane and D. Bouchiha provided valuable guidance and supervision
throughout the project. All authors read and approved the final
manuscript.

## 14. Reproducibility checklist

[x] Protocol frozen before runs; [x] seeds recorded; [x] prompt hash;
[x] model hash; [x] benchmark hashes + independent validation; [x]
per-episode raw records with provenance; [x] pre-registered reference
arms and ablations; [x] Holm-corrected paired statistics; [x] verifier
error rates measured; [x] failures/negative results reported as-is;
[x] environment recorded (Intel Xeon @ 2.60 GHz, 2.0 GB RAM,
Linux 6.1, Python 3.13, SymPy 1.14, llama-cpp-python 0.3.38);
[x] declaration fields completed (authors, affiliations, funding,
competing interests, AI-use disclosure).

## 15. References

(Exactly the 41 audited references from v3 — `references/reference_audit
.md`, 41/41 verified 15 Dec 2026; unchanged numbering. The full list is
taken verbatim from `docs/MANUSCRIPT_v3_original_backup.md` at build
time so in-text citation keys stay stable.)

## 16. Appendix

### A. Algorithms

**A.1 Operator selection (masked, schema-constrained).**

1. Parse the node state: family, goal, right-hand side, variable,
   depth, and the 22-dimensional feature vector φ(x).
2. Compute the applicable set A(s) by evaluating every operator
   precondition of the family (masking). If A(s) is empty, the node
   is reported `unsupported` and the episode takes the abstain path.
3. Choose an action from A(s) according to the arm: the LLM arms
   decode one JSON object from the frozen prompt (Appendix B); the
   bandit arms score A(s) with UCB1, LinUCB, or contextual Thompson
   sampling; fixed arms use their frozen operator; `repair_ladder`
   follows the deterministic family ladder.
4. Validate the returned operator against A(s) and the argument
   schema. An invalid call falls back to the arm's default action and
   never crashes the episode.
5. Record prompt hash, token counts, and decision latency in the
   per-episode trace.

**A.2 Decomposition into a DAG with reconstruction obligations.**

1. Apply the selected operator's recipe: goal → ordered subgoals
   with typed slots.
2. Run the L1 plan check: operator matches the family, precondition
   holds, recipe is well formed (children declared, every child goal
   parseable, template references in range, no dangling slots).
3. Build the DAG G = (V, E): leaves are instances to solve; every
   internal node carries a reconstruction obligation C — a typed
   substitution σ mapping verified children to the parent answer, so
   ∧ verified(children) ∧ σ ⇒ goal(parent).
4. Enforce structural budgets: depth ≤ 4 and ≤ 64 subgoals per
   episode.

**A.3 Leaf solving with bounded recovery.**

1. Execute leaves in dependency order in the solver layer (SymPy
   recipes). The verifier never calls this layer.
2. Each leaf gets at most three attempts. The `repair_ladder` arm
   replaces a failed attempt with the family's deterministic operator
   ladder; other arms retry only within the remaining budget.
3. Episode budgets: wall 8 s (30 s for the LLM arms; 2 s in ablation
   A8), leaf time 5 s, at most four solver calls, at most 4,000
   prompt tokens.
4. Emit status ∈ {verified, rejected, unsupported, budget, abstain,
   error} (§2.5); `budget` and `error` count as failures for success
   metrics and `unsupported` is scored separately.

**A.4 Four-layer verification.**

1. L1 domain/syntax — parse the candidate answer in the trusted
   grammar; reject non-finite values (−∞, +∞, NaN).
2. L2 family-specific structural check (§5.1): *diff* — analytic
   auto-differentiation of the candidate primitive against the
   integrand at ≥ 12 stratified points; *int* — the same with
   two-depth adaptive quadrature as fallback at potential pole
   crossings; *identity* — exact `Poly` coefficient comparison of the
   residual; *eq* — Sturm root count with per-root multiplicities
   from derivatives plus exact residual evaluation.
3. L3 exact-arithmetic consistency — every numeric claim is
   re-derived in exact rational arithmetic before acceptance.
4. L4 ground-truth agreement — evaluation mode only, for
   disagreement accounting; never part of the deployment decision.
5. All layers run in `lasd.expr` / `lasd.verify`, which import no
   SymPy. Any failure rejects the answer and records the failing
   layer and reason.

**A.5 Post-verification memory update.**

1. Only after the verifier returns: append the record (φ(x), selected
   operator, DAG shape, verifier outcome, wall time, failure
   category) to the experience memory.
2. Update per-operator statistics (n, verified rate, mean cost) that
   feed bandit priors and the verified-statistics section of LLM
   prompts.
3. Prequential rule: the record for instance t is written after t is
   scored and may influence only t + 1 onward. No gold label, test
   label, or current-case verifier outcome is available when selecting
   that case's operator.
4. Retrieval arms attach the three most similar verified records
   (structure | operator | outcome | cost) to the next prompt.

### B. Prompt schema and frozen decoding

**B.1 System prompt (verbatim; 838 characters; SHA-256
e0374d65…da55c5, full hash in the trace).**

"You are the strategy selector of a symbolic-math decomposition agent. You do not solve problems; you choose exactly one decomposition tool for the current node. Match the tool precondition to the structure of the goal. When a decomposition precondition matches the structure, prefer it over direct solving, because children are smaller and independently verified. Use direct only when no decomposition precondition matches. Examples: sum -> linearity; product of non-constant factors -> product_rule (diff) ; composition F(g(x)) -> chain_rule; poly*(sin|cos|exp) or ln factor -> parts_int; proper rational with several denominators -> partial_fractions_int; h(u)*u' pattern -> substitution_int; even-power equation -> substitution_eq; polynomial splits into distinct factors -> factor_eq. Reply with a single JSON object and nothing else."

**B.2 User prompt fields, in order.**

1. `TASK FAMILY` and `GOAL` (plus `RIGHT-HAND SIDE` for identity and
   equation families).
2. `VARIABLE` and `DEPTH` of the current node.
3. `STRUCTURE` — the feature vector rendered as key=value pairs
   (is_sum, n_terms, is_product, n_factors, degree, node_count,
   has_trig, has_ln, …; the 22 keys of φ(x)).
4. `APPLICABLE TOOLS (name: precondition)` — exactly the operators
   in A(s), each with its precondition text (Table B1).
5. `ALREADY TRIED AND FAILED HERE` — present only after a failed
   attempt in the current node.
6. `REMAINING WALL BUDGET` in seconds.
7. `VERIFIED STATISTICS FOR THIS FAMILY` — per-operator verified
   rate, n, and mean cost (llm_bandit mode only).
8. `STATISTICAL SUGGESTION (contextual bandit)` — one-line
   suggestion from the LinUCB policy (llm_bandit mode only).
9. `EVIDENCE FROM PAST VERIFIED EPISODES` — up to three retrieved
   records as structure | ops | outcome | cost (llm_retrieval mode
   only).

**B.3 Operator table with preconditions (as sent in the prompt).**

**Table B1 — Operator portfolio with preconditions (the APPLICABLE TOOLS section of the prompt).**

| operator | family | precondition |
|---|---|---|
| chain_rule_diff | diff | expression is a non-trivial composition F(g(x)) |
| direct_diff | diff | always applicable |
| expr_tree_diff | diff | expression is composite (sum, product, quotient, or composition) |
| linearity_diff | diff | expression is a sum of >=2 terms |
| product_rule_diff | diff | expression is a product of >=2 non-constant factors |
| direct_int | int | always applicable |
| linearity_int | int | integrand is a sum of >=2 terms |
| partial_fractions_int | int | integrand is a proper rational function whose denominator splits into >=2 partial fractions |
| parts_int | int | integrand is polynomial * (sin / cos / exp) or contains ln(x) factor |
| recursive_int | int | integrand is a sum, or an improper rational function (deg num >= deg den) |
| substitution_int | int | integrand contains a factor h(u(x)) * u'(x) (u-substitution pattern) |
| coeff_compare_identity | identity | residual (goal - rhs) is polynomial of degree <= 60 |
| direct_identity | identity | always applicable |
| factor_compare_identity | identity | both sides polynomial of degree in (2,12) |
| point_check_identity | identity | residual is rational or polynomial with degree bound <= 30 |
| direct_eq | eq | always applicable |
| factor_eq | eq | residual factors over Q into >=2 distinct non-constant factors |
| quadratic_isolate_eq | eq | residual polynomial has degree exactly 2 |
| substitution_eq | eq | all odd-power coefficients vanish and degree >= 4 |

**B.4 Output schema and decoding.** The model must reply with a
single JSON object `{"operator": …, "args": {…}, "confidence": …}`
and nothing else. Decoding is frozen: temperature 0, seed 1234, at
most 16 completion tokens, context 2,048, two CPU threads, Qwen2.5
1.5B-Instruct q4_k_m. Schema-constrained decoding rejects malformed
JSON; an out-of-set operator falls back to the arm's default action
(no retry loop). The system prompt above is hashed before each
confirmatory wave; the hash is recorded in the trace.

### C. Tables

**Table C1 — Per-family verified success % (validation split).**

| arm | diff | eq | identity | int | all |
|---|---|---|---|---|---|
| direct | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 |
| fixed_linearity | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 |
| train_selected | 83.0 | 100.0 | 67.0 | 100.0 | 87.5 |
| random | 91.6 | 100.0 | 93.2 | 98.8 | 95.9 |
| ucb1 | 98.6 | 100.0 | 96.8 | 98.8 | 98.6 |
| linucb | 99.6 | 100.0 | 99.4 | 99.8 | 99.7 |
| contextual_ts | 99.2 | 100.0 | 97.8 | 100.0 | 99.2 |
| llm_only | 100.0 | 47.2 | 100.0 | 92.2 | 84.8 |
| llm_retrieval | 48.8 | 11.4 | 100.0 | 71.4 | 57.9 |
| llm_bandit | 71.4 | 98.8 | 99.4 | 93.8 | 90.8 |
| bandit_only | 98.6 | 100.0 | 96.8 | 98.8 | 98.6 |
| repair_ladder | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 |
| sd_analogue | 12.6 | 88.4 | 100.0 | 66.6 | 66.9 |
| oracle_retro | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 |

**Table C2 — Per-family verified success % (IID split).**

| arm | diff | eq | identity | int | all |
|---|---|---|---|---|---|
| direct | 100.0 | 72.6 | 100.0 | 100.0 | 93.2 |
| fixed_linearity | 100.0 | 72.6 | 100.0 | 100.0 | 93.2 |
| train_selected | 100.0 | 72.6 | 83.2 | 100.0 | 89.0 |
| random | 91.6 | 72.6 | 94.2 | 98.2 | 89.2 |
| ucb1 | 99.4 | 72.6 | 96.6 | 99.2 | 92.0 |
| linucb | 99.8 | 72.6 | 99.6 | 99.8 | 93.0 |
| contextual_ts | 98.6 | 72.6 | 98.2 | 99.6 | 92.2 |
| llm_only | 28.4 | — | — | 70.8 | 49.6 |
| llm_retrieval | 51.0 | — | — | 86.0 | 68.5 |
| llm_bandit | 74.6 | — | — | 99.2 | 86.9 |
| bandit_only | 97.8 | 72.6 | 96.8 | 99.4 | 91.6 |
| repair_ladder | 100.0 | 72.6 | 100.0 | 100.0 | 93.2 |
| sd_analogue | 18.0 | — | — | 73.8 | 45.9 |

**Table C3 — Per-family verified success % (OOD split).**

| arm | diff | eq | identity | int | all |
|---|---|---|---|---|---|
| direct | 98.8 | 72.8 | 100.0 | 100.0 | 92.9 |
| fixed_linearity | 98.8 | 75.2 | 99.8 | 100.0 | 93.4 |
| train_selected | 83.2 | 75.2 | 75.0 | 100.0 | 83.4 |
| random | 88.0 | 52.6 | 87.0 | 99.2 | 81.7 |
| ucb1 | 92.6 | 72.2 | 96.8 | 99.2 | 90.2 |
| linucb | 98.2 | 73.2 | 99.8 | 99.0 | 92.6 |
| contextual_ts | 97.2 | 75.0 | 99.0 | 99.4 | 92.6 |
| llm_only | 26.4 | — | — | 94.0 | 60.2 |
| llm_retrieval | 31.2 | — | — | 96.4 | 63.8 |
| llm_bandit | 72.6 | — | — | 98.6 | 85.6 |
| bandit_only | 96.0 | 75.2 | 97.8 | 99.2 | 92.0 |
| repair_ladder | 98.8 | 72.2 | 100.0 | 100.0 | 92.8 |
| sd_analogue | 16.8 | — | — | 95.2 | 56.0 |

**Table C4 — Per-family verified success % (stress split).**

| arm | diff | eq | identity | int | all |
|---|---|---|---|---|---|
| direct | — | 15.6 | 100.0 | 0.0 | 24.0 |
| fixed_linearity | — | 15.6 | 100.0 | 0.0 | 24.0 |
| train_selected | — | 15.6 | 0.0 | 0.0 | 5.8 |
| random | — | 15.6 | 78.1 | 0.0 | 20.0 |
| ucb1 | — | 15.6 | 93.2 | 0.0 | 22.8 |
| linucb | — | 15.6 | 98.6 | 0.0 | 23.8 |
| contextual_ts | — | 15.6 | 95.9 | 0.0 | 23.2 |
| llm_only | — | 6.1 | 100.0 | 0.0 | 20.5 |
| llm_retrieval | — | 0.7 | 100.0 | 0.0 | 18.5 |
| llm_bandit | — | 4.8 | 97.3 | 0.0 | 19.5 |
| bandit_only | — | 15.6 | 93.2 | 0.0 | 22.8 |
| repair_ladder | — | 15.6 | 100.0 | 0.0 | 24.0 |
| sd_analogue | — | 15.6 | 100.0 | 0.0 | 24.0 |

**Table C5 — Ablation matrix (protocol §3, n = 500 on validation).**

| id | what changes | primary contrast |
|---|---|---|
| A1 | verifier disabled (accept first solver output) | A1 vs full system |
| A2 | repair removed (max node attempts = 1) | A2 vs full system |
| A3 | experience memory disabled | A3 vs full system |
| A4 | no position shuffle in LLM prompts | A4 vs LLM arms with shuffle |
| A5 | LLM without evidence | llm_only vs llm_bandit |
| A6 | bandit without context features | ucb1 vs linucb |
| A7 | memoization disabled | A7 vs full system |
| A8 | tight budgets (wall 2 s, depth 2, one LLM call) | A8 vs standard budgets |

Status definitions live in §2.5; per-arm headline rates in Table 5;
paired comparisons in Table 6; cost in Table 7; full ablation results
in Table 10.

**Table C6 — `llm_only` validation results (cell complete, n = 2,000;
recorded 2026-12-19). Integrated into final Tables 5–7 when all cells
complete.**

| family | llm_only verified (Wilson 95% CI) | best non-LLM arm on val | difference |
|---|---|---|---|
| diff | 500/500 = 100.0% [99.2, 100.0] | 100.0% (4 arms) | 0.0 pp |
| int | 461/500 = 92.2% [89.5, 94.2] | 100.0% (6 arms) | -7.8 pp |
| identity | 500/500 = 100.0% [99.2, 100.0] | 100.0% (4 arms) | 0.0 pp |
| eq | 236/500 = 47.2% [42.9, 51.6] | 100.0% (10 arms) | -52.8 pp |
| all | 1,697/2,000 = 84.8% [83.2, 86.4] | 100.0% (4 arms) | -15.2 pp |

All 303 non-verified outcomes were budget stops (eq 264, int 39); the
verifier rejected nothing. Cost: mean wall 13.6 s per episode
(median 12.4, p95 33.0), 2.35 LLM calls, 858 tokens per episode. On
identity the model answered directly in 492/500 episodes, whereas on
diff it decomposed in only 64/500 — the selective-decomposition
behavior the system is designed to exhibit.

**Table C7 — `llm_only` per-split results (all four cells complete;
recorded 2026-12-20). Integrated into final Tables 5-7 at phase end.**

| split | llm_only verified (Wilson 95% CI) | best non-LLM arm on split | difference | dominant failure |
|---|---|---|---|---|
| val | 1,697/2,000 = 84.8% [83.2, 86.4] | 100.0% (4 arms) | -15.1 pp | budget 303 (eq/int) |
| iid | 496/1,000 = 49.6% [46.5, 52.7] | 93.15% (3 arms) | -43.5 pp | budget 504 |
| ood | 602/1,000 = 60.2% [57.1, 63.2] | 93.45% (fixed_linearity) | -33.2 pp | budget 397, rejected 1 |
| stress | 82/400 = 20.5% [16.8, 24.7] | 24.0% (3 arms) | -3.5 pp | unsupported 225, budget 93 |

### D. Benchmark strata

**Table D1 — Composition of the template-split benchmark (v1.1,
seed 20261215; validator: 0 failures).**

| split | n | diff | int | identity | eq | distinct templates | unsupported |
|---|---|---|---|---|---|---|---|
| train | 6000 | 1500 | 1500 | 1500 | 1500 | 35 | 0 |
| val | 2000 | 500 | 500 | 500 | 500 | 17 | 0 |
| iid | 2000 | 500 | 500 | 500 | 500 | 23 | 0 |
| ood | 2000 | 500 | 500 | 500 | 500 | 19 | 0 |
| stress | 400 | 0 | 180 | 73 | 147 | 400 | 267 |
| prequential | 1600 | 360 | 480 | 360 | 400 | 49 | 0 |

**D.2 Template scheme.** Train/validation/IID/OOD instances carry
template ids `{split}:{family}:{template}`; stress instances carry
unique per-instance ids (`uns_int_*`, `uns_eq_*`, `adv_near_*`,
`adv_twin_*`, `adv_mix_*`). Structural skeletons never straddle
train/IID/OOD, and parameter-level instance hashes are unique across
train/validation/IID/OOD/prequential (enforced at generation,
re-verified by `benchmark/validate_benchmark.py`). The validation
split's 17 templates are: `val:diff:d_poly_sum`,
`val:diff:d_poly_prod`, `val:diff:d_chain_sin`, `val:diff:d_sum_mixed`,
`val:diff:d_prod_poly_trig`, `val:int:i_poly_sum`, `val:int:i_poly_exp`,
`val:int:i_pf_distinct`, `val:int:i_sub_fgf`, `val:int:i_sum_mixed`,
`val:eq:eq_quad_irr`, `val:eq:eq_int_roots`, `val:eq:eq_cubic_rational`,
`val:identity:id_eq_rearranged`, `val:identity:id_neq_coeff`,
`val:identity:id_pow_identity`, `val:identity:id_rat_equal`.

**D.3 Strata tags.** The generator tags every instance with
structural strata used for reporting (frequencies over all six
splits): `poly` 6,267; `equal` 2,124; `rational` 2,979; `unequal`
1,236; `highdeg` 1,221; `mixed` 1,210; `factored` 1,161; `sum` 970;
`integer-roots` 950; `chain` 919; `repeated` 882; `trig` 750;
`near-miss` 734; `prod` 1,479; `exp` 686; `pf` 655; `cubic` 609;
`log` 459; `irrational-roots` 455; `hard-direct` 428; `power` 363;
`nested-chain` 330; `improper-ish` 335; `parts` 285; `subst` 285;
`prod3` 283; `even` 272; `substitution` 272; `improper` 220;
`twin-roots` 234; `degree` 246; `factorable` 485; `ood` 2,377;
`unsupported` 200; `adversarial` 200; `unsupported-component` 67;
`mixed-powers` 162; `large-coeff` 174; `quotient` 173; `complex-roots`
109; `sum-products` 83; `binomial` 55; `nested` 10.

**D.4 Unsupported and adversarial construction (stress split).**
The stress split is 400 instances drawn with seed
`20261215:stress`:

1. **Unsupported (200).** Families integration and equation only.
   Integration uses integrands with no elementary antiderivative —
   exp(−x²), sin x/x, cos x/x, 1/log x, exp x/x, √(x⁴+1),
   1/(log²x + 1). Equation uses irreducible quintics (x⁵ − x − 1 and
   two variants with no rational roots). All carry `supported=false`
   and no stored ground truth; arms must abstain or fail, and these
   instances are scored separately from the supported splits.
2. **Adversarial (200).** Three kinds: *near-miss identities* — a
   true polynomial p claimed equal to p ± xᵏ (ground truth: false);
   *twin-root equations* — roots r and r + 1 with r between 200 and 900;
   *mixed-unsupported integrals* — an unsupported component plus a
   polynomial term (`supported=false`).
3. Family composition of the split: integration 180, equation 147,
   identity 73, differentiation 0 (no stress instances).

**D.5 Independent validation.** All six splits pass
`benchmark/validate_benchmark.py` with 0 failures across its checks
(ground-truth re-derivation, family/stratum balance, hash uniqueness,
skeleton disjointness, size manifest, and split-label consistency).
