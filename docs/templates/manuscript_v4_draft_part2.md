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
structural skeleton (the `recipes` instantiation pattern) is disjoint across train (6,000), IID test (2,000), and OOD test (2,000); the validator checks this as V2. The validation split (2,000) is in-distribution by design and shares 17 skeletons with train; this overlap is recorded in `validation_report.json`, not hidden. IID re-uses the template *families* of validation with new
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
counts via Sturm (V6). Final run: **0 hard failures** (`failures: []` in `results/validation_report.json`). The validator also emits 91 warnings, all of the form "too few clean points" in the V5 ground-truth audit (4 diff, 87 int). V5 coverage is diff 396/400, int 313/400, identity 400/400, and eq 400/400. These warnings mean the independent numerical check had too few clean sample points to decide a case. They are inconclusive, not correctness failures, and they are reported rather than omitted.not correctness failures).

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

Wall time per episode is 8 s for the non-LLM arms, 30 s for the four LLM arms, and 2 s in ablation A8. The LLM amendment (ADDENDUM A) was logged on 16 December 2026, before the confirmatory LLM runs, after a pilot LLM cell at 8 s produced 61% budget stops. The measured median LLM-call latency was 4.11 s, against an assumed 0.55–1.2 s. The pilot's partial output was deleted and was not analysed. The amendment was made after observing that pilot, so we disclose it as a post-observation change rather than present it as a fully pre-registered one. The 8 s cap was not raised for the non-LLM arms, where it binds in a few validation episodes (ucb1 6, bandit_only 6, contextual_ts 4, linucb 1, random 1); those episodes are counted as `budget` failures. Because the wall budget differs between the LLM and non-LLM arms, the cross-family comparisons are budget-heterogeneous; §10 discusses the consequence.

Other budgets: depth 4; 64 subgoals; 3 operator attempts per node; 5 s per leaf; at most 4 LLM calls and 4,000 tokens (prompt plus completion) per episode. A8 uses 2 s, depth 2, and 1 LLM call. Every episode writes `#META` (hash of the frozen prompt and policy seed) before any record. Records carry pid, family, status, policy, wall, nodes, tool calls, retries, LLM calls and tokens, operator trace, and depth. Resume is keyed on `.summary.json` per cell. Success means status `verified` only, so every other status is a non-success in the headline rate; abstention on instances flagged `supported=false` is reported separately as correct behaviour. No instance or test-split selection occurred after protocol freeze. Two resource clarifications were logged pre-hoc (resource matrix; memory-state persistence for retention), and one budget amendment (ADDENDUM A) is described above.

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
llama-cpp-python 0.3.38, CPU (2 vCPU Intel Xeon at 2.60 GHz, ~2 GB RAM sandbox), model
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
strategy chosen on training data, is the weakest non-LLM adaptive arm at
87.5% (llm_only is lower at 84.8%), showing that static selection does not transfer as well as
online adaptation even in-distribution. Paired comparisons (Table 6)
are computed with exact McNemar tests on discordant pairs, Holm
correction within family, and Cohen's h; the oracle row is
retrospective (operator-swap oracle, computed over the 1,000-instance validation operator audit, 250 per family) and is never used as a policy.

### 8.2 Cost and status composition

Figure 4 breaks down status composition and Figure 5 places the arms on
the cost–success Pareto frontier. Table 7 decomposes per-episode cost
for the LLM arms (wall time,
calls, tokens; budget events counted separately from successes), and
Table 8 shows status composition. Statuses, not only rates, are the
honest currency of a budgeted agent: `budget`, `unsupported`, and
`error` outcomes are reported as first-class results, never folded
into failures silently.

### 8.3 Generalization and the matched IID/OOD comparison

The LLM arms were run on the first 1,000 instances of each IID and OOD split, as the pre-registered positional rule of protocol §8 specifies. Those 1,000 instances contain only `diff` and `int` (500 each). The non-LLM arms were run on all 2,000 instances. Full-family rates therefore compare different instance sets. An earlier reading of the unmatched full-family rates suggested that the LLM arms were relatively competitive; the matched comparison in Table 5b reverses that reading, and we report the matched comparison as the primary one.

**Table 5b — Matched IID/OOD comparison (verified %; `diff` + `int` only, 500 per family per split).**

