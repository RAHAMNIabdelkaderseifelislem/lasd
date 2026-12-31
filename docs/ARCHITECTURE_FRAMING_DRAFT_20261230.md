# Architecture and LLM-strategist framing: draft (30 Dec 2026)

Status: DRAFT for user review. Nothing here has been inserted into the manuscript. Every number traces to `analysis/step2/s1_selection_output.txt` (selection analysis), `analysis/step2/s3_chosen_op_output.txt` (paired success), or a read-only code or record check named inline.

Rules followed: "LLM strategist" (never "thinking" or "reasoning" model); "designed to be domain-independent" (never "shown to generalize"); no performance benefit claimed beyond the results.

---

## 1. Lead paragraph (approach first)

We study a decomposition agent for symbolic calculus in which a language model acts as a strategist. At each node, the strategist reads a typed description of the current goal, retrieved evidence from earlier episodes, and the remaining wall-clock budget, and selects one decomposition operator from those whose preconditions hold. Solvers execute the chosen operator and its children. An independent verifier judges every leaf answer, every plan, and every reconstruction. The architecture, its operators, and its verifier exist to support and test the strategist; the evaluation asks whether the strategist's choices help and reports where they did not.

Correction to earlier wording: the retrieved evidence is not filtered by outcome (`memory.py` `retrieve()` has no outcome filter), so it can include budget-stopped episodes. The prompt header "EVIDENCE FROM PAST VERIFIED EPISODES" (`strategist.py` L185) is therefore inaccurate. Do not write "verified evidence" until the code is changed or the wording is corrected.

## 2. Contributions (revised)

1. A domain-independent architecture as designed: typed state; a policy that selects one operator from the applicable set; a plan DAG whose nodes carry reconstruction obligations; a budgeted executor; an independent verifier; and memory that receives episode outcomes at episode end. Only the verified outcomes count toward operator statistics (`memory.py` `op_stats()`). The architecture is designed to be domain-independent; the implementation is symbolic calculus.
2. A symbolic-calculus instantiation, chosen because its answers can be checked independently (residual and numeric-identity checks at sampled points).
3. An empirical evaluation that reports where the LLM strategist and the learned policies helped and where they did not. On this benchmark, the LLM strategist underperforms direct solving (Section 7).

Removed from earlier drafts: "memory written only after verification" (memory is written at episode end, including failed and budget-stopped episodes), and any claim that the strategist directs problem solving well.

## 3. Component interface and design principle (mapped to implementation)

| Component | Design principle (plain language) | Interface | Implementation | Symbolic dependence |
|---|---|---|---|---|
| Typed state | Each problem is a typed record with a family, a goal, an optional right-hand side, a variable, and structural features. | Problem → features | `problems.py` `features_from` (L80); `dag.py` `Engine` | High: features come from an expression AST (`expr.py`) and are math-specific (`is_sum`, `has_ln`, `composition`) |
| Policy (selector) | Choose one operator from the applicable set, given state, evidence, and statistics. | (state, evidence, stats, budget) → operator name | `strategist.py` `LLMStrategist.select()`; `policies.py` `UCB1Policy` (L98–143), `LinUCB`, `ContextualTS` | Medium: `SYSTEM_PROMPT` names math tools and rules; `policies.py` has 2–3 family strings |
| Operator registry | Each operator declares a precondition in plain text and a planning function. | Node → applicable operators; operator → children + recipe | `operators.py` `REGISTRY` (L120, 19 operators), `applicable_ops` (L132), `OpSpec` (L110) | High: 86 SymPy references and 46 family strings |
| Plan DAG with reconstruction obligations | A node is solved by children plus a recipe that rebuilds the parent answer from the child answers. Each recipe is an obligation that the verifier checks. | Plan → child nodes (dependency order) + recipe | `dag.py` L223–285; `recipes.py` `apply_recipe` (L116–238, 12 recipe kinds) | Medium: recipe kinds are declarative but are math reductions (chain, quotient, parts, quadratic formula, biquadratic back-substitution) |
| Budgeted executor | Every episode runs under explicit limits on wall time, depth, subgoals, node attempts, solver time, and LLM calls and tokens. | Budget config → statuses (`verified`, `budget`, `unsupported`, …) | `dag.py` `BudgetConfig` (L42); `deadline = t0 + wall_s` (L93); guard in `strategist.py` L229 | Low: budget logic is generic; the solver is symbolic |
| Solver | Executes a leaf goal and returns a canonical answer or an `Unsupported` error. | Leaf goal → answer string | `operators.py` `solve_leaf` (L948) with SymPy | High (SymPy) |
| Independent verifier | Judges each leaf answer (L2), each plan (L1), and each reconstruction (L3) without trusting the solver. | (goal, answer) → accept/reject with reason | `verify.py` `check_answer` (L106), `check_plan` (L452) | High: per-family routines (`_check_diff`, `_check_int`, `_check_identity`, `_check_eq`) |
| Memory | Stores each episode at its end, with the outcome and the operators used. Statistics count verified outcomes only. | Episode event → record; (family, vector) → evidence; family → per-operator stats | `memory.py` `add()` (L37–52), `evidence_for()` (L81–87), `op_stats()` (L89–101) | Low: family is a string key; the feature vector is domain-agnostic once supplied |

