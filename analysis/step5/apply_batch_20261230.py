"""Batch edits for the JAIR manuscript (30 Dec 2026).

All replacements are exact. Each `rep` asserts its match count; `span` asserts
unique start and end anchors. Nothing is written unless every edit succeeds.
Sources: jair_submission/{body,main,appendix}.tex and references.bib.
Backup of the pre-batch sources: analysis/step5/backup_20261230/.
"""
import re
import sys
from pathlib import Path

ROOT = Path("/home/user/lasd/jair_submission")
FILES = {k: (ROOT / k).read_text(encoding="utf-8")
         for k in ("body.tex", "main.tex", "appendix.tex", "references.bib")}
LOG = []


def rep(fn, old, new, count=1):
    t = FILES[fn]
    n = t.count(old)
    if n < 1 or (count is not None and n != count):
        sys.exit(f"MATCH FAIL in {fn}: want {count}, got {n}: {old[:90]!r}")
    FILES[fn] = t.replace(old, new)
    LOG.append((fn, n, old[:60]))


def span(fn, start, end, new, include_end=False):
    t = FILES[fn]
    assert t.count(start) == 1, f"start not unique in {fn}: {start[:70]!r} ({t.count(start)})"
    i = t.index(start)
    j = t.find(end, i + len(start))
    assert j >= 0, f"end not found in {fn}: {end[:70]!r}"
    if include_end:
        j += len(end)
    FILES[fn] = t[:i] + new + t[j:]
    LOG.append((fn, 1, "SPAN " + start[:50]))


# ---------------------------------------------------------------- body.tex
B = "body.tex"

rep(B, "prior verifier-backed outcomes",
    "retrieved prior episodes with their verifier status")
rep(B, "cross-episode experience memory that can carry verified strategy utility",
    "cross-episode experience memory that records every episode's verifier status")

span(B, r"\item \textbf{Independent verification.}", r"\item \textbf{Benchmark.}",
     r"""\item \textbf{Independent verification.} A four-layer verifier that does not import SymPy and shares only the expression parser \texttt{lasd.expr} with the solver layer. L1 checks the plan, L2 checks each leaf, L3 checks each reconstruction, and L4 checks the root answer; the L4 verdict sets the status to verified or rejected. False-accept and false-reject rates are measured on mutation batteries (n $\geq$ 200 per family; \S\ref{sec:5.2}). The battery uses one audit seed per instance. Seed-dependent false rejects on sin/cos-of-exponential integrands and on other instances are disclosed and reported per instance (\S\ref{sec:5.3}), and the trusted computing boundary is documented (\S\ref{sec:5.1}).
""")

span(B, r"\item \textbf{Comparison.}", r"\item \textbf{Ablations and adaptation.}",
     r"""\item \textbf{Comparison.} Executed comparison of 13 arms under frozen budgets (LLM arms 30 s wall; non-LLM arms 8 s; the arms are not matched on wall time) --- direct, fixed-structure, train-selected fixed, random, UCB1, LinUCB, contextual Thompson sampling, a UCB1 replicate (bandit\_only), verifier-guided repair, three LLM strategist variants (only; plus retrieved episodes; plus retrieved episodes and a LinUCB suggestion), and a clearly labeled S\&D-style analogue --- plus a retrospective oracle, with paired statistics and full correction. LLM arms were run only on the diff and int families of the IID and OOD splits (protocol \S\ref{sec:8}); comparisons are therefore reported on matched instances (\S\ref{sec:8.3}).
""")

rep(B, "memoization, tight budget)",
    "memoization, and a tight budget that reduces to direct solving)")

rep(B, "\\mathit{calls},\n  \\mathit{tokens}), \\qquad",
    "\\mathit{calls}), \\qquad")
rep(B, "\\ 4,\\ 4000).", "\\ 4).")
rep(B, "The objective is to maximize verified success under the frozen budget,",
    "The objective is to maximize verified success under the frozen budget (for the non-LLM arms; the LLM arms use 30 s wall, \\S\\ref{sec:7.1}; no token budget is enforced),")