| arm | IID matched | OOD matched | IID full family | OOD full family |
|---|---|---|---|---|
| direct | 100.0 | 99.4 | 93.15 | 92.90 |
| fixed_linearity | 100.0 | 99.4 | 93.15 | 93.45 |
| repair_ladder | 100.0 | 99.4 | 93.15 | 92.75 |
| linucb | 99.8 | 98.6 | 92.95 | 92.55 |
| contextual_ts | 99.1 | 98.3 | 92.25 | 92.65 |
| ucb1 | 99.3 | 95.9 | 91.95 | 90.20 |
| bandit_only | 98.6 | 97.6 | 91.65 | 92.05 |
| train_selected | 100.0 | 91.6 | 88.95 | 83.35 |
| random | 94.9 | 93.6 | 89.15 | 81.70 |
| llm_bandit | 86.9 | 85.6 | not run (diff+int only) | not run |
| llm_retrieval | 68.5 | 63.8 | not run | not run |
| llm_only | 49.6 | 60.2 | not run | not run |
| sd_analogue | 45.9 | 56.0 | not run | not run |

Matched columns restrict every arm to the same instances. Full-family columns are shown for reference and are not like-for-like for the LLM arms. Computed by `scripts/final_stats.py` (`results/final_stats.json`).

On identical instances, every LLM arm is below every non-LLM arm on both splits. The best LLM arm, llm_bandit (86.9% IID, 85.6% OOD), trails the weakest non-LLM arm on each split (random 94.9% IID; train_selected 91.6% OOD) by at least 4.7 points. On IID, llm_bandit is 12.4 pp below ucb1 on the same 1,000 instances (paired bootstrap 95% CI [−14.6, −10.3]; McNemar p = 1.9e-31). On OOD, it is 10.3 pp below ucb1 (CI [−12.7, −8.1]; McNemar p = 1.1e-18).

Among the non-LLM arms, the transferable finding holds on the matched subset as well. Training-time strategy selection does not survive shift: train_selected is 100.0% on IID diff+int but 91.6% on OOD, and its full-family OOD rate is 83.35%. Online bandit feedback does: linucb holds 98.6% and contextual Thompson sampling 98.3% on matched OOD. The full-family OOD ordering is different: random (81.70%) is the weakest arm, with train_selected second weakest. On IID, the non-LLM full-family arms span 88.95–93.15%.

### 8.4 Stress split and the equation-family result

The stress split (400 instances, Table 9) contains 267 instances flagged `supported=false` by construction: 200 unsupported integrals and equations, and 67 adversarial integrals with an unsupported component. It also contains 133 supported instances (73 near-miss identities and 60 twin-root equations). No arm can verify the 267 unsupported instances, so every overall stress rate is bounded above by 133/400 = 33.3%. The overall stress rates in Table 9 are therefore not a measure of policy quality by themselves.

On the 133 supported instances, direct, fixed_linearity, and repair_ladder verify 96 (72.2%); sd_analogue verifies 96 (72.2%); linucb 71.4%; contextual_ts 69.9%; ucb1 and bandit_only 68.4%; random 60.2%; llm_only 61.7%; llm_bandit 58.6%; llm_retrieval 55.6%; and train_selected 17.3%. Direct, fixed, and repair return `unsupported` on 37 of the 133 supported instances (a solver-coverage gap, counted as non-verified). The LLM arms have 37–59 budget stops on the same supported instances. The overall stress collapse (all arms between 18.5% and 24.0%, except train_selected at 5.8%) is thus driven mainly by the unsupported-by-construction share. Among supported instances, the spread is driven by budget stops for the LLM arms and by the static selection of train_selected.

The strongest in-distribution non-LLM result is a null. On the IID split, the equation-family success rate is identical for every non-LLM arm: 363/500 = 72.6%, with identical status counts (133 solver timeouts and 4 wall-budget stops). Operator choice does not move this number under the frozen per-leaf solver budget, because the failures are solver timeouts inside the leaf solver that no decomposition choice removes. On validation, all nine non-LLM arms reach 100.0% on the equation family. We report this as a negative finding rather than burying it.

### 8.5 LLM-guided arms

Table 7 reports the LLM arms' per-episode cost (wall time, calls, tokens) on validation and Table 8 their status composition. Table 10 reports the ablations and Table 12 the prequential trends. All four LLM arms are complete on validation (n = 2,000), where the comparison with non-LLM arms is on identical instances.

