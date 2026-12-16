**LASD: LLM-Guided Adaptive Symbolic Problem Decomposition with Verifier-Backed Tool Use** 

Version: v3 working manuscript, internal research draft, 11 December 2026 

# **Abstract** 

Reasoning agents often use a fixed decomposition or choose a solver only after a task has become a single problem. We propose LASD, an LLM strategist that reads a symbolic state, compares decomposition tools, and selects one through a typed function call. The selected tool creates a subproblem graph with reconstruction obligations; solvers execute its subgoals, and a verifier checks the result. Verified outcomes are stored to inform later strategy choices. This LLM toolcalling layer has not been implemented or evaluated. 

We report an engineering pilot of a non-LLM prototype with symbolic operators and LinUCB proxies. Five policies tested 100 generated cases, replayed in five processes. Each policy returned verifier-accepted outputs on all 500 presentations. Mean wall time per 100-case run ranged from 0.856 s for fixed decomposition to 1.040 s for direct solving; mean peak process memory ranged from 68.60 to 69.38 MiB. Fixed decomposition was fastest. Accuracy saturated on this narrow suite, and parts of the verifier share SymPy dependencies with the solver. The pilot therefore demonstrates neither an adaptive advantage nor LLM-agent performance. We position LASD relative to Select-Then-Decompose, AlphaIntegrator, and external LADDER, and outline matched symbolic and integration evaluations. 

Keywords: Adaptive decomposition; Symbolic reasoning; Contextual bandits; Algorithm portfolios; Subgoal planning; Formal verification; Resource measurement 

# **1. Introduction** 

Reasoning systems often face a strategic choice before they invoke a solver: should they solve a problem directly, factor it, separate its terms or variables, introduce intermediate lemmas, or split a constraint graph? These transformations can change the subproblem graph, solver cost, and opportunities for verification. The strategy may depend on expression structure, dependencies, progress, earlier failures, and the remaining budget. A single fixed “ladder” can be effective on some structures and wasteful or invalid on others. 

We call the proposed system LASD (LLM-Guided Adaptive Symbolic Problem Decomposition). The name is operational: it refers to explicit state tracking, goal-directed strategy selection, progress monitoring, and feedback-based adaptation, not human-like cognition. The contribution in this manuscript is LLM-guided adaptive problem decomposition, not merely solver/API selection. The strategist LLM receives a typed state summary, strategy descriptions, prior verifier-backed outcomes, and the remaining budget. It may reason internally, but the interface requires a schema-constrained function/tool call selecting a real operator and supplying its arguments; the action changes the work plan into a subproblem graph. The solver layer executes those children. After checking the composed answer against the original goal, the system stores feedback and updates strategy statistics for later episodes. We do not require the model to reveal private chain-of-thought: action choice, tool arguments, short rationale if useful, and verifier traces are the auditable record. Choosing solve rather than solveset is not itself a decomposition contribution; choosing factor-then-solve and constructing one equation subgoal per factor is. 

This direction is closely related to recent LLM decomposition and tool-use systems, notably Select-Then-Decompose (S&D), which uses an LLM to select a decomposition approach and an LLM confidence check to trigger fallback [34], and AlphaIntegrator, which learns symbolic integration actions executed by a correct-by-construction engine [26]. These papers mean we cannot claim that adaptive method selection or learned symbolic actions are new in isolation. We position LASD more narrowly: typed function calls to symbolic decomposition operators, explicit parent-child reconstruction obligations, feedback memory that can carry verified strategy utility across episodes, and a controlled comparison separating the LLM's selection from tool execution and verification. Algorithm portfolios and contextual bandits motivate adaptation [2, 10, 13, 19, 29]; hierarchical planning provides a precedent for subgoal representations [7, 16, 22]. Toolformer, ToolLLM, API-Bank, TaskBench, and LATS establish the relevance of tool-call selection, multistep execution, planning, and feedback [35–39]. None of these related systems alone proves that LASD is useful; a direct headto-head test against S&D and AlphaIntegrator is essential. 

This manuscript also develops a research direction identified in the conclusion of our earlier survey [17]. That survey noted an unpublished lightweight adaptive controller for strategy selection in structured reasoning and recommended a narrower, single-domain pilot as a natural next step. LASD is a focused symbolic-decomposition formulation of that agenda; the present non-LLM pilot remains preliminary and does not evaluate the LLM system. The earlier MetaLADDER conference-presentation abstract [18] used a previous name for this same line of work. It is project provenance, not a separate baseline or independent validation; we use LASD as the current name. 

We use “cognitive” only in an operational design sense: state tracking, goal-directed control, progress monitoring, strategy selection, and feedback-based adaptation. This is not a claim of human-like cognition. Similarly, “global” in the limited pilot means one shared controller across four symbolic task families. It does not mean global competence across science, natural language, theorem proving, or arbitrary domains. 

The manuscript makes five contributions, each limited to the current proposal and available evidence: 

1. We specify an LLM strategist that reasons over state and prior outcomes, then emits a constrained tool call selecting a substantive symbolic decomposition transformation. 

2. We formalize verifier-backed subproblem graphs and keep strategy choice distinct from solver choice and composition verification. 

3. We propose feedback memory and contextual reward summaries that inform later LLM choices; this is a design proposal, not an implemented LLM system. 

4. We provide an executable non-LLM operator/controller prototype and an instrumented small synthetic pilot. All pilot methods tie on verification, and fixed decomposition is faster; the pilot is non-confirmatory. 

5. We define a direct comparative evaluation against S&D, AlphaIntegrator, tool-use/planning systems, fixed decomposition, and bandit controls, while restricting broader cross-domain claims until tested. 

The remainder of the manuscript is organized as follows. Section 2 reviews related work and states the comparative positioning. Section 3 formalizes the task and policy. Section 4 presents the proposed architecture. Section 5 reports the engineering pilot, and Section 6 specifies the evaluation needed to test the research claims. Section 7 discusses limitations and risks; Section 8 concludes and outlines future work. 

# **2. Related work** 

This section reviews algorithm selection, LLM decomposition and tool use, symbolic-action systems, and evaluation methods. It then compares the closest precedents with the proposed system, without treating results from different studies as directly comparable. 

### **2.1 Algorithm selection and contextual adaptation** 

The algorithm-selection problem asks which procedure should be applied to an instance, using instance features and expected performance [19]. Automated selection surveys discuss feature construction, model fitting, and generalization [10]; SATzilla is a portfolio-based solver-selection example [29], while hyper-heuristics select or generate heuristics across problem instances [4]. Contextual bandits select actions from partial feedback: UCB [2], Thompson sampling [1], and contextual-bandit methods [13] are plausible controllers, with Sutton and Barto providing a broader reinforcementlearning framework [25]. Recent LLM routing work applies contextual bandits to choose a model under quality/cost feedback, including PILOT's preference-prior LinUCB and budget policy [40]. These are useful baselines and design analogues, but they route among solvers/models; the primary action here should alter the decomposition itself. 

