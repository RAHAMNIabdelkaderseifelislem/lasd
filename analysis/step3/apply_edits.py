import sys
sys.path.insert(0, "/home/user/lasd/analysis/step3")
from patchlib import rep, rep_between, FAILS

J = "/home/user/lasd/jair_submission/"
main = open(J + "main.tex", encoding="utf-8").read()
body = open(J + "body.tex", encoding="utf-8").read()
app = open(J + "appendix.tex", encoding="utf-8").read()

# ---- main.tex abstract ----
main = rep(main,
 r"The verifier produced zero false accepts in 200 corrupted answers and zero false rejects in 200 valid answers per family (Wilson 95\% upper bounds 1.9\%).",
 r"On a mutation audit of 200 corrupted and 200 valid answers per family, the verifier produced zero false accepts and zero false rejects (Wilson 95\% upper bounds 1.9\%). A later audit of 7,020 direct-solver answers found 18 correct answers that the verifier rejected at its audit seed, and its leaf check is seed-dependent on these instances. No accepted answer was high-precision wrong, but 1,871 accepted answers could not be high-precision confirmed (\S\ref{sec:5.2}).",
 "abstract verifier")

# ---- body.tex ----
body = rep(body,
 r"with directly measured false-accept and false-reject rates over mutation batteries (n $\geq$ 200 per family) and a documented trusted computing boundary.",
 r"with false-accept and false-reject rates measured on mutation batteries (n $\geq$ 200 per family), a disclosed seed-dependent false-reject class on sin/cos-of-exponential integrands (\S\ref{sec:5.2}), and a documented trusted computing boundary.",
 "contrib verifier")
body = rep(body,
 r"Web-verified reference audit (41/41), frozen protocol, hashed prompts, and honest reporting of losses and non-reproductions (AlphaIntegrator, LADDER).",
 r"Frozen protocol, hashed prompts, and honest reporting of losses, verifier false rejects, and non-reproductions (AlphaIntegrator, LADDER).",
 "contrib transparency")
body = rep(body,
 "Regret is reported\nagainst the best fixed operator in hindsight (Figure~\\ref{fig:9}).",
 r"Learning curves report the cumulative 0-1 loss (one minus verified success; Figure~\ref{fig:9}); no regret against a best-fixed-operator oracle is computed.",
 "sec3 regret")
body = rep(body,
 r"the cumulative regret against the best fixed operator in hindsight.",
 r"the cumulative 0-1 loss (one minus verified success, normalised by $t$). This is not regret against the best fixed operator in hindsight.",
 "sec9 regret text")
body = rep(body,
 r"\caption{Cumulative regret vs the best fixed operator in hindsight.}",
 r"\caption{Cumulative 0-1 loss (one minus verified success, normalised by $t$) per prequential arm. This is not regret against a hindsight oracle.}",
 "fig07 caption")
body = rep(body,
 r"a four-layer verifier on a non-SymPy trusted base with directly measured false-accept and false-reject rates,",
 r"a four-layer verifier on a non-SymPy trusted base with measured false-accept and false-reject behaviour, including a seed-dependent false-reject class (\S\ref{sec:5.2}),",
 "conclusions verifier")
body = rep(body,
 r"an independent verifier with measured false-accept and false-reject rates, and post-verification memory.",
 r"an independent verifier whose false-accept and false-reject behaviour is measured on a mutation battery and a direct-solver audit that finds a seed-dependent false-reject class, and post-verification memory.",
 "sec11 verifier")
body = rep(body,
 r"[x] verifier error rates measured;",
 r"[x] verifier error rates measured on mutation batteries, with the seed-dependent false-reject class disclosed (\S\ref{sec:5.2});",
 "checklist verifier")
body = rep(body,
 r"and no valid-answer shape triggers a false rejection;",
 r"and no valid-answer shape in this battery triggers a false rejection;",
 "5.2 battery sentence")
body = rep(body,
 r"The mutation batteries measure the residual risk directly, and \S\ref{sec:9} lists what remains outside the boundary.",
 r"The mutation batteries do not sample the transcendental-integrand regime, where the false rejections in \S\ref{sec:5.2} occur; the direct-solver audit does. \S\ref{sec:9} lists what remains outside the boundary.",
 "5.3 why")
