# LASD: LLM-Guided Adaptive Symbolic Problem Decomposition with Verifier-Backed Tool Use

**Authors:** AbdElKader Seif El Islem Rahmani (1,2,3)*, Yasser Yahiaoui
(2,3), Abdelghani Bouziane (2), Djelloul Bouchiha (2,3), Ikram Amina
Rahmani (1,2,3). *Affiliations:* (1) Laboratory of Mathematics,
Statistics and Computer Science for Scientific Research, University of
Naama, Naama, Algeria; (2) EEDIS Laboratory, Djillali Liabes
University, Sidi Bel Abbès, Algeria; (3) Computer Science Department,
University of Naama Salhi Ahmed, Naama, Algeria. *Corresponding
author:* rahmani.abdelkaderseifelislem@cuniv-naama.dz. *Contributing
authors:* yahiaoui@cuniv-naama.dz; bouziane@cuniv-naama.dz;
bouchiha@cuniv-naama.dz; rahmani.ikramamina@cuniv-naama.dz.

---

## Abstract

Reasoning agents often face a strategic choice before any solver runs: decompose the problem or solve it monolithically. We present LASD, an agent in which a local LLM strategist reads a typed symbolic state, compares a portfolio of 19 decomposition operators, and commits to one through a schema-constrained function call. The selected operator builds a subproblem DAG with explicit reconstruction obligations, solvers execute the leaves, and an independent four-layer verifier, which shares no code with SymPy, checks child answers and the recomposed result before any outcome is written to experience memory. We evaluate the system on a new 12,000-instance template-split benchmark (6,000 train, 2,000 validation, 2,000 IID test, 2,000 OOD test, plus a 400-instance stress split and a 1,600-instance prequential stream). Ground truth was re-validated independently with zero hard failures; the 91 tolerance warnings are reported in full. Thirteen deployable arms, including a Select-Then-Decompose-style analogue, bandit controls, verifier-guided repair, and three LLM strategist variants, are compared under frozen budgets with paired statistics. Six ablation arms, two paired contrasts on the full validation split, and a retention experiment complete the evaluation. The verifier produced zero false accepts in 200 corrupted answers and zero false rejects in 200 valid answers per family (Wilson 95% upper bounds 1.9%). The main findings are negative for the LLM policies under our budgets. On identical instances, every LLM arm trails every non-LLM arm on both IID and OOD splits (best LLM 86.9% and 85.6%; weakest non-LLM 94.9% and 91.6%). Among non-LLM arms, online bandit feedback holds under distribution shift (about 92.6% on the full OOD family for LinUCB and contextual Thompson sampling), while training-time static selection does not (83.35%). The equation family is operator-independent (72.6% IID for all nine non-LLM arms), and the stress split is capped by its unsupported-by-construction share (267 of 400 instances). Code, benchmark, prompts (hashed), seeds, and raw results are released for reproduction.

**Keywords:** adaptive decomposition; symbolic reasoning; LLM tool use;
contextual bandits; subgoal planning; independent verification; benchmark

---

## 1. Introduction

Reasoning systems face a strategic choice before a solver is invoked:
solve the problem directly, factor it, separate its additive terms,
introduce intermediate goals, or split a constraint graph. These
transformations change the subproblem structure, the solver cost, and the
opportunities for verification. A single fixed strategy can be effective
on some expression structures and wasteful or invalid on others; the best
choice depends on structure, dependencies, earlier failures, and the
remaining budget.

We call the system LASD (LLM-Guided Adaptive Symbolic Problem
Decomposition). The name is operational: explicit state tracking,
goal-directed strategy selection, progress monitoring, and
feedback-based adaptation — not human-like cognition. The contribution is
LLM-guided adaptive *decomposition*, not merely solver or API selection.
The strategist receives a typed state summary, operator descriptions with
preconditions, prior verifier-backed outcomes, and the remaining budget,
and must return one schema-constrained function call selecting a real
operator with arguments. The action changes the work plan into a
subproblem DAG; a solver layer executes its leaves; a verifier checks the
composed answer against the original goal; only then is the outcome
stored and strategy statistics updated. We do not require the model to
disclose private chain-of-thought: the action choice, arguments, verifier
traces, and resource counters are the auditable record.