### **2.2 LLM decomposition, reasoning, and tool calling** 

Prompted reasoning methods such as chain-of-thought [28], self-consistency [27], least-to-most prompting [33], and automatic chain-of-thought generation [32] produce intermediate reasoning or ordered subquestions, but do not by themselves provide typed, executable symbolic decomposition operators. Tree of Thoughts explores and evaluates alternative reasoning branches [31]; ReAct interleaves reasoning with environmental actions [30]; LATS applies MCTS to language-agent reasoning and acting with external feedback [39]. Program-aided language models delegate computation to executable programs [8], and FrugalGPT studies cost-aware LLM selection/cascades [5]. These methods make strategic deliberation and tool use natural parts of an agent, but search over textual thoughts or action trajectories is not the same as constructing a sound algebraic subproblem graph with recomposition obligations. 

Toolformer learns when and how to call APIs [35]. ToolLLM combines API retrieval, multi-step tool-use reasoning, and tool evaluation [36]. API-Bank evaluates planning, API retrieval, and calling [38], while TaskBench separates task decomposition, tool-graph selection/dependencies, and argument prediction [37]. These works motivate schemaconstrained function calling and component-level evaluation. Verifier training and step-level verification [6, 12], iterative self-feedback [14], and verbal experience across attempts [24] are relevant to reliability and adaptation, but an LLM confidence score is not a formal symbolic proof. The proposed LLM should receive strategy/tool descriptions and state, then return one valid typed decomposition-tool call; free-form text that merely says “factor this” is not an adequate action trace. 

### **2.3 Closest adaptive decomposition and symbolic-action precedents** 

Select-Then-Decompose (S&D) is the closest general task-decomposition precedent. Liu et al. use an LLM selection module to choose among decomposition approaches based on task characteristics, execute the selected approach, and use an LLM confidence threshold to trigger staged fallback. Their paper evaluates performance/cost trade-offs across five benchmarks and reports a Pareto-frontier result [34]. This directly overlaps with our high-level loop: LLM strategy selection, execution, validation, and fallback. We therefore do not claim that those ingredients, individually or in simple combination, are novel. The proposed distinction is narrower and must be demonstrated: the selected option is a typed symbolic decomposition tool that emits algebraic children and a checkable recomposition obligation; verifier outcomes are stored as per-context experience and influence later tool choices; and policy selection, solver execution, and proof/goal verification are separately evaluated. These distinctions are design goals, not yet experimental findings. S&D must be included as a direct baseline with matched LLM, benchmark, token budget, and verifier access. 

AlphaIntegrator is the closest symbolic-action precedent. Ünsal et al. learn a Transformer policy for symbolic integration actions executed by a correct-by-construction symbolic engine, with feedback at each step [26]. This demonstrates that learned policies can select concrete symbolic actions and that formal action spaces are valuable. The proposal here differs in target scope and control: multiple symbolic task families and decomposition operators (not integration rules alone), explicit selection among decomposition strategies that create subproblem graphs, and cross-episode experienceconditioned selection. AlphaIntegrator should be included as a task-specific comparator on integration, not portrayed as an unrelated system. 

External LADDER is a relevant integration-learning method, but not the same controller. Simonds and Yoshiyama recursively generate easier variants of problems and use reinforcement learning (GRPO) to train an LLM solver; their evaluations focus on mathematical integration [41]. This is a substantive symbolic-mathematics comparison for the shared integration track, but its mechanism is curriculum generation and model training, not per-episode selection among typed symbolic decomposition tools. Its training data, variant generation, optimization, and test-time adaptation costs must be counted separately. This external LADDER work is distinct from Meta-LADDER, the former presentation name of this LASD research line. 

ToolLLM/LATS offer search over API or agent trajectories [36, 39], whereas LASD constrains the action schema to symbolic transformations with verifier-checkable semantics. The earlier Meta-LADDER conference-presentation abstract [18] introduced the same research line under a previous name; it is not an independent competing system or an independently validated empirical baseline. 

### **2.4 Symbolic computation and evaluation** 

SymPy is the symbolic software environment used by the prototype [15]. Symbolic integration remains a difficult algorithmic problem with classical decision procedures and extensive rule-based systems [20, 21]; recent work studies generated integrable expressions and learned search over formal integration actions [3, 26]. Neural symbolic-mathematics research provides additional context for learned transformation policies [11]. Mathematical-reasoning benchmarks such as MATH and the synthetic mathematical-reasoning dataset of Saxton et al. are relevant background [9, 23], but neither is used in this pilot. Our generator is local and synthetic, so no natural-language benchmark or broad mathematics generalization is claimed. 

### **2.5 Comparative positioning** 

As summarized in Table 1, this is a qualitative scope comparison, not a cross-paper ranking. The cited studies use different models, benchmarks, budgets, and correctness criteria; their published scores must not be compared as if obtained in one experiment. “Our proposed method” describes the intended LLM/tool-calling system. The pilot in this manuscript evaluates only its non-LLM symbolic operators and bandit proxy controllers. 

Table 1. Qualitative comparison of decomposition, tool-use, and symbolic-action methods. 