body = rep(body,
 r"every numeric claim is re-derived in exact rational arithmetic before acceptance (e.g., candidate primitives are differentiated symbolically, then evaluated exactly where possible).",
 r"numeric claims are re-derived before acceptance. For \emph{diff}, the derivative comparison uses double-precision automatic differentiation (\texttt{verify.py}, \texttt{\_check\_diff}), not exact rational arithmetic; this is the source of the false-reject class in \S\ref{sec:5.2}.",
 "5.1 L3")

NEW_52 = r"""
\paragraph{Direct-solver audit: seed-dependent false rejections.}
The mutation battery does not sample the transcendental integrands that dominate the OOD and prequential splits (sine and cosine of exponentials of quadratics). We therefore replayed every direct-solver answer on the full benchmark (7,020 instances) through the verifier with the executor's per-instance seeds, and compared each accepted answer against a 400-digit high-precision check. Of 6,828 accepted answers, none was high-precision wrong; 4,957 were high-precision confirmed, and 1,871 could not be labelled, for example because the check hit evaluation errors at singular points. ``Verified'' therefore means accepted by the verifier, not confirmed correct. The 1,871 are an open residual.

The same audit found 18 correct answers rejected at the audit seed (0.26\% of direct-solver instances). Seven are rejected by the root check (L4); the sweep records reproduce these rejections (57 \texttt{rejected} records in 11 arms: 53 OOD and 4 prequential). Eleven are rejected by the leaf check (L2): six by L2 alone and five by L2 and L4. The L2 check evaluates the derivative at randomly stratified sample points, so its verdict depends on the seed. Replaying the stored answers under 200 seeds, L2 rejected ood-diff-00162 in 37 seeds, ood-diff-00174 in 59, ood-diff-00246 in 25, ood-diff-00252 in 49, ood-diff-00312 in 28, train-diff-00994 in 2, and preq-01474 in 34. The sweep records for the six L2-only instances are \texttt{verified} or \texttt{budget} and never \texttt{rejected}; preq-01474 is recorded as \texttt{unsupported} with the L2 reason in four arms (\texttt{bandit\_only}, \texttt{contextual\_ts}, \texttt{linucb}, \texttt{ucb1}). The sweep files do not store per-layer verdicts, so we cannot say how many \texttt{budget} outcomes were caused by a rejected correct answer. For the 57 recorded rejections, no arm loses more than seven test episodes (at most 0.9 percentage points on any split).
"""
body = rep(body,
 r"\subsection{Why this matters}\label{sec:5.3}",
 NEW_52.strip() + "\n\n" + r"\subsection{Why this matters}\label{sec:5.3}",
 "insert 5.2 direct audit")

body = rep(body,
 r"The verifier audit reports zero false accepts and zero false rejects in 200 cases per family; the Wilson 95\% upper bound is 1.9\% per family, not zero.",
 r"The mutation audit reports zero false accepts and zero false rejects in 200 cases per family (Wilson 95\% upper bound 1.9\%). The direct-solver audit finds 18 of 7,020 correct answers (0.26\%) rejected at its audit seed, with seed-dependent leaf rejections (\S\ref{sec:5.2}). The false-reject rate on this regime is therefore not zero, and the mutation batteries do not estimate it.",
 "10 verifier scope")

body = rep(body,
 r"The 8 s cap binds for a few non-LLM validation episodes (ucb1 6, bandit\_only 6, contextual\_ts 4, linucb 1, random 1), which are counted as budget failures.",
 r"On validation the 8 s cap binds for few non-LLM episodes (ucb1 6, bandit\_only 6, contextual\_ts 4, linucb 1, random 1), and most validation budget stops are depth-limit stops. On OOD the cap binds for 101--242 episodes per non-LLM arm, almost all in the equation family. All of these count as budget failures.",
 "10 budgets")

body = rep(body,
 r"The 8 s cap binds for the non-LLM arms in a few validation episodes (ucb1 6, bandit\_only 6, contextual\_ts 4, linucb 1, random 1); these count as \texttt{budget} failures.",
 r"The 8 s cap binds for non-LLM arms in few validation episodes (ucb1 6, bandit\_only 6, contextual\_ts 4, linucb 1, random 1), and on OOD in 101--242 episodes per arm, almost all equation-family episodes; these count as \texttt{budget} failures.",
 "7.1 budget")

app_ok = True  # no appendix edits in this pass
if FAILS:
    print("FAILURES:")
    for f in FAILS:
        print(" -", f)
    sys.exit(1)
open(J + "main.tex", "w", encoding="utf-8").write(main)
open(J + "body.tex", "w", encoding="utf-8").write(body)
print("applied all edits, rc 0")