On validation, llm_bandit verifies 90.85% (1,817/2,000), llm_only 84.85% (1,697/2,000), sd_analogue 66.9% (1,338/2,000), and llm_retrieval 57.9% (1,158/2,000). On the same 2,000 instances, llm_only is 6.0 pp below llm_bandit (paired bootstrap CI [−8.1, −3.9]; McNemar p = 2.8e-8), and llm_bandit is 7.7 pp below ucb1 (McNemar p = 7.5e-29). The llm_only validation cell by family is: diff 500/500 (100.0%), identity 500/500 (100.0%), int 461/500 (92.2%, Wilson 95% CI [89.5, 94.2]), and eq 236/500 (47.2%, [42.9, 51.6]). All 303 non-verified outcomes are budget stops (eq 264, int 39), and the verifier rejects nothing. Over all 2,000 episodes, llm_only averages 13.6 s of wall time (median 12.4 s, p95 32.9 s), 2.35 LLM calls, and 286 tokens (prompt plus completion). Table 7 reports wall-time median and p95 over the verified episodes only. Selective decomposition is visible in the records: the first operator after the expression-tree parse step is direct in 492/500 identity episodes, 324/500 int, 101/500 diff, and 103/500 eq.

On the IID and OOD splits, llm_only verifies 496/1,000 (49.6%, Wilson 95% CI [46.5, 52.7]) and 602/1,000 (60.2%, [57.1, 63.2]). The non-verified outcomes are budget stops (504 IID; 397 OOD) plus one rejection on OOD. On the same diff+int instances, direct verifies 100.0% (IID) and 99.4% (OOD), so the matched gaps are −50.4 pp and −39.2 pp (Table 5b). On the stress split, llm_only verifies 82/400 (20.5%, [16.8, 24.7]), which lies inside the 18.5–24.0% band of every arm except train_selected. Because stress is dominated by unsupported-by-construction instances (§8.4), LLM latency costs little there.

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

**Table 9 — Stress split (all arms). The overall rates are bounded above by 133/400 because 267 instances are unsupported; the supported-subset column (133 instances) is the comparable measure.**
<!--TABLE:stress-->

![Figure 7 — Operator coverage (applicable n) vs per-operator success rate, validation audit.](figures/fig10_op_complementarity.png)

## 9. Discussion

This section interprets the experimental results as a whole: what the
ablations attribute to each component, what the retention experiment
says about persistent memory, how the policies generalize and adapt
prequentially, and what threats remain (§9.1–§9.3).

### 9.1 Ablations and retention

Table 10 reports the ablations. Following the pre-registered rule (protocol §3: "val, n=500 (first 500)"), the ablation subset is the first 500 validation instances. Those 500 instances are all `diff` (the validation file is ordered in blocks of 500 by family: diff, int, identity, eq). The ablation evidence therefore characterizes the differentiation family and is not a validation-wide estimate. The main llm_bandit arm succeeds on 71.4% of this subset (357/500), compared with 90.85% over all 2,000 validation instances. Each ablation arm runs on the identical 500 instances as the main arm, and its delta is paired against it.

Six ablation arms are run. A1 disables the independent verifier. A2 removes the bounded repair ladder. A3 disables persistent memory writes. A4 removes the operator-order shuffle, which exposes position bias in selection. A7 disables DAG node memoization. A8 tightens the per-episode budget to 2 s, depth 2, and one LLM call. Two further contrasts compare existing validation cells over all 2,000 instances: A5 compares llm_only with llm_bandit (the evidence-section contrast), and A6 compares linucb with ucb1 (the contextual-feature contrast). A5 and A6 are contrasts, not ablation runs.