|**Method**|**What selects the**<br>**strategy/action?**|**Decomposition / action**<br>**representation**|**Feedback, tools, and**<br>**verification**|**Relation and difference**<br>**fromproposed method**|
|---|---|---|---|---|
|CoT / least-to-most [28, 33]|Prompted LLM generation;<br>usually fixed prompting<br>recipe|Textual reasoning or ordered<br>subquestions|LLM-generated intermediate<br>text; no required executable<br>decomposition tool or formal<br>recomposition verifier|Establishes verbal<br>decomposition; not explicit<br>strategy portfolio with typed<br>symbolic tools and persistent<br>verifier-reward memory|
|ReAct [30]|LLM alternates reasoning<br>and action|Interleaved text/action<br>trajectory|Calls external tools and<br>observes results|Supports tool use and<br>feedback, but does not itself<br>define a portfolio of proof-<br>preserving symbolic<br>decomposition operators|
|Tree of Thoughts / LATS<br>[31, 39]|LLM evaluation/search;<br>LATS uses MCTS|Branching thought or action<br>trajectories|Search, environmental<br>feedback, reflection;<br>potentially many LLM calls|Strong search/adaptation<br>comparator; search is over<br>trajectories, not necessarily<br>algebraic decomposition<br>DAGs with explicit proof<br>obligations|
|Toolformer [35]|Trained LM predicts API-<br>call position, tool, and<br>arguments|API calls inserted into token<br>generation|External API execution; self-<br>supervised training signal|Establishes learned tool<br>calling; not a verifier-guided<br>symbolic subproblem<br>planner with online strategy<br>memory|
|ToolLLM [36]|Retriever plus LLM multi-<br>step decision/search|API-call paths over retrieved<br>tools|Tool retrieval, execution<br>paths, ToolEval|Scales general API use;<br>action selection is API<br>choice, not symbolic<br>decomposition<br>transformation|
|API-Bank / TaskBench [37,<br>38]|Benchmarks, not a single<br>decomposition policy|API dialogues or tool<br>invocation graphs|Component metrics for<br>planning, tool retrieval/call,<br>dependencies, and<br>arguments|Useful evaluation<br>precedents; proposed work<br>must separate<br>decomposition-choice<br>accuracy, graph soundness,<br>execution, and final<br>correctness|
|S&D [34]|LLM selection prompt<br>chooses among<br>decomposition approaches;<br>confidence-based staged<br>fallback|General task-decomposition<br>approaches across diverse<br>tasks|Execute, LLM confidence<br>validation, fallback; studies<br>performance/token-cost<br>trade-off|Closest high-level precedent.<br>Proposed delta is typed<br>symbolic transformation<br>tools, reconstruction<br>obligations, and cross-<br>episode verifier-backed<br>experience; direct baseline<br>required|
|AlphaIntegrator [26]|Transformer policy selects<br>integration actions|Formal symbolic integration<br>steps/actions|Correct-by-construction<br>symbolic engine and step<br>feedback|Closest symbolic-action<br>precedent. Proposed delta is<br>multi-family decomposition<br>strategy selection and DAG-<br>level recomposition;<br>compare on a shared<br>integration subset|
|External LADDER [41]|RL-trained LLM solver<br>learns from recursively<br>generated easier problem<br>variants|Difficulty-graded integration<br>variants; GRPO fine-tunes<br>the solver|Numerical solution<br>verification; includes train-<br>time self-improvement and a<br>test-time RL extension|Relevant integration-<br>learning baseline, but not a<br>per-episode typed-tool<br>selector; keep its<br>training/adaptation costs and<br>evaluation track distinct|
|PILOT [40] / contextual<br>LLM routers|Contextual bandit chooses<br>among LLMs under<br>reward/cost feedback|Query-to-model routing|Online bandit feedback and<br>budget-aware selection|Strong adaptation/resource<br>baseline; chooses the model,<br>not the problem's<br>decomposition<br>transformation|
|**Proposed LLM +**<br>**decomposition tools**|**LLM deliberates over**<br>**state, tool schemas, budget,**<br>**and retrieved verifier-**<br>**backed history; emits a**<br>**constrained strategy-tool**<br>**call**|**Typed symbolic subgoal**<br>**DAG plus reconstruction**<br>**obligations; direct solve is**<br>**an available tool**|**Actual tool execution;**<br>**deterministic/proof-**<br>**oriented verification; store**<br>**outcomes and update**<br>**contextual strategy**<br>**statistics for later decisions**|**Intended contribution. Not**<br>**yet implemented as an**<br>**LLM system, and its**<br>**advantage over S&D,**<br>**AlphaIntegrator, or**<br>**external LADDER is not**<br>**established.**|



# **3. Problem formulation** 

Let an episode begin with structured symbolic input and goal x. At decision step t, the controller receives a state s_t containing a compact representation of the current expression/constraint graph, target predicate, variables, dependency structure, prior decompositions, solved and unresolved nodes, verifier feedback, and remaining budget. The available action set A(s_t) contains decomposition operators applicable to that state. 

A selected action a_t returns a plan P_t = (G_t, C_t), where G_t is a directed acyclic graph of subgoals and dependencies, and C_t is a set of reconstruction obligations that specify why solving the children is sufficient for the parent goal. A lower-level solver policy executes each child. A checker evaluates child results and the final composed answer against the original goal. The system terminates with a verified result, an explicit abstention, or a budget-limited failure. 

The proposed strategy policy is an LLM-conditioned tool-call policy pi_theta (a_t, z_t | s_t, M_t, B_t, T), where s_t is the current symbolic state, M_t is retrieved strategy experience/statistics, B_t is remaining budget, T is the registry of typed decomposition tools, a_t is the selected strategy, and z_t contains schema-valid arguments. The LLM deliberates over task structure and tool descriptions, then returns one permitted function call (or an explicit direct-solve, abstain, or ask-forclarification action). The runtime validates the tool name, arguments, preconditions, and budget before execution. The agent is not required to reveal or store private chain-of-thought; reproducibility uses model/version, prompt, decoding, selected tool, arguments, and outcome traces. 

To make feedback actionable rather than merely appended as prose, an experience service stores (state features, selected strategy, subgoal graph, verifier outcome, runtime, memory/solver costs, failure category). A contextual bandit may maintain empirical reward/uncertainty estimates and retrieve analogous prior cases; these are supplied to the LLM as evidence or recommendations, while the LLM makes the final strategy-tool call in the primary proposed variant. The study must ablate LLM-only tool selection, LLM plus outcome memory, LLM plus contextual-bandit evidence, and bandit-only selection. This reveals whether gains arise from model reasoning, retrieved experience, or statistical control. 

After the episode is checked, the selected strategy receives reward. The prototype uses a simple form r_t = +1 - lambda min (T_t, 2) for accepted outcomes and r_t = -1 - lambda min (T_t, 2) for rejected outcomes, where T_t is measured episode time in seconds and lambda = 0.01. Reward weights are engineering defaults, not tuned scientific constants; they must be fixed from validation data in the main experiment. Log correctness, invalidity, time, memory, token use, and cost separately so a weighted score cannot hide regressions. The outcome update occurs after the current episode's execution and verification. No gold answer, test label, future episode reward, or current-case verifier outcome is available when selecting that case's tool. In a prequential stream, only prior completed episodes may update the next prompt's experience summary. 

# **4. Agent architecture** 

This section describes the proposed LLM strategist and the boundary between strategy selection, symbolic tool execution, solving, verification, and feedback. It also distinguishes those proposed components from the non-LLM prototype used in the pilot. 

### **4.1 State and action portfolio** 

The target system separates six modules: (1) structured input and goal representation, (2) state/progress feature extraction, (3) LLM strategist with access to a typed tool registry and feedback memory, (4) decomposition-tool execution, (5) subgoal scheduler/solver layer, and (6) verifier plus composition checker. The LLM chooses an actual transformation by function call; the solver layer remains a separate decision and cost. 

Table 2 summarizes the four task families and the two arms implemented in the current prototype, along with each decomposition arm’s main correctness obligation. The table describes the pilot implementation, not the full proposed tool portfolio. 

Table 2. Symbolic task families, implemented pilot arms, and decomposition obligations. 

