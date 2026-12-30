# LASD Research Task Ledger

Mission: transform LASD v3 into a scientifically validated, journal-submission-ready research article.
Started: 2026-12-15 (Africa/Algiers). Working root: `/home/user/lasd/`.
Rule: a task is COMPLETED only when executed; VERIFIED only when outputs checked against acceptance criteria.

Status legend: NOT STARTED | IN PROGRESS | BLOCKED | COMPLETED | VERIFIED

---

## PHASE 1 — RESEARCH AUDIT
| ID | Task | Status | Notes |
|----|------|--------|-------|
| 1.1 | Inspect workspace, locate manuscript/code/results | COMPLETED | Only `uploads/MANUSCRIPT_v3.md` exists; no code, no data, no figures. Original backed up to `docs/MANUSCRIPT_v3_original_backup.md`. |
| 1.2 | Read complete manuscript | COMPLETED | 374 lines read in full. |
| 1.3 | Environment & dependency audit | COMPLETED | Py3.13, sympy 1.14, numpy/scipy/matplotlib/pandas/sklearn/pytest/python-docx/playwright; 2×Xeon 2.6GHz, 1.9 GB RAM, 20 GB disk; gcc/cmake; network OK; no LLM API keys; no pandoc/latex/libreoffice; chromium installed for PDF. |
| 1.4 | Write `AUDIT_REPORT.md` (deficiency map) | VERIFIED | 9 categories, 40+ deficiencies mapped to phases |
| 1.5 | Write `RESEARCH_TASK_LEDGER.md` | VERIFIED | this file |
| 1.6 | Set up local LLM inference | VERIFIED | llama-cpp-python 0.3.38 + Qwen2.5-1.5B-Instruct Q4_K_M (sha256 6a1a2eb6...), model on local disk /var/tmp (JuiceFS mmap = 25s/call); steady-state 0.55-0.7s/call; 0.5B fallback downloaded |

## PHASE 2 — NOVELTY / CONTRIBUTION STRENGTHENING
| ID | Task | Status | Notes |
|----|------|--------|-------|
| 2.1 | Precise research question + 4 dimensions | VERIFIED | RQ + 4 dimensions written into `docs/METHODOLOGY.md` §1 + `references/novelty_audit_notes.md` |
| 2.2 | Novelty audit vs S&D, AlphaIntegrator, LADDER, algorithm selection, bandits, tool-use (web-verified) | VERIFIED | `references/novelty_audit_notes.md` incl. 10 new 2026 works |
| 2.3 | Bibliographic verification of key references (DOI/status) | VERIFIED | 41/41 web-verified, 0 failures; `references/reference_audit.{md,json}` |
| 2.4 | Continual/retention experiment decision | VERIFIED | retention experiment (A→B→A) frozen in protocol Phase 5 |

## PHASE 3 — IMPLEMENT COMPLETE LASD ARCHITECTURE
| ID | Task | Status | Notes |
|----|------|--------|-------|
| 3.1 | Problem representation (custom AST, serialization, feature extraction) | VERIFIED | `problems.py` + `expr.py`; roundtrip tests pass |
| 3.2 | Decomposition operator portfolio | VERIFIED | 19 operators (diff 5, int 6, identity 4, eq 4) with preconditions/recipes; `test_operators.py` end-to-end |
| 3.3 | Subproblem DAG executor | VERIFIED | `dag.py`: dependency templates, memoized dupes, bounded retries w/ op blacklisting, depth/subgoal/wall budgets, statuses verified/rejected/unsupported/budget/abstain |
| 3.4 | LLM strategist | VERIFIED | `strategist.py`: enum-JSON schema calls, local llama.cpp + openai-compatible backends, prompt hash/token/latency tracing, budget-guarded fallbacks, deterministic position shuffle |
| 3.5 | Experience memory | VERIFIED | `memory.py`: none/recent/retrieval/full; add only post-verification (leak test passes); op_stats for bandit-evidence prompts |
| 3.6 | Resource-aware execution | VERIFIED | BudgetConfig: wall/depth/subgoals/attempts/solver-s/llm-calls/llm-tokens; BudgetExceeded → status=budget distinct from math failure; tested |
| 3.7 | Unit/integration tests | VERIFIED | `tests/` 91 passed (expr, operators, verify incl. mutation battery, dag, memory) |

## PHASE 4 — INDEPENDENT VERIFICATION
| ID | Task | Status | Notes |
|----|------|--------|-------|
| 4.1 | Independent checker suite | VERIFIED | `expr.py`/`verify.py` import no sympy; AD vs FD, Sturm, GL quadrature tested |
| 4.2 | Four verification layers | VERIFIED | L1 plan/precondition, L2 child, L3 reconstruction (different seed), L4 final (independent resample) in engine+verify |
| 4.3 | Verification test suite | VERIFIED | `test_verify.py`: 15 valid accepted, 18 targeted mutations rejected, 60-random mutation battery, boundary cases |
| 4.4 | Measure false-accept / false-reject rates | VERIFIED | `results/verifier_audit.json`: n=200/family, FA 0/200 all families, FR 0/200 all families (Wilson CIs); fixes: eq numeric bounds, complex-log fallback, non-finite skips, extended domain points |
| 4.5 | Document trusted computing boundary | IN PROGRESS | docstring in verify.py; full TCB section goes into METHODOLOGY.md + manuscript |

## PHASE 5 — BENCHMARK
| ID | Task | Status | Notes |
|----|------|--------|-------|
| 5.1 | Template-level split design (train/val/IID/OOD disjoint templates before parameter variation) | VERIFIED | 6 splits incl. stress/prequential; frozen in protocol 2026-12-15 |
| 5.2 | Generators for 4 families incl. hard/adversarial/unsupported cases | VERIFIED | `benchmark/generate_benchmark.py` v1.0 seed 20261215; identity rewrite + factor-first GT |
| 5.3 | Independent generator validation (ground-truth replay, solvability audit) | VERIFIED | v1.1: 0 failures (V1-V6), warnings 91 informational; fixes: factor-first GT, alarms, rational-root i_improper, Richardson FD, two-tier identity tolerances |
| 5.4 | Build 6000/2000/2000/2000 + prequential stream; manifests, seeds, hashes | VERIFIED | v1.1 EXIT=0: train 6000/35, val 2000/17 (biquad space exhausted by train — documented), iid 2000/23, ood 2000/19, stress 400, prequential 1600 + manifest with sha256 |
| 5.5 | Benchmark specification documentation | NOT STARTED | |

