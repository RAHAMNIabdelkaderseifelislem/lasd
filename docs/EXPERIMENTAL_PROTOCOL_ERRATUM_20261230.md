# Erratum to the frozen experimental protocol (dated 30 Dec 2026)

**Protocol referenced:** `docs/EXPERIMENTAL_PROTOCOL.md` (last changed in commit `c319990`, 16 Dec 2026).
**Status of the protocol file:** not edited. This erratum is a separate file. The protocol body, the pre-hoc sections (§8 resource clarifications), and **ADDENDUM A (LLM arms at 30 s wall) remain in force and are not reverted.**
**Scope:** descriptions of arms, ablations, budgets, and the verifier that the protocol states differently from what the code and the run records show. No runs, reruns, seed sweeps, or model calls were made to write this erratum. Code paths below were read directly; record counts come from `results/sweeps/*.jsonl` and `analysis/`.

## E1. `llm_retrieval` evidence (protocol §3, arm 9)
- **Protocol:** "LLM + retrieved verified experiences in prompt."
- **Code and records:** `memory.add()` stores every episode after verification, with its status (`src/lasd/memory.py` L37–52). `retrieve()` and `evidence_for()` do not filter by outcome (L81–87). Retrieved records can be rejected, unsupported, or budget episodes.
- **Manuscript:** §4.5 and Table 2 now say "retrieved past episodes (any outcome)".

## E2. `llm_bandit` evidence (protocol §3, arm 10)
- **Protocol:** "LLM + bandit op-statistics evidence."
- **Code:** the prompt receives (a) up to three retrieved episodes of any outcome and (b) a one-line suggestion from an internal LinUCB learner (`strategist.py` L217, L235–245, L183). The per-operator statistics block is never populated: `build_user_prompt()` receives `stats = None` on every call (`strategist.py` L235, L178).
- **Manuscript:** §4.5, Table 2, §4.6, Appendix B.2, and A5 now describe this. `op_stats()` (`memory.py` L89–101) computes verified-only statistics, but no reported arm passes them to a prompt.

## E3. `bandit_only` (protocol §3, arm 11; protocol §8)
- **Protocol §3:** "UCB1 with memory records (no LLM)." **Protocol §8:** "bandit_only is UCB1 + memory bookkeeping (expected ≈ ucb1 numerically)."
- **Code:** `run_policy.py` L57–58 maps `bandit_only` to `UCB1Policy`. UCB1, LinUCB, and Thompson sampling do not bind memory (`policies.py`; only `LLMStrategist` has `bind_memory`, `strategist.py` L327). The memory label in the META line ("full") has no effect on the policy.
- **Seeds differ:** 1010 (`bandit_only`) vs 1004 (`ucb1`), per `run_sweeps.py`.
- **Manuscript:** Table 2 previously said "linucb + memory; LLM disabled (A5 counterpart)". It now says "UCB1 (memory ignored); replicate of ucb1". `bandit_only` is kept as a replicate, not a distinct policy.

## E4. Ablation A1 (protocol §3)
- **Protocol:** "no-verifier (accept first solver output)."
- **Code:** `verify_enabled=False` makes `verify()` return "verification-disabled" for the L2 and L3 checks only (`dag.py` L118–125). The L1 plan check (`dag.py` L222) and the L4 root check (`dag.py` L316) still run. L4 sets the status (`dag.py` L320).
- **Manuscript:** §8 now says A1 disables the L2 and L3 checks, and that L1 and L4 still run.

## E5. Ablation A8 (protocol §3: "1 LLM call"; §4 A8 budget)
- **Records:** all 500 episodes in `llm_bandit__val__A8_tight_budget.jsonl` have `llm_calls = 0` and `fallback = low_wall_budget`.
- **Mechanism:** the strategist returns the direct operator when remaining wall is below 2.0 s (`strategist.py` L228–231). A8's wall budget is 2 s, so every decision falls back. A8 therefore measures direct solving on this family, not a tightened LLM policy.
- **Manuscript:** §7.1, §8 (A8 paragraph), and Appendix A table now say so.

