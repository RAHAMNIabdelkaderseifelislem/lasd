# LASD v3 — Complete Research Audit Report

Date: 15 December 2026 (Africa/Algiers)
Auditor: autonomous research agent (Phase 1 of the LASD v4 mission)
Source: `docs/MANUSCRIPT_v3.md` (backup of original: `docs/MANUSCRIPT_v3_original_backup.md`)
Workspace state at audit time: **manuscript only** — no source code, no experiment scripts, no datasets, no figures, no configurations exist in the workspace. All implementation/experimental artifacts referenced by v3 (the "non-LLM prototype") are absent and must be rebuilt from scratch with provenance recording.

Severity scale: **C** = critical (blocks scientific validity), **M** = major (weakens publishability), **m** = minor (polish/format).

---

## A. SCIENTIFIC DEFICIENCIES

| # | Deficiency | Manuscript location | Sev | Scientific importance | Proposed resolution | Implementation/Experiment needed | Verification criteria |
|---|-----------|---------------------|----|----------------------|--------------------|----------------------------------|----------------------|
| S1 | Central contribution (LLM strategist with typed function calls) is explicitly *not implemented or evaluated*; the paper evaluates only non-LLM proxies | Abstract, §1 contribution 1–3, §4.2, §7.1 | C | The title/claim and the evidence diverge; v3 is a proposal document, not a research article | Implement a real LLM strategist (schema-constrained tool calls) and evaluate it | Phase 3.4; llama.cpp + Qwen2.5-1.5B-Instruct local model; experiment 6.2 | LLM makes ≥1 substantive tool call per episode; tool-call validity rate logged; results reported honestly regardless of sign |
| S2 | No demonstrated adaptive advantage; accuracy saturated (100% for all policies) so the benchmark cannot discriminate | §5.2–5.3 | C | Core hypothesis (A: adaptive decomposition) untestable | Build discriminative benchmark where arms have complementary strengths (Phase 5) | Template-level splits; hard instances; direct-vs-decomposition complementarity audit | Benchmark validated: measurable per-arm success/cost variance across instances (pilot check before confirmatory runs) |
| S3 | Novelty claim ambiguous vs Select-Then-Decompose, AlphaIntegrator, external LADDER | §1, §2.3, Table 1 | C | Risk of rejection for insufficient novelty | Novelty audit; narrow claims to verified deltas: typed symbolic DAG + reconstruction obligations + verifier-backed cross-episode memory under budget | Phase 2.2 web-verified audit; head-to-head comparisons (6.4–6.5) | `AUDIT_REPORT` §L + manuscript §2 state verified deltas with citations checked against original papers |
| S4 | Four research dimensions (A adaptive, B experience, C verification, D efficiency) never formally posed as testable hypotheses | §1, §6 | M | Without hypotheses, results cannot be interpreted | Formalize H1–H4 (+H5 retention if tested) with metrics and decision rules | `EXPERIMENTAL_PROTOCOL.md` | Each result section maps to a hypothesis with supported/unsupported verdict |
| S5 | Continual retention claimed as *possible* contribution with no experiment | §1 (contribution 3), §4.3 | M | Risk of overclaiming | Run retention experiment (family A→B→A) or drop claim | Phase 7.3 | Either forgetting metrics reported or claim removed |
| S6 | No scientific interpretation of negative results beyond pilot (fixed faster) | §5.3, §8 | M | v3 correctly hedges but never resolves | Interpretation section driven by actual v4 results | Phase 9 | Every table/figure has an interpretive paragraph; hypotheses verdicts explicit |

## B. IMPLEMENTATION DEFICIENCIES

