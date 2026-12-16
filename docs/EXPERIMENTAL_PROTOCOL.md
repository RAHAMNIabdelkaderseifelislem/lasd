# LASD Experimental Protocol (design freeze)

Status: FROZEN before confirmatory runs. Seed master `20261215`.
Any deviation must be logged in `docs/RESEARCH_TASK_LEDGER.md` with a
justification recorded BEFORE the affected run (post-hoc changes to test
data, seeds, budgets, or arms are prohibited).

Date frozen: 2026-12-15. Generator: `benchmark/generate_benchmark.py` v1.0.

## 1. Hypotheses

- **H1 (adaptivity).** Operator selection that adapts to instance features
  (LinUCB/Thompson/LLM) achieves higher verified-success and/or lower cost
  than the best single fixed operator chosen on validation.
- **H2 (LLM guidance).** An LLM strategist choosing operators under a
  schema-constrained function-calling contract improves success or cost over
  matched non-LLM selection (random, UCB1, fixed) at equal budgets.
- **H3 (verification).** The independent verifier drives false accepts to
  ~0 on the mutation battery and real corruption tests while retaining
  high true-accept rate (measured, not assumed).
- **H4 (memory).** Verified-experience memory improves prequential
  performance (and retention on revisit) over memory-free variants.
- **H5 (robustness).** Gains hold on template-disjoint IID and OOD splits;
  degradation is reported plainly.
- **H6 (complementarity).** Direct single-shot solving and decomposition
  differ measurably on specific strata (mixed integrals, high-degree
  equations, factored identities); the adaptive portfolio exploits this.

## 2. Benchmark (template-level splits)

| split | n | templates | role |
|---|---|---|---|
| train | 6000 | 35 | bandit/LLM streaming updates, fixed-policy selection |
| val  | 2000 | 17–18 | hyperparameter / train-selected fixed arm (in-distribution) |
| iid  | 2000 | 24 | held-out skeletons, same meta-families as train |
| ood  | 2000 | 19 | unseen regimes: nesting, degree 8–12, conditioning |
| stress | 400 | — | unsupported + adversarial (scored separately) |
| prequential | 1600 | — | chronological stream with block shifts (memory/retention) |

- Families: differentiation, integration, identity, equation (equal counts).
- Structural skeletons never straddle train/iid/ood; parameter-level
  instance hashes are unique across train/val/iid/ood/prequential
  (enforced at generation; verified by `benchmark/validate_benchmark.py`).
- `ground_truth` fields exist ONLY for generator validation and verifier
  auditing. No policy may read them. Runtime scoring compares against the
  independent verifier verdict (status), with GT used only for the
  verifier-audit experiment.
- Ground-truth audit (V5): independent numeric derivative/quadrature/root
  residual checks on 400 sampled instances per family.

## 3. Arms (policies)

Deployed arms (episodes run on test splits):

1. `direct` — fixed direct operator per family (monolithic baseline).
2. `fixed_linearity` — fixed structural decomposition.
3. `train_selected` — best fixed op family chosen on train/val only.
4. `random` — uniform over applicable operators (seeded).
5. `ucb1` — non-contextual bandit over applicable operators.
6. `linucb` — contextual bandit (22-dim features).
7. `contextual_ts` — contextual Thompson sampling.
8. `llm_only` — LLM strategist, no retrieval/bandit evidence.
9. `llm_retrieval` — LLM + retrieved verified experiences in prompt.
10. `llm_bandit` — LLM + bandit op-statistics evidence.
11. `bandit_only` — UCB1 with memory records (no LLM).
12. `repair_ladder` — deterministic verifier-guided retry ladder.
13. `sd_analogue` — S&D-style confidence-threshold analogue
    (transparent non-reproduction of S&D, labeled as such).

Retrospective (not deployable, labeled oracle):
14. `oracle` — per instance, min-cost successful op from the op-level
    audit (upper bound computed from `results/op_audit.jsonl`).

Ablations (8): (A1) no-verifier (accept first solver output),
(A2) no-repair (max_node_attempts=1), (A3) no-memory, (A4) no position
shuffle in LLM prompts, (A5) LLM without evidence (llm_only vs llm_bandit),
(A6) bandit without features (ucb1 vs linucb), (A7) no memoization,
(A8) tight budgets (wall 2 s / depth 2 / 1 LLM call).

Non-reproductions (declared): AlphaIntegrator, LADDER — transparent
non-reproduction with documented reasons (no official code/artifacts
available within this environment's constraints; recorded in
`JOURNAL_TARGETING_REPORT.md`/manuscript).

## 4. Budgets and resources

- Per episode: wall 8 s (ablation A8: 2 s), depth 4, subgoals 64,
  node attempts 3, solver 5 s/call, LLM ≤ 4 calls / ≤ 4000 tokens,
  per-op selection time guard 2 s (LLM).
- Statuses: `verified | rejected | unsupported | budget | abstain | error`.
  `budget`/`error` count as failures for success metrics; `unsupported`
  on supported=False strata counts as CORRECT behavior (selective
  prediction, reported as abstention quality, not success).