## E6. Token budget (protocol §4: "LLM ≤ 4 calls / ≤ 4000 tokens")
- **Code:** `max_llm_tokens` appears only as a budget field (`dag.py` L49). The `llm_tokens_in/out` counters are initialised (`dag.py` L101) and read (`run_policy.py` L204–216) but are not incremented anywhere in `src/lasd/`. The 4,000-token limit is not enforced.
- **Manuscript:** the token budget is removed from §3, §4.4, §7.1, Appendix A, and the cost tables (§8.2, Table 8). No token figures are reported. The 448, 402, 409, and 286 token values were not reconciled with the trace and have been removed.

## E7. "The 8 s cap never binds" for non-LLM arms (ADDENDUM A text, protocol §8 and ADDENDUM A)
- **Records:** the 8 s wall cap does bind for non-LLM arms. On OOD, wall-budget stops at 8 s include random 242, ucb1 121, repair_ladder 116, linucb 115, and direct 113. On IID, 4–9 per arm. On validation, ucb1 has 6 wall stops and bandit_only 6.
- **Decision:** ADDENDUM A (LLM arms at 30 s) is unchanged. The statement that the non-LLM cap "never binds" is wrong and is corrected in the manuscript (§7.1). The non-LLM and LLM arms are therefore not matched on wall time, and the manuscript no longer calls the comparison budget-matched.

## E8. Verifier audit scope (protocol §6, "Verifier audit")
- **Code:** `scripts/audit_verifier.py` L155 checks each valid answer at one seed, `seed_for(pid, "L4", "audit-valid")`. The audit therefore does not measure seed dependence.
- **Records:** a later exposure check (`analysis/accept_check/direct_exposure.py`) found 18 correct answers rejected by at least one layer at its audit seed, and L2 rejection rates of 1–30% across 200 seeds for the instances measured. These are reported in manuscript §5.2–§5.3 and Table 4.

## E9. Retention memory configurations (protocol §7)
- **Code:** `evidence_for()` returns the same kNN evidence for `retrieval` and `full` (`memory.py` L81–87). The prompt-level evidence for the two configurations is identical.
- **Open:** the retention runner's policy and any remaining difference between those two cells are not checked here. The manuscript (§4.6) states the code-level identity, and §9.1 is unchanged.

## Learning signal, arm by arm (checked against code)
Reward for `ucb1`, `linucb`, `contextual_ts`, and the internal LinUCB of `llm_bandit`: +1 if verified, −1 otherwise, minus λ·min(wall, 2) with λ = 0.01 (`policies.py` L125–131, L177–181, L236–240). Memory is written after verification for all arms that have it.

| Arm | Memory setting in META | What adapts | Verified-only? | Evidence in prompt |
|---|---|---|---|---|
| direct, fixed_linearity, random, repair_ladder | none | nothing (repair_ladder uses verifier verdicts within a node, not learning) | n/a | n/a |
| train_selected | none | fixed per-family operator from the train audit (verified rate, n ≥ 50) | yes (offline) | n/a |
| ucb1 | none | UCB1 per operator | yes (verdict as reward) | n/a |
| bandit_only | full (ignored by policy) | identical to ucb1 | yes | n/a |
| linucb | none | LinUCB on 22-d features | yes (verdict as reward) | n/a |
| contextual_ts | none | Thompson sampling | yes (verdict as reward) | n/a |
| llm_only | none | nothing | n/a | none |
| llm_retrieval | retrieval | nothing | no: any outcome | 3 nearest episodes, any outcome |
| llm_bandit | retrieval | internal LinUCB (alpha 0.5, seed 7) | yes for the learner; no for retrieved evidence | 3 nearest episodes, any outcome, plus LinUCB suggestion; no op-stats block |
| sd_analogue | none | nothing | n/a | none (no memory) |

**Answer to the question "do verified outcomes drive selection statistics?":** yes for the bandit learners (their reward is the verifier verdict). No for the LLM arms' evidence, which contains episodes of any outcome. The "verified experiences" wording in the protocol and manuscript was incorrect for those arms.