rep(B, "calls, tokens; Table~\\ref{tab:7})", "calls; Table~\\ref{tab:7})")

rep(B, "Sturm sequences for real-root counting; ", "")
rep(B, "SymPy is used \\textbf{by the solver layer only} --- never inside the verifier --- removing the shared-dependency risk of using one library for both solving and checking.",
    "SymPy is used \\textbf{by the solver layer only}; the verifier does not import it. The verifier and the solver do share the expression parser \\texttt{lasd.expr}, so a parser defect could affect both; \\S\\ref{sec:5.1} discusses this shared dependency. \\texttt{lasd.expr} also contains Sturm-sequence code that no verifier path calls.")

rep(B, "LLM calls (4) and tokens (4,000, prompt plus completion).",
    "LLM calls (4). No token budget is enforced: a token limit is recorded in the budget metadata, but the engine does not check it.")

span(B, r"\item \texttt{llm\_\allowbreak{}retrieval} --- plus k = 3",
     "differences are only in the evidence section of the prompt.",
     r"""\item \texttt{llm\_\allowbreak{}retrieval} --- plus up to k = 3 retrieved past episodes (kNN on the feature vector, cosine). Retrieved episodes carry their verifier status, and rejected, unsupported, and budget episodes are retrieved as well as verified ones;
\item \texttt{llm\_\allowbreak{}bandit} --- plus the same retrieved episodes and a one-line suggestion from an internal LinUCB learner (alpha = 0.5, seed 7), updated from episode outcome labels. The prompt contains no per-operator statistics: the statistics block exists in the prompt code but is never populated;
\item \texttt{sd} --- the S\&D-style analogue: the model returns a confidence with its choice, and a choice below T = 0.7 falls back to the direct operator. The K = 3 staged fallback of S\&D is not implemented. This arm has no memory evidence in the reported runs.
\end{itemize}

All four LLM modes share the same model, prompt family, wall budget (30 s), and decoding. They differ only in the evidence block of the prompt, and llm\_\allowbreak{}bandit also receives the LinUCB suggestion line.""",
     include_end=True)

span(B, r"\texttt{lasd.memory.ExperienceMemory} stores one record per episode",
     r"\subsection{Policies (arms)}\label{sec:4.7}",
     r"""\texttt{lasd.memory.ExperienceMemory} stores one record per episode after the verifier returns, whatever the outcome (verified, rejected, unsupported, budget, or error). Each record holds the state vector, family, operator sequence, root operator, outcome, and wall time. Configurations are \texttt{none}, \texttt{recent} (FIFO 40), \texttt{retrieval} (kNN, k = 3), and \texttt{full}. Recency and retrieval do not filter by outcome, so the evidence shown to an LLM arm can include unverified episodes. For the prompt, \texttt{full} and \texttt{retrieval} return the same kNN evidence. The method \texttt{op\_\allowbreak{}stats} filters to verified outcomes, but no reported arm passes its output to a prompt. The engine guarantees that no episode can read its own outcome, because records are added after the verifier returns. Memory can be persisted to disk (\texttt{save}) and reloaded, which the retention experiment uses to carry state across process boundaries.

""")

rep(B, r"8 & bandit\_only & linucb + memory & LLM disabled (A5 counterpart) \\",
    r"8 & bandit\_only & UCB1 (memory ignored) & replicate of ucb1; seed 1010 vs 1004 \\")
rep(B, r"10 & llm\_retrieval & LLM + retrieval & kNN k=3 \\",
    r"10 & llm\_retrieval & LLM + retrieved episodes & kNN k=3, any outcome \\")
rep(B, r"11 & llm\_bandit & LLM + retrieval + op-stats & primary system arm \\",
    r"11 & llm\_bandit & LLM + retrieved episodes + LinUCB suggestion & primary system arm; no op-stats in prompt \\")
rep(B, r"13 & sd\_analogue & S\&D-style confidence & T=0.7, K=3 (transparent non-reproduction) \\",
    r"13 & sd\_analogue & S\&D-style confidence & T=0.7 gate, direct fallback; no K=3 staging \\")

