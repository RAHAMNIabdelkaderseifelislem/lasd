# Novelty & Related-Work Audit Notes (Phase 2)

Working notes for positioning v4. Web-verified 15 Dec 2026 (session searches).
Final citations go through the reference audit (`references/` + manuscript).

## A. Manuscript-declared baselines (must be handled honestly)

- **S&D — Select-Then-Decompose** (Liu et al., EMNLP 2025, pp. 5454–5477,
  doi 10.18653/v1/2025.emnlp-main.278): LLM selects a decomposition
  approach + LLM confidence threshold with staged fallback. Closest
  high-level precedent. LASD's declared delta: typed symbolic tools with
  reconstruction obligations, verifier-backed cross-episode experience,
  separation of selection/execution/verification. Protocol: matched-LLM
  `sd_analogue` arm (transparent non-reproduction, confidence threshold 0.7).
- **AlphaIntegrator** (Ünsal, Gehr, Vechev, arXiv:2410.02666, 2024):
  Transformer action search for symbolic integration, correct-by-
  construction engine. Transparent non-reproduction (no official
  implementation available in this environment; document reason).
- **External LADDER** (Simonds & Yoshiyama, arXiv:2503.00735, 2025):
  recursive easier-variant generation + GRPO training for integration.
  Training-based; transparent non-reproduction (training costs/data not
  available; mechanism = curriculum training, not inference-time
  selection). MUST cite arXiv:2503.00735 (verify) — a separate paper
  2506.20729 (Jun 2025) also discusses LAD-DER usage; keep both distinct.

## B. New related works found 15 Dec 2026 (v4 related-work MUST add)

1. **GVR: Generate, Verify, Refine** — Belyy, Zuriel, Raz, Shalyt, Kaminer
   (Technion) + Schneider/Gao (RISC), SCML 2026 poster:
   scml.risc.jku.at/conference-2026/presentations/scml2026.44.belyy-et-al.pdf.
   LLM proposes candidate antiderivatives/transformations; CAS verifies
   by differentiation; refine loop. ~1,500 integrals. DIFFERENCE: verifies
   FINAL answers via CAS; no typed decomposition-DAG portfolio, no
   adaptive operator selection, no independent non-CAS verifier, no
   bandit/memory. Closest integration-domain verification-loop precedent.
2. **Verify-RL** — arXiv:2602.07559 (7 Feb 2026): verifiable recursive
   decomposition for RL training on differentiation (V1 complexity,
   V2 solution containment, V3 rule derivation); trains 0.6–3B models.
   DIFFERENCE: training-time curriculum construction, differentiation
   only; LASD is inference-time selection across 4 families with budgets/
   abstention and no training. CITE + differentiate carefully (closest
   decomposition-verification concept).
3. **VHG: Verifier-Backed Hard Problem Generation** — arXiv:2605.06660
   (7 May 2026): SymPy derivative check as validity gate in setter-solver
   RL. DIFFERENCE: data generation for training, not inference-time
   solving; uses SymPy as oracle (LASD verifier is independent of solver).
4. **IntegralBench** — arXiv:2507.21130: 317 definite integrals, dual
   (numeric+symbolic) verification; noted self-referential symbolic check
   flaw (Pith review). Relevant as benchmark + verification-methodology
   contrast (LASD verifier is independent, mutation-tested).
5. **MAVEN-Bench / CoreThink Agentic Reasoner** — arXiv:2605.30738 and
   arXiv:2510.22898: tool-calling agents with symbolic layer, adaptive
   orchestration, step verification, MCP persistence. DIFFERENCE: general
   tool-agent benchmark/framework, not symbolic decomposition strategy
   selection with reconstruction obligations; no bandit/memory theory.
6. **AgentMath** — arXiv:2512.20745 (ICLR 2026): tool-augmented math
   agent (SFT+RL), code execution. DIFFERENCE: training tool invocation,
   no typed decomposition verification.
7. **TIR distillation** — arXiv:2506.19171: solver agent with SymPy
   toolkit + function-calling, back-translated traces. Tool-selection
   relevance; not decomposition-verified.
8. **Verified SOS certificates agent** — arXiv:2608.00326 (Caltech/OpenAI,
   Aug 2026): SFT+GRPO symbolic tool coordination with exact verifier.
   DIFFERENCE: single task family (SOS), training-time.
9. **DDRSSR** — arXiv:2608.02628: symbolic-regression decomposition
   principles. Different domain (SR), cite if decomposition-scope needed.
10. **Executable CoT symbolic regression** — Research Square rs-11095379
    (under review Sep 2026): typed transformation verification for SR.

## C. LASD's narrow novelty claim (v4 wording candidates)

No existing system combines ALL of: (i) typed inference-time selection
among ≥4 families × multiple decomposition operators with explicit
parent→child reconstruction obligations; (ii) an independent
non-solver (no SymPy) four-layer verifier with measured false-accept/
false-reject rates; (iii) resource budgets with principled
abstention (budget ≠ math failure); (iv) cross-episode verifier-backed
experience memory + contextual bandits + LLM function-calling selection
under matched budgets; (v) a template-split (train/iid/ood) 12k-instance
benchmark with prequential streams. Each component exists in prior work
(S&D, AlphaIntegrator, LADDER, Verify-RL, GVR, bandit/algorithm-selection
literature); the combination and the controlled separation of
selection/execution/verification is the claimed contribution — and the
experiments may REJECT parts of it (H1/H2 are genuinely uncertain).

## D. Verification-methodology contrast

- IntegralBench symbolic check = self-referential (LLM-written eval code
  vs model's own numeric answer) — documented flaw; supports our
  motivation for independent verification with mutation batteries.
- GVR/VHG use SymPy as verifier while solver also SymPy-based (shared
  failure modes possible). LASD TCB: own parser/AD/Sturm/quadrature with
  L1–L4 checks and different SHA-256 sample seeds than the solver.
- Formal methods (Lean/Coq) out of scope; state plainly.

## E. Actions remaining (Phase 2/12)

- Web-verify each of the 41 manuscript references (DOI/arXiv resolution,
  title/venue match, retraction check) → references/reference_audit.md.
- Verify new 2026 additions (arXiv IDs above) resolve correctly.
- Check S&D EMNLP page, AlphaIntegrator arXiv:2410.02666,
  LADDER arXiv:2503.00735, PILOT/Findings EMNLP 2025 routing paper.
- Update manuscript related-work + comparative table with section B items.