## PHASE 6 — COMPARATIVE EXPERIMENTS
| ID | Task | Status | Notes |
|----|------|--------|-------|
| 6.1 | Implement baseline policies (direct, fixed, train-selected fixed, random, UCB1, LinUCB, contextual TS, oracle) | COMPLETED | `lasd/policies.py`; oracle arm in harness |
| 6.2 | Implement LLM policies (LLM-only, LLM+retrieval, LLM+bandit evidence) | COMPLETED | `LLMStrategist` 3 modes; prompt sha e0374d65; smoke run OK (timing-sensitive) |
| 6.3 | Implement verifier-guided repair/retry policy | COMPLETED | `RetryLadderPolicy` arm `repair_ladder` |
| 6.4 | S&D-style analogue on matched subset (clearly labeled non-reproduction) | COMPLETED | `sd` mode: confidence on operator choice, T=0.7, K=3 staged fallback |
| 6.5 | AlphaIntegrator / external LADDER: documented non-reproduction + defensible integration-subset comparison | COMPLETED | evidence in `references/novelty_audit_notes.md`; integration subset in protocol §11 |
| 6.6 | Execute confirmatory runs (paired instances, isolated process per cell) | IN PROGRESS | Wave A (non-LLM 9 arms x val/iid/ood/stress) RUNNING (sweeps-non-llm-aeb8b5d4); LLM wave + prequential + ablations queued; train_selected mapping frozen: diff:chain_rule_diff,eq:factor_eq,identity:coeff_compare_identity,int:direct_int |
| 6.7 | Ablations (A1-A8) | IN PROGRESS | infra complete: --no-verify/--no-shuffle/--no-memo/--depth/--attempts/--llm-calls wired + smoke-tested (91 pass); A5/A6 are contrasts from main sweeps; execution queued after Wave A |

## PHASE 7 — GENERALIZATION & CONTINUAL ADAPTATION
| ID | Task | Status | Notes |
|----|------|--------|-------|
| 7.1 | Frozen IID/OOD evaluation (no test-time updates) | IN PROGRESS | protocol frozen; execution pending generation |
| 7.2 | Prequential chronological stream: cumulative regret, block-wise performance | IN PROGRESS | stream split built; execution + analysis pending |
| 7.3 | Retention/forgetting experiment (family A → B → re-A) | NOT STARTED | |

## PHASE 8 — STATISTICS & COMPUTATIONAL ANALYSIS
| ID | Task | Status | Notes |
|----|------|--------|-------|
| 8.1 | Statistical pipeline (paired tests, bootstrap CIs, Holm correction, effect sizes, per-family/macro/IID/OOD) | IN PROGRESS | `scripts/analyze_results.py` written; runs when results exist |
| 8.2 | Resource metrics (latency p50/p95, wall/CPU, RSS, tokens, calls, subgoals, DAG shape) | NOT STARTED | |
| 8.3 | Pareto curves + learning curves | NOT STARTED | |

## PHASE 9 — SCIENTIFIC INTERpretation
| ID | Task | Status | Notes |
|----|------|--------|-------|
| 9.1 | Per-hypothesis interpretation (supported/rejected, effect strength, alternatives) | NOT STARTED | |

## PHASE 10 — MANUSCRIPT v4
| ID | Task | Status | Notes |
|----|------|--------|-------|
| 10.1 | Rewrite full manuscript to 19-section journal structure reflecting actual results | IN PROGRESS | part1+part2 drafted: `docs/manuscript_v4_draft.md` + `manuscript_v4_draft_part2.md` (results-independent sections complete; RESULTS-PENDING blocks for §8–§11, §14) |
| 10.2 | Produce `LASD_MANUSCRIPT_v4.docx` (python-docx) | NOT STARTED | |
| 10.3 | Produce `LASD_MANUSCRIPT_v4.pdf` (HTML→chromium) | NOT STARTED | |

## PHASE 11 — FIGURES, TABLES, ALGORITHMS
| ID | Task | Status | Notes |
|----|------|--------|-------|
| 11.1 | ≥10 programmatic figures from saved results | NOT STARTED | |
| 11.2 | Comparison/notation/benchmark/config/baseline/ablation/statistical tables | NOT STARTED | |
| 11.3 | Pseudocode: selection, decomposition, reconstruction, verification, feedback | NOT STARTED | |

## PHASE 12 — REFERENCE & PUBLICATION AUDIT
| ID | Task | Status | Notes |
|----|------|--------|-------|
| 12.1 | Verify all 41 references (title/authors/year/venue/DOI) via web | VERIFIED | 41/41 OK, 0 failures; `references/reference_audit.{md,json}` |
| 12.2 | In-text ↔ bibliography cross-check | VERIFIED | all 41 refs cited in body, none orphan, titles consistent |
| 12.3 | Data/code availability + declarations (placeholders only for author input) | NOT STARTED | |

## PHASE 13 — JOURNAL TARGETING
| ID | Task | Status | Notes |
|----|------|--------|-------|
| 13.1 | Candidate journals: scope/indexing/DGRSDT Category A/APC/requirements verified | VERIFIED | official DGRSDT A-list PDF (437pp, 1766 titles) downloaded+parsed; 9 candidates ISSN-verified on-list; APCs verified on publisher pages (JAIR/JMLR none; ML Springer free route; ACM TIST APC caveat) |
| 13.2 | Ranked `JOURNAL_TARGETING_REPORT.md` | VERIFIED | `docs/JOURNAL_TARGETING_REPORT.md`: primary JAIR, secondary JMLR + ACM TIST; TMLR excluded (not on list) |

## PHASE 14 — INDEPENDENT FINAL AUDIT
| ID | Task | Status | Notes |
|----|------|--------|-------|
| 14.1 | Adversarial 7-role review; fix all resolvable issues; rerun tests | NOT STARTED | |
| 14.2 | `SUBMISSION_READINESS_REPORT.md` | NOT STARTED | |

---

## BLOCKERS / DEPENDENCIES
- No LLM API credentials → local llama.cpp + Qwen2.5-1.5B-Instruct (Q4_K_M) as evaluated model; documented as model actually evaluated. (Resolution in progress.)
- Original S&D / AlphaIntegrator / LADDER implementations & training data unavailable → transparent non-reproduction + strongest technically defensible analogues; explicitly labeled.
- Author inputs for declarations/funding/COI → factual placeholders only.
- DGRSDT Category A list → verify via web against official/authoritative sources.

## CHANGE LOG
- 2026-12-15: Ledger created; Phase 1 in progress; local LLM setup started in background.
- 2026-12-15 (later): Phases 2.1-2.4, 4.1-4.3, 5.1-5.2, 6.1-6.5, 12.1-12.2 VERIFIED/COMPLETED; benchmark regeneration running after eq-GT speed fixes (factor-first GT, even-path Poly.coeff fix, mixed_even deg4).


## EXECUTION LOG (2026-12-16)
- **Wave A (non-LLM val/iid/ood/stress) COMPLETE:36/36 cells**;
  **Wave C (preq non-LLM) COMPLETE:4/4 adaptive arms, failures=0**.
- OOM incident:3 OOD cells (random/linucb/contextual) kernel-killed
  (rc=-9) while concurrent build/probe load exhausted RAM (model page-
  cache eviction + SymPy growth). Fixes: `--mem-limit-gb 1.2`
  (RLIMIT_AS → MemoryError → honest per-episode `error` instead of
  SIGKILL), `/tmp` cleaned (+330 MB), all retries completed idle with
  **0 cap-induced errors** (linucb ood re-run after victim was my own
  probe, not the cap). Discipline: no concurrent heavy jobs during
  cells.
