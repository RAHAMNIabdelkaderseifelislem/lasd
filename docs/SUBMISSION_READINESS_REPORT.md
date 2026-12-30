# Submission Readiness Report — LASD (v5 manuscript)

Status date: 30 Dec 2026 (UTC). Supersedes the 16 Dec report.
Gate list G1–G15 is the working proxy for the 13 final criteria until the
user supplies the criteria in writing.

## Gate checklist

| # | Gate | Status | Evidence |
|---|------|--------|----------|
| G1 | Source manuscript preserved (v3 backup) | GREEN | `docs/MANUSCRIPT_v3_original_backup.md` |
| G2 | Authors and affiliations | AMBER | Unchanged from v3. Author list, affiliations, and emails need confirmation by the authors before submission. |
| G3 | Full system implemented | GREEN | `src/lasd/` (19 operators; `FEATURE_DIM` = 22); `pytest tests` 91 passed (30 Dec) |
| G4 | Verifier false-accept / false-reject measured | GREEN | `results/verifier_audit.json`, re-run 30 Dec: FA 0/200 and FR 0/200 for each of the four families |
| G5 | 12,000-instance template-split benchmark, validated | GREEN | 6 JSONL splits + manifest; `benchmark/validation_report.json`: 0 hard failures; 91 "too few clean points" warnings (87 int, 4 diff), reported as inconclusive |
| G6 | 13 deployable arms executed under frozen protocol | GREEN | 52 main cells verified against raw records (`results/final_verification.json`). LLM arms cover diff and int on IID/OOD (protocol §8, first 1,000 per split). |
| G7 | Ablations executed | AMBER | Six ablations (A1–A4, A7, A8) run on validation first 500 (all `diff`). A5 and A6 are run as paired contrasts on the full validation split instead of ablations. Scope is disclosed in the manuscript. |
| G8 | Retention experiment executed | GREEN | `results/retention.json` (seed 1009; single seed, no CIs). Discarded runs in `results/retention/_discarded_*` are not used. |
| G9 | Full statistics | GREEN | `scripts/final_stats.py` → `results/final_stats.json`: 14 arms, 78 paired comparisons, 10,000-resample bootstrap (seed 987654), McNemar, Holm within family, Cohen's h. Headline rates match `results/analysis_summary.json` (0 mismatches). |
| G10 | ≥10 programmatic figures | AMBER | 13 figures generated (`figures/`); 9 embedded in the manuscript (Figures 1–9). Figures 8, 11, 12 are not embedded. |
| G11 | Manuscript rewritten on audited data | AMBER | v5 built (see Build status). Rewrite and template prose check done for the defects listed below. Full line-by-line read by a human co-author is still needed. |
| G12 | Reference audit (web-verified, through 15 Dec 2026) | GREEN | 41/41, `references/reference_audit.{md,json}` |
| G13 | DGRSDT-aware journal targeting | GREEN | `docs/JOURNAL_TARGETING_REPORT.md` (ranking: JAIR, JMLR, ACM TIST, Machine Learning, …) |
| G14 | Adversarial final audit | RED | Not performed as an independent audit. The 30 Dec raw-record re-audit is internal, not adversarial. |
| G15 | Declarations | RED (external) | Declarations need author input. The generative-AI statement ("language correction only") is unverified and must be confirmed by the authors. |

## What the 30 Dec re-audit changed in the manuscript

