# JAIR revision, Step 1 report (30 Dec 2026)

Scope: re-analysis of existing records and code only. No experiments, model runs, benchmark changes, or manuscript edits. Scripts: `analysis/step1/t2_meta.py` … `t10_ablation_cost.py`, plus the code and record checks named below.

Assumption: "the attached JAIR manuscript" = `LASD_MANUSCRIPT_v5_JAIR.pdf` (`jair_submission/main.pdf`). `/home/user/uploads/image-1.png` has not been viewed.

Status key: RESOLVED (traced to raw records or code), PARTIAL, OPEN (cannot be resolved from existing files).

---

## Check 1: 16-token truncation; parse and fallback per LLM arm. RESOLVED (counts)

- Trace: 66,122 calls. Finish reason `stop`: 65,206. Length cut: 916.
- All 916 length cuts are in `sd_analogue` (the sd schema has three fields: tool, confidence, rc). 38 of these are invalid JSON; 878 parse.
- sd malformed: 38 of 8,199 calls (0.46%).
- llm_only, llm_retrieval, llm_bandit: 0 malformed outputs and 0 length cuts. Non-sd completions are at most 9 tokens.
- Unknown tool names: 0.
- Fallback labels (`llm_info.fallback`): llm_only budget 625, low_wall_budget 47; retrieval 57 / 586; bandit 96 / 436; sd 54 / 2.
- OPEN: whether each of the 38 malformed sd outputs led to a fallback choice in its episode. The fallback path in `_parse()` was not traced per episode.

## Check 2: llm_only token counting and the prompt sent. PARTIAL

Resolved from code:
- `run_policy.py` L204–217: `llm_tokens` = engine counters `llm_tokens_in + llm_tokens_out`. The engine never increments these counters (`dag.py`). If the result is 0, the code falls back to `llm_info["usage"]["total_tokens"]`.
- `strategist.py` L262–267 overwrites `last_llm_info` on every call. The fallback therefore holds the **last call's** usage only.
- Consequence: the record field `llm_tokens` is the last call's total, not the episode total. The "286 tokens" llm_only figure is a mean of last-call totals and must not be reported as tokens per episode.

Open:
- The prompt actually sent is not stored. `llm_info` stores only `prompt_sha` (16 hex characters of sha256). No `prompt_len` field exists. Verifying the prompt would need a rerun, which is not permitted.
- Trace-side prompt tokens (median 447, range 318–696) and `llm_info` per-call totals (llm_only 367.6; retrieval 467.1; bandit 483.5; sd 410.7) do not agree in a way I can reconcile: a per-call total (prompt + completion) mean of 367.6 cannot coexist with a prompt median of 447 in the same arm. Not resolved; sources not separated by arm.
- Episodes with calls but record `llm_tokens` = 0: llm_only 672, retrieval 643, bandit 532, sd 56. Cause not established.
- Reconciliation of trace lines: non-sd trace 57,923 vs record-side 38,136 (~19,800 unexplained). OPEN.

## Check 3: llm_only 100% on val diff vs 28.4% on IID diff. PARTIAL (latency confound supported, not established)

- llm_only val ran on 16 Dec at median 4.6 s/call. IID, OOD, and prequential ran at about 10.5–11 s/call.
- llm_only budget stops: val 303; IID 504; OOD 397. All LLM-arm budget stops are wall-kind.
- Within llm_only val diff, all 436 decomposition-root episodes that completed verified (100%). In IID diff, 358 of 414 decomposition-root episodes ended in a wall stop (`s3_chosen_op_output.txt`).
- Not a paired comparison: val and IID are different instance sets. A causal test would need a rerun at the same latency, which is not permitted.
- Status: consistent with latency, not established.

## Check 4: why A1, A2, A7 are lower and A4 is 8.4%. PARTIAL (mechanism identified; cause of call increase open)

Same 500 val instances, test phase, file order (`first500`):

| Run | Verified | Wall stops | Calls/episode | Other |
|---|---|---|---|---|
| main | 357 (71.4%) | 143 | 1.83 | |
| A1 no_verify | 268 (53.6%) | 232 | 2.23 | |
| A2 no_repair | 243 (48.6%) | 195 | 2.05 | 62 unsupported |
| A3 no_memory | 483 (96.6%) | 17 | 1.22 | |
| A4 no_shuffle | 42 (8.4%) | 458 | 2.91 | |
| A7 no_memo | 265 (53.0%) | 235 | 2.09 | |
| A8 tight | 500 (100%) | 0 | 0.00 | |

