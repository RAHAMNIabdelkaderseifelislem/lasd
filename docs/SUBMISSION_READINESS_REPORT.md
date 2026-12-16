# Submission Readiness Report — LASD v4

**Status: IN PROGRESS** (updated 16 Dec 2026 07:20 UTC)
**Target venue:** JAIR (primary; DGRSDT Category A #6779, ISSN 1076-9757,
no APC) — see `JOURNAL_TARGETING_REPORT.md`.
**Gate rule:** this report is FINAL only when every gate below is
GREEN; RED/AMBER items are honest blockers, never waived (Rule 2/3).

## Gate checklist

| # | Gate | Status | Evidence |
|---|------|--------|----------|
| G1 | Source manuscript preserved (v3 backup) | **GREEN** | `docs/MANUSCRIPT_v3_original_backup.md` (373 lines, hash unchanged) |
| G2 | Authors/affiliations unchanged | **GREEN** (pending author confirmation at submission) | v4 uses v3 placeholders; no changes made (Rule 5) |
| G3 | Full system implemented (LLM strategist, ≥4 ops/family, DAG, memory, budgets, independent verifier) | **GREEN** | `src/lasd/` (19 operators), pytest 91/91, METHODOLOGY v0.1 |
| G4 | Verifier false-accept/false-reject measured | **GREEN** | `results/verifier_audit.json`: FA 0/200, FR 0/200 ×4 families |
| G5 | Benchmark 12k template-split + stress + prequential, validated | **GREEN** | 6 JSONL splits + manifest; `validation_report.json`: 0 failures (91 documented warnings) |
| G6 | 13 arms + oracle executed under frozen protocol | **AMBER** | Wave A 6/36 cells (non-LLM), Wave B not started; ETA below |
| G7 | 8 ablations executed | **AMBER** | queued (`--phase ablation` after Wave B) |
| G8 | Retention experiment executed | **AMBER** | `scripts/run_retention.py` ready; probe built; after Wave B |
| G9 | Full statistics (paired, bootstrap, Holm, effect sizes) | **AMBER** | `analyze_results.py` verified on partial data; final run after G6 |
| G10 | ≥10 programmatic figures | **AMBER** | 6/12 present (rest need results) |
| G11 | Manuscript v4 (19 sections, results filled) | **AMBER** | draft parts 1–2 written; 10 RESULTS-PENDING blocks; build pipeline (docx+pdf) verified |
| G12 | Reference audit (web-verified, ≤15 Dec 2026) | **GREEN** | 41/41, `references/reference_audit.{md,json}` |
| G13 | DGRSDT-aware journal targeting | **GREEN** | `JOURNAL_TARGETING_REPORT.md` (9 candidates ISSN/APC-verified) |
| G14 | Adversarial final audit | **RED** | scheduled after G6–G11 |
| G15 | Declarations (author input) | **RED — external blocker** | placeholders only; requires authors (Rule 5: cannot invent) |

## Honest blockers (external)

1. **Declarations/author metadata** (G15): funding, COI, CRediT,
   corresponding-author details require the authors. Cannot proceed
   without input; does not block scientific content work.
2. **Algerian fee rule**: JAIR has no APC (verified) — no blocker.

## Execution ETA (measured pace, 16 Dec 07:16 UTC)

- Wave A (non-LLM): 29/36 cells at 09:46 UTC ⇒ ≈ 1 h remaining
  (ETA ≈ 11:00 UTC). Preq non-LLM: **COMPLETE** (4/4, failures=0).
- Wave B (LLM,16 cells, serial for timing consistency):
  ≈ 17,600 episodes × 2–4 s ⇒ ≈ 12–20 h (ETA Dec 17 ~00:00–08:00 UTC).
- Ablations (6×500) + retention (4 configs +4×1000 probes ≈ 8,800 LLM
  episodes): ≈ 7–14 h (ETA Dec 17 ~10:00–22:00 UTC).
- Analysis + figures + fill + rebuild + final audit: ≈ 3–4 h.
- Wave A + preq non-LLM: **COMPLETE (40/40 cells)**; analysis +
  9 figures + manuscript fill already refreshed on that data.
- Wave B running with per-call trace (healthy ~14.5 calls/min):
  ≈ 15.5 s/ep × 17,600 eps ≈ 65–70 h ⇒ ETA Dec 19 ~12:00 UTC.
- Ablations ≈ 3 h + retention ≈ 35 h (post Wave B) ⇒ ≈ Dec 21.
- Final analysis + fill + rebuild + adversarial audit ≈ 4 h.
- **Total ETA ≈ Dec 21–22** (serial LLM inference,2 cores, honest;
  all cells resumable via .summary.json; liveness via llm_trace).

## What "done" looks like

`LASD_MANUSCRIPT_v4.docx/.pdf` with zero RESULTS-PENDING blocks, all
tables/figures populated from `results/analysis_summary.json`, all
ledger rows COMPLETED/VERIFIED, G1–G14 GREEN (G15 GREEN only with
author input), and `AUDIT_REPORT.md` + this report final.

**G-figures/tables update (2026-12-16):** architecture figure added
(Fig1); all13 figures + all10 numbered tables are embedded and
text-referenced (automated docx audit: caption=1, body-mentions≥1 for
every Table1–10 / Figure1–13); related-work comparison Table1 added at
§2.5. Outstanding: regenerate fig08/fig11/fig12 when ablation/LLM/
retention data land; rebuild PDF at the next phase boundary; replace7
RESULTS-PENDING prose markers in the final pass.