- Ablations: "eight ablations" replaced by six run ablations plus two paired contrasts (A5, A6), in the abstract, §1, Table 1, §8, §9.
- Matched comparison: LLM arms cover diff and int only on IID/OOD. Headline IID/OOD comparisons use matched figures (Table 5b). Full-family non-LLM numbers are shown for reference only.
- Stress: headline stress rates use the 133-instance supported subset. The overall 400-instance rates are bounded above by 133/400 = 33.3%. Table 9 now shows both.
- Budgets: §3 and §7.1 state wall 8 s for non-LLM arms and 30 s for LLM arms (ADDENDUM A). On validation, the 8 s wall cap stopped episodes for ucb1 (6), bandit_only (6), contextual_ts (4), linucb (1), and random (1); direct, fixed_linearity, and repair_ladder had none.
- Wall time: Table 7 reports verified-episode medians and p95; §8.5 prose reports all-episode figures and says so.
- Citations: PILOT [40] is a routing paper (Panda et al., 2025); TaskBench [37] and ToolLLM [36] corrected in Table 1 and §1.
- Claim scope: "train_selected is the weakest adaptive arm" narrowed to non-LLM arms (llm_only is lower on validation). The unverified "16 paired comparisons reach Holm-adjusted significance" sentence was removed from the JAIR abstract (`latex/main.tex`, now synced from `latex/abstract.txt`).
- Exponent notation: negative exponents in p-values written as `e-N` for LaTeX compatibility.

## Build status (30 Dec 2026)

| Artifact | Result |
|---|---|
| `LASD_MANUSCRIPT_v5.docx` | built by `scripts/build_manuscript.py --docx --pdf` (rc 0) |
| `LASD_MANUSCRIPT_v5.pdf` | 26 pages (Markdown pipeline) |
| `LASD_MANUSCRIPT_v5_JAIR.docx` | `scripts/tex2docx_jair.py`: JAIR DOCX AUDIT PASS (forbidden words 0; 9 images) |
| `latex/main.pdf` (JAIR LaTeX) | 35 pages; 0 errors; 0 undefined references; 3 overfull boxes (cosmetic, AlphaIntegrator in a table) |
| `scripts/audit_verifier.py` | rc 0; FA 0/200, FR 0/200 per family |

Compile note: `latexmk` fails with `Class acmart Error: No country present for an affiliation` from the `latexmk` invocation, although `main.tex` is correct and plain `pdflatex`/`biber` runs succeed. The reproducible build is therefore `pdflatex → biber main → pdflatex → pdflatex` in `latex/`. Cause of the `latexmk` difference not identified.

Earlier build claims ("33 pp", "JAIR PASS" from the 30 Dec 01:30 pass) are superseded by the numbers above.

## Remaining blockers before submission

1. Author confirmation of author list, affiliations, and emails (G2).
2. Declarations, including the generative-AI statement (G15).
3. Independent adversarial audit of the v5 manuscript (G14).
4. Human read-through of the full v5 PDF (G11).
5. Optional: rerun the two cells with swallowed solver timeouts (`llm_bandit__stress`, `llm_retrieval__val`). Not required for the reported claims, which disclose them as bounded (`docs/RESEARCH_TASK_LEDGER.md`, 29–30 Dec entries).
6. Rotate the GitHub personal access token. It was typed inline in shell commands during the session and should be treated as exposed.

## JAIR-format submission package (30 Dec 2026)

- Source: `latex/main.tex` (+ `body.tex`, `appendix.tex`, `references.bib`), using the JAIR AuthorKit `jair.cls` and `acmart.cls`, byte-identical to the kit.
- Standalone package: `jair_submission/` (compiles from scratch to `main.pdf`, 35 pages, 0 errors, 0 undefined references). Public copy: `LASD_MANUSCRIPT_v5_JAIR.pdf`.
- Changes for kit compliance: keywords block removed (the kit says not to include keywords or CCS concepts). Abstract synced from `latex/abstract.txt`.
- Kept, with reasons: the `blx@opt@pre` shim in `main.tex`. The unmodified kit sample fails on this installation with `halid undefined`, so the shim is needed to compile. It does not change rendering. `\setlength{\emergencystretch}{3em}` is a line-breaking parameter, not a style command. Removing it raises overfull boxes from 3 to 18 (max 36 pt).
- Needs editor or author values, not set here: `\acmVolume{83}`, `\acmArticle{1}`, `\acmMonth{12}`, `\acmYear{2026}` (the header reads "Vol. 83, Article 1, December 2026", an assumption); `\acmDOI{10.1613/jair.1.xxxxx}` (JAIR assigns the DOI at acceptance); `\JAIRAE{To be assigned}`; `\received` dates (absent).
- Not verified: page layout by eye. No rasterizer is installed here, so layout was checked through the text layer and build logs only.