| # | Deficiency | Location | Sev | Importance | Resolution | Needed work | Verification |
|---|-----------|----------|----|-----------|------------|-------------|--------------|
| I1 | **No code exists in workspace** — prototype described in v3 is unavailable | §4.1, §5 | C | Reproducibility impossible; all claims unverifiable | Rebuild full system with tests and provenance | Phase 3 entirely | `pytest` suite green; code in `src/lasd/` |
| I2 | Decomposition portfolio = 1 non-direct arm per family (trivially weak) | §4.1 Table 2, §7.1 | C | Cannot test adaptive selection among *substantive* transformations | ≥4 operators per family with real differing semantics (product/chain/substitution/parts/partial fractions/factorization/…) | Phase 3.2 | Each operator has schema+preconditions+reconstruction+tests; applicability enforced |
| I3 | Root-level control only: no recursive decomposition, no persistent DAG, no backtracking, no parallel subgoals | §4.1, §7.1 | C | "Subproblem graph" is a design sketch | Implement DAG executor with topological execution, recursion, cycle/dupe detection, bounded retries, backtracking, abstention | Phase 3.3 | DAG coverage & reconstruction-completeness validators; tests incl. cycle/dup/failure paths |
| I4 | No LLM interface layer; no function-calling schema; no auditable decision record | §4.2 | C | — | Separate `strategist/` module; grammar-constrained JSON tool calls; full traces | Phase 3.4 | Malformed-call rejection tests; trace schema logged per episode |
| I5 | Experience memory not implemented (store/retrieve/influence) | §4.3 | C | Contribution 3 unevidenced | Implement memory configs: none/recent/kNN-retrieval/full/bandit-stats/LLM+evidence; enforce no-self-leak (decision before outcome) | Phase 3.5 | Unit tests proving an episode's outcome cannot enter its own decision; contamination audit |
| I6 | No budgets: no wall-time/memory/depth/subgoal/retry/token enforcement; no exhaustion-vs-failure distinction | §4.2, §7.1 | M | Resource claims impossible; hangs possible | Budget object + enforcement at each layer + typed `budget_exhausted` status | Phase 3.6 | Budget tests: induced exhaustion returns distinct status, never conflated with math failure |
| I7 | Solver/verifier share SymPy (equation verifier literally calls `solveset`) | §4.5, §7.3 | C | Shared-defect risk undermines "verifier-backed" | Build SymPy-free checker suite: exact Fraction polynomial engine, own evaluator, forward AD (dual numbers), Sturm counting, own quadrature | Phase 4.1 | Import-linter test: `lasd/verify/*` imports no sympy; mutation tests measure false accepts/rejects |
| I8 | No typed error taxonomy (invalid identity / unsatisfied reconstruction / unsupported / timeout) as executable codes | §4.2 | M | Recovery loop undefined | Enumerated error codes carried through DAG and memory | Phase 3.3/3.6 | Errors classified in logs; recovery experiment uses them |
| I9 | Reward λ, features, reward function are engineering defaults, unvalidated | §3 | M | Tuning on test would leak | Fix reward/features on validation set only; document in protocol | Phase 5/6 protocol | Protocol file records pre-experiment choices with timestamps |

## C. METHODOLOGICAL DEFICIENCIES