|**Family**|**Direct arm**|**Decomposition arm**|**Main obligation**|
|---|---|---|---|
|Differentiation|Differentiate the full expression|Split additive terms and differentiate<br>each|Sum of child derivatives equals<br>derivative ofparent|
|Elementary integration|Integrate the full integrand|Use linearity and integrate each<br>additive term|Derivative of recomposed primitive<br>equals integrand|
|Polynomial identity decision|Simplify/check the complete equality|Expand residual and check each<br>polynomial coefficient|All coefficient residuals vanish iff<br>polynomial residual is zero|
|Polynomial equation|Solve the original equation|Factor and solve each factor, then<br>union solution sets|Factorization equivalence and exact<br>union of child root sets|



The decomposition arm returns named subgoals and an executable recomposition. The current implementation uses SymPy to execute the child operations. It is root-level: it does not recursively call the bandit at every child node, maintain a persistent DAG, backtrack, or enforce a hard wall-clock budget. 

### **4.2 Proposed LLM strategist and typed tool calls** 

At each decision, the LLM receives (a) the normalized problem and current subgoal/progress state, (b) a concise list of applicable decomposition tools with preconditions, expected output schema, reconstruction rule, estimated cost, and known failure modes, (c) remaining time/token/memory budget, and (d) retrieved outcomes from structurally similar prior episodes. Its task is to compare options, not to solve by unconstrained prose. It emits one schema-constrained function call such as factor_then_solve (problem_id, variable, domain, budget) or decompose_additive(expression_id, target_operator). The runtime masks tools that are inapplicable or exceed budget, rejects malformed calls, and checks that the emitted child graph is acyclic and complete. The tool returns explicit children and a recomposition obligation; execution and proof checking happen outside the LLM. 

The LLM may use hidden internal reasoning, but neither training nor evaluation requires publishing raw chain-of-thought. The reproducible policy trace is the model/version, system/developer prompt and tool schema, available-tool mask, selected function and arguments, short optional rationale code, retrieved evidence, tool result, verifier verdict, and resource counters. If the first plan is invalid or fails to make progress, the verifier returns a typed error (e.g., invalid identity, unsatisfied reconstruction condition, unsupported transformation, timeout); the LLM may choose a different tool subject to a predeclared retry and budget limit, then fall back to direct solving or abstain. 

### **4.3 Feedback memory and strategy adaptation** 

After verification, the experience store records state features, selected strategy, DAG shape, subgoal closure, final correctness, failure category, wall/CPU time, peak incremental memory where measurable, solver/verifier calls, and model tokens/API cost for the LLM layer. A contextual bandit or retrieval model summarizes arm-level reward and uncertainty for the current context and passes those statistics back to the strategist. Thus, the LLM makes the final strategy choice, while the bandit or retrieval component provides evidence for that decision and does not override the LLM's typed tool call. An ablation where the bandit directly selects the arm is required to quantify the value of LLM deliberation; another ablation removes stored outcomes to test feedback-driven improvement. Updates must occur after episode verification only. Persistent online learning is evaluated prequentially on a separate chronological stream, never by updating on the frozen IID/OOD test suite. 

### **4.4 Implemented proxy controllers and comparator set** 

The executable prototype does not yet include an LLM. Instead, it includes family-wise disjoint LinUCB and a shared LinUCB controller. The family-wise controller maintains distinct arm statistics by task family. The shared controller pools action statistics across the four families and uses structural features plus one-hot family identity; unavailable arms are masked per task. This provides an initial cross-family shared-policy implementation, but not zero-shot transfer: all four families occur in the same stream, each has task-specific operators, and no family is held out. 

Uniform random choice, fixed direct solving, and fixed decomposition provide pilot comparators. Confirmatory work should additionally include S&D [34], AlphaIntegrator on integration [26], a prompted LLM selector without memory, LLM plus experience retrieval, LLM plus contextual-bandit evidence, direct bandit selection, noncontextual UCB, contextual Thompson sampling, discounted/nonstationary UCB, verifier-guided repair/retry, per-family specialists, and a retrospective per-instance oracle. The oracle is a non-deployable ceiling only. Match LLM model, tools, prompt budget, verifier access, and total inference budget when comparing with S&D; do not compare scores across papers with different benchmarks or model settings. 

### **4.5 Verification and shared dependencies** 

The prototype checks derivatives by residual equality; antiderivatives by differentiating the returned primitive; identities by comparing the truth value of the exact polynomial equality; and equations by root residual and solution-set comparison. The present equation verifier calls SymPy solveset to obtain the comparison set, so it shares an important dependency with the direct solver. Identity checks also rely on SymPy simplification/polynomial functions. These are useful engineering checks but are not independent proof certificates. Independent checkers, proof-producing transformations, or a second CAS should be used in the larger study. False answers, invalid decompositions, unsupported cases, timeouts, and abstentions must be reported separately. 

### **4.6 Resource accounting** 

Symbolic rewriting and solver control are not dense floating-point arithmetic. We therefore do not convert SymPy's symbolic operation count to FLOPs or claim TFLOPs. The pilot reports wall time, process CPU time, per-episode latency, throughput, and fresh-process peak resident set size. A TFLOP claim would require a named hardware counter or an explicit profiling/accounting model; none was available here. For a future LLM-backed system, token counts, API cost, GPU type, energy, and profiled FLOPs (if directly measured) should be additional metrics. 



<!-- Start of picture text -->
Proble + goal State + evidence LLM strategist tool call Decomposition tools<br>symbolic input structure / progress compare tools split / factor<br>target goal dependencies select strategy coefficient checks<br>budget past outcomes function call subgoal DAG<br>feedback on next episode execute<br>Experience memory Verifier Subgoal DAG + solver<br>store verified result check subgoals solve children<br>update strategy stats rebuild original goal solver choice separate<br><!-- End of picture text -->

### PROPOSED LLM LAYER — pilot used non-LLM bandit proxies only 

_Figure 1. Proposed LLM tool-calling control loop. The LLM strategist selects a typed symbolic decomposition tool; feedback is stored only after verification. The LLM layer is proposed and was not used in the engineering pilot._ 

# **5. Engineering pilot** 

This section reports an engineering check of the implemented symbolic operators and non-LLM proxy controllers. It is descriptive and does not evaluate the proposed LLM strategist or provide confirmatory evidence for an adaptivedecomposition benefit. 

### **5.1 Questions and design** 

The pilot asks only whether the implemented arms execute and verify on a modest generated suite, and what descriptive resource costs they incur relative to simple policies. It does not test a causal scientific hypothesis or out-of-distribution generalization. 

A deterministic generator (seed 20261213) created 25 cases each for differentiation, integration, identity decision, and polynomial equation solving: 100 distinct structured cases total. Integrands were generated by differentiating known elementary primitives; this deliberately narrow construction is not a representative sample of integration. Identities include both equal and unequal polynomial pairs, and the correct output is the truth value. Equation cases are products constructed from integer roots. Five fresh spawned processes ran each policy on the same 100-case sequence; thus, the table contains 500 episode presentations per policy, not 500 unique cases. A policy-specific context state was reset at each fresh process. The order of cases was fixed by repeat and shared across policies. 

