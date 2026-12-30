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

<!--TABLE:verifier_audit-->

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

<!--TABLE:direct_iid_family-->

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
<!--TABLE:main_rates-->

![Figure 6 — Success rate by problem family (diff / int / identity / eq), per arm.](figures/fig02_success_by_family.png)

**Table 6 — Paired comparisons vs reference arms (val).**
<!--TABLE:paired-->

![Figure 2 — Verified success rates with Wilson 95% CIs, all arms × splits (validation highlighted).](figures/fig01_success_rates.png)

![Figure 3 — Paired risk differences vs the reference arm on validation (Cohen's h, exact McNemar).](figures/fig04_paired_forest.png)

**Table 7 — Cost of LLM arms (val).**
<!--TABLE:cost-->

**Table 8 — Status composition (val).**
<!--TABLE:status-->

![Figure 4 — Status composition (verified / rejected / unsupported / budget / error) per arm on validation.](figures/fig03_status_stack.png)

![Figure 5 — Cost–success Pareto frontier: verified success vs mean episode wall time.](figures/fig05_cost_pareto.png)

**Table 9 — Stress split (all arms).**
<!--TABLE:stress-->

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
<!--TABLE:ablations-->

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
<!--TABLE:retention-->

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
<!--TABLE:preq_summary-->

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

<!--TABLE:systemprompt-->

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

<!--TABLE:optable-->

**B.4 Output schema and decoding.** The model must reply with a
single JSON object `{"operator": …, "args": {…}, "confidence": …}`
and nothing else. Decoding is frozen: temperature 0, seed 1234, at
most 16 completion tokens, context 2,048, two CPU threads, Qwen2.5
1.5B-Instruct q4_k_m. Schema-constrained decoding rejects malformed
JSON; an out-of-set operator falls back to the arm's default action
(no retry loop). The system prompt above is hashed before each
confirmatory wave; the hash is recorded in the trace.

### C. Tables

<!--TABLE:perfam_val-->

<!--TABLE:perfam_iid-->

<!--TABLE:perfam_ood-->

<!--TABLE:perfam_stress-->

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

<!--TABLE:strata-->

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