v3 of this manuscript reported an engineering pilot of a non-LLM
prototype on 100 generated cases in which every policy saturated at 100%
verified success and fixed decomposition was fastest. That pilot could
neither support nor refute an adaptive advantage. The present manuscript
replaces the pilot with the full evaluation the research claim requires:
the LLM tool-calling layer is implemented and evaluated; the benchmark is
12,000 instances with template-level splits, stress, and prequential
sections; the comparison set is 13 deployable arms plus a retrospective
oracle; and the verifier is independent of the solver stack with measured
error rates.

This direction is closely related to recent LLM decomposition and
tool-use systems. Select-Then-Decompose (S&D) uses an LLM to select a
decomposition approach with confidence-triggered staged fallback [34];
AlphaIntegrator learns symbolic integration actions executed by a
correct-by-construction engine [26]; external LADDER trains an LLM solver
on recursively generated easier variants [41]. These papers rule out
claiming that adaptive method selection or learned symbolic actions are
novel in isolation. Our positioning is narrower and is tested
experimentally: typed function calls to symbolic decomposition operators
that emit algebraic children and checkable reconstruction obligations;
an independent verifier whose false-accept/false-reject rates are
measured; cross-episode experience memory that can carry verified
strategy utility; hard budgets with explicit abstention; and a
controlled comparison that separates the LLM's selection from tool
execution and verification. Algorithm portfolios and contextual bandits
motivate the adaptation mechanism [2, 10, 13, 19, 29]; hierarchical
planning provides precedent for subgoal representations [7, 16, 22];
tool-call benchmarks establish the evaluation style for typed actions
[35–39]. We continue the research direction identified in our earlier
survey [17]; the Meta-LADDER conference abstract [18] is project
provenance of this same line under a former name, not an independent
baseline.

The manuscript makes six contributions, each tied to executed evidence:

1. **System.** A complete LLM-guided decomposition agent: schema-
   constrained function-calling strategist (local, reproducible model),
   19-operator portfolio across four symbolic families, subproblem DAG
   executor with memoization and bounded recovery, persistent
   experience memory, and hard resource budgets with explicit statuses
   (`verified | rejected | unsupported | budget | abstain | error`).

2. **Independent verification.** A four-layer verifier built on an
   independent trusted base (custom AST, parser, exact polynomial
   arithmetic, Sturm sequences, Gauss–Legendre quadrature — no SymPy),
   with directly measured false-accept and false-reject rates over
   mutation batteries (n ≥ 200 per family) and a documented trusted
   computing boundary.

3. **Benchmark.** A 12,000-instance, template-disjoint benchmark
   (train/val/IID/OOD + stress + prequential stream) with generator
   ground truth independently re-validated (zero hard failures; the 91
   tolerance warnings are reported in full), released with hashes and seeds.

4. **Comparison.** Executed, budget-matched comparison of 13 arms —
   direct, fixed-structure, train-selected fixed, random, UCB1, LinUCB,
   contextual Thompson sampling, bandit-with-memory, verifier-guided
   repair, three LLM strategist variants (only / +retrieval /+bandit-
   evidence), and a clearly labeled S&D-style analogue — plus a
   retrospective oracle, with paired statistics and full correction.
   LLM arms were run only on the diff and int families of the IID and
   OOD splits (protocol §8); comparisons are therefore reported on
   matched instances (§8.3).

5. **Ablations and adaptation.** Six ablation arms (verification, repair,
   memory, operator-order shuffle, memoization, tight budget) and two
   contrasts (LLM evidence; contextual features), plus prequential and
   retention evaluation of memory configurations.

6. **Transparency.** Web-verified reference audit (41/41), frozen
   protocol with pre-hoc resource clarifications, hashed prompts, and
   honest reporting of losses and non-reproductions (AlphaIntegrator,
   LADDER).