span(B, r"\item \textbf{L1 domain/syntax}", r"\subsection{Measured error rates}",
     r"""\item \textbf{L1 plan check} --- before a node expands, the chosen operator must belong to the node's family, its precondition must hold, and its recipe must be a known kind (\texttt{verify.check\_\allowbreak{}plan}, called from \texttt{dag.py}). Answers that do not parse are rejected by the leaf checks.
\item \textbf{L2 leaf check} --- \emph{diff:} double-precision automatic differentiation of the candidate against the integrand at sampled points; \emph{int:} the same derivative test, plus an adaptive Gauss--Legendre cross-check of the fundamental theorem on intervals where both sides are defined; \emph{identity:} exact \texttt{Poly} coefficient comparison, or an exact cross-multiplied numerator, with numeric point sampling as a fallback; \emph{eq:} exact residual polynomial, a multiplicity-sum check, and numeric residual and derivative tests at each claimed root. Sturm sequences are not used. Non-finite values are rejected.
\item \textbf{L3 reconstruction check} --- the same leaf checker applied to the answer assembled from the child answers. It is not an independent exact re-derivation.
\item \textbf{L4 root check} --- the same checker applied to the final answer under an independent sample seed. Its verdict sets the status to verified or rejected. Benchmark ground truth is not used in verification.
\end{itemize}
Trusted computing boundary: \texttt{lasd.expr} (tokenizer, parser, AST, polynomial arithmetic, quadrature, and evaluation) plus the fixed numeric constants of the checks. The verifier does not import SymPy. It does share \texttt{lasd.expr} with the solver layer, so a defect in the parser or AST is a common-mode risk for both; this study does not separately audit that shared path. Operators, policies, the LLM, and memory are outside the boundary.

""")

rep(B, "What the battery establishes is that no failure mode in the mutation set reaches the accept branch and no valid-answer shape in this battery triggers a false rejection; the audit found no \\texttt{corrupt\\_\\allowbreak{}accepted} and no \\texttt{valid\\_\\allowbreak{}rejected} example in any family (Table~\\ref{tab:3}).",
    "The battery covers the mutation classes and valid-answer shapes it generates. It does not establish the absence of false rejects elsewhere, and it did not sample sin/cos-of-exponential integrands or the 18 flagged instances of \\S\\ref{sec:5.3}. The audit found no \\texttt{corrupt\\_\\allowbreak{}accepted} and no \\texttt{valid\\_\\allowbreak{}rejected} example in any family (Table~\\ref{tab:3}).")
rep(B, "submit 200 independently re-derived valid answers.",
    "submit 200 valid answers taken from the benchmark ground truth, each checked at one audit seed per instance.")

# New section 5.3, inserted before the section that follows the mutation audit table.
T52 = (ROOT.parent / "analysis/step4/table52.tex").read_text(encoding="utf-8")
S53 = r"""\subsection{Seed dependence and the flagged instances}\label{sec:5.3}
Each verifier layer draws its test points from a seed derived from the instance, the layer, and the node key (\texttt{verify.seed\_for}). A verdict on a fixed answer can therefore change with the seed. The mutation audit above used one audit seed per instance (\texttt{audit-valid}; \texttt{scripts/audit\_verifier.py}) and does not measure this dependence.

A later exposure check (\texttt{analysis/accept\_check/direct\_exposure.py}) ran the direct solver on 7,020 benchmark instances and scored each answer at L2 and L4 with that layer's seed. Accepted answers were compared with a 400-digit checker (\texttt{hp.py}). None was high-precision wrong. Of the accepted answers, 4,957 were confirmed by the 400-digit check and 1,871 could not be decided by it. Eighteen correct answers were rejected by at least one layer at that audit seed (Table~\ref{tab:52}): six by both L2 and L4, six by L2 only, and six by L4 only. Exact symbolic checks confirm all 18 as correct. Across 200 verifier seeds, the L2 rejection rate for the nine flagged instances in which it was measured ranges from 1\% to 30\% (Table~\ref{tab:52}). A single-seed verdict is therefore not a stable property of these answers.

The diff cases examined in Step 2 trace to double-precision differentiation at large sin/cos arguments (about $10^{14}$ to $10^{57}$), where double-precision evaluation is inadequate (\texttt{verify.py}, \texttt{\_check\_diff}). We have not isolated the cause for the four int instances. Table~\ref{tab:52} lists the layer verdicts from the exposure check. The layer labels in the flagged-sweep file (\texttt{flagged\_sweep\_effects.json}) come from the original runs with other seeds, so they can differ from these columns; ood-diff-00030 is an example.

""" + T52 + "\n\n"
t_body = FILES[B]
anchor = t_body.index("Verifier mutation audit")
nxt = t_body.index("\\section{", anchor)
print("section after mutation audit:", t_body[nxt:nxt + 60].splitlines()[0])
FILES[B] = t_body[:nxt] + S53 + t_body[nxt:]
LOG.append((B, 1, "INSERT 5.3"))