Policies were fixed direct, fixed decomposition, uniform random among the two applicable arms, family-wise LinUCB, and shared LinUCB across the four families. All used the same task generator, symbolic solver library, and post-execution verification code. Policy execution time includes context extraction, arm selection, plan construction, subgoal execution, verification, and (for adaptive policies) feedback update. It excludes interpreter startup and problem generation. Peak RSS is the operating-system process high-water mark for the fresh worker, so it includes Python/SymPy and generated problem state as well as the agent. The measured absolute RSS is therefore not the incremental memory attributable to the controller. 

### **5.2 Results** 

All policies returned verifier-accepted outputs on all 500 episode presentations. Each family was 125/125 for each policy across the five repeats. Because every policy saturated on this suite, accuracy does not distinguish them. Descriptive resource measurements are reported in Table 3. 

Table 3. Instrumented engineering pilot (mean over five fresh-process runs; each run processes the same 100 cases). 

|**Policy**|**Verified**|**Mean wall**<br>**time / 100**<br>**cases(s)**|**SD wall time**<br>**(s)**|**Mean CPU**<br>**time / 100**<br>**cases(s)**|**Median per-**<br>**case latency**<br>**(ms)**|**p95 latency**<br>**(ms)**|**Mean peak**<br>**RSS (MiB)**|**Throughput**<br>**(cases/s)**|
|---|---|---|---|---|---|---|---|---|
|Fixed direct|500/500<br>(100%)|1.040|0.051|1.039|8.98|30.89|68.95|96.37|
|Fixed<br>decomposition|500/500<br>(100%)|0.856|0.007|0.856|7.19|20.76|68.60|116.84|
|Uniform<br>random|500/500<br>(100%)|0.945|0.027|0.944|8.46|26.18|68.89|105.91|
|Family-wise<br>LinUCB|500/500<br>(100%)|1.015|0.039|1.014|8.73|28.86|69.38|98.65|
|Shared<br>LinUCB|500/500<br>(100%)|1.013|0.007|1.012|8.63|25.07|69.36|98.77|



## All policies: 100% verified success | bars = mean, whiskers = SD across 5 process runs 



<!-- Start of picture text -->
Wall time per 100-case run Peak process RSS (includes Python/SymPy)<br>1.2 70 68.95 68.60 68.89 69.38 69.36<br>1.04 1.01 1.01<br>1.0 0.94 60<br>0.86<br>50<br>0.8<br>0.6 MiB 40<br>Seconds<br>30<br>0.4<br>20<br>0.2<br>10<br>0.0 0<br>Direct Fixed RandomFamily Shared Direct Fixed RandomFamily Shared<br>decomp. LinUCB LinUCB decomp. LinUCB LinUCB<br><!-- End of picture text -->

_Figure 2. Resource comparison for the engineering pilot. All policies had 100% verified success (reported in Table 3); bars show mean wall time and process peak RSS, with ±1 SD across five fresh-process runs. The same 100 cases were repeated in each run, so error bars describe run variability, not uncertainty over a population._ 

### **5.3 Interpretation** 

The fixed decomposition policy was the fastest in this pilot. Mean wall time per 100 cases was 0.184 s lower than fixed direct and about 0.157 s lower than family-wise LinUCB; the adaptive controllers did not earn their selection/update overhead on this simple generator. The fixed decomposition policy's peak RSS was about 0.76 MiB below family-wise LinUCB, while the shared controller was about 0.76 MiB above fixed decomposition. These process-level differences are small, include interpreter/SymPy baseline, and have no inferential interpretation here. No policy has an observed accuracy advantage, and no claim that the proposed method is better is warranted from this pilot. 

The result is still useful: it shows that when a fixed decomposition fits every generated family, online selection can add cost without improving correctness. The scientific case for adaptation must therefore be established on heterogeneous instances where decomposition arms have complementary success or cost profiles, with strict budget matching and heldout templates. If adaptive methods do not beat fixed decomposition or a tuned noncontextual baseline on verified cost/robustness, the claimed advantage should be rejected or narrowed. 

### **5.4 FLOPs and RAM interpretation** 

No TFLOPs were measured. Symbolic operation counts are not floating-point operation counts, and the reported RSS includes the process interpreter and SymPy. The RSS range of 68.56–69.38 MiB is a high-water mark, not incremental agent memory. The script records process CPU seconds and wall seconds; CPU utilization is not separately profiled. The 

comparisons should be repeated on the target hardware under isolated cgroup limits, with the exact CPU model and OS release recorded. We report these limitations rather than infer energy use or hardware utilization from wall time. 

# **6. Confirmatory evaluation plan** 

The pilot above is not the evaluation the research claim requires. Before the main run, freeze the problem schema, decomposition operators, reward, split manifest, solver/verifier versions, budgets, and analysis code. Then generate 3,000 items per family (12,000 total) with template-level train/validation/IID-test/OOD-test splits, 1,500/500/500/500 per family, and a separate chronological prequential stream. The existing recipes are a starting point, not a sufficient benchmark; add structural families where decomposition choices genuinely differ and include adversarial/unsupported cases. Do not split random numeric variants of the same structural template across train and test. 

### **6.1 Required comparisons** 

Under equal model, verifier, token, wall-time, memory, and tool-call budgets, compare direct solve; faithful S&D reproduction on a shared subset; AlphaIntegrator on integration; external LADDER on the integration intersection, counting variant generation, training, and test-time adaptation separately; training-selected fixed decomposition; uniform random; noncontextual UCB; contextual LinUCB and Thompson sampling; LLM-only strategy-tool selection; LLM plus retrieved outcome memory; LLM plus contextual-bandit evidence; bandit-only control; verifier-guided repair/retry with an ablation without repair; shared controller versus family specialists; and a retrospective oracle ceiling. For LLM comparisons, hold model/version, prompt, temperature/decoding, maximum reasoning/tool tokens, retries, and verifier access constant; report calls/tokens as well as wall time and cost. Methods that do not support a family are marked N/A rather than scored as failures. The current pilot's fixed direct and decomposition policies are generic ablations, not reproductions of S&D or of the previously presented Meta-LADDER-named LASD research line. 

Report every domain/family separately and macro averages. For each policy, give verified success, abstentions, invalid decompositions, timeouts, wall/CPU time, median and p95 latency, peak RSS, solver and verifier calls, subgoal count, DAG depth/width, retries, and successful episodes per unit time and memory. Plot accuracy-resource Pareto curves and use equal-budget comparisons. FLOPs are “not applicable/not measured” unless a named counter and accounting method provide a defensible value. Run at least five isolated process repeats; pair policies on identical instances and report uncertainty for paired per-instance cost differences. Do not infer a population rate from the pilot's repeated runs on identical examples. 