The remainder is organized as follows: §2 related work; §3 problem
formulation; §4 system (strategist, operators, DAG, memory, budgets);
§5 verification and trusted computing boundary; §6 benchmark; §7
experimental protocol; §8 results; §9 discussion (ablations,
retention, generalization and prequential adaptation, threats to
validity); §10 limitations (including quantitative context from
related systems); §11 conclusions and future directions; §12 data and
code availability; §13 declarations; §14 reproducibility checklist;
§15 references; §16 appendix (algorithms, pseudocode, prompt schema).

---

## 2. Related work

### 2.1 Algorithm selection and contextual adaptation

The algorithm-selection problem asks which procedure to apply to an
instance given features and expected performance [19]; surveys cover
feature construction, model fitting, and generalization [10]; SATzilla is
a portfolio-based selector [29]; hyper-heuristics select or generate
heuristics across instances [4]. Contextual bandits select actions from
partial feedback: UCB [2], Thompson sampling [1], contextual bandits [13],
with Sutton & Barto as the broader RL framework [25]. Recent work on LLM routing selects among models under budget constraints [40]. These are baseline and design
analogues; the action in LASD alters the *decomposition* of the problem
itself, not which solver or model processes it.

### 2.2 LLM decomposition, reasoning, and tool calling

Chain-of-thought [28], self-consistency [27], least-to-most [33], and
automatic CoT [32] produce intermediate text or ordered subquestions but
no typed executable decomposition operators. Tree of Thoughts [31] and
LATS [39] search reasoning/agent trajectories; ReAct [30] interleaves
reasoning and actions; PAL [8] delegates computation to programs; FrugalGPT
[5] studies cost-aware LLM cascades. Toolformer learns when to call APIs
[35]; ToolLLM combines retrieval, multi-step tool use, and tool
evaluation over 16,000+ APIs [36]; API-Bank [38] and TaskBench [37]
evaluate planning, retrieval, call, dependency, and argument prediction
components. Verifier training [6], step-level verification [12], self-
feedback [14], and verbal experience across attempts [24] address
reliability and adaptation — but an LLM confidence score is not a formal
symbolic check. LASD constrains the action to one valid typed
decomposition-tool call whose children and recomposition obligation are
checked outside the model.

### 2.3 Closest adaptive-decomposition and symbolic-action precedents

**Select-Then-Decompose [34]** is the closest general task-decomposition
precedent (EMNLP 2025, oral): an LLM selects among decomposition
approaches, an LLM confidence threshold (T = 0.7) triggers staged
fallback (K = 3), evaluated on five benchmarks with performance/token
trade-offs. We do not claim those ingredients, individually or in
combination, as novel. The delta we test: the selected option is a typed
symbolic operator emitting algebraic children plus a reconstruction
obligation; verifier outcomes are stored as per-context experience and
influence later choices; policy selection, execution, and verification
are separately evaluated with an independent verifier. Because the
original code and prompts are unavailable in this environment, we run a
clearly labeled **S&D-style analogue** (confidence on the operator
choice, T = 0.7, K = staged fallback) under our budgets — a transparent
non-reproduction, not a claim of replicating their numbers.

**AlphaIntegrator [26]** learns a Transformer policy over symbolic
integration actions executed by a correct-by-construction engine (87.3%
vs SymPy 83.3% on its benchmark). No official implementation was
available; we declare non-reproduction and compare only qualitatively.

**External LADDER [41]** recursively generates easier variants and
GRPO-trains an LLM solver (reported ~90% on MIT Integration Bee after
TTRL). It is training-based; its data, optimization, and test-time
adaptation costs are out of scope for an inference-time study.
Non-reproduction declared. The Meta-LADDER abstract [18] is our own
line's earlier name, not a separate system.

PILOT [40] routes among models; LASD selects decompositions. ToolLLM /
LATS [36, 39] search API or agent trajectories; LASD's action schema is
restricted to proof-preserving symbolic transformations.

