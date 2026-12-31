# JAIR revision, batch 2 report (30 Dec 2026)

Scope: user request "Finish these. No model runs, commit or push." No model runs, no seed sweep, no commit, no push.
Build: `scripts/build_jair_latex.sh` → 40 pp, 0 errors, 0 undefined, 0 multiply defined, 9 overfull (batch 1: 37 pp, 9 overfull).
Backup of sources before batch 2: `analysis/step5/backup_batch2_20261230/`.
Checks: compiled PDF text (`analysis/step5/pdf_batch2.txt`, pypdf, page-marked) and figure images. Page numbers are PDF pages.

## Item status

| # | Item | Status | Where / evidence |
|---|---|---|---|
| 1 | Delete "Explanations on any of the answers above" heading and text | DONE | Removed from `main.tex`; string absent from PDF. |
| 2 | Strategist-as-object-of-study title, abstract, intro, framing; post hoc selection analysis | PARTIAL | Title changed (p1; flagged for review). Abstract opening and added sentence (p1–2). Intro: "Reasoning systems" → "Decomposition agents"; "not merely solver or API selection" removed; domain-independence and object-of-study sentence added (p3). Post hoc analysis added as §8.6 (p18) with Table 11 (p22). Not done: framing §1–2 text beyond the intro and abstract; discussion and conclusions not reviewed against the framing rules; memory-row scope note (framing §3) not applied to §4.6. |
| 3a | "operator with arguments" | DONE | Changed to "one real operator and its arguments" (p3); absent from PDF. |
| 3b | "4.7 to 6.0" | DONE | "at least 4.7 points" → "at least 6.0 points on each split" (p14). IID gap is 8.0, OOD gap 6.0. |
| 3c | λ | NOT CHECKED | No change made. The λ symbol does not appear in extracted text (batch 1 recorded it as present). Reward formula not added. |
| 3d | "buys robustness" | DONE | Now "adaptation is associated with smaller OOD loss rather than a higher ceiling" (p26–27 area); absent from PDF. |
| 3e | "transferable finding" | DONE | Now "the same ordering holds on the matched subset"; absent from PDF (p14). |
| 3f | "every reported count" | DONE | Checklist now "reported summary cells re-derived from raw records"; absent from PDF. |
| 3g | §2.3 "K = staged fallback" | DONE | Now "the K = 3 staged fallback is not implemented" (p4). |
| 3h | Table 19 A1 and A2 | DONE (A1) / no change (A2) | A1 row now "L2 and L3 checks disabled (L1 and L4 still run)" (p36). A2 row ("repair removed (max node attempts = 1)") was already consistent with the code. |
| 3i | §2.5 references | DONE | Status-definition references now point to §4.4 (body p30; appendix). The "§2.5" target was comparative positioning, which defines no statuses. |
| 3j | Table B1 reference | DONE | "(Table B1)" was literal text; now `\ref{tab:B1}` (p32–33). Rendered number not confirmed in text extraction. |
| 3k | B/D labels | DONE | Hard-coded labels in `body.tex` renumbered to the appendix structure: algorithm steps A.1.1–A.1.5, prompt material A.2.1–A.2.4, strata A.4.2–A.4.5 (p29–30). The "(Appendix B)" reference is now `\S\ref{sec:B}` (p32). |
| 4a | Figure 1 regenerated to match the code | DONE | `scripts/make_architecture_figure.py` (new) → `figures/fig00_architecture.png`, copied to `jair_submission/figures/`. Components and labels taken from `problems.py`, `strategist.py`, `policies.py`, `operators.py`, `dag.py`, `verify.py`, `memory.py`. Viewed; text fits boxes. Printed Figure 1 on p6. |
| 4b | Figure 6 (fig05 cost–success) without overlaps | DONE | Log x-axis; direct labels; leader-line labels for the nine non-LLM arms. Viewed; no overlaps. Printed Figure 6. |
| 4c | Figure 8 (fig06 learning curves; overlap flagged earlier) | NOT DONE (scope open) | Viewed. No text overlaps in the current image. Four arms (bandit_only, contextual_ts, linucb, ucb1) overplot near 1.0 and cannot be told apart. Needs a user decision on whether to change it. Printed Figure 8 (p24). |
| 5 | Appendix table "Evaluation measures and rationale" | DONE (text); visual check NOT DONE | A.5, p35–36. Twelve reported measures; six columns as specified. Expected behaviour from protocol §1/§4/§6 where stated, otherwise "post hoc". Layout not viewed as a rendered page. |
| 6 | Check each "Not checked" item from batch 1 | See table below | |

## Batch 1 "Not checked" list (item 6)

| Item | Status | Evidence |
|---|---|---|
| §8.3 IID band (89.0–93.2; OOD 81.7–93.5) | DONE | Text now "88.95–93.15%" (p14), which matches the table rounded (p13–15). OOD minimum 81.70% (random) confirmed. |
| §8.4 "363/500 = 72.6%" | DONE | Arithmetic correct. The causal sentence ("no decomposition choice removes") replaced with "we have not identified why the counts are identical across arms" (p14, p27). |
| §6.1–6.2 "every template in exactly one split" | PARTIAL | Phrase absent from PDF. Replacement wording not reviewed. |
| §11 "train_selected weakest" | PARTIAL | Phrase absent from PDF. §11 text not read in this batch. Remaining "weakest" statements (p2, p13) are qualified as validation or IID. |
| §9.1 raw vs adjusted retention deltas | DONE | Table 13 caption/text states "raw pre-to-post deltas" (p23–24). Values match `results/retention.json` (full +0.8, none −0.8, recent −20.2, retrieval −41.4 pp). |
| Appendix C7 mismatched families | PARTIAL | "C7" absent from PDF. Table content not inspected. |
| "41/41 reference audit" | DONE | Absent from PDF. |
| §10 verifier-scope FR statement | DONE | p26 and p37: "18 of 7,020 correct answers (0.26%) rejected at its audit seed". |
| E9 (`full` vs `retrieval` retention cells; runner not checked) | NOT DONE | Retention runner not inspected. |
| Figure-number mapping in `make_figures.py` header | DONE | The header cites `scripts/make_architecture_figure.py` for fig00, which now exists. Header re-checked against printed figure order (Figure 1 = fig00 … Figure 9 = fig07). |

## Open decisions for the user
1. New title (p1): "LASD: A Budgeted Decomposition Architecture with an LLM Strategist and Independent Verification: Typed State, Reconstruction Plans, and a Symbolic-Calculus Evaluation". Chosen from framing §8, option 1. Please review.
2. Figure 8 overplotting (4c): change or keep.
3. λ reward wording (3c): add the reward formula or leave the "time penalty" description.
4. AI-use statement and AI-agent list still [TO CONFIRM] (unchanged in this batch).

## Not done in this batch
- Framing §1–2 text in the discussion and conclusions; the memory-row scope note in §4.6.
- Items 3c, 4c, 6 (E9, C7 content, §11 text).
- Visual check of the new appendix table page.
- No commit, no push, no model runs.