rep(B, "(Table~\\ref{tab:5}b)", "(Table~\\ref{tab:5b})")
rep(B, "LLM calls and tokens, operator trace", "LLM calls, operator trace")
rep(B, "at most 4 LLM calls and 4,000 tokens (prompt plus completion) per episode. A8 uses 2 s, depth 2, and 1 LLM call.",
    "at most 4 LLM calls per episode, and no token budget is enforced. A8 uses 2 s, depth 2, and one allowed LLM call. Because its 2 s wall budget is below the strategist's 2 s guard, every A8 decision fell back to the direct operator, and no A8 episode made an LLM call.")
rep(B, "(wall time, calls, tokens; budget events counted separately from successes)",
    "(wall time, calls; budget events counted separately from successes)")
rep(B, "(wall time, calls, tokens) on validation", "(wall time, calls) on validation")
rep(B, ", and 286 tokens (prompt plus completion). Table~\\ref{tab:7} reports",
    ". Table~\\ref{tab:7} reports")
rep(B, "the mean wall, calls, and tokens are over all test episodes.",
    "the mean wall and calls are over all test episodes.")
rep(B, "2.35 LLM calls, and 286 tokens (prompt plus completion) per episode.",
    "2.35 LLM calls per episode.")

# Table 7: drop the token column (unreconciled figures).
t_body = FILES[B]
idx = t_body.index("mean tokens (all episodes)")
bstart = t_body.rfind("\\begin{table}", 0, idx)
bend = t_body.index("\\end{table}", idx) + len("\\end{table}")
block = t_body[bstart:bend]
cs0 = block.index("\\begin{tabular}{") + len("\\begin{tabular}{")
cs1 = block.index("}", block.index("p{", cs0) + 0)
# column spec ends at the first '}' that is followed by newline after the last p-column
cs_end = block.index("}\n", cs0)
new_spec = ">{\\raggedright\\arraybackslash}p{0.20\\linewidth}" + \
           ">{\\raggedright\\arraybackslash}p{0.18\\linewidth}" * 4
block = block[:cs0] + new_spec + block[cs_end:]
out_lines = []
for line in block.split("\n"):
    if " & " in line and line.rstrip().endswith("\\\\") and not line.lstrip().startswith("\\"):
        body_part = line.rstrip()[:-2]
        parts = body_part.rsplit(" & ", 1)
        line = parts[0].rstrip() + " \\\\"
    out_lines.append(line)
block = "\n".join(out_lines)
assert "token" not in block.lower(), "table 7 still mentions tokens: " + block[:400]
FILES[B] = t_body[:bstart] + block + t_body[bend:]
LOG.append((B, 1, "TABLE 7 token column removed"))

rep(B, "A1 disables the independent verifier.",
    "A1 disables the leaf (L2) and reconstruction (L3) checks; the plan check (L1) and the root check (L4) still run and set the status.")