| # | Deficiency | Location | Sev | Importance | Resolution | Needed work | Verification |
|---|-----------|----------|----|-----------|------------|-------------|--------------|
| M1 | 100 instances, 25/family, one seed, no splits | §5.1, §7.2 | C | No generalization evidence | 12,000-instance design: 6000/2000/2000/2000 with template-level split + prequential stream (scale justified by compute if reduced, disclosed) | Phase 5 | Split manifests + SHA-256 hashes; zero template overlap across splits (checked) |
| M2 | No train/val/test separation; generator "developed and inspected in same environment" | §7.2 | C | Researcher degrees of freedom | Freeze generator + protocol before confirmatory run; val used for all choices | Protocol + frozen config hash | Config hash recorded in results; no post-hoc test inspection for decisions |
| M3 | No IID/OOD distinction; no chronological stream | §6.2 | M | — | IID test = in-distribution templates (disjoint params/templates); OOD = shifted template pool; separate prequential stream | Phase 5.1, 7.1–7.2 | Manifests show disjointness; frozen run has zero memory updates |
| M4 | Repeats on identical cases misused as if independent (acknowledged but still the only evidence) | §5.1 | M | — | Paired per-instance analysis; process repeats only for timing variance | Phase 8 | Stats script uses per-instance pairing; ledger notes |
| M5 | Baseline set incomplete vs §6 plan (13 comparisons specified but none executed) | §6.1 | C | — | Implement & run all technically applicable baselines; mark N/A where not applicable | Phase 6 | Results table covers every baseline with status (run/N/A/non-reproduced) |
| M6 | External comparisons (S&D, AlphaIntegrator, LADDER) not executed; reproduction feasibility unknown | §6.1 | C | Core positioning untested | Feasibility triage: implement S&D-style analogue with matched local LLM; document non-reproduction for AlphaIntegrator/LADDER with reasons; no cross-paper number comparisons | Phase 6.4–6.5 | Analogue code + label "not a faithful reproduction"; non-reproduction statement in manuscript |
| M7 | No ablation plan tied to contributions | §6 (implied) | M | — | 8 ablations mapping to H1–H4 | Phase 6.7 | Ablation table with hypothesis column |
| M8 | Oracle definition missing (retrospective upper bound not operationalized) | §4.4, §6.1 | m | — | Per-instance best-arm oracle executed on test instances (cost reported, non-deployable) | Phase 6.1 | Oracle computed post-hoc from all-arm executions; marked non-deployable |
| M9 | Adversarial/unsupported instances absent | §6 (implied), §7.2 | M | Abstention/robustness untested | Add unsupported + adversarial strata (documented, separately scored) | Phase 5.2 | Strata flagged in manifest; reported separately |

## D. FORMALIZATION / MATHEMATICAL DEFICIENCIES

| # | Deficiency | Location | Sev | Importance | Resolution | Needed work | Verification |
|---|-----------|----------|----|-----------|------------|-------------|--------------|
| F1 | Reconstruction obligations described in prose, never defined as checkable predicates | §3, §4.1 | C | "Verifier-backed" undefined | Formal definitions: transformation soundness, obligation O(G, children), satisfaction check; per-operator obligations | §5 of v4 + `lasd/verify` code | Each operator's obligation has an executable checker + tests |
| F2 | No termination argument for recursive decomposition | §3 | M | Recursion could diverge | Depth/subgoal bounds + measure argument (each decomposition strictly reduces a complexity measure) in formalization | Design + v4 §5 | Code enforces bounds; measure monotonicity tested per operator |
| F3 | Applicability conditions never formalized (only prose) | §3, §4.2 | M | — | Precondition predicates per operator (executable) | Phase 3.2 | Precondition tests incl. near-miss negatives |
| F4 | Reward function presented as both "engineering default" and used for bandit updates without sensitivity analysis | §3, §7.4 | m | — | Fix on val; sensitivity check (λ ∈ {0, 0.01, 0.1}) on val only | Phase 6 | Sensitivity reported in appendix |
| F5 | Graph formalism (DAG, nodes, edges) lacks definitions of duplicate-subgoal detection, cycle detection, failure propagation | §3 | M | — | Formal definitions + executable checks | Phase 3.3 | Validator tests |
| F6 | No trusted-computing-boundary statement for verification claims | §4.5, §7.3 | C | Overclaim risk | Explicit TCB section: what is checked exactly, what assumptions (numeric tolerance, evaluator correctness), what is NOT claimed (formal proof) | v4 verification section + docs | Boundary documented; wording audit in Phase 14 |

## E. EXPERIMENTAL DEFICIENCIES

