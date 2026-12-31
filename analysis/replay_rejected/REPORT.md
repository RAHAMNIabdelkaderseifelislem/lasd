# Replay of the 57 rejected records (30 Dec 2026, scratch analysis)

Status: stop-and-report. The check found verifier false rejects, so Steps 2–5 of the JAIR revision have NOT been started. No record, status, summary, or manuscript file was changed. Outputs are in this folder only.

## 0. Check 1: does check_answer read the stored ground truth?

No. `check_answer(family, goal, rhs, var, answer, seed, layer)` (`src/lasd/verify.py` L106) takes no ground-truth argument. The only `ground_truth` in `src/lasd` is the field declaration `src/lasd/problems.py` L25: `ground_truth: Optional[str] = None  # for evaluation/verifier-audit only`. The harness builds the engine's `Problem` with `to_problem()` (`scripts/run_policy.py` L100–104), which omits `ground_truth`. The verifier's own search of benchmark data (`grep -n "ground\|benchmark\|jsonl\|truth\|open("`) finds only the boolean identity-truth variables and the `truth=` field in identity results (`verify.py` L338–357), which are computed from exact polynomial arithmetic, not from stored answers.

## 1. Replay method

- Records: 57 `status == rejected` records across 15 sweep files (test and prequential; no LLM arm rows were excluded).
- Distinct instances: 7 (`ood-diff-00030`, `-00084`, `-00096`, `-00120`, `-00300`, `-00408`, `preq-01420`). All are `diff` instances of the form `sin(exp(q(x)))` or `cos(exp(q(x)))`.
- Replay: the unchanged `lasd.dag.Engine` runs with a `ReplayPolicy` that returns, at each `select()` call, the next operator from the record's `op_trace`. No model is loaded and no LLM is called. Budget: wall 60 s (so budget stops cannot hide the answer). Solver timeout 5 s per leaf, as in the harness.
- Script: `replay.py`; log `replay_log.txt`; output `replay_results.json`.

## 2. Replay result

- 57 of 57 replays reproduce `rejected` at L4.
- 0 operator-sequence mismatches; all recorded operators were applicable at their node.
- Replayed answers: 7 instances, 1–3 distinct answer strings per instance (equivalent forms).

## 3. Independent checks of the replayed answers

Method A (SymPy symbolic equivalence, `simplify(claimed − d/dx goal) == 0`): true for 57/57.

Method B (mpmath, 60 digits, numerical differentiation at 21 rational points in [−10/7, 10/7]): agreement for 57/57, max relative error about 1e−50. These points are inside the range where the verifier does not fail, so B does not test the failing points.

Method C (high precision at the verifier's own failing points; `highprec.py`): the failing point is taken from each L4 reason. Both the claimed answer and the exact symbolic derivative are evaluated at 400 digits. Agreement for 7/7 failing points.

Method D (mpmath `diff` at 400 digits, no symbolic differentiation; `highprec_mp.py`): relative error ≤ 1e−340 at all 7 failing points.

| instance | failing x | verifier "claimed" (double) | verifier "AD" (double) | true derivative (400 digits) |
|---|---|---|---|---|
| ood-diff-00408 | 20/3 | −1.8726e55 | +4.1300e56 | +8.7457e56 |
| ood-diff-00084 | 21/5 | −1.4895e57 | −2.9043e57 | −6.2225e56 |
| ood-diff-00300 | 21/5 | −2.9665e56 | −2.4086e56 | −2.0461e56 |
| ood-diff-00120 | −49/12 | −3.0373e30 | −2.7357e30 | +1.3230e30 |
| ood-diff-00096 | 16/3 | −3.0661e14 | −1.5370e14 | −1.8766e14 |
| ood-diff-00030 | 113/12 | +5.5872e56 | −2.5018e56 | −5.9436e55 |
| preq-01420 | 17/5 | +7.02990393e8 | +7.02989681e8 | +7.02989863e8 |

Reading the table: the two verifier columns are the verifier's double-precision values at the failing point (copied from the L4 reason text). The "claimed" column is the verifier's double evaluation of the replayed answer, which is correct by Methods A–D. In six rows the double value is off by a large factor or has the wrong sign; in preq-01420 it is off by about 7.5e-7 relative, which is enough to fail the verifier's tolerance. The verifier's "claimed" value has the opposite sign to the truth for 00408, 00120, and 00030. Its AD value has the opposite sign for 00120 only. The 400-digit true values agree with the claimed answer at each failing point (Method C), so the claimed answer is correct and the verifier's comparison is between two wrong double values.

## 4. Classification of the 7 instances (57 records)

- Wrong solver answer: 0.
- Not reproducible: 0.
- **Verifier false reject: 7 instances, 57 records.** The claimed answer is correct by four independent checks (A–D). The rejection comes from the verifier's double-precision forward-AD evaluation at points where the argument of `sin`/`cos` is about 1e14–1e57.

Mechanism (evidence, not an instrumented trace): at x = 20/3, `exp(q)` with q ≈ 127.9 is about 3.48e55. One ulp of that value is about 5.4e39, so the argument of `sin` is known only to about ±1e39 in doubles and the sine is meaningless. Perturbing q by 1, 2, or 3 ulps changes the double-precision value of the claimed expression from 4.13e56 to 7.83e56, 1.04e57, and 1.14e57. The verifier's own "claimed" and "AD" values for the same formula (−1.87e55 and 4.13e56) differ in sign and magnitude, which shows that double evaluation is unreliable at these points.

## 5. Scope and limits

- The 7 instances are the rejected ones. The 84 OOD and 26 prequential diff instances of this form were not all replayed. The direct arm (`direct__ood`) verified 78 and rejected 6 of the 84 OOD instances. Its 78 accepted answers were not checked independently. Those are open false-accept exposure, not verified as correct.
- The high-precision checks use SymPy and mpmath. SymPy is the solver's library (Method A and C use SymPy's differentiation and evaluation); Method D uses only mpmath numerical differentiation.
- The original L4 reason strings were not stored, so the replay reasons are compared to the original status only.
- Replays used a 60 s wall; the original arms ran at 8 s or 30 s. The replays reproduced the same rejection, so the budget did not change the outcome for these records.
- Affected records by arm: bandit_only 6, contextual_ts 7, direct 6, fixed_linearity 6, linucb 7, llm_bandit 4, llm_only 1, llm_retrieval 3, random 5, repair_ladder 6, ucb1 6. Split: OOD 53, prequential 4.

## 6. Consequences (not yet acted on)

- The verifier audit (`results/verifier_audit.json`, 0/200 false rejects per family) did not sample this instance family. Its 0/200 result does not cover these false rejects.
- The paper's verifier claims must change: the check is numeric and double precision on this family, and it can false-reject correct answers at large magnitudes.
- Headline figures that include these rejections would rise if they were corrected. I have not recomputed any headline figure, because the rule was to stop and report.

## 7. Decision needed

Do you want (a) the verifier fixed and the affected records rerun (a new experiment, which the JAIR rules do not allow), (b) the affected records reported as verifier false rejects in the paper with the corrected rates computed from the existing records, or (c) something else? Steps 2–5 wait on this decision.