rep(B, "removing the verifier (A1) lowers success",
    "disabling the L2 and L3 checks (A1) lowers success")
rep(B, "A8 tightens the per-episode budget to 2 s, depth 2, and one LLM call.",
    "A8 tightens the per-episode budget to 2 s, depth 2, and one allowed LLM call; under this budget the strategist's 2 s guard fires at every decision (\\S\\ref{sec:7.1}).")
rep(B, "(the evidence-section contrast)",
    "(the evidence contrast: llm\\_bandit adds retrieved episodes and a LinUCB suggestion; the contrast is latency-confounded, see Table~\\ref{tab:7})")
rep(B, "~90\\% MIT Integration Bee (their setup)",
    "73\\% on the 2025 MIT Integration Bee; 90\\% with TTRL (their setup)")

span(B, r"\textbf{Use of generative AI.}", r"\section{Reproducibility checklist}",
     r"""\textbf{Use of generative AI.} [TO CONFIRM] Generative AI tools were used in this work. An autonomous AI agent (Arena.ai Agent Mode; [TO CONFIRM: model name, version, and provider]) drafted and revised manuscript text; wrote and refined the implementation, the benchmark generator and validator, the experiment runners, and the analysis and figure scripts; ran and monitored the experiments; and checked results, figures, and references. The research ideas and the research questions are the authors'. The authors reviewed all AI-assisted material and take full responsibility for its content. [TO CONFIRM: the scope of each use listed above.]

\textbf{Author contributions.} [TO CONFIRM] A.S.E. Rahmani conceived the study and the system, set the experimental design, directed the implementation and the analysis, and is responsible for the manuscript. I.A. Rahmani assisted in running and analysing the experiments [TO CONFIRM: the repository history shows a single committing account, so this role is not visible there]. Y. Yahiaoui, A. Bouziane, and D. Bouchiha provided guidance and supervision [TO CONFIRM]. The AI-assisted work described above was carried out under the authors' direction.

""")

rep(B, "are publicly available in the GitHub repository",
    "will be released upon acceptance in the GitHub repository")
rep(B, "is publicly available in the same GitHub repository:",
    "will be released upon acceptance in the same GitHub repository:")

# ----------------------------------------------------------------- main.tex
M = "main.tex"
rep(M, "an independent four-layer verifier, which shares no code with SymPy, checks",
    "an independent four-layer verifier, which does not use SymPy and shares only the expression parser with the solver, checks")
rep(M, "and only verified outcomes count toward selection statistics.",
    "and bandit learners update from the verifier's verdict, while memory records every episode with its status.")
rep(M, "zero false accepts and zero false rejects (Wilson 95\\% upper bounds 1.9\\%)",
    "zero false accepts and zero false rejects at one audit seed per instance (Wilson 95\\% upper bounds 1.9\\%)")
rep(M, "will be made publicly available upon publication of the paper",
    "will be made publicly available upon acceptance of the paper", count=None)

# --------------------------------------------------------------- appendix.tex
A = "appendix.tex"
rep(A, "; at most 4,000 tokens (prompt plus completion) per episode.",
    "; no token budget is enforced.")
span(A, r"\item L1 domain/syntax", r"\item All layers run in",
     r"""\item L1 plan check --- the chosen operator belongs to the node's family, its precondition holds, and its recipe is a known kind; answers that do not parse are rejected.
\item L2 leaf check (\S\ref{sec:5.1}) --- \emph{diff}: double-precision automatic differentiation of the candidate against the integrand at sampled points; \emph{int}: the same derivative test plus an adaptive Gauss--Legendre cross-check on intervals where both sides are defined; \emph{identity}: exact \texttt{Poly} coefficient comparison or an exact cross-multiplied numerator, with numeric sampling as a fallback; \emph{eq}: exact residual polynomial, multiplicity-sum check, and numeric residual and derivative tests at each claimed root. Sturm sequences are not used.
\item L3 reconstruction check --- the same leaf checker applied to the answer assembled from the child answers. It is not an independent exact re-derivation.
\item L4 root check --- the same checker applied to the final answer under an independent sample seed; its verdict sets the status. Benchmark ground truth is not used.
""")
rep(A, r"\item Update per-operator statistics (n, verified rate, mean cost) that feed bandit priors and the verified-statistics section of LLM prompts.",
    r"\item Update the bandit learners (UCB1, LinUCB, Thompson sampling) from the episode verdict. Per-operator statistics (n, verified rate, mean cost) are computed by \texttt{op\_stats}, but no reported arm passes them to a prompt.")