| # | Deficiency | Location | Sev | Resolution | Needed work | Verification |
|---|-----------|----------|----|------------|-------------|--------------|
| E1 | No confirmatory experiments of any kind | §6 | C | Execute full protocol | Phase 6–7 scripts + raw JSON results | Results files exist, hash-logged, reproducible by script |
| E2 | No independent generator validation | — | M | Validate before experiments: ground-truth replay, solvability, distribution audit | Phase 5.3 | Validation report with pass criteria |
| E3 | Timing measured without isolation/affinity; no p95 per policy on hard strata | §5.1, §7.5 | m | Isolated processes, declared hardware, per-stratum latency | Phase 8.2 | Environment block in results |
| E4 | LLM cost dimensions (tokens, calls, latency) undefined | §4.6 | M | Token accounting via llama.cpp usage; report per policy | Phase 6.2 | Token counters in logs |
| E5 | No energy/FLOP measurement capability (correctly declared) | §5.4 | m | Keep "not measured" statement; add CPU-time and RSS only | — | Consistency check in v4 |

## F. STATISTICAL DEFICIENCIES

| # | Deficiency | Location | Sev | Resolution | Needed work | Verification |
|---|-----------|----------|----|------------|-------------|--------------|
| T1 | No inferential statistics anywhere (no CIs, effect sizes, tests) | all | C | Paired bootstrap CIs; McNemar (binary success); Wilcoxon signed-rank (cost); Holm correction; Cliff's delta/Cohen's d; per-family + macro | `scripts/stats.py` | Reproduces every number in statistical tables |
| T2 | No multiple-comparison handling across ~13 policies | §6.1 | M | Holm–Bonferroni within hypothesis families | stats pipeline | Corrected p-values reported |
| T3 | No power/precision justification for sample sizes | — | M | Precision analysis: binomial CI half-width at n=500/family-stratum; document | Protocol | Documented in `EXPERIMENTAL_PROTOCOL.md` |
| T4 | 500 presentations ≠ 500 observations acknowledged but not structurally fixed | §7.2 | M | Unit of analysis = unique instance; repeats only for timing | Stats script design | Ledger + manuscript wording |
| T5 | No learning curves / block-wise online metrics defined | §6.2 | M | Cumulative regret vs oracle, block accuracy | Phase 7.2/8.3 | Figures generated from stream logs |

## G. REPRODUCIBILITY DEFICIENCIES

| # | Deficiency | Sev | Resolution | Verification |
|---|-----------|----|------------|--------------|
| R1 | No code, seeds, configs, environment spec in workspace | C | Full repo: `src/`, `scripts/`, `env/requirements.txt`, seeds, config hashes, README | Fresh-clone rerun instructions validated |
| R2 | Data/code availability section empty | C | Written with real paths, hashes, license note | Section filled; hash values match files |
| R3 | No raw results provenance (timestamps, versions, model id) | M | Every results JSON carries: timestamp, git-less config hash, model file SHA-256, sympy/python versions, seed | Schema check script |
| R4 | Model identifiers for any future LLM run unspecified | M | Record GGUF SHA-256, llama-cpp version, decoding params | Logged in results |
| R5 | No figure/table reproducibility scripts | M | All figures/tables generated by `scripts/make_figures.py`, `scripts/make_tables.py` from `results/` | Regeneration check |

## H. LITERATURE & CITATION ISSUES

| # | Issue | Location | Sev | Resolution |
|---|-------|----------|----|------------|
| L1 | Key citations (S&D EMNLP 2025 DOI, AlphaIntegrator arXiv, LADDER arXiv, PILOT) not verified against sources | Refs 26, 34, 40, 41 | C | Web verification of metadata/DOI/status (Phase 12.1); fix or flag each |
| L2 | Reference [18] (Meta-LADDER abstract) has ResearchGate URL, no DOI; provenance only | Ref 18 | m | Keep as provenance with explicit non-evaluation label (v3 already does); verify URL reachable |
| L3 | Missing related work likely: prompting-for-selection baselines, verification-of-LLM-math (e.g., proof-carrying/step-verification lines), symbolic regression? | §2 | M | Add 2–4 verified primary references if relevant after novelty audit |
| L4 | In-text citation numbering vs bibliography consistency unchecked | all | M | Automated cross-check script in Phase 12.2 |
| L5 | Some refs lack DOI (arXiv entries) — acceptable if status correct | various | m | Verify arXiv IDs |