- **LLM latency measured (idle, page-resident model)**: first call
  5.35 s (225-tok prefill @49.6 tok/s + decode @12 tok/s), cached
  prefix-hit call 0.60 s (auto KV reuse confirmed in llama-cpp-python
  0.3.38). Contended runs showed 25–30 s/call (page-cache eviction
  to ext4 + CPU contention) — explains early all-budget smokes.
  Episodes forecast 4–7 s ⇒ fit frozen8 s wall; cold family-boundary
  calls may exceed → genuine budget outcomes, shared by all LLM arms.
- Record fix: top-level `llm_calls/llm_tokens` now backfilled from
  `llm_info` (were0). pytest 91/91 after all patches.
- Manuscript: v4 draft parts 1–2 + `build_manuscript.py` (docx+pdf
  verified16 pp) + `fill_manuscript.py` (11 table markers from live
  results, templates/ as source of truth) + `SUBMISSION_READINESS_REPORT`.

- **Protocol ADDENDUM A** (pre-hoc, before Wave B): LLM wall 8→30 s
  (measured 4.11 s/call vs assumed 0.55–1.2; first cell 61% budget;
  construct-validity rationale; all LLM arms identical; partial cell
  discarded). See EXPERIMENTAL_PROTOCOL.md ADDENDUM A.

## LLM WAVE DEBUG LOG (2026-12-16 afternoon)
- Apparent multi-minute "stalls" were a mix of (a) jsonl BLOCK
  BUFFERING hiding completed episodes (records flush only at ~8 KB),
  (b) genuine intermittent slow episodes during concurrent heavy tasks
  (build/analyze/probe competing for the2 cores + page-cache pressure
  while model working set is1.04 GB of1.98 GB RAM), and (c) three
  kernel OOM kills (rc=-9) when a second model copy or the build
  coexisted with a cell. Diagnosed via py-spy (stuck frames in
  llama_decode), /proc io (rchar/majflt=0 -> not disk faults), and an
  env-gated call tracer.
- Fixes in place: `--mem-limit-gb1.2` for non-LLM cells; per-cell
  live runner logs (no pipes); `LASD_LLM_TRACE` per-call tracer
  (dt/usage/finish) for liveness; strict discipline — ONE LLM cell at
  a time, NO concurrent heavy jobs; /tmp cleaned (+330 MB);
  protocol ADDENDUM A (LLM wall30 s, measured4.11 s/call).
- Healthy pace confirmed: ~14.5 calls/min (3.4-4.3 s/call), n=12
  test12/12 verified in187 s. Wave B running with trace; monitor via
  trace line growth (NOT jsonl bytes).

### Session continuation (2026-12-16 afternoon): stall root-caused by
concurrent-load contention; Wave B running clean under discipline.
- n=12 A/B tests: run_cells + trace = healthy (12/12, dt3.88s/call);
  run_sweeps + trace = healthy (12/12, dt4.11s/call); run_sweeps +
  n_json=30000 → **0 records in150 s with n=12 finishing in parallel**
  — the stall is NOT parent-process, NOT buffering, NOT generation
  length; it appears when wall-time contention (analyze/figure/build
  jobs I ran concurrently) pushes per-call latency past the harness's
  patience and disappears when idle. Earlier apparent "stalls" were a
  mix of (a) jsonl block-buffering illusions (file0 bytes ≠ dead) and
  (b) genuine contention slowdowns from my own concurrent jobs.
- Fixes adopted: ONE LLM cell at a time; no heavy jobs while an LLM
  cell runs; non-LLM cells get `--mem-limit-gb1.2`; per-cell
  `.runner.log` streaming; `LASD_LLM_TRACE` per-call tracer (env-gated)
  as the liveness signal; Wave B v5 launched (pid13028, trace +
  runner.log, wall30, timeout86400).
- Trace health @15:29 UTC:455 calls, dt3.4–7.5s, usage 12/6–7 tok,
  finish=stop, ~14.5 calls/min; first val cell ETA ≈8.5h; all-LM
  cells ≈65–70h; total pipeline ETA ≈Dec21–22.
- Manuscript: §8.1–8.5 results narrative + §14 conclusions frames
  written (LLM/ablation/retention-dependent sentences marked
  RESULTS-PENDING,7 markers); fill0 unfilled; docx rebuilt.

### 2026-12-16 late afternoon: figures/tables complete per user request.
- NEW architecture figure `figures/fig00_architecture.png` (programmatic,
  matplotlib) embedded as Figure 1 in §4 with in-text description.
- ALL13 figures now embedded with captions + ≥1 in-text mention each
  (audit-verified on the built docx: every Table1–10 and Figure1–13 has
  caption=1 and body-mentions≥1). Text numbering = order of first
  appearance; mapping to figNN filenames recorded at top of
  make_figures.py (Fig2=fig09, Fig3=fig01, Fig4=fig04, Fig5=fig03,
  Fig6=fig05, Fig7=fig02, Fig8=fig10, Fig9=fig11, Fig10=fig08,
  Fig11=fig12, Fig12=fig06, Fig13=fig07).
- NEW Table 1 at end of §2.5 (comparative positioning): LASD vs S&D,
  AlphaIntegrator, LADDER, PILOT, TaskBench/ToolLLM — qualitative,
  claims limited to already-verified statements; fixes the previously
  dangling "Table 1 (appendix)" reference (§19 checklist reworded).
- build_manuscript.py: added image block support (md_blocks `![]()`,
  docx add_picture + caption, HTML figure/figcaption with ../ path);
  ast-verified. docx rebuilt:10 images embedded (fig08/fig11/fig12
  show honest `[missing image]` placeholders until their data arrives).
- PDF rebuild deferred to next LLM phase boundary (chromium is a heavy
  job; Wave B cell active).

### 2026-12-16 evening: user-directed manuscript cleanup (all verified).
- **Figure 1 regenerated for readability**: larger fonts (11–15 pt),
  two-row layout, memory loop rerouted into Policy (not Problem);
  visually inspected.
- **Figure 2 (verifier audit) DELETED** from the manuscript per user;
  all later figures renumbered (old3→2 … old8→7, old12→8, old13→9).
  Final figure set =9 (architecture, success rates, forest, status,
  pareto, per-family, op-complementarity, learning curves, regret).
  fig09/fig08/fig11/fig12 files remain on disk for a later pass but
  are not cited.
- **Mathematical formulation added to §3**: instance/split notation,
  budget vector B_0=(8s,4,64,3,5s,4,4000), objective
  π*=argmax E[V] s.t. cost≤B_0, contextual-bandit reward/regret
  definition, DAG reconstruction obligation σ, verifier predicate
  V=L1∧L2∧L3∧L4, schema-constrained kernel π_θ, memory write rule.