rep(A, r"\item Retrieval arms attach the three most similar verified records (structure | operator | outcome | cost) to the next prompt.",
    r"\item Retrieval arms attach the three most similar past records, of any outcome (structure | operator | outcome | cost), to the next prompt.")
rep(A, r"\item \texttt{VERIFIED STATISTICS FOR THIS FAMILY} --- per-operator verified rate, n, and mean cost (llm\_bandit mode only).",
    r"\item \texttt{VERIFIED STATISTICS FOR THIS FAMILY} --- defined in the prompt code but never populated in the reported runs.")
rep(A, r"\item \texttt{EVIDENCE FROM PAST VERIFIED EPISODES} --- up to three retrieved records as structure | ops | outcome | cost (llm\_retrieval mode only).",
    r"\item \texttt{EVIDENCE FROM PAST VERIFIED EPISODES} --- the header as sent (it does not mean the records are verified); up to three retrieved records of any outcome as structure | ops | outcome | cost (llm\_retrieval and llm\_bandit modes).")
rep(A, r"A5 & LLM without evidence & llm\_only vs llm\_bandit \\",
    r"A5 & LLM without evidence (latency-confounded) & llm\_only vs llm\_bandit \\")
rep(A, r"A8 & tight budgets (wall 2 s, depth 2, one LLM call) & A8 vs standard budgets \\",
    r"A8 & tight budgets (wall 2 s, depth 2, one allowed LLM call; the 2 s guard makes every decision direct) & A8 vs standard budgets \\")

# ------------------------------------------------------------ references.bib
R = "references.bib"
span(R, "@article{ref16,", "@article{ref17,",
     """@book{ref16,
    author    = {Newell, A. and Simon, H. A.},
    title     = {Human Problem Solving},
    year      = {1972},
    publisher = {Prentice-Hall},
    address   = {Englewood Cliffs, NJ}
}

""")
span(R, "@inproceedings{ref18,", "@article{ref19,",
     """@inproceedings{ref18,
    author    = {Rahmani, A. S. E. I. and Yahiaoui, Y. and Bouziane, A. and Kabouia, A. and Berbouchi, O. F. and Rahmani, I. A},
    title     = {Meta-LADDER: Adaptive UCB-based strategy selection for self-improving symbolic reasoning in large language models},
    year      = {2026},
    booktitle = {8th International Conference on Scientific and Innovative Studies (ICSIS 2026)},
    note      = {Conference-presentation abstract (author-uploaded copy); earlier name for the present research line}
}

""")
rep(R, "title     = {[2410.02666] AlphaIntegrator: Transformer Action Search for Symbolic Integration Proofs},",
    "title     = {AlphaIntegrator: Transformer Action Search for Symbolic Integration Proofs},")
span(R, "@misc{ref41,", "\n}\n",
     """@misc{ref41,
    author    = {Simonds, T. and Yoshiyama, A},
    title     = {LADDER: Self-Improving LLMs Through Recursive Problem Decomposition},
    year      = {2025},
    eprint    = {2503.00735},
    archivePrefix = {arXiv},
    note      = {arXiv preprint; reports 73\\% on the 2025 MIT Integration Bee and 90\\% with test-time RL (TTRL)}
}
""", include_end=True)

# ------------------------------------------------------------------- write
for k, v in FILES.items():
    (ROOT / k).write_text(v, encoding="utf-8")
print("applied", len(LOG), "edits")
for fn, n, what in LOG:
    print(f"  {fn}: {n}  {what}")