### **6.2 Generalization and online adaptation** 

Use two separate test protocols. Frozen generalization: freeze the policy after train/validation and evaluate on untouched IID and template-shift OOD tests without policy updates. Prequential adaptation: present a separate ordered stream; choose using only current state and prior outcomes, then execute, verify, and update. Report block-wise performance and cumulative regret. No current episode's answer may influence its own selection. 

The initial global target is a shared controller across symbolic families, compared with specialists and a family held out from controller fitting. The present pilot has not held out a family and cannot support transfer. Broader claims should proceed in stages: symbolic families first, then one distinct formal domain with domain-specific decomposition operators and verifiers, and only later natural-language/LLM-mediated formalization. Any parser/formalization failure must be measured separately from decomposition policy failure. Do not call four symbolic families “global across domains.” 

# **7. Limitations, risks, and scope** 

The limitations below define what the current prototype and pilot can support, identify risks in the proposed LLM-based system, and set boundaries on claims about transfer and resources. They should be read alongside the staged evaluation plan in Section 6. 

### **7.1 Implementation and system-boundary limitations** 

The LLM strategist described in the proposed architecture is not implemented. The current executable prototype uses symbolic Python code and LinUCB proxies; it does not call a language model, expose a function-calling tool registry to one, or test whether an LLM can reliably choose between decomposition tools. The feedback memory, prompt conditioning on historical rewards, recursive graph executor, bounded recovery loop, and hard resource scheduler are 

architectural proposals rather than completed system components. Accordingly, the pilot cannot support claims about LLM reasoning, tool-call accuracy, in-context learning, persistent adaptation, or LLM-agent performance. 

The implemented controller acts once at the root of each input. It does not recursively select a strategy for every internal subgoal, maintain a durable evolving plan graph, locally repair descendants, parallelize independent subgoals, or backtrack after an execution failure. Its current decomposition portfolio has only one non-direct arm per family. Several operations use SymPy for both transformation and execution, so the distinction between proposing a decomposition and invoking solver functionality is not yet as modular as the target design. The prototype also lacks interruptible per-call deadlines and comprehensive rejection/abstention behavior. These omissions matter because a practical decomposition agent must demonstrate that planning overhead, graph management, and recovery are worth their cost. 

### **7.2 Benchmark and inference limitations** 

The pilot contains only 100 distinct generated instances (25 per family), replayed in five process runs. It uses one generator seed, has no train/validation/IID-test/OOD-test split, and was developed and inspected in the same environment in which it was run. The five repetitions measure process/run variability on the same examples; they do not provide five independent samples from a problem population. The 100% result is therefore a finite-suite observation, not a population accuracy estimation or a confidence interval. 

The generator deliberately favors solvability: integration cases are created by differentiating known elementary primitives; equation cases are factored products with known integer roots; and the identity family consists of polynomial comparisons with a direct exact decision. The pilot lacks broad degree/size strata, adversarial transformations, unsolvable or unsupported cases, realistic mixed constraints, and external benchmark inputs. Because every policy is correct on these instances, the pilot cannot show whether adaptation helps on heterogeneous cases where strategies have complementary strengths. Its fixed-decomposition time advantage instead warns that a controller may add overhead unnecessarily when one strategy suffices. 

### **7.3 Verification and soundness risks** 

The prototype's checkers are engineering checks, not independently certified proof procedures. Derivative and antiderivative residual checks rely on SymPy simplification/differentiation; identity checks use SymPy's exact polynomial/equality operations; the equation checker calls SymPy solveset to compare solution sets. This creates shareddependency risk: a solver and its verifier can agree while sharing the same defect or unsupported-case behavior. The current tests cover a small hand-constructed set of soundness and edge cases, not exhaustive property-based or mutation testing. 

The target system must distinguish (i) whether a proposed decomposition preserves the parent goal, (ii) whether each child answer is correct, (iii) whether recomposition is complete, and (iv) whether the resulting answer satisfies the original task. A language model's confidence or explanation cannot substitute for these checks. Until transformations emit explicit proof obligations that an independent checker validates, “verifier-backed” should be read as a design target with the implementation limitations disclosed, not as a formal soundness guarantee. 

### **7.4 Learning, LLM, and comparison limitations** 

The pilot's LinUCB controllers use compact hand-crafted features and a simple bounded reward. They are not the proposed LLM decision policy, and the reward weights have not been tuned or preregistered for a confirmatory run. Linear context assumptions may be poor for nonstationary or sparse feedback; cross-family sharing can be hurt by task-specific reward scales or incompatible arms. The pilot's mixed stream contains all four families, so the shared controller is not a leave-onefamily-out transfer test. 

An LLM tool caller introduces additional risks not measured here: prompt sensitivity, unstable tool ranking, malformed or inapplicable calls, hallucinated strategy names, hidden costs of long deliberation, dependence on proprietary model versions, and reward/memory contamination. The design should log only reproducible decisions and tool traces; raw private chain-of-thought is not a required measurement. The closest prior work includes Select-Then-Decompose, which combines LLM-based decomposition selection, execution, validation, and fallback; AlphaIntegrator, which learns symbolic integration actions; and external LADDER, which improves an integration solver through recursive variant generation and reinforcement learning. The present draft has no head-to-head experiments against these methods. Consequently, the proposed novelty is narrow and provisional, and may disappear if typed symbolic tools and crossepisode feedback do not improve outcomes under matched budgets. 

The earlier Meta-LADDER conference-presentation abstract [18] is a preliminary presentation of this same research line under its former name, not an independent baseline or evidence of validated performance. The comparative table is 

qualitative and must not be interpreted as a ranking: the independent related papers use different models, benchmarks, resource budgets, and correctness criteria. 

### **7.5 Resource accounting and global-scope limitations** 

Peak RSS in the pilot is a fresh process high-water mark that includes the Python interpreter, SymPy imports, and generated inputs. It is not incremental memory attributable to the controller. Runs were not conducted under enforced CPU or memory cgroups, and CPU utilization, energy, hardware counters, or FLOPs were not measured. The values are descriptive for this environment only. A future LLM study must add model and hardware identifiers, prompt/completion token counts, API charges, inference latency, retry/tool-call counts, and GPU memory/energy when available, while reporting actual measured FLOPs only with a named counter and accounting method. 

“Global” is limited to one shared symbolic-family controller. No family was held out, no second formal domain was evaluated, and no natural-language task or parser was used. There is no evidence here of global reasoning or transfer across mathematics, programming, science, or other domains. Extending to these settings will require new task-specific transformation tools and independent verifiers, with formalization errors reported separately from strategy-selection errors. 

# **8. Conclusion and future directions** 