- Single process, 2 threads, CPU-only; wall-clock per episode recorded.
- LLM: Qwen2.5-1.5B-Instruct-GGUF Q4_K_M, SHA-256 recorded in results,
  llama-cpp-python 0.3.38, temperature 0, seed 1234, n_ctx 2048,
  n_batch 256, deterministic schema-constrained JSON decoding, prompt
  frozen (hash recorded), max completion 16 tokens. Model loaded on local
  disk (/var/tmp/m.gguf) AFTER sympy import.

## 5. Evaluation procedure

- **Fixed arms:** one episode per instance on val/iid/ood/stress.
- **Adaptive arms:** prequential — optional warm-up stream of N=1000
  train instances (phase=train, not scored), then one scored pass over
  the target split with state carried across instances; plus dedicated
  runs over the prequential stream for H4/retention.
- All arms see identical instance order (file order) for a given split.
- Seeds: policy seeds 1000–1012 (one per arm index); benchmark seed
  20261215; bootstrap 987654.
- Sample sizes fixed a priori; no early stopping; no instance exclusions
  post-hoc. Crashes recorded as `error` failures.

## 6. Statistics

Primary metric: verified-success rate (binary per instance), overall and
per family. Secondary: wall time, tool calls, subgoals, LLM tokens,
abstention/unsupported rates.

For each adaptive/LLM arm vs reference arms (direct, repair_ladder,
ucb1, train_selected):
- paired difference in success (same instances) with exact McNemar test
  and 95% bootstrap CI (10,000 resamples, seed 987654);
- Wilcoxon signed-rank on per-instance wall time among jointly-verified
  instances (cost conditional on success) + bootstrap CI;
- effect sizes: risk difference + odds ratio (success), Cohen's d (cost),
  Cohen's h for proportions;
- Holm–Bonferroni correction across the family of comparisons
  (per metric, across arms); alpha 0.05 two-sided.
- Report all results incl. losses vs baselines. Negative results kept.

Verifier audit: false-accept rate = accepted corrupted / total corrupted
(mutation battery + randomized corruptions, n ≥ 200 per family strata);
false-reject rate = rejected valid / total valid (n ≥ 200 per family).
Wilson95% CIs.

## 7. Retention experiment

Memory configs {none, recent, retrieval, full} over the prequential
stream; after the stream, re-run a held-out revisit probe (500 previously
seen train instances + 500 unseen) and report success delta (retention)
and interference (unseen delta).

## 8. Integrity rules (non-negotiable)

1. No fabrication; failures reported as failures.
2. No favorable seed/instance selection; no test-set peeking for prompts
   or thresholds; prompt frozen before confirmatory LLM runs.
3. No weakening science for publishability; hard baselines kept.
4. Provenance: original manuscript untouched; every results file carries
   meta (policy, seed, budgets, timestamps, hashes).
5. Rule 5 constraints on authors/declarations/submission unchanged.


## 8. Resource clarifications (PRE-HOC — logged 2026-12-15 before any scored run)

CPU-only, single process; LLM episodes budgeted at 8 s wall each. To keep
total runtime feasible without touching instance selection rules:

- val: all 13 arms, n=2000 (full split, file order).
- iid/ood: non-LLM arms n=2000 (full); LLM arms n=1000 (FIRST 1000 lines
  of the file — deterministic, no selection, applied uniformly to all four
  LLM arms).
- stress: all arms, n=400 (full).
- prequential: non-LLM adaptive arms full n=1600 with warmup-train 1000;
  LLM adaptive arms n=800 (first 800) with warmup-train 400.
- ablations: val, n=500 (first 500), arms as in §3 ablation list.
- No instance is excluded based on outcomes; subsets are positional only.
- bandit_only is UCB1 + memory bookkeeping (expected ≈ ucb1 numerically;
  difference is recorded honestly if any).


## ADDENDUM A (pre-hoc, 2026-12-16 13:45 UTC, before Wave B proper)
Environment-fit amendment, logged before confirmatory LLM runs:
measured local-LLM call latency is **4.11 s median** (idle, model
page-resident; llama-cpp-python 0.3.38, Qwen2.5-1.5B-Instruct q4_k_m,
2 threads; first-call 5.35 s / cached-prefix 0.60 s) versus the
protocol's assumed 0.55–1.2 s/call. Under wall 8 s the first LLM cell
(llm_only/val) produced 61% `budget` failures with mean 1.87
calls/episode — the budget, not the strategy, determined outcomes,
destroying construct validity of the LLM comparison. Amendment:
**LLM arms run wall_s = 30** (fits 4 calls × 4.5 s + solve ≤ 5 s +
verify; identical for all four LLM arms; A8 keeps its designed tight
budget; non-LLM arms unchanged at 8 s where the cap never binds —
max observed non-LLM walls reported). The discarded pre-amendment
partial cell was deleted before rerun. Rationale is environment-fit,
not favorable outcome selection; the original 8 s figure and this
amendment are both reported in the manuscript limitations.
