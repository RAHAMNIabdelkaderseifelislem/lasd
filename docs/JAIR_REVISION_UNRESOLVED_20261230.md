# JAIR revision: unresolved items (30 Dec 2026)

Items are ordered by how much they affect the manuscript. Each needs a decision or an analysis before submission.

## A. Verifier (affects §5, §10, abstract)

1. **Seed-key equivalence not verified.** `analysis/accept_check/direct_exposure.py` uses `V.seed_for(pid, layer, goal)`. `src/lasd/dag.py` L123 uses `V.seed_for(problem.pid, layer, key)`, where `key` is not confirmed to equal the goal. This may explain why `ood-diff-00162` is rejected in the exposure run but `verified` in the direct sweep arm. Check the value of `key` at each call site, then replay with the sweep's exact key.
2. **Sweep effect of L2 rejections is unknown.** Sweep records store no per-layer verdict. For the six L2-only instances (five OOD, train-diff-00994) and preq-01474, we cannot tell how many `budget` outcomes came from a rejected correct answer. The paper says so (§5.2). Fixing it needs a replay of the sweeps with per-layer logging.
3. **False-accept behaviour under seed variation not tested.** The 0/200 battery used one seed per answer. Seed-dependent accepts of wrong answers were not measured. A 200-seed run over the mutated battery would test this. If a false accept is found, the stop-and-report rule applies.
4. **`_check_diff` silently skips non-finite points** (`verify.py` L137–163, from the 30 Dec read). The effect on false accepts is not analysed.
5. **1,871 accepted answers are high-precision undetermined** (label None; e.g., evaluation errors at singular points). The paper now says "verified ≠ confirmed". Whether they are correct is not known.
6. **Verifier rejection is not a rate estimate on the benchmark.** 18 of 7,020 (0.26%) at one seed; the seed-sensitivity replay covered only 9 instances. A full seed sweep would give per-instance rejection probabilities.

## B. Statistics and reproducibility

7. **IID equation-family composition identical across all nine non-LLM arms** (363 verified, 133 solver timeout, 4 wall budget; `numbers_check_output.txt` §3). Unexplained. §8.4 and the Conclusions say "operator-independent at 72.6% for all nine arms". This must be checked before the claim is kept.
8. **Token accounting does not reconcile.** Per-record `llm_tokens` (e.g., 348) ≠ `llm_info` episode sum (1,421). `counters["llm_tokens_in/out"]` is never incremented (`dag.py`). Do not report token figures until reconciled. Check the manuscript for any token figure.
9. **Trace reconciliation.** Non-sd trace 57,923 vs record-side 38,136 calls. Unexplained.
10. **Count reconciliation.** `accept_check` per-arm rejected counts differ from the Step 2 replay tally (57 rejected records, 11 arms). The 57 figure is used in the paper; the other tally must be explained or removed.
11. **Hardware statement.** The manuscript says 2.0 GB RAM (abstract checklist) and "~2 GB" (§10). The current sandbox reports 1 GB total memory (`free -g`). The run-time environment should be confirmed from the run logs, not the current sandbox.
12. **llm_only wall figures** (mean 13.6 s, median 12.4, p95 32.9; 2.35 calls) are from `val`, n = 2,000 (`numbers_check_output.txt` §2). Check they appear with the correct split label wherever used.
13. **McNemar p-value** is now reproducible from `analysis/step3/mcnemar_iid.py`. Check the manuscript value and the other paired p-values against `results/final_stats.json`.

## C. Manuscript defects still open (from the Step 1 and Step 2 reviews)

14. "Eight ablations": six are run, plus paired A5 and A6. Correct the count.
15. "0 failures" omits the 91 V5 tolerance warnings (the abstract mentions them; check other places).
16. §3 budget tuple applies to non-LLM arms only (LLM arms run at 30 s).
17. Table 1: TaskBench/ToolLLM citation. PILOT [40] is LLM routing, not plan-then-solve.
18. §8.3 IID band wrong: full-family IID 89.0–93.2, OOD 81.7–93.5.
19. §8.4: 363/500 = 72.6% (correct); re-check the IID equation claim (item 7).
20. §6.1 and §6.2: "every template in exactly one split" is false. Correct.
21. "train_selected weakest" (§11 and Conclusions): true on validation among non-LLM arms (87.5%), and on full-family IID (89.0%). On OOD, random (81.70%) is weakest. The Conclusions sentence is qualified; check the intro.
22. §9.1 mixes raw and adjusted retention deltas. Not fixed.
23. Appendix C7 compares mismatched families. Not fixed.
24. "Language correction only" is unverified. Not fixed.
25. `composition` flag bug (`problems.py` ~L104–112: any numeric-exponent Pow on the variable sets `composition=True`). Document in README; do not change code.
26. `memory.py` docstring says "verified outcomes only"; `add()` stores every outcome. The paper now describes the code's behaviour. Fix the docstring or leave it with a note.
27. Budget-stop claim in §8: the paper says the wall cap "binds for few validation episodes". Corrected here; check the appendix tables for the same wording.

## D. Process and decisions for the user

28. **Generative-AI statement (declarations).** The user asked for actual use, which must be confirmed. The current text is not checked.
29. **Dated erratum location.** `docs/EXPERIMENTAL_PROTOCOL.md` is frozen; a dated erratum is needed for the Step 2 finding, but the location (new file vs appended section) is not decided.
30. **README known-issues file.** Not decided. Would hold items 1, 2, 4, 25, 26.
31. **Commit and push.** Not done. The user must approve.
32. **Architecture framing (Request A).** Paused. `prescribed()` vs SYSTEM_PROMPT mismatch for `parts_int` and `partial_fractions_int` still open. `substitution_eq` and `factor_eq` unclassified.
33. **Figure 10 re-view.** Done 30 Dec after the last render: label collisions cleared. Figure 2 was re-checked earlier.
34. **Overwritten analysis summary.** `results/analysis_summary.json` was overwritten on 30 Dec with no backup. Regenerate if it is cited.
35. **Attached manuscript identity.** The attached manuscript is assumed to be `LASD_MANUSCRIPT_v5_JAIR.pdf`; the user has not confirmed this.