LASD frames the research problem as LLM-guided adaptive decomposition, rather than solver/API selection. In the intended agent, the LLM strategist examines the current symbolic state, tool descriptions, resource limits, and prior verifier-backed experience, then makes a typed function call to a substantive decomposition operator. That operator must produce an explicit subproblem graph and a reconstruction obligation; a separate solver executes the children, and a verifier checks both the transformation and the final composition. A feedback store can inform later decisions, with contextual-bandit statistics serving as evidence or as a separately evaluated alternative, not silently replacing the LLM as the main strategy chooser. 

The implementation and evidence are preliminary. The current code is a non-LLM, root-level prototype, and its pilot comprises 100 generated cases repeated across five fresh processes. Every tested policy achieved 100% verified success on that suite, while fixed decomposition was fastest. These results show executable code paths and provide initial resource measurements, but they do not demonstrate that adaptive selection is more accurate, more efficient, or more general. The closest existing systems, S&D, AlphaIntegrator, and external LADDER, further require us to state the contribution narrowly and test it directly, while respecting their different mechanisms and domains. We make no claim of superiority, cross-domain transfer, formal proof soundness, or an evaluated LLM agent in this version. 

The next work should proceed in stages, with a stop/go decision at each stage rather than assuming the proposed architecture will win. 

1. Implement the LLM tool-calling layer. Register typed tools with explicit applicability conditions, argument schemas, output DAGs, resource estimates, and reconstruction obligations. Have the LLM return a constrained function call rather than a free-form strategy description. Freeze the model/version, prompt, tool catalog, decoding settings, maximum tokens, retry limits, and memory interface for evaluation. Use a concise auditable tool trace; do not require disclosure of private chain-of-thought. 

2. Make transformations checkable. Add recursive per-node strategy decisions, acyclicity and coverage checks, bounded repair/backtracking, explicit abstention, and hard time/memory/token budgets. Develop proof-producing operators or independent checkers; separately audit false accepts, false rejects, and unsupported cases. 

3. Build a discriminative benchmark before scaling. Expand beyond the current easy recipes to include structural templates with complementary decomposition strengths, variable-dependency cases, mixed constraints, nontrivial factorizations, difficult and unsupported integrals, and negative/adversarial examples. Split by template before generating parameter variants. A 3,000-per-family scale is a candidate, not a result; preregister the final family set, splits, metrics, and analysis after the generator and checks pass review. 

4. Run direct, budget-matched comparisons. Evaluate S&D, AlphaIntegrator, and external LADDER on their applicable integration subset, with LADDER's variant-generation, training, and test-time adaptation costs reported separately; also compare fixed and training-selected decompositions, direct solve, random selection, noncontextual UCB, LinUCB, contextual Thompson sampling, LLM-only selection, LLM with retrieved memory, LLM with bandit evidence, and bandit-only control. The Meta-LADDER abstract is a prior presentation of this research line, not a separate comparator. Match the LLM/model, prompt allowance, tools, solver calls, retries, verifier access, wall time, and memory. Report task success, decomposition validity, recomposition correctness, cost/latency, peak RSS, tool/LLM calls, tokens, and 

Pareto trade-offs by family. If a fixed policy remains as accurate and cheaper, narrow or reject the adaptive-benefit hypothesis. 

5. Separate adaptation from generalization. Use a frozen IID/OOD evaluation with no test-time updates and a distinct prequential stream in which each outcome can affect only later decisions. Then test leave-one-family-out symbolic transfer; only after that should the system be ported to another formal domain, and later to natural-language tasks with formalization accuracy reported separately. 

6. Strengthen resource reproducibility. Repeat policies on the same instances in isolated processes under declared CPU/RAM limits, report uncertainty for paired cost differences, and measure model tokens/API costs for LLM variants. Treat TFLOPs as not applicable unless an appropriate hardware-counter measurement is actually available. 

Only after these steps can the work determine whether an LLM thinking-and-tool-calling controller with verifier-backed memory improves on existing adaptive decomposition methods. A negative result, such as extra LLM/tool overhead without better verified success or robustness, would still be informative and should be reported without reframing it as an efficiency gain. 

# **Data, code, and reproducibility** 

# **Declarations (author input required)** 

# **References** 

1. Agrawal, S., & Goyal, N. (2013). Further optimal regret bounds for Thompson sampling. Proceedings of the 16th International Conference on Artificial Intelligence and Statistics, PMLR 31, 99–107. 

2. Auer, P., Cesa-Bianchi, N., & Fischer, P. (2002). Finite-time analysis of the multiarmed bandit problem. Machine Learning, 47(2–3), 235–256. https://doi.org/10.1023/A:1013689704352 

3. Barket, R., England, M., & Gerhard, J. (2023). Generating elementary integrable expressions. Computer Algebra in Scientific Computing, LNCS 14139, 21–38. https://doi.org/10.1007/978-3-031-41724-5_2 

4. Burke, E. K., Gendreau, M., Hyde, M., Kendall, G., Ochoa, G., Özcan, E., & Qu, R. (2013). Hyper-heuristics: A survey of the state of the art. Journal of the Operational Research Society, 64(12), 1695–1724. https://doi.org/10.1057/jors.2013.71 

5. Chen, L., Zaharia, M., & Zou, J. (2023). FrugalGPT: How to use large language models while reducing cost and improving performance. arXiv:2305.05176. 

6. Cobbe, K., Kosaraju, V., Bavarian, M., Chen, M., Jun, H., Kaiser, L., Plappert, M., Tworek, J., Hilton, J., Nakano, R., Hesse, C., & Schulman, J. (2021). Training verifiers to solve math word problems. arXiv:2110.14168. 

7. Fikes, R. E., & Nilsson, N. J. (1971). STRIPS: A new approach to the application of theorem proving to problem solving. Artificial Intelligence, 2(3–4), 189–208. https://doi.org/10.1016/0004-3702(71)90010-5 

8. Gao, L., Madaan, A., Zhou, S., et al. (2023). PAL: Program-aided language models. Proceedings of the 40th International Conference on Machine Learning, PMLR 202, 10764–10799. 

9. Hendrycks, D., Burns, C., Kadavath, S., et al. (2021). Measuring mathematical problem solving with the MATH dataset. Advances in Neural Information Processing Systems. 

10. Kerschke, P., Hoos, H. H., Neumann, F., & Trautmann, H. (2019). Automated algorithm selection: Survey and perspectives. Evolutionary Computation, 27(1), 3–45. https://doi.org/10.1162/evco_a_00242 

11. Lample, G., & Charton, F. (2020). Deep learning for symbolic mathematics. International Conference on Learning Representations. 

12. Lightman, H., et al. (2023). Let’s verify step by step. Advances in Neural Information Processing Systems. 

13. Li, L., Chu, W., Langford, J., & Schapire, R. E. (2010). A contextual-bandit approach to personalized news article recommendation. Proceedings of the 19th International Conference on World Wide Web, 661–670. https://doi.org/10.1145/1772690.1772758 