On the 500-instance subset, removing the verifier (A1) lowers success to 53.6% (−17.8 pp); removing the repair ladder (A2) lowers it to 48.6% (−22.8 pp); removing node memoization (A7) lowers it to 53.0% (−18.4 pp); and removing the operator-order shuffle (A4) lowers it to 8.4% (−63.0 pp), the largest effect in the matrix. Two ablation arms score higher than the main arm. Disabling memory writes (A3) gives 96.6% (+25.2 pp), and the tight budget (A8) gives 100.0% (+28.6 pp). The A8 trace shows that all 500 episodes executed only the direct operator with zero LLM calls, so A8 is the direct baseline on this family, not a tightened LLM policy. On this subset, persistent memory and the 30 s LLM budget reduce success relative to the ablated variants under the reported budgets. Paired 95% bootstrap intervals are in Table 10; an independent recomputation (`results/final_stats.json`) reproduces every point estimate exactly and every interval endpoint within 0.2 pp. The contrasts are paired on identical validation instances: A5 is −6.0 pp (paired bootstrap CI [−8.1, −3.9]; McNemar p = 2.8e-8), and A6 is +1.15 pp (CI [0.7, 1.7]; McNemar p = 5.6e-6).

Table 11 reports the retention experiment. Four memory configurations (none, recent-only, retrieval, and full) run the same prequential stream. Each is probed on 500 seen and 500 unseen goals before and after the stream. The seen-probe change measures retention of what the stream taught. The unseen-probe change measures interference on goals the stream never covered. Table 11 reports raw pre-to-post deltas and, alongside them, deltas relative to the no-memory control, which absorbs probe re-run noise (the control itself moves −0.8 pp on the seen probe). Relative to the control, the seen-probe changes are: recent-only −19.4 pp (raw −20.2 pp; 97.8% to 77.6%), retrieval −40.6 pp (raw −41.4 pp; 97.8% to 56.4%), and full memory +1.6 pp (raw +0.8 pp; 97.8% to 98.6%). Raw unseen-probe changes lie between −0.8 pp (recent-only) and +0.2 pp (the other three configurations). Each configuration was run once, on one seed, with one probe pass, and no confidence intervals were computed for the probe deltas. These results therefore describe this run and do not establish a general ranking of memory policies.

**Table 10 — Ablations (n=500 val, paired vs main llm_bandit).**
<!--TABLE:ablations-->

**Table 11 — Retention experiment.**
<!--TABLE:retention-->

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
  are paired on the same 500 instances; the oracle is labeled
  non-deployable.

## 10. Limitations