## 4. What another domain must supply (table)

Symbolic calculus is the only implemented instantiation. The NLP and CV rows are proposals for discussion only.

| Component | Symbolic calculus (implemented) | What another domain must supply | Requirement that may not hold elsewhere |
|---|---|---|---|
| State | Expression AST, structural features | A typed description of a task node and its features | Features must be computable without running the solver |
| Operators | 19 calculus operators with preconditions | Named decomposition operators with preconditions and a planning function | A useful decomposition must exist and be describable as a precondition |
| Solver | SymPy plus per-family routines | Something that executes a leaf and returns an answer | Leaf answers must be produced in a checkable form |
| Verifier | Sampled residual and identity checks, independent of the solver's search | A check on each leaf answer, each plan, and each reconstruction | **An independent verifier is required.** Without one, memory learns from unverified outcomes and the verified-only statistics are not meaningful |
| Reconstruction | Declarative recipes over child answers | A way to combine child answers into a parent answer that the verifier can check | The combination must be checkable, not only plausible |
| Budget | Wall, depth, subgoals, solver time, LLM calls and tokens | Equivalent limits for the new solver and strategist | Latency must be stable enough for the wall budget to measure the same thing across runs |

**NLP (proposed, not implemented or evaluated).** State: a question with its source passages. Operators: retrieve a passage, split a question into sub-questions, extract an answer from a passage. Solver: an extractor or a language model. Verifier: check that the answer is entailed by a cited span. Requirement that may not hold: an entailment check that is independent of the extractor. Open-ended questions may have no such check.

**CV (proposed, not implemented or evaluated).** State: an image and a query. Operators: detect objects, crop a region, count instances. Solver: a detector. Verifier: re-run a second detector on the crop, or check the count against annotations. Requirement that may not hold: an independent verifier for most visual claims is unknown. The design gives no guarantee without one.

## 5. Verifier caveats (for the manuscript)

- **Not fully independent of the solver.** `verify.py` does not import SymPy; its only SymPy mention is a comment (L51). It does import `expr.py`, which is also imported by `operators.py`, `problems.py`, `recipes.py`, and `dag.py`. A parser or AST error would affect both the solver and the verifier. The verifier is independent of the solver's search and simplification, not of its parser.
- **Numeric checks.** Checks evaluate at sampled points with a tolerance (`sample_points`, L56; `_close`, L77). A check can accept an identity that fails off the sample.
- **Audit.** `verifier_audit.json`: false accepts 0/200 and false rejects 0/200 per family. The 95% upper bound on false-accept rate is 0.0188. This is a small sample and must be reported as such.
- **Domain-specific.** Each family has its own check routine. Porting the verifier is a separate task, not a parameter change.

## 6. Hard-coding audit (where the code is tied to symbolic math)

Counts are from grep over `src/lasd/*.py` (30 Dec). They are reference counts, not a measure of coupling.

- `operators.py`: 86 SymPy references; 46 family-string references. Most specific.
- `verify.py`: family-specific check routines; no SymPy import.
- `problems.py`: calculus features (`is_sum`, `is_product`, `is_quotient`, `has_trig`, `has_exp`, `has_ln`, `composition`).
- `dag.py`: 2–3 family strings (e.g. `direct_` + family at L153).
- `policies.py`: 2–3 family strings. `ContextualTS` and `LinUCB` read a context vector built by `_ctx_vec` (L26–33), which re-parses the goal through `features_from` and falls back to a family one-hot.
- `strategist.py`: no SymPy references. `SYSTEM_PROMPT` (L136–150) names calculus rules and operators; the feature keys are calculus features.
- `memory.py`: family-agnostic; stores `vec`, `outcome`, `ops`, `root_op`.
- `recipes.py`: declarative, but its 12 recipe kinds encode calculus reductions.