- Every shortfall in A1, A2, A4, and A7 is a wall stop. The mechanism is more calls per episode, hence more wall stops.
- OPEN: why calls per episode increase in A1, A2, A7 and A4. Not traced.
- A4 chooses decomposition first on 476/500. Under natural registry order, position 1 is chosen 94.8% (`s1_selection_output.txt`, section D). This is consistent with the position preference in shuffled runs (position 1: 48.8–55.0%).
- Overshoot: the wall budget is a soft limit. Main: 166 of its 2,000 val budget stops ran past 30.5 s (max 42.3 s). A4: 457 of 458 stops ran past 30.5 s; median `wall_s` 37.6 s. A1: 231 of 232 past 30.5 s.
- A4's mean LLM time per episode is 36.0 s, which is above the 30 s cap. The deadline (`dag.py` L93) is checked at loop points; a call that starts just before the deadline can run past it. This is inferred from code, not instrumented. OPEN.

## Check 5: does bandit_only run LinUCB? RESOLVED: no

- `scripts/run_policy.py` L57–58 maps `bandit_only` to `UCB1Policy` (`policies.py` L98–143).
- Protocol §8 describes it as "UCB1 + memory bookkeeping".
- Per-family val verified counts match `ucb1` exactly: diff 493, eq 500, identity 484, int 494.
- Statuses differ on 16 pids; operator traces differ on 214 pids. Cause not established. OPEN for the 214.

## Check 6: did A8 make zero LLM calls because of the 2 s guard? RESOLVED (by code and records)

- `dag.py` L93: `deadline = t0 + wall_s`. `dag.py` L180: `remaining_wall_s = max(0, deadline − now)`.
- `strategist.py` L229: `if remaining_wall_s < 2.0 or calls >= max_llm_calls: skip the LLM`.
- With `wall_s = 2.0`, the remaining budget at the first selection is strictly less than 2.0 (time has elapsed since `t0`). The guard fires at every first selection, so zero LLM calls is structural.
- Records: all 500 A8 test records show 0 calls and 0 tokens; 500/500 verified.
- A8 is therefore direct solving under a 2 s budget. It is not an ablation of an LLM component.
- No per-episode guard trace was written. It is not needed for this conclusion.

## Additional findings

**direct__ood budget stops (open item from earlier): RESOLVED.** 113 stops, all `eq`, all at `wall_s` = 8.00, all 0 LLM calls. The direct arm's META sets `wall_s` = 8.0. These are solver-time stops in the equation family, not LLM stops. direct__iid has 4 stops, also `eq`.

**Wall budget differs by arm group (not disclosed in the manuscript):** every non-LLM arm ran at `wall_s` = 8.0 (META); every LLM arm and every LLM ablation ran at 30.0; A8 at 2.0. Protocol ADDENDUM A says non-LLM arms stay at 8 s "where the cap never binds". The records contradict this:

| Arm | OOD budget stops (test) | Stops in diff/int (val, IID, OOD) |
|---|---|---|
| direct | 113 (all eq) | 0 |
| fixed_linearity | 101 (eq) | 0 |
| repair_ladder | 116 (eq) | 0 |
| ucb1 | 168 | diff 7 / 3 / 32; int 6 / 4 / 4 |
| bandit_only | 132 | diff 7 / 11 / 15; int 6 / 3 / 4 |
| train_selected | 310 (eq 101, identity 125, diff 84) | diff 85 / 0 / 84 |
| random | 341 (eq 217, identity 65, diff 55) | diff 42 / 42 / 55 |

Consequences: the diff+int comparison is not budget-matched between LLM arms (30 s) and several non-LLM arms (8 s). The LLM deficit is not explained by less time (LLM arms had more), but the non-LLM diff+int figures for ucb1, random, and train_selected include 8 s stops. Direct, fixed_linearity, and repair_ladder have no diff or int stops, so their results are not wall-limited.

**Overshoot of the LLM wall budget** is described under Check 4.

## Summary table for the JAIR revision

| Item | Status | What can be reported now |
|---|---|---|
| 1. Truncation, parse, fallback | RESOLVED (counts) | 916 length cuts, all sd; 38 malformed; 0 elsewhere |
| 2. Token counting; prompt sent | PARTIAL | `llm_tokens` = last call only; prompt not stored; 286 is not per-episode tokens |
| 3. llm_only val 100% vs IID 28.4% | PARTIAL | Latency window confound supported; causal link untested |
| 4. A1, A2, A7, A4 | PARTIAL | Shortfall = wall stops; call increase and A4 overshoot cause open |
| 5. bandit_only is LinUCB? | RESOLVED | No, UCB1; 214 trace differences unexplained |
| 6. A8 zero calls from guard | RESOLVED | Structural: guard fires at wall 2.0 |
| direct__ood wall stops | RESOLVED | 8 s solver stops in eq family |
| 8 s vs 30 s budget asymmetry | RESOLVED (fact); disclosure needed | Must appear in manuscript |
| ~19,800 unexplained trace lines | OPEN | |
| `s2_outcomes.py` section K | OPEN | Not rerun in this step |

## Stop point

No edits have been made to the manuscript, template, record, or code files for this request. Steps 2–5 are on hold pending your go-ahead.