### 2.4 Symbolic computation and evaluation

SymPy is the solver environment [15]; classical integration theory and
rule-based systems frame the difficulty of the integration family
[20, 21]; generated integrable expressions and learned action search are
recent points of contact [3, 26]; deep learning for symbolic mathematics
[11] provides context for learned transformation policies. MATH [9] and
Saxton et al. [23] are natural-language reasoning benchmarks — not used
here; our generator is local and synthetic, and no natural-language or
broad-mathematics generalization is claimed.

### 2.5 Comparative positioning

Table 1 is a qualitative scope comparison of the proposed method against
the closest related systems, not a cross-paper ranking: cited studies
use different models, benchmarks, budgets, and correctness criteria,
and their published scores are not comparable to ours.

**Table 1 — Scope comparison of LASD with related systems (qualitative;
scores not comparable across rows).**

| Study | Decomposition source | Scope | Verification | Adaptation/memory | Published evaluation |
|---|---|---|---|---|---|
| Select-Then-Decompose [34] | NL agent selects, then decomposes (T=0.7, K=3) | general NL reasoning | answer-level | none reported | five NL benchmarks; token Pareto |
| AlphaIntegrator [26] | LLM-proposed integration steps | integration only | none reported | none reported | 87.3% vs SymPy 83.3% (their setup) |
| LADDER [41] | recursive decomposition, GRPO training | integration (MIT Bee) | none reported | RL during TTRL | ~90% MIT Integration Bee (their setup) |
| PILOT [40] | LLM routing among models under a budget | model selection (not decomposition) | none reported | none reported | EMNLP Findings benchmarks |
| TaskBench [37], ToolLLM [36] | task/tool-graph planning | tool APIs | execution checks | retrieval variants | tool-use benchmarks |
| **LASD (ours)** | adaptive selection over a typed operator DAG (LLM + bandit policies) | 19 symbolic operators, four families | four-layer independent verifier with measured FA/FR | persistent post-verification experience memory | 12,000-instance template-split benchmark; frozen budgets; paired statistics; six ablation arms and two contrasts; retention experiment |

---

## 3. Problem formulation

An episode begins with structured symbolic input and goal *g*. At
decision step *t* the controller receives state *s_t* — a compact
representation of the current expression/constraint graph, target
predicate, variables, dependencies, prior decompositions, solved and
unresolved nodes, verifier feedback, and remaining budget. The action set
*A(s_t)* contains the decomposition operators applicable at *s_t*.

A selected action *a_t* returns a plan *P_t = (G_t, C_t)*: a DAG *G_t* of
subgoals and dependencies, and reconstruction obligations *C_t* that make
solving the children sufficient for the parent goal. A solver policy
executes each leaf. A checker evaluates child results and the final
composed answer against the original goal. The episode terminates with a
verified result, an explicit abstention, or a budget-limited failure.

The strategist is an LLM-conditioned tool-call policy
π_θ(a_t, z_t | s_t, M_t, B_t, T): state *s_t*, retrieved experience
*M_t*, remaining budget *B_t*, tool registry *T*; it returns one
permitted function call (strategy *a_t* plus schema-valid arguments
*z_t*). The runtime validates tool name, arguments, preconditions, and
budget before execution. Reproducibility uses model/version, prompt hash,
decoding parameters, selected tool, arguments, and outcome traces — not
private chain-of-thought.

**Mathematical formulation.** An instance is *x* = (family, goal *g*,
right-hand side, variable, features φ(*x*) ∈ ℝ²²) drawn from split
*D* ∈ {train, val, iid, ood, stress}. An episode under policy π runs
for decision steps *t* = 1, …, *T* with state *s_t*, applicable set
*A*(*s_t*) ⊆ 𝒪 (the19-operator portfolio), and remaining budget

  *B_t* = (wall, depth, subgoals, attempts, leaf-time, calls, tokens),
  *B_0* = (8 s, 4, 64, 3, 5 s, 4, 4000) for non-LLM arms; the four LLM arms use wall = 30 s (ADDENDUM A, §7.1) with all other components unchanged.