14. Madaan, A., Tandon, N., Gupta, P., et al. (2023). Self-Refine: Iterative refinement with self-feedback. Advances in Neural Information Processing Systems. 

15. Meurer, A., Smith, C. P., Paprocki, M., et al. (2017). SymPy: Symbolic computing in Python. PeerJ Computer Science, 3, e103. https://doi.org/10.7717/peerj-cs.103 

16. Newell, A., & Simon, H. A. (1972). Human problem solving. Prentice-Hall. 

17. Rahmani, A. S. E. I., Yahiaoui, Y., & Bouziane, A. (2026). Architectural patterns for self-improving intelligent agents: A systematic survey of generative and cognitive approaches. SN Computer Science, 7, Article 746. https://doi.org/10.1007/s42979-026-05333-6 

18. Rahmani, A. S. E. I., Yahiaoui, Y., Bouziane, A., Kabouia, A., Berbouchi, O. F., & Rahmani, I. A. (2026, October 10– 11). Meta-LADDER: Adaptive UCB-based strategy selection for self-improving symbolic reasoning in large language models [Conference-presentation abstract; author-uploaded copy; earlier name for the present research line]. 8th International Conference on Scientific and Innovative Studies (ICSIS 2026), Konya, Türkiye. All Sciences Academy. https://www.researchgate.net/publication/415706420_Meta-LADDER_Adaptive_UCBBased_Strategy_Selection_for_Self-_Improving_Symbolic_Reasoning_in_Large_Language_Models. This abstract is not an independent evaluation; proceedings pagination and DOI are not shown in the supplied record. 

19. Rice, J. R. (1976). The algorithm selection problem. Advances in Computers, 15, 65–118. https://doi.org/10.1016/S0065-2458(08)60520-3 

20. Rich, A., Scheibe, P., & Abbasi, N. M. (2018). Rule-based integration: An extensive system of symbolic integration rules. Journal of Open Source Software, 3(32), 1073. https://doi.org/10.21105/joss.01073 

21. Risch, R. H. (1969). The problem of integration in finite terms. Transactions of the American Mathematical Society, 139, 167–189. https://doi.org/10.1090/S0002-9947-1969-0237477-8 

22. Sacerdoti, E. D. (1974). Planning in a hierarchy of abstraction spaces. Artificial Intelligence, 5(2), 115–135. https://doi.org/10.1016/0004-3702(74)90026-5 

23. Saxton, D., Grefenstette, E., Hill, F., & Kohli, P. (2019). Analysing mathematical reasoning abilities of neural models. International Conference on Learning Representations. 

24. Shinn, N., Cassano, F., Gopinath, A., et al. (2023). Reflexion: Language agents with verbal reinforcement learning. Advances in Neural Information Processing Systems. 

25. Sutton, R. S., & Barto, A. G. (2018). Reinforcement learning: An introduction (2nd ed.). MIT Press. 

26. Unsal, M., Gehr, T., & Vechev, M. (2024). AlphaIntegrator: Transformer action search for symbolic integration proofs. arXiv:2410.02666. 

27. Wang, X., Wei, J., Schuurmans, D., et al. (2023). Self-consistency improves chain of thought reasoning in language models. International Conference on Learning Representations. 

28. Wei, J., Wang, X., Schuurmans, D., et al. (2022). Chain-of-thought prompting elicits reasoning in large language models. Advances in Neural Information Processing Systems. 

29. Xu, L., Hutter, F., Hoos, H. H., & Leyton-Brown, K. (2008). SATzilla: Portfolio-based algorithm selection for SAT. Journal of Artificial Intelligence Research, 32, 565–606. https://doi.org/10.1613/jair.2490 

30. Yao, S., Zhao, J., Yu, D., Du, N., Shafran, I., Narasimhan, K., & Cao, Y. (2023). ReAct: Synergizing reasoning and acting in language models. International Conference on Learning Representations. 

31. Yao, S., et al. (2023). Tree of Thoughts: Deliberate problem solving with large language models. Advances in Neural Information Processing Systems. 

32. Zhang, Z., Zhang, A., Li, M., & Smola, A. (2023). Automatic chain of thought prompting in large language models. International Conference on Learning Representations. 

33. Zhou, D., Schärli, N., Hou, L., et al. (2023). Least-to-most prompting enables complex reasoning in large language models. International Conference on Learning Representations. 

34. Liu, S., Liu, Y., Wang, Z., Wang, Y., Wu, H., Xiang, L., & He, Z. (2025). Select-Then-Decompose: From empirical analysis to adaptive selection strategy for task decomposition in large language models. Proceedings of the 2025 Conference on Empirical Methods in Natural Language Processing, 5454–5477. https://doi.org/10.18653/v1/2025.emnlp-main.278 

35. Schick, T., Dwivedi-Yu, J., Dessì, R., Raileanu, R., Lomeli, M., Hambro, E., Zettlemoyer, L., Cancedda, N., & Scialom, T. (2023). Toolformer: Language models can teach themselves to use tools. Advances in Neural Information Processing Systems 36, 68539–68551. 

36. Qin, Y., Liang, S., Ye, Y., et al. (2024). ToolLLM: Facilitating large language models to master 16,000+ real-world APIs. International Conference on Learning Representations. 

37. Shen, Y., Song, K., Tan, X., Zhang, W., Ren, K., Yuan, S., Lu, W., Li, D., & Zhuang, Y. (2024). TaskBench: Benchmarking large language models for task automation. Advances in Neural Information Processing Systems 37, 4540–4574. https://doi.org/10.52202/079017-0148 

38. Li, M., Zhao, Y., Yu, B., Song, F., Li, H., Yu, H., Li, Z., Huang, F., & Li, Y. (2023). API-Bank: A comprehensive benchmark for tool-augmented LLMs. Proceedings of the 2023 Conference on Empirical Methods in Natural Language Processing, 3102–3116. https://doi.org/10.18653/v1/2023.emnlp-main.187 

39. Zhou, A., Yan, K., Shlapentokh-Rothman, M., Wang, H., & Wang, Y.-X. (2024). Language Agent Tree Search unifies reasoning, acting, and planning in language models. Proceedings of the 41st International Conference on Machine Learning, PMLR 235, 62138–62160. 

40. Panda, P., Magazine, R., Devaguptapu, C., Takemori, S., & Sharma, V. (2025). Adaptive LLM routing under budget constraints. Findings of the Association for Computational Linguistics: EMNLP 2025, 23934–23949. https://doi.org/10.18653/v1/2025.findings-emnlp.1301 

41. Simonds, T., & Yoshiyama, A. (2025). LADDER: Self-improving LLMs through recursive problem decomposition. arXiv:2503.00735. https://doi.org/10.48550/arXiv.2503.00735 