## 7. Selection analysis (post hoc; separate from latency)

Post hoc and latency-independent. The root operator is the first entry of `op_trace`. "Rule match" means the root is in the rule-prescribed set (the set of operators whose structural feature holds and whose precondition is satisfied, `s1_selection.py` `prescribed()`), or `direct_<family>` when the set is empty. "Chance" is the expected match from choosing uniformly among applicable operators. Rule match measures agreement with this re-implemented rule, not correctness.

**Rule-mapping check (done 30 Dec).** `prescribed()` was compared with `SYSTEM_PROMPT`:
- Sum → linearity, product → product rule, composition → chain rule (diff): matches the prompt.
- Partial fractions: the prompt says "proper rational with several denominators"; the script uses `is_quotient` gated by the operator precondition ("proper rational… splits into ≥2 partial fractions"). The gate makes this close, but the wording is not identical.
- Parts: the prompt says "poly·(sin|cos|exp) or ln factor"; the script uses `has_ln`, or `is_product` with trig or exp, gated by the precondition. Close, not identical.
- Substitution: the prompt says "h(u)·u′"; the script uses `composition` gated by the precondition. Close, not identical.
- Equation family (`substitution_eq`, `factor_eq`): not classified by the script. No rule-match figure is given for equations.
- Composition feature: `problems.py` L104–111 sets `composition=True` for any numeric-exponent power of the variable (e.g. `x**7`), so the STRUCTURE line the strategist sees says `composition=True` on all 1,500 diff prompts. The rule is gated by `_is_composition` (correct), so the rule is unaffected, but the strategist's input is affected. Its effect on behaviour is not measured.

**(a) Rule match, post-fix rerun (95% Wilson CI; chance in brackets).**

| Arm | Diff | Int |
|---|---|---|
| llm_only | 76.5 [74.3, 78.6] (35.3) | 50.8 [48.4, 53.2] (53.3) |
| llm_retrieval | 81.4 [79.4, 83.3] (35.3) | 51.2 [48.9, 53.6] (53.3) |
| llm_bandit | 57.8 [55.3, 60.3] (35.3) | 42.9 [40.6, 45.3] (53.3) |
| sd_analogue | 76.2 [74.0, 78.3] (35.3) | 49.1 [46.7, 51.5] (53.3) |

Unfavourable: on int, every arm is at or below chance, and `llm_bandit` is about 10 points below. On diff, the LLM strategists follow the rule above chance, and `llm_bandit` is at 57.8 with 47.9% direct roots.

**(b) Variation by family and instance.**
- Root distribution. Diff: `llm_bandit` chooses `direct_diff` 827/1,700; `llm_only` chooses `direct_diff` 290/1,700. Int: `llm_bandit` chooses `direct_int` 1,608/1,880.
- Cross-arm agreement on the same instance (chance in brackets). Diff: `llm_only` vs `llm_retrieval` 85.8% (35.3%); `llm_only` vs `llm_bandit` 65.6%; `llm_retrieval` vs `llm_bandit` 64.0%. Int: 90.0%, 69.8%, 69.6% (chance 51.5%).
- Within-template consistency for `llm_bandit`: diff 68.7% modal share (17 templates with ≥3 instances); int 89.5% (16 templates).

**(c) Success of the chosen root vs direct, paired records only.** The records store the episode outcome and the operator trace, but not per-node outcomes (`nodes` is an integer count). The chosen operator's own success therefore cannot be measured separately from its subtree and from the budget. The measure below conditions the episode outcome on the root, pairs each episode with the direct arm on the same instance, and separates budget stops (`s3_chosen_op.py`).

| Arm, split, family | Decomposition-root episodes: LLM verified | Same instances, direct arm |
|---|---|---|
| llm_bandit, IID, diff | 49.6% (n = 252) | 100% |
| llm_bandit, OOD, diff | 45.6% (n = 241) | 98.3% |
| llm_only, IID, diff | 13.5% (n = 414) | 100% |
| llm_retrieval, IID, diff | 34.7% (n = 375) | 100% |
| sd_analogue, IID, diff | 4.0% (n = 427) | 100% |
| llm_bandit, IID, int (substitution) | 97.4% (n = 155) | 100% |

