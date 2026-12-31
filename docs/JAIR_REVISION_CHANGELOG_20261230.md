# JAIR revision: change log (30 Dec 2026)

Scope: Request B, Steps 2–5 (verifier false-reject disclosure and related corrections). Not committed or pushed; the user must approve before any commit or push.

Sources edited: `jair_submission/main.tex`, `jair_submission/body.tex`. Mirrored to `latex/` (`main.tex`, `body.tex`; `appendix.tex` unchanged). Pre-edit copies: `analysis/step3_backup_20261230/`.

Build: `scripts/build_jair_latex.sh` → 36 pages (was 35), 0 errors, 0 undefined references, 3 overfull boxes (unchanged). Output: `latex/main.pdf` → `jair_submission/main.pdf` and `LASD_MANUSCRIPT_v5_JAIR_revised.pdf`. The original `LASD_MANUSCRIPT_v5_JAIR.pdf` is untouched.

## Verifier false rejects (Step 2 gate: disclose)

1. **Abstract.** The "zero false accepts / zero false rejects" sentence now states the mutation audit scope (200 per family). It adds the 7,020-instance direct-solver audit: 18 correct answers rejected at the audit seed; no accepted answer high-precision wrong; 1,871 accepted answers not high-precision confirmed.
2. **Contributions (verification item).** "Directly measured" replaced with the measured scope and a pointer to §5.2 for the seed-dependent false-reject class.
3. **§5.1, L3 description.** Removed "every numeric claim is re-derived in exact rational arithmetic". For `diff`, the derivative check is double-precision automatic differentiation (`verify.py`, `_check_diff`).
4. **§5.2 (new paragraphs).** Direct-solver audit: 7,020 instances; 6,828 accepted (4,957 high-precision confirmed, 1,871 undetermined); 18 rejected at the audit seed (7 by L4, 11 by L2, of which 5 also by L4). Seed-sensitivity replay (200 seeds): L2 rejects ood-diff-00162 in 37, -00174 in 59, -00246 in 25, -00252 in 49, -00312 in 28, train-diff-00994 in 2, preq-01474 in 34. Sweep effects: 57 `rejected` records (11 arms) and at most 7 episodes per arm (≤0.9 pp on any split); preq-01474 `unsupported` in four arms. The sweep files do not store per-layer verdicts.
5. **§5.2 battery sentence.** "no valid-answer shape triggers a false rejection" → "in this battery".
6. **§5.3.** "The mutation batteries measure the residual risk directly" → they do not sample the transcendental-integrand regime; the direct-solver audit does.
7. **§10 verifier scope.** Adds 18 of 7,020 (0.26%) and states the rate is not zero and not estimated by the mutation batteries.
8. **§11 conclusions (two places) and §14 checklist.** "directly measured" removed; checklist item now says the seed-dependent false-reject class is disclosed.

## Budgets (§7.1 and §10)

9. **§7.1 and §10.** The 8 s cap "binds for a few validation episodes" was incomplete. Now: validation counts unchanged (ucb1 6, bandit_only 6, contextual_ts 4, linucb 1, random 1), most validation budget stops are depth-limit stops, and on OOD the cap binds for 101–242 episodes per non-LLM arm, almost all equation-family. Source: `analysis/step3/numbers_check_output.txt`, `analysis/step3/budget_fields_output.txt`.

## Memory semantics (abstract, §4.6, §11, Appendix A.5 title)

10. "Memory updated only after verification" was contradicted by `memory.py add()`, which stores every outcome. Rewritten as: each episode's outcome is written with its verifier status; `op_stats` counts verified outcomes only.

## Regret wording (§3, §8 prequential, Figure 7)

11. The text claimed "regret against the best fixed operator in hindsight". The code (`make_figures.py` `fig07`) plots cumulative 0-1 loss (1 − verified), normalised by t. Text and caption corrected. Figure 7 title and y-label changed to "0-1 loss" and regenerated (`figures/fig07_cumulative_regret.png`, copied to `jair_submission/figures/`). Filename unchanged.

## Removed claims

12. "Web-verified reference audit (41/41)" removed from the transparency contribution (audit not supported by the current record).

## Unchanged (verified or deliberately kept)

- 0/200 mutation audit (Table 3) kept, with the non-sampling caveat.
- Headline matched IID/OOD numbers, paired statistics, ablations, and retention were not re-derived in this pass.
- No change to `docs/EXPERIMENTAL_PROTOCOL.md` (frozen). ADDENDUM A untouched.

## New analysis artefacts (read-only)

- `analysis/step3/flagged_sweep_effects.py` / `_output.txt` / `.json`
- `analysis/step3/seed_sensitivity.py` / `seed_sensitivity.json`
- `analysis/step3/mcnemar_iid.py` (reproduces p = 1.89e-31; 6 vs 130 discordant)
- `analysis/step3/budget_fields_output.txt` (saved output of the existing script)
- `analysis/step3/patchlib.py`, `apply_edits.py` (exact-match edit scripts; kept for audit)