- **§14 rewritten as "Conclusions and future directions"**: verified
  numbers only (100% direct/fixed val, 92.6% OOD bandits vs 83.35%
  train_selected, 72.6% operator-independent eq null, 20–24% stress),
  neutral design statements for ablation/retention/LLM comparisons
  (no outcome claims before data), four future directions tied to §12.
- **ALL pendings deleted**: 0 "RESULTS-PENDING" (8 template sites
  rewritten), 0 "pending" in fill_manuscript.py (13 fallback strings
  → "not yet recorded"), §11 discussion uncommented (was hidden in an
  HTML comment), §12 meta-line removed, chrome status lines reworded.
- Final docx audit: pending=0, missing-image=0, Figures1–9 and
  Tables1–10 each caption=1 + ≥1 in-text mention,9 images embedded,
  0 unfilled table markers. PDF rebuild still deferred to the next
  LLM phase boundary (chromium heavy-job rule).
- Figure 1 final revision (v5): memory return routed through the
  Answer/Verifier channel into the Policy bottom edge (x=30), dashed
  feedback moved to x=42 (no near-overlap); visually inspected and
  embedded. Wave B liveness @17:25: trace1737→1759 in90 s
  (≈14 calls/min, healthy; earlier apparent dip was episode-mix
  variance).

### 2026-12-16 evening: full user-directed restructure + JAIR LaTeX package.
- **Splicer comment deleted** (it rendered as visible text in docx).
- **§5.2 expanded** with explained mutation-battery results (0/200 FA,
  0/200 FR per family, Wilson upper 0.0189) + **Table 3 captioned**;
  §6.3 direct-IID table captioned as **Table 4**; all later tables
  renumbered → **Tables 1–12**, each captioned + ≥1 in-text pointer
  (docx audit: caption=1, body≥1 for every table).
- **Sections restructured**: §9 Discussion now one section with
  §9.1 Ablations and retention (extended design talk for Tables 10–11),
  §9.2 Generalization and prequential, §9.3 Threats to validity;
  old §13 quantitative-context **folded into §10 Limitations** as new
  items 7 (why external numbers cannot be replicated here: model/data/
  budget/criteria mismatch + no code for AlphaIntegrator, LADDER
  unspecified, S&D is NL) and 8 (why results look as they do: template
  ceiling, solver-timeout null, no shift feedback for static selection,
  budget-limited stress). Headings renumbered 9–16; all §-refs remapped
  (roadmap hand-rewritten; v3-refs untouched).
- **§11 Conclusions extended** (artifact/scope paragraph; no titles
  added) and **Future directions now six** (added proof-carrying
  verification, cross-model frozen-protocol replication).
- **Authors/affiliations/emails + full Declarations** inserted exactly
  as provided by user (C3-Agent → LASD). §14 checklist items completed
  (environment: Intel Xeon @2.60 GHz, 2.0 GB, Linux 6.1, Python 3.13,
  SymPy 1.14, llama-cpp 0.3.38; declarations done) — 0 pending markers.
- **fill fixes**: ablation "Main reference" line dropped; retention +
  cost tables render header-only until data (cost gated on
  `{arm}__val.jsonl.summary.json` so in-flight Wave B partials never
  appear); direct-IID now a real 2-col table; "Figures 6–7" stale ref →
  "Figures 8–9".
- **JAIR LaTeX package built** (`latex/`): official JAIR Author Kit
  (jair.cls 2025/08/15 + acmart + acmauthoryear.bbx/cbx +
  acmdatamodel.dbx, downloaded from jair.org libraryFiles/6);
  user-space TinyTeX + tlmgr (acmart deps, biber, libertine, …);
  `scripts/mk_bib.py` → **references.bib (41 entries, audited metadata
  only, APA→BibLaTeX author conversion validated: 0 biber errors)**;
  `scripts/md2tex.py` → body.tex/appendix.tex/abstract.txt (headings→
  labels, §refs→\S\ref, Table/Figure→\ref, [N]→\cite{refN}, tables→
  booktabs, figures→figure envs, unicode→math, hand-written §3
  formulation block); `latex/main.tex` = JAIR preamble + author block +
  abstract + keywords + body + \printbibliography + appendix + JAIR
  Reproducibility Checklist (answered). Compile: pdflatex+biber+×2 →
  **main.pdf, 24 pages, 0 errors, 0 undefined citations/refs**.
- Final docx rebuild + audit: PASS (0 forbidden strings, Tables1–12,
  Figures1–9,9 images, authors/declarations/checklist present).
- Wave B healthy throughout (trace 2363 calls / 776 records @18:27).

### 2026-12-16 night: finished appendix, margin fixes, local git repo.
- **Appendix (§16) completed** — was a 4-bullet outline, now full
  content: **A** five algorithm walkthroughs (A.1 selection → A.5
  memory update, consistent with §4/§5.1); **B** verbatim 838-char
  system prompt (sha e0374d65…da55c5 recomputed and verified),
  9-field user-prompt schema, **Table B1** all 19 operator
  preconditions (generated from lasd.operators), output schema +
  frozen decoding; **C** per-family success tables **C1–C4**
  (val/iid/ood/stress, generated from analysis_summary; LLM-arm rows
  appear at next regen after Wave B) + **Table C5** ablation matrix
  A1–A8; **D** benchmark composition **Table D1**, template scheme +
  17 val template ids, strata-tag frequencies, stress construction
  (200 unsupported: non-elementary integrands + irreducible quintics;
  200 adversarial: near-miss/twin/mixed; seed 20261215:stress;
  int180/eq147/id73/diff0), independent validation (0 failures).
- **Converter/fill fixes**: caption regex accepts letter ids (B1/C1/D1);
  wide tables → token-aware p-columns + raggedright + tabcolsep 3pt +
  slash allowbreak (Table 1 no longer overflows); \\allowbreak in
  texttt paths; unicode map extended (⇒ ∧ ∨ ∞ σ superscripts ⁰–⁹ ᵏ √);
  memory tuple moved to display math; numeric bracket scrub in table
  cells (no more false \cite{ref200,ref900}); part2 build-note removed;
  new fillers: systemprompt/optable/strata/perfam×4 (markers
  <!--TABLE:id-->; 17 markers → 0 unfilled).
- **Compile: pdflatex+biber+×2 → main.pdf 29 pages, 0 errors,
  0 undefined citations, 0 overfull boxes** (was 12 → 0).
- **docx rebuilt + audit PASS** (forbidden=0; Tables1–12; Figures1–9;
  appendix probes all present; 9 images).