## I. FORMATTING & PUBLICATION ISSUES

| # | Issue | Sev | Resolution |
|---|-------|----|------------|
| P1 | Empty Data/Code and Declarations sections | C | Fill with real statements; author-input placeholders only for funding/COI/contributions |
| P2 | No PDF/DOCX deliverable; markdown only with ASCII-art figure placeholders | C | Generate v4 DOCX (python-docx) + PDF (HTML→Chromium) with real figures |
| P3 | Figures 1–2 are ASCII art, not publication quality | M | Programmatic matplotlib figures from real data (≥10) |
| P4 | Table 1 mixes proposed vs implemented; must be updated to actual implemented system | M | Rebuild Table 1 with implemented-vs-related distinctions |
| P5 | No journal target structure; section scheme is internal | M | Restructure to 19-section journal format (Phase 10) |
| P6 | Line-break/hyphenation artifacts ("headtohead", "schemaconstrained") in v3 | m | Fixed in v4 rewrite |
| P7 | No notation table / algorithm pseudocode | M | Add notation table + 5 algorithms |

---

## DEFICIENCY → PHASE MAPPING (traceability)

- S1,I1,I4,I5,I6,F1–F5 → Phase 3 (architecture) + Phase 4 (verification)
- S2,M1,M2,M3,M9,E2 → Phase 5 (benchmark)
- S3,M5,M6,M7,M8,E1 → Phase 6 (experiments)
- S4,T1–T5 → Protocol + Phase 8 (statistics)
- S5,M3 → Phase 7 (continual adaptation)
- S6,T*, E3–E5 → Phase 8–9 (analysis & interpretation)
- R1–R5,P1–P7 → Phase 10–12 (manuscript, figures, references)
- L1–L5 → Phase 2 + Phase 12 (reference audit)
- Journals → Phase 13; final adversarial review → Phase 14

## TOP-RISK REGISTER
1. **Local 1.5B LLM may select strategies near chance** → risk to H1. Mitigation: report honestly; design prompt+retrieval variants; if chance, contribution narrows to (i) benchmark+verification infrastructure, (ii) negative-result analysis of LLM-vs-bandit selection (still publishable if framed as controlled study), (iii) DAG/verification methodology.
2. **Compute limits** (2 cores, 1.9 GB RAM) → mitigate with stratified LLM subsamples (preregistered), constrained decoding (short outputs), checkpointed runs.
3. **Benchmark too easy** → run complementarity audit *before* confirmatory runs; strengthen generator if all arms tie.
4. **Independent verifier false-rejects valid results** → calibrate tolerances on validation only; measure both error rates.

*End of audit. Task ledger: `RESEARCH_TASK_LEDGER.md`.*


## STATUS UPDATE (2026-12-16)
- Phase 10 pipeline VERIFIED: `scripts/build_manuscript.py` builds
  `LASD_MANUSCRIPT_v4.docx` + `.pdf` (16 pp, 41 refs merged from v3
  backup, appendix intact); 10 RESULTS-PENDING blocks await experiment
  completion. Draft parts: `docs/manuscript_v4_draft.md` (§1–§4) +
  `manuscript_v4_draft_part2.md` (§5–§19).
- Analysis engine fixed and verified on partial sweep data
  (filename-based arm keys incl. ablation tags, sweeps/ globs,
  oracle_retro arm from op_audit; fig04/fig11 schema fixes).
- Waves running: nonllm 15/36 (runner1+runner2 disjoint), preq
  non-LLM COMPLETE (4/4 adaptive arms, failures=0), figures 8/12.
- Readiness report: `docs/SUBMISSION_READINESS_REPORT.md` (G1–G5
  GREEN, G6–G11 AMBER, G14–G15 RED with honest blockers).