1. **Verifier scope.** Independent ≠ complete: the four layers cover the four families' answer shapes; unsupported answer types are rejected as `unsupported`, not silently accepted. Residual risk is quantified by the mutation batteries (§5.2), not assumed zero. The verifier audit reports zero false accepts and zero false rejects in 200 cases per family; the Wilson 95% upper bound is 1.9% per family, not zero.
2. **Model scale.** The evaluated strategist is a 1.5B local model (Qwen2.5-1.5B-Instruct, q4_k_m). We did not report a separate tool-call compliance rate. Format failures appear only as status counts (for example, `unsupported: unparseable answer` on the stress split). Conclusions about LLM-guided selection are bounded by this model's capability.
3. **Domain.** Four synthetic symbolic families; no natural-language parsing, no theorem proving, no cross-domain transfer claims.
4. **Budgets.** The wall budget differs by arm family: 8 s for non-LLM arms and 30 s for LLM arms (§7.1). The 8 s cap binds for a few non-LLM validation episodes (ucb1 6, bandit_only 6, contextual_ts 4, linucb 1, random 1), which are counted as budget failures. Absolute costs are hardware-specific (2 vCPU, ~2 GB RAM) and are reported as such.
5. **Matched subset.** The LLM arms cover only the diff and int families of the IID and OOD splits, as the protocol's positional rule specifies. Cross-arm comparisons on those splits must therefore use the matched values of Table 5b. The full-family IID and OOD rates of the LLM arms are not comparable with the non-LLM rates.
6. **Ablation scope.** The six ablation arms and the first-500 subset are all `diff` instances. They characterize that family only.
7. **Non-reproduced systems.** S&D-style analogue, AlphaIntegrator, and LADDER comparisons are qualitative or analogous, never numeric head-to-heads with their published scores. The analogue runs at T = 0.7 with staged fallback, as in the S&D default, and is not the original system.
8. **Reward engineering.** λ = 0.01 time penalty is an engineering default (v3 §3), frozen before confirmatory runs, not tuned.
9. **Solver timeouts inside a finalizer.** In two cells (`llm_bandit` stress and `llm_retrieval` validation), one leaf-solver timeout was raised inside a model finalizer and logged as "Exception ignored" rather than converted to a `budget` status. The affected episode may therefore be misclassified, at most once per cell (0.25% of the stress cell and 0.05% of the validation cell). The timer defect was fixed in `src/lasd/operators.py` (commit 7a7f789) before the later cells ran. The two cells were not rerun; the bound is stated here rather than assumed away.
10. **Single run for the retention experiment.** The retention experiment is one seed, one probe pass, with no confidence intervals (§9.1).
11. **Quantitative context from related systems, and why those numbers could not be replicated here.** For orientation only (not comparable evaluations): S&D [34] reports performance/token Pareto results on five natural-language benchmarks; AlphaIntegrator [26] reports 87.3% integration accuracy vs SymPy 83.3%; external LADDER [41] reports ≈90% on the MIT Integration Bee after TTRL. None of these figures can be reproduced on the LASD benchmark, and ours cannot be read against theirs, because every relevant axis differs: different models (their frontier or RL-tuned setups vs our frozen 1.5B local model), different data (natural-language task suites or competition integrals vs template-generated symbolic expressions with template-disjoint splits), different budgets (open-ended compute vs the frozen wall and 4-call budgets of §7.1), and different correctness criteria (execution checks or exact match vs four-layer verified re-derivation). Two of the three systems also cannot be re-run at all: AlphaIntegrator releases no code, and LADDER's GRPO training pipeline is not specified for our environment; S&D's selection stage targets natural-language decomposition rather than typed symbolic operators. An honest replication would require re-implementing three systems from prose under conditions we cannot control, so we declare non-reproduction and restrict all cross-system statements to the qualitative scope comparison of Table 1.
12. **Why the results look the way they do.** The observed pattern (near-ceiling in-distribution rates for direct and fixed strategies, small adaptation costs, online bandits that hold under shift while static selection degrades, an operator-independent equation family, and a stress split capped by unsupported-by-construction instances) follows from the design rather than from chance. The families are template-generated, so direct methods saturate in-distribution. Equation failures are dominated by per-leaf solver timeouts under the frozen budget (133 on IID, identical across arms), which no operator choice can remove. Static selection receives no shift feedback while bandit policies keep updating. The stress split is capped at 133/400 supported instances by construction. These explanations are bounded to this benchmark, this 1.5B model, and this hardware regime. The results are a map of where adaptation helps (robustness under shift) and where it cannot (budget walls, solver-limited families, unverifiable instances), not a universal ranking of decomposition strategies.


## 11. Conclusions and future directions

**Conclusions.** We presented LASD, a complete LLM-guided adaptive symbolic decomposition system. It combines a schema-constrained function-calling strategist over a typed 19-operator portfolio, a DAG executor with frozen budgets and bounded recovery, a four-layer verifier on a non-SymPy trusted base with directly measured false-accept and false-reject rates, and persistent memory updated only after verification. On the 12,000-instance template-split benchmark, four findings stand out.

First, the LLM-guided policies do not beat the non-LLM adaptive policies under our budgets. On identical instances (diff and int only), every LLM arm is below every non-LLM arm on IID and OOD. The best LLM arm, llm_bandit, reaches 86.9% and 85.6%, against 94.9% and 91.6% for the weakest non-LLM arms (§8.3, Table 5b). This is a negative result for the 1.5B local strategist in this setting. It also reverses the reading that the unmatched full-family rates would suggest.

Second, adaptation buys robustness rather than a higher ceiling. Direct and fixed strategies reach 100.0% on validation. Online bandit policies hold about 92.6% on the full OOD family (LinUCB and contextual Thompson sampling), while static training-time selection drops to 83.35% (§8.1, §8.3).

Third, two results bound the claims. The equation-family rate is operator-independent at 72.6% IID for all nine non-LLM arms (§8.4). The stress split is capped by its 267 unsupported-by-construction instances, so no method in this study can exceed 33.3% overall there.

Losses are stated plainly. Among the non-LLM arms, train_selected is the weakest adaptive arm on validation (87.5%) and has the lowest full-family IID rate (89.0%). On OOD, random (81.70%) is weakest among the non-LLM arms, and train_selected (83.35%) is second weakest. Negative and null results are part of the contribution.