The objective is to maximize verified success under the frozen budget,

  π* = argmax_π  𝔼_{x∼D}[ V(x, π) ]   subject to   cost(π, x) ≤ *B_0*,

where *V*(*x*, π) ∈ {0,1} is1 iff the episode's final answer passes the
four-layer verifier, and cost is measured componentwise (wall time,
calls, tokens — Table 7). Operator selection is a contextual-bandit
problem: context *c_t* = φ(*x*) ⊕ *s_t*, action *a_t* ∈ *A*(*s_t*)
(masked), reward *r_t* = *V* after verification only; linear policies
use score *c_t*⊤*ŵ_a* and Thompson sampling draws *ŵ_a* ~
 posterior(*D*_{<t}, *a*). Regret is reported against the best fixed
operator in hindsight (Figure 9).

A selected action returns plan *P_t* = (*G_t*, *C_t*) with DAG
*G_t* = (*V_t*, *E_t*) of subgoals and reconstruction obligations
*C_t* — a typed substitution σ : children → parent such that
(∧_{u∈children} verified(*u*)) ∧ σ ⇒ goal(*parent*); the executor
accepts an answer *y* only if *V*(*x*, *y*) = L1 ∧ L2 ∧ L3 ∧ L4 holds,
with each layer evaluated by code that never imports SymPy. The LLM
strategist is a schema-constrained stochastic kernel

  π_θ(a_t, z_t | s_t, M_t, B_t, T) → one permitted function call,

whose arguments *z_t* are validated against preconditions and budget
before execution; θ fixes model, prompt hash, and decoding (temp0,
seed 1234). Memory *M_t* stores (φ(*x*), *a_t*, DAG shape, verifier
outcome, runtime, failure category) and is written **after**
verification only, so prequential evaluation never leaks current or
future labels.

After the episode is checked, the strategy receives a reward and an
experience record (state features, selected operator, DAG shape,
verifier outcome, runtime, failure category). Updates occur **after**
verification only; no gold answer, test label, or current-case verifier
outcome is available when selecting that case's operator. In the
prequential stream, only prior completed episodes may influence later
choices.

---

## 4. The LASD system

Figure 1 shows the full pipeline: a problem's structural features feed a
selection policy (bandit, fixed, or the schema-constrained LLM
strategist, optionally prompted by persistent memory), which chooses
from the typed operator portfolio; the DAG executor runs the resulting
plan under frozen budgets, the four-layer verifier checks every
candidate answer independently of SymPy, and post-verification outcomes
update memory for future episodes.

![Figure 1 — LASD system architecture: policy → operator portfolio → DAG executor under budgets → independent verifier; persistent memory feeds future prompts.](figures/fig00_architecture.png)

### 4.1 Trusted base and expression layer

LASD separates a **trusted computing base** (TCB) from the solver stack.
`lasd.expr` implements a custom tokenizer, parser, and AST with
round-trip guarantees; real and complex evaluation (`evalf`, `evalf_complex`,
`evald` for automatic differentiation); exact univariate polynomial
arithmetic over ℚ (`Poly` with fractions); Sturm sequences for real-root
counting; Gauss–Legendre adaptive quadrature; and constant folding.
SymPy is used **by the solver layer only** — never inside the verifier —
removing the shared-dependency risk that v3 disclosed (v3 §4.5, §7.3).

### 4.2 Problem representation and features

`lasd.problems.Problem` carries family (`diff | int | identity | eq`),
goal, right-hand side, variable, string form, ground truth (for
evaluation only), strata tags, supported flag, and a 22-dimensional
structural feature vector (degree, parity, operator counts, presence of
transcendental/composition markers, coefficient statistics) used by
contextual policies.

### 4.3 Operator portfolio (19 operators)

Each family exposes a portfolio of typed operators with preconditions,
recipes (child construction templates), and reconstruction rules:

- **Differentiation (5):** linearity split, product rule, quotient
  rule, chain rule, expression-tree decomposition; `direct_diff` always
  available.
- **Integration (6):** linearity, substitution (u = g(x) detection
  with trivial-u guard), by-parts, partial fractions (distinct and
  repeated roots), direct table; `direct_int` always available.
- **Identity (4):** coefficient comparison, factor-and-compare,
  point check (non-identity rejection), expansion; `direct_identity`
  always available.
- **Equations (4):** factor-then-union, quadratic isolation,
  biquadratic back-substitution, direct solve.

Operators are pure functions over the trusted AST; a failed precondition
raises a typed error the executor converts into a retry signal, never a
silent wrong answer. Applicability (`applicable_ops`) is computed
independently of any policy, so masks are identical across arms.

### 4.4 Subproblem DAG executor

`lasd.dag.Engine.run_episode` executes a plan under a `BudgetConfig`:
wall time (8 s for non-LLM arms; 30 s for LLM arms, §7.1), recursion depth
(4), subgoals (64), per-node operator attempts (3), per-leaf solver time (5 s),
LLM calls (4) and tokens (4,000, prompt plus completion). Nodes are memoized by (family, goal, rhs, var) to reuse
verified duplicates; operator order is deterministically shuffled per
node (hash-seeded) to neutralize list-position bias in prompts.
Recovery is bounded: failed operators are blacklisted for the node and
the next attempt is selected until the attempt budget is exhausted,
after which the node raises `Unsupported` and the episode records the
typed reason. Statuses are `verified | rejected | unsupported | budget |
abstain | error`; `budget` and `error` count as failures for success
metrics; `unsupported` on `supported=false` strata is correct selective
behavior and is reported as abstention quality.

### 4.5 LLM strategist

`lasd.strategist.LLMStrategist` wraps a backend with schema-constrained
JSON decoding. The evaluated configuration is **Qwen2.5-1.5B-Instruct,
GGUF q4_k_m** (SHA-256 recorded in results), served locally with
llama-cpp-python 0.3.38, temperature 0, seed 1234, n_ctx 2048, two CPU
threads, max completion 16 tokens. The system prompt (SHA-256
`e0374d65…da55c5`, 838 characters) is frozen before confirmatory runs;
it lists the family's operators with preconditions and asks for exactly
one function call from the applicable set. Budget guard: if less than
2 s of episode wall remains, the strategist falls back to the direct
operator without an LLM call. Modes:

- `llm_only` — selection from state and tool descriptions alone;
- `llm_retrieval` — plus k = 3 retrieved verified experiences
  (kNN on the feature vector, cosine);
- `llm_bandit` — plus LinUCB op-statistics evidence (success rate and
  mean cost per operator);
- `sd` — the S&D-style analogue: confidence on the operator choice
  against threshold T = 0.7 with K = 3 staged fallback (matched to the
  published S&D hyperparameters; transparent non-reproduction).

All four LLM modes share the same model, prompt family, budgets, and
decoding; differences are only in the evidence section of the prompt.

### 4.6 Experience memory

`lasd.memory.ExperienceMemory` stores **post-verification** records only
(state vector, family, root operator, outcome, cost) with configurations
`none | recent (FIFO 40) | retrieval (kNN k=3) | full`. The engine
guarantees no episode can read its own outcome: records are added after
the verifier returns. `op_stats` aggregates per-(family, operator)
verified rates and mean cost for bandit-evidence prompts. Memory can be
persisted to disk (`save`) and reloaded, which the retention experiment
uses to carry state across process boundaries.

### 4.7 Policies (arms)

Table 2 lists the 13 deployable arms and the retrospective oracle.
Fixed arms act once per node; adaptive arms update only from completed
episodes. The `train_selected` arm deploys the per-family best operator
chosen on the train audit only (selection rule frozen: highest verified
rate, then lowest mean wall, applicability ≥ 50 train samples):
`diff:chain_rule_diff, eq:factor_eq, identity:coeff_compare_identity,
int:direct_int`.