Almost every decomposition failure is a wall-budget stop. Restricting to decomposition-root episodes that completed within budget, the verified rate is 100% in every printed cell except three: `llm_retrieval` OOD diff chain rule (24/26), `llm_retrieval` OOD diff expression tree (35/36), and `llm_bandit` OOD diff chain rule (37/39). This means that when a decomposition finishes, it nearly always verifies. It does not show that the chosen operator is good, because completed episodes are cheaper on average (selection on completion), and the records cannot separate operator quality from time.

**(d) Position in the presented list (shuffled order, reconstructed from code).** The shuffle key was reproduced from code (sha256 of pid, root, op); the positions are not logged and should be described as reconstructed.
- `llm_only` val diff: position 0 chosen 15.6%, position 1 53.4%, position 2 31.0%.
- `llm_only` IID diff: 24.4%, 48.8%, 26.8%. `llm_bandit` IID diff: 20.2%, 55.0%, 24.8%.
- A4 (natural registry order, no shuffle): position 0 4.8%, position 1 94.8%, position 2 0.4%. A4 chooses decomposition first on 476/500 instances.

The strategist picks the second-listed operator most often. The A4 result is consistent with this position preference. It is not a separate measurement of the shuffle.

**(e) Changes with retrieved evidence and bandit statistics (val diff, first 500).** Decomposition share and rule match, as a percentage of 500:
- `llm_only` 87.2 / 79.6; `llm_retrieval` 87.8 / 86.0; `llm_bandit` 57.6 / 56.8.
- IID: 82.8 / 79.0; 75.0 / 87.6; 50.4 / 64.0. OOD: 80.0 / 71.0; 90.6 / 70.6; 48.2 / 52.6.
- `llm_bandit` and `llm_retrieval` choose different roots on 163/500 (val), 137/500 (IID), and 240/500 (OOD) instances. On the 163 val changes, `llm_bandit` chose `direct_diff` 153 times; `llm_retrieval` chose decomposition operators there.
- Removing memory (A3): decomposition falls from 288 to 47 of 500 (57.6% → 9.4%), and the verified rate rises from 71.4% to 96.6%. The evidence pushes the strategist toward decomposition, and under this budget decomposition is what produces budget stops.

**Summary of the selection analysis.** The strategist follows its rule on diff and not on int. Its decomposition choices, when they finish, verify. Net success is below direct solving, mainly because decomposition runs out of wall time. Retrieved evidence increases decomposition choices, and removing it raises success. The analysis does not support the claim that the strategist directs problem solving well.

**Items the records cannot answer.**
- Per-operator node success (no per-node outcomes stored).
- The exact prompt text (only a 16-character hash is stored in `llm_info`).
- Position in the shuffled list (reconstructed, not logged).
- The effect of the `composition` flag on the strategist's choices (no counterfactual run).
- Rule match for the equation family (not classified).

## 8. Three titles (architecture named; no superiority claim)

1. A Budgeted Decomposition Architecture with an LLM Strategist and Independent Verification: Typed State, Reconstruction Plans, and a Symbolic-Calculus Evaluation
2. Typed State, Operator Selection, and Verified Reconstruction: An Architecture for LLM-Guided Decomposition, Evaluated on Symbolic Calculus
3. LLM-Guided Operator Selection Under Budgets: A Domain-Independent Decomposition Architecture and Its Symbolic-Calculus Instantiation

## 9. Open points for the user

1. Approve the lead wording and the correction to "verified evidence".
2. Decide whether the memory docstring and prompt header should be corrected in the code (`memory.py` "verified outcomes only"; `strategist.py` L185) or only in the paper.
3. The budget asymmetry must be disclosed in the manuscript before any cross-arm claim: LLM arms ran at 30 s wall; non-LLM arms ran at 8 s wall. ADDENDUM A says non-LLM arms stay at 8 s "where the cap never binds", but the records show 8 s stops in several arms, including inside diff and int (for example `train_selected` val diff 85, `random` val diff 42, `ucb1` OOD diff 32). `direct`, `fixed_linearity`, and `repair_ladder` have no diff or int stops; their diff and int results are not wall-limited.
4. No manuscript edit has been made. Waiting for your go-ahead.