Beyond the headline numbers, the contribution is an executable and fully instrumented system: a schema-constrained strategist, a typed operator portfolio, a budgeted DAG executor, an independent verifier with measured false-accept and false-reject rates, and post-verification memory. These come with a 12,000-instance template-split benchmark, thirteen deployable arms under frozen budgets, paired statistics, six ablation arms and two contrasts, and a retention experiment. Code, prompts (hashed), seeds, and raw per-episode logs are released for reproduction. Every claim above is tied to a table, a figure, or an audit in those artifacts. Every reported count was re-derived from the raw records before this version (§14). Where the evidence is negative or null (operator independence, stress collapse, static-selection fragility, and the LLM deficit on matched instances), it is reported as such rather than reframed. The scope is bounded to one synthetic symbolic domain, one local 1.5B model, and one hardware regime, as detailed in §10. The ablation matrix (Table 10) and the retention experiment (Table 11) isolate components under the paired protocol of §7.2, with the diff-family scope stated in §9.1. §8.5 compares the three LLM strategist variants on identical instances.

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
fixed at the commit recorded in the submission package.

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

[x] Protocol frozen before runs (one disclosed amendment, ADDENDUM A; §7.1); [x] every reported count re-derived from raw records (`scripts/final_verify.py`, `scripts/final_stats.py`); [x] seeds recorded; [x] prompt hash;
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
3. Episode budgets: wall 8 s for non-LLM arms, 30 s for the LLM arms (ADDENDUM A), and 2 s in ablation A8; leaf time 5 s; at most four solver calls; at most 4,000 tokens (prompt plus completion) per episode.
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

**Table C6 — `llm_only` validation results (complete, n = 2,000), by family.**

| family | llm_only verified (Wilson 95% CI) | best non-LLM on val | difference | non-LLM arms at 100.0% |
|---|---|---|---|---|
| diff | 500/500 = 100.0% [99.2, 100.0] | 100.0% | 0.0 pp | 3 |
| int | 461/500 = 92.2% [89.5, 94.2] | 100.0% | −7.8 pp | 5 |
| identity | 500/500 = 100.0% [99.2, 100.0] | 100.0% | 0.0 pp | 3 |
| eq | 236/500 = 47.2% [42.9, 51.6] | 100.0% | −52.8 pp | 9 |
| all | 1,697/2,000 = 84.85% [83.2, 86.4] | 100.0% | −15.15 pp | 3 |

The best non-LLM arm is compared on each family. The count column gives how many non-LLM arms reach 100.0% on that family.

All 303 non-verified outcomes are budget stops (eq 264, int 39), and the verifier rejects nothing. Cost over all 2,000 episodes: mean wall 13.6 s (median 12.4 s), 2.35 LLM calls, and 286 tokens (prompt plus completion) per episode.

**Table C7 — `llm_only` per-split results (all four splits complete).**

| split | llm_only verified (Wilson 95% CI) | matched comparator (diff+int) | best non-LLM, full family | dominant non-verified outcome |
|---|---|---|---|---|
| val | 1,697/2,000 = 84.85% [83.2, 86.4] | not applicable (full family) | 100.0% (direct, fixed_linearity, repair_ladder) | budget 303 (eq 264, int 39) |
| iid | 496/1,000 = 49.6% [46.5, 52.7] | direct 100.0% (gap −50.4 pp) | 93.15% (direct, fixed_linearity, repair_ladder) | budget 504 |
| ood | 602/1,000 = 60.2% [57.1, 63.2] | direct 99.4% (gap −39.2 pp) | 93.45% (fixed_linearity) | budget 397; rejected 1 |
| stress | 82/400 = 20.5% [16.8, 24.7] | not applicable | 24.0% (direct, fixed_linearity, repair_ladder) | unsupported 225; budget 93 |

The matched column is the comparison on the same diff+int instances, and the full-family column is shown for reference.

The full-family IID and OOD gaps (−43.5 pp and −33.2 pp against the best full-family non-LLM arm) mix instance sets and are shown only for completeness. The matched gaps are the primary comparison.

### D. Benchmark strata

**Table D1 — Composition of the template-split benchmark (v1.1,
seed 20261215; validator: 0 hard failures; 91 V5 warnings).**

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
`benchmark/validate_benchmark.py` with 0 hard failures across its checks (91 V5 tolerance warnings, §6.2)
(ground-truth re-derivation, family/stratum balance, hash uniqueness,
skeleton disjointness, size manifest, and split-label consistency).