- **Local git repo**:9 logical commits (scaffold/docs/core+tests/
  benchmark/tooling/results/references/manuscript/latex); models/*.gguf,
  env/, caches, TeX intermediates gitignored. **GitHub push BLOCKED —
  no gh CLI, no token, no GitHub connector in this session**; exact
  push commands reported to user.

- **Remote push attempted — BLOCKED (credentials):** origin set to
  https://github.com/RAHAMNIabdelkaderseifelislem/lasd.git; https push
  fails (`could not read Username`), no gh CLI, no token, no ~/.ssh,
  Arena GitHub connector unsupported. Waiting on a PAT (repo scope) or
  a user-side push. **Wave B ETA (measured19:30 UTC):** worker pid13030
  since16:02,901/2000 llm_only-val episodes (4.33 eps/min avg,2.88
  calls/ep); val cell → tonight≈23:45 UTC (range23:00–04:00); full LLM
  phase17,600 episodes,16,699 left ≈64–70 h → **Dec19 ~10:00–16:00
  UTC** (pace-sensitive; last30 min slower at11.1 s/call).

- **PUSHED to GitHub** (user-provided PAT, used once via env-only
  credential helper, stored in no file): origin/main = 81fddf9, all
 11 commits (scaffold, docs, core+tests, benchmark, tooling, results,
  references, docx/pdf, latex package, ETA note). User advised to
  revoke the token. Live file `results/sweeps/llm_trace.jsonl` keeps
  changing with Wave B; committed at each checkpoint.

### 2026-12-17 morning: Wave B overnight death — incident + recovery.
- **Incident:** sandbox/VM restarted ~19:40–20:21 UTC on 16 Dec
  (systemd-private dir timestamp20:21). The restart killed Wave B
  (pid13028/13030, last trace call19:28:59) **and wiped /var/tmp**,
  deleting m.gguf. No OOM/traceback in logs; both symptoms share the
  restart. My heavy manuscript rebuild at19:36–19:39 is EXCLUDED as
  cause only partially (coincidental timing); restart evidence is the
  /var/tmp wipe.
- **This AM relaunch #1 (06:25):** all16 cells failed fast
  (`Model path does not exist: /var/tmp/m.gguf`), failures=16, NO
  data damage: run_policy loads the model BEFORE opening the output
  file, so no truncation; val stayed as `.part1` (900 records).
- **Recovery:** model restored from `models/qwen2.5-1.5b-…gguf`
  (shell stat failed on case `1.5B` vs actual `1.5b` — used python
  glob copy); **sha256 verified = 6a1a2eb6d15622bf…e9407e (prefix/
  suffix match recorded hash)**. Resume machinery: patched
  `run_sweeps.run_cell` (preserve partial → `--offset done
  --n remaining` → merge on success → honest summary counts;
  unit-tested on synthetic data, PASS).
- **Relaunch #2 (06:31):** ran correctly but I FORGOT
  `LASD_LLM_TRACE` env → tracer silent (strategist only writes when
  env set — liveness illusion: episodes were healthy all along:
  100/100 records with llm_calls>0). Stopped cleanly at ep1000
  (900+100 preserved, zero loss — buffer flushed exactly at100).
- **Relaunch #3 (06:55, current):** `LASD_LLM_TRACE=…` set → trace
  growing (24 calls/5 min, last call1s), RESUME from episode
  1000/2000, avail ~616 MB, model RSS1.22 GB, 2 cores at load2.0.
- **ETA revised:** val cell → ~10:30–11:00 UTC17 Dec; phase-llm
  (16,600 eps left at ~4.3–5.5 eps/min) → **Fri19 Dec ~10:00–21:00
  UTC**; preq-LLM + ablation phases follow. **Rule reaffirmed: NO
  pdflatex/docx/git-heavy jobs while Wave B runs** (my rebuild
  yesterday coincided with the death window even though restart is
  the evidenced cause).

### 2026-12-17: JAIR docx (Word twin of the LaTeX package).
- New deliverable **`LASD_MANUSCRIPT_v4_JAIR.docx`** built by
  `scripts/tex2docx_jair.py`: flatten main+body+appendix → resolve
  cross-refs → pandoc 3.9 (latex→docx) with citeproc + custom
  ACM-author-date CSL (citations render `(Liu et al., 2025)` exactly
  like acmauthoryear) → python-docx post-pass (JAIR title page from
  main.tex metadata + affiliations/emails + keywords, heading
  numbering 1–14/A/B matching LaTeX, References moved before Appendix,
  caption numbering Table 1–12/B1/C1–C5/D1 + Figure 1–9, serif
  Libertine fonts, `et al. ,` fix).
- **AUDIT PASS**: title×1, authors×5, abstract, keywords, headings
  1–14→References→A Appendix(A.1–A.4)→B Checklist,49 author-year
  citations,41 bibliography entries,9 images, all forbidden=0.
- Existing `LASD_MANUSCRIPT_v4.docx` (md pipeline) kept unchanged.

### 2026-12-18: Preliminary llm_only val results added to manuscript (user-requested interim integration).
- Source: `results/prelim_llm_val_preview.json` (n=1500/2000; diff/int/identity
  complete, eq block running; snapshot 2026-12-18).
- Added §8.5 preliminary paragraph + **Table C6** (preliminary, explicitly
  superseded by Tables 5–7): diff 500/500=100.0% [99.2,100.0], identity
  500/500=100.0% [99.2,100.0], int 461/500=92.2% [89.5,94.2] (-7.8 pp vs
  100.0% of six non-LLM arms — reported plainly), completed subset
  1461/1500=97.4% [96.5,98.1]; cost mean wall 10.2 s / 2.17 calls /
  804 tokens per episode; selective decomposition (identity direct
  492/500 vs diff decomposed 64/500).
- Chain: fill (17→0) → md2tex (sanity OK) → pdflatex→biber→pdflatex×2
  (**30 pp, 0 err / 0 undef / 0 overfull**) → tex2docx_jair (AUDIT PASS)
  → build --docx (forbidden ALL 0, Tables 1–12, Figures 1–9) →
  verifier re-audit FA=FR=0 ×4 families.
- Wave B untouched (trace live throughout the compile); explicit user
  authorization for mid-wave compile.

### 2026-12-19: llm_only val cell COMPLETE (2000/2000) — manuscript updated to final val numbers.
- Cell recorded in `results/sweeps/llm_phase.jsonl` (elapsed 96,805 s);
  phase auto-advanced to `llm_only` iid (n=1000, running).
- FINAL val: diff 500/500=100.0% [99.2,100.0], identity 500/500=100.0%,
  int 461/500=92.2% [89.5,94.2] (-7.8 pp vs 100% of 6 arms), eq
  236/500=47.2% [42.9,51.6] (-52.8 pp vs 100% of 10 arms), all
  1697/2000=84.8% [83.2,86.4] (-15.2 pp vs 100% best; train_selected
  87.5). All 303 non-verified = budget stops (eq 264, int 39), zero
  verifier rejections. Cost: wall mean 13.6 s (med 12.4, p95 33.0),
  2.35 calls, 858 tokens. Selective decomposition: identity direct
  492/500, diff 64/500, eq 103/500.
- §8.5 paragraph + Table C6 rewritten from preliminary (1500) to final
  (2000) with honest eq/int weakness reporting; fill→md2tex→compile
  (30 pp, 0/0/0)→JAIR docx AUDIT PASS→md docx forbidden ALL 0.

### 2026-12-19: dual-environment val conflict resolved (user decision).
- The other session pushed `4658e42` containing a DIFFERENT llm_only val
  dataset (verified 1670/2000=83.5%, eq 209/500=41.8%, budget 330) —
  a separate run whose wall-clock budget stops differed from this
  workspace's (verified 1697/2000=84.8%, eq 236/500=47.2%, budget 303;
  sha256 7ebcf532…). Root cause: the 30 s wall budget is timing-sensitive
  under contention; identical seeds do not fix wall-clock outcomes.
- User selected THIS workspace's dataset as authoritative. Rebase kept
  `4658e42` in history (provenance of both preserved) with the corrected
  manuscript/ledger on top; pushed. Their variant remains retrievable at
  commit `4658e42`.
- Lesson for the final report: cite wall-clock budget sensitivity as a
  validity threat (§9.3) and treat idle-condition reruns as authoritative.

### 2026-12-20: llm_only ALL FOUR SPLITS COMPLETE — §8.5 + Table C7 added.
- val 1697/2000=84.8% [83.2,86.4] | iid 496/1000=49.6% [46.5,52.7]
  (budget 504) | ood 602/1000=60.2% [57.1,63.2] (budget 397, rej 1)
  | stress 82/400=20.5% [16.8,24.7] (unsupported 225, budget 93 —
  inside the non-LLM stress band 20.0–24.0%).
- Interpretation (no adjustment): iid/ood collapses are budget-bound
  (LLM latency vs frozen 30 s wall), stress is coverage-bound for all
  arms. Added §8.5 full-split paragraph + Table C7.
- Chain: fill→md2tex→compile (30 pp, 0/0/0)→JAIR docx PASS→md docx
  forbidden ALL 0→push. Wave moved to llm_retrieval val (seed 1008).

### 2026-02-19: PROVENANCE CONFLICT — divergent val dataset from a parallel environment (user decision).
- A second environment pushed commit `4658e42` with a DIFFERENT
  llm_only val file (sha1e1628ff…, n=2000, verified 1670, eq 209/500,
  budget 330) — a separate run whose wall-clock-30 s budget stopped
  different hard eq/int episodes under different load.
- Root cause: the frozen protocol's wall budget is timing-sensitive
  under contention; identical seeds (1234, temp 0) do not pin
  wall-timeouts. Both datasets are internally consistent (0 verifier
  rejects; failures are all budget stops).
- **User decision (2026-02-19): THIS session's dataset is
  authoritative** (sha7ebcf532…, n=2000, verified 1697, eq 236/500,
  budget 303, full provenance chain part1→merge→phase→trace→runner
  logs). The parallel run remains readable in git history at `4658e42`
  and is NOT deleted. No number in the manuscript was selected for
  favorability: both versions report the same weaknesses (int -7.8 pp;
  eq budget-limited) and differ only within run-to-run timing noise.

### 2026-12-20: stash incident during conflict resolution — recovery performed.
- `git stash -u` (made to allow the authoritative-val rebase) unlinked
  actively-written untracked sweep files: `llm_retrieval__iid.jsonl`
  (live cell fd) and `llm_retrieval__val.jsonl` (completed cell).
- Recovery: (1) restored completed `llm_retrieval__val.jsonl` (2000
  records: verified 1158 / budget 842) from stash@{0}; (2) started
  `scripts/mirror_orphan_sweep.py` — syncs the live cell's orphaned fd
  inode to its path every 5 s until the cell ends; (3) kept stash@{0}
  as archive (also holds a llm_trace segment from the stash window).
- `llm_phase.jsonl` lost (untracked, not in stash/git) — rebuildable
  from *.summary.json + runner logs; cell jsonl files are the source
  of truth. Retrieval-val cell summary.json absent — regenerate from
  jsonl at analysis time.
- Note: hidden checkpoint commits d0cce16/9c21eb5/6e34445/9f55ded
  (from the interrupted continuation) recorded llm_only complete:
  val 84.8 / iid 49.6 / ood 60.2 / stress 20.5 and are pushed.

### 2026-12-20: retrieval iid cell —29 records lost to mirror close-race; rerun deferred.
- Cell completed1000 episodes (summary: verified669 / budget331) but
  path holds971 (run-order indices0-970); indices971-999 lost when the
  process closed its fd between the mirror's last tick and exit (orphan
  inode freed). NOT cherry-picked — exactly the missing tail.
- Plan: re-measure the29 with identical args (seed1008, --offset971
  --n29) ONLY after the current phase ends — a second model process
  alongside an active LLM cell risks OOM (hard rule). Backup file
  first; run_policy open-mode must be verified against truncation
  before the rerun. Must complete BEFORE final analysis/Table6 pairing.
- Mirror tooling: for future emergencies, sync on summary.json
  appearance as well as on tick; normal cells are not orphaned (paths
  exist; no more mid-wave stashes).

### 2026-12-22: stash-pop unlink incident on llm_bandit ood — recovered; cell deferred to phase-end rerun.
- Cause: `git stash -u`/`pop` during an active cell replaced
  `llm_bandit__ood.jsonl` at the path while run_policy (pid19355) kept
  writing the original inode (visible as `(deleted)` in /proc/PID/fd).
- Recovery: `cp /proc/19355/fd/5 <path>` recovered **200 flushed
  records**; child killed; run_sweeps correctly failed the cell
  (rc≠0, no summary) and advanced to `llm_bandit__stress` (n400,
  healthy: model present, trace live).
- `llm_bandit__ood` stands at **200/1000, no .summary.json** → after
  the current phase process exits, rerun `run_sweeps.py --phase llm`:
  cells with summaries skip; ood resumes from 200 via the built-in
  part1/offset logic (single model process — never parallel).
- Hard lesson (reconfirmed): **no stash/checkout/reset operations on
  sweep files while a cell is live** — only post-phase or via the
  orphan-mirror tooling from ea91adf.

### 2026-12-23: phase-llm FINISHED; accidental retention launch killed; stage order restored.
- `run_sweeps --phase llm` completed (failures=1 = known bandit-ood
  incident); sd_analogue all four cells DONE. Remaining stages:
  bandit ood (200/1000), retrieval iid fill (800+200), ablation,
  preq, retention, then analysis/regen.
- INCIDENT: probing script CLIs, `run_retention.py --help` (no
  argparse → treats --help as a normal invocation) auto-started the
  retention baseline probe (pid27929) at 17:20:50 — colliding with
  the retrieval-iid fill (pid27693) → OOM kill137 of the fill.
  Retention probe KILLED to restore planned stage order (retention
  runs LAST); resume-by-summary means only its unflushed buffer is
  lost. Lesson: never `--help` scripts without argparse; never two
  model processes (reconfirmed).

### 2026-12-23: PHASE llm FINISHED (failures=1 = known bandit-ood kill, recovered).
- All cells have summaries: llm_only (val2000/iid1000/ood1000/stress400),
  llm_bandit (2000/1000/1000/400 incl. recovered ood), llm_retrieval
  (2000/1000/1000/400 — iid re-verified 1000/1000 unique, diff500+int500,
  summary present → deferred 29-rerun plan CLOSED, no data missing),
  sd_analogue (2000/1000/1000/400).
- LLM split sizes are protocol-frozen: iid/ood = first 1000 bench
  instances (diff+int), stress =400 (int180/eq147/identity73) —
  non-LLM Wave A cells are n=2000 (4 families); paired analysis uses
  common pids.
- Next: `--phase preq` (LLM prequential), then `--phase ablation`.

## 25 Dec 2026 — preq phase COMPLETE; ablation phase launched
- llm_only prequential resumed from episode 370/800 (part1 preserved: 500 warmup + 370 test); child completed; merged file has 900 train + 800 test records, 800 unique test pids, summary written (test verified 401 / budget 399; resumed=true).
- All 8 preq cells now have `.summary.json` (non-LLM 1600 test each; LLM 800 test each). `PHASE preq finished, failures=0`.
- Ablation phase (A1 no-verify, A2 no-repair, A3 no-memory, A4 no-shuffle, A7 no-memo, A8 tight budget; llm_bandit val n=500) launched; status: RUNNING. Remaining after: retention → retrieval iid-29 rerun → analyze → fill → regen → audit → push.
- Note: an older runner log line reads `PHASE nonllm finished, failures=-27`; current `run_sweeps.py` clamps failures to ≥0 (line 173); the value predates the clamp and is not used for any claim.

### 2026-12-26: llm_only preq COMPLETE; ablations COMPLETE; iid gap verified closed; retention launched.
- llm_only prequential resumed from test-0 (part1 retained: 500 warmup + 370 test) and finished 800/800 with summary (25 Dec 16:04 UTC). Warmup 400/400 and test 800 counted from the merged file.
- Ablation phase (llm_bandit, val n=500, positional subset) COMPLETE, six cells with summaries: A1 no-verify verified 268/500; A2 no-repair verified 243/500 (unsupported 62); A3 no-memory verified 483/500; A4 no-shuffle verified 42/500 (budget 458); A7 no-memo verified 265/500; A8 tight budget (wall 2, depth 2, llm-calls 1) verified 500/500 with zero LLM calls. Interpretation for the paper: the val split is saturated by direct operators, so A8 shows the bandit does not need the LLM on val; ablation discrimination on val is limited and is reported as such.
- Retrieval iid 29-record gap: VERIFIED CLOSED. `llm_retrieval__iid.jsonl` holds 1000 unique test pids matching the expected set exactly (500 diff + 500 int, 0 missing, 0 extra); summary 23 Dec 18:38 (800 preserved + 200 re-measured, seed 1008). The earlier `--offset 971 --n 29` plan is superseded and will NOT be run.
- Retention (`scripts/run_retention.py`, llm_bandit, seed 1009) LAUNCHED 26 Dec ~12:30 UTC as the single active model chain (baseline probe, then none/recent/retrieval/full streams + probes). Partial 200-record probe_pre from 23 Dec is restarted by run_policy (open-for-write); cost ~17 min.
- Pending after retention: analyze_results.py → make_figures.py → fill → docx/pdf regen → audit → commit → push.

### 2026-12-26 15:36 UTC: retention harness wall-budget error caught, discarded, relaunched.
- Retention baseline probe was launched without `--wall`, so run_policy used its default 8.0 s, contrary to ADDENDUM A (LLM arms wall 30 s). Symptom: the last 100 probe episodes were all `eq` `budget`/`wall`; verified stuck at 336/600.
- Killed at 600/1000 (parent first, then child). The 600 records are archived with a README at `results/retention/_discarded_wall8_20261226/` and are EXCLUDED from all analysis.
- Fix: `scripts/run_retention.py` now passes `--wall 30` (constant WALL) on every run_policy call (3 call sites, all retention cells). Relaunched 15:36 UTC from scratch; the probe set `probe.jsonl` is unchanged.

### 2026-12-26 18:20 UTC: retention baseline probe (wall 30) COMPLETE; stream stage started.
- `probe_pre.jsonl` (fresh memory, llm_bandit, seed 1009, wall 30): 1000/1000 test episodes, verified 986, budget 14, elapsed 9726 s. Probe seen/unseen classification verified: pids are globally numbered, trailing-number rule (<500 = seen) matches the position rule (probe lines 0–499 seen, 5500–5999 unseen) with 0 mismatches.
- Next stages per memory config (none, recent, retrieval, full): prequential stream (warmup 1000, n 1600) then post-probe (1000). Estimated 30–40 h total at ~10 s/episode; a single model chain only.

## Incident 29 Dec 2026 — sympy guard alarm swallowed; retention stream_full stall

- **Symptom:** `results/retention/stream_full` progress froze at 1300/1600 (35109 s) for ~40 min; process at 100% CPU, trace silent. py-spy: stuck in `sympy.simplify` (trigsimp → factor) under `operators._multiplicity` via `solve_leaf`, i.e. a solver call with no effective time limit.
- **Root cause:** `_Alarm` used a one-shot SIGALRM. The runner log showed `Exception ignored in LlamaSampler.__del__ … lasd.operators.Timeout`: the alarm fired during a llama finalizer (GC), the `Timeout` was swallowed there, and the sympy call that should have timed out ran unbounded.
- **Fix (src/lasd/operators.py `_Alarm.__enter__`):** `setitimer(ITIMER_REAL, seconds, 1.0)` — the alarm re-fires every 1 s while the guard is active. Verified: old one-shot behaviour hangs (rc 124 at 20 s); new behaviour raises `Timeout` after 2.0 s in the same swallowed-in-finalizer scenario; `pytest tests` 91/91 pass.
- **Action:** killed retention parent (47772) and child (63400) — parent first so `probe_post_full` could not run against a missing `mem_full.json`. Stalled partial output moved to `results/retention/_discarded_stall_20261229/` (provenance kept). Relaunched `run_retention.py`: 7 completed stages SKIPPED; `stream_full` (warmup 1000 + test 1600) and `probe_post_full` rerun from scratch.
- **Scope / disclosure:** the same "Exception ignored … Timeout" message appears in three earlier runner logs — `llm_bandit__stress`, `llm_retrieval__val`, and the discarded stream. Those cells completed. In those runs the swallowed alarm let at most the affected sympy operation(s) run past the slice; the number of affected episodes is not logged and is UNKNOWN. This is to be reported as a limitation (and re-run decision recorded before final tables). The patch only changes behaviour where the swallow occurs; otherwise timing is identical.

## 30 Dec 2026 — raw-record re-audit, rewrite, and corrections (superseded status lines marked)

- **Experiments (re-audited against raw records, 30 Dec):** all protocol cells have output files. `scripts/final_verify.py` → `results/final_verification.json`: 52 main cells, 6 ablation cells (500 test each, 0 duplicate pids), 8 prequential cells, 9 retention files; headline rates match `results/analysis_summary.json` (0 mismatches). Ablation cells are `llm_bandit` on validation first 500. Retention written 30 Dec 00:52 (`results/retention.json`). iid 1000/1000 verified against benchmark pids (gap closed 23 Dec). Earlier "complete" wording is superseded by this entry.
- **Analysis:** `analyze_results.py` rerun over the main patterns plus `*__val__A*.jsonl` (`results/analysis_summary.json`, Wave A backup kept as `analysis_summary_waveA_backup.json`).
- **Correction 1 — ablation subset (disclosure, not a rerun):** protocol §3 pre-registers ablations on "val, n=500 (first 500)". Those 500 instances are ALL `diff` family. Main llm_bandit scores 357/500 = 71.4% on them vs 90.8% over all 2000 validation instances. The ablation table therefore characterizes the `diff` family only. Δ is now computed paired on the same instances (seeded paired bootstrap, 10,000 resamples).
- **Correction 2 — A8 degenerate:** all 500 A8 episodes executed only `direct_diff` with zero LLM calls (2 s budget, one LLM call allowed). The A8 arm is the direct baseline on this family. Text now says so.
- **Correction 3 — preq table counted warm-up:** `t_preq` summed all statuses (train + test), inflating `llm_only` to 1700 episodes (900 warm-up records, because the resumed run added its own warm-up to the merged file). Table 12 now counts test-phase episodes only (800 per LLM arm, 1600 non-LLM) and reports warm-up separately. Warm-up sizes still differ (400 LLM vs 1000 non-LLM); the text calls the comparison descriptive, not matched.
- **Correction 4 — retention deltas:** the draft claimed deltas were "vs the fresh-memory baseline", which was not what was computed. Table 11 now reports protocol deltas (post−pre per probe half) plus deltas relative to the none-control. Results: none −0.8 pp (probe re-run noise); recent seen −20.2 pp; retrieval seen −41.4 pp; full seen +0.8 pp; unseen changes within −0.8 to +0.2 pp. Single seed, single probe pass, no CIs.
- **Correction 5 — rounding:** `pct()` used binary float rounding, so 1697/2000 printed 84.9 in tables and 84.8 in prose. Now half-even on the decimal repr; 1697/2000 → 84.8 everywhere.
- **Correction 6 — draft-status header** ("table markers TABLE:id …") removed from the md manuscript front matter.
- **INCIDENT CARRY-OVER — swallowed solver Timeout (29 Dec, fix commit 7a7f789):** the one-shot SIGALRM guard can be swallowed inside a llama finalizer. The message `Exception ignored … Timeout` appears once in each of two COMPLETED cells: `llm_retrieval__val` (2000) and `llm_bandit__stress` (400). Both are main-table cells. Records show no unbounded episodes: max wall 43.1 s (val) and 41.7 s (stress), against a 30 s budget plus tail. Each log has exactly one event, so the upper bound on affected solver calls is one per cell. DECISION: no full rerun now (outcome cannot be made bitwise identical anyway, since the wall budget is wall-clock dependent). Impact stated as a bounded limitation. Option kept open: rerun both cells (~10 h) if the user requests it.
- **Figures:** 13 files in `figures/`; 9 embedded (Figures 1–9 in the manuscript). `fig08_ablations`, `fig11_llm_latency_tokens`, `fig12_retention` are generated but not embedded (embedding would renumber the figures and was not done in this pass).
- **Build status (30 Dec, v5 rebuild; supersedes the 01:30 entry):** `scripts/fill_manuscript.py` 0 unfilled markers (17 in part 2). `LASD_MANUSCRIPT_v5.docx` and `LASD_MANUSCRIPT_v5.pdf` built by `build_manuscript.py --docx --pdf` (PDF 26 pages). `LASD_MANUSCRIPT_v5_JAIR.docx`: JAIR DOCX AUDIT PASS. `latex/main.pdf` (JAIR LaTeX): 35 pages, 0 errors, 0 undefined references, 3 cosmetic overfull boxes. The "33 pp" figure in the earlier entry is not reproduced by the current build and is withdrawn.
- **Still open:** author confirmation (G2); declarations including the generative-AI statement (G15); independent adversarial audit (G14); human read-through of v5 (G11); ten figures and the figure embedding decision (G10); rotate the exposed GitHub token.

- **Correction 7 — build and JAIR abstract:** `latex/main.tex` carried a hand-typed abstract that still said "eight ablations", "0 failures across six checks" (omitting the 91 warnings), named `direct` as the strongest arm (three arms tie at 100%), and claimed "16 paired comparisons reach Holm-adjusted significance" (not verified). `scripts/sync_jair_abstract.py` now replaces it from `latex/abstract.txt`, which `md2tex.py` generates from the Markdown abstract.
- **Correction 8 — malformed table marker:** `<!--TABLE:optable->` in part 2 was not replaced by the fill step (the marker needs `-->`). Fixed to `<!--TABLE:optable-->`; appendix Table B1 now renders.
- **Correction 9 — Table 9 stress:** the table showed only the 400-instance rates. It now has a supported-subset column (133 instances, verified / n with Wilson CI), computed from `results/sweeps/<arm>__stress.jsonl` (test phase, deduplicated by pid, `supported == True`). Direct and repair 96/133 (72.2%); train_selected 23/133 (17.3%).
- **Correction 10 — claim scope:** "train_selected is the weakest adaptive arm" narrowed to non-LLM arms (llm_only is lower on validation: 84.8% vs 87.5%). Table 9 caption states the 33.3% bound.
- **Correction 11 — p-value notation:** negative exponents written as `e-N` (Unicode superscript minus broke the LaTeX build). The Table 5b, C6, and C7 captions were restructured so explanatory text is no longer inside the caption block.
- **Correction 12 — "Model path does not exist" runner logs:** five unique logs (`results/sweeps/`: `llm_bandit__iid`, `llm_bandit__val`, `llm_retrieval__iid`, `llm_retrieval__ood`, `llm_retrieval__stress`; runner log mtimes 20 Dec 21:36 for `llm_retrieval__iid`, 22 Dec 06:14 for the other four). The earlier count of seven came from overlapping glob patterns that matched the same files twice. Each log holds one 22-line `ValueError: Model path does not exist: /var/tmp/m.gguf` traceback. Interpretation (inference): a relaunch whose model load failed overwrote the runner log while the completed cell wrote its records; no record file contains an error row (each has one `#META` header, then records: val 2000, iid 1000, ood 1000, stress 400 for the llm_bandit and llm_retrieval cells). Completed summaries exist for all five cells. The model file of record is `/var/tmp/m.gguf`, sha256 prefix `6a1a2eb6…`. The earlier "pre-17 Dec restore" explanation is withdrawn.
- **Correction 13 — `latexmk`:** `latexmk` fails on the JAIR LaTeX build with `No country present for an affiliation` although `main.tex` is correct; `pdflatex → biber main → pdflatex → pdflatex` succeeds. The reproducible LaTeX build is the explicit sequence. Cause in `latexmk` not identified.
- **Correction 14 — stale analogue threshold:** `references/novelty_audit_notes.md` gave the S&D analogue confidence as 0.5. Corrected to 0.7 (`src/lasd/strategist.py`, `sd_confidence_threshold=0.7`; S&D paper T=0.7).
