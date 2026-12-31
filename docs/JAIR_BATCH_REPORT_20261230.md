# JAIR revision batch report (30 Dec 2026)

Evidence: compiled `jair_submission/main.pdf` (37 pp; build 0 errors, 0 undefined, 0 multiply defined). Text extracted with `analysis/step4/pdftext.py` to `analysis/step5/pdf_after.txt`; checks in `analysis/step5/verify_batch.py` (C1–C55). Page:line = line in the extracted page text.
No model runs, no seed sweep, no commit, no push. Protocol file unchanged (`git diff` empty).

## DONE (verified in PDF)
| Item | Evidence |
|---|---|
| Verifier scope: no SymPy; shares only `lasd.expr` with solver | p1:18 (abstract), p3 (§4.1), p6 (§4.1 note) |
| No "shares no code" / "shared-dependency" / "cannot produce agreeing wrong answers" claims | absent (C6, C22, C24, C53) |
| Sturm: removed from verifier claims; eq check uses no Sturm | p9:77, p32:59 (absent elsewhere in verifier text) |
| "exact re-derivation" for L3 removed; L3 = reconstruction check | p9:78, p32:60 |
| L4 described as root check, not evaluation-only | p9:80, p32:62 |
| Token budget and token figures removed (§3, §4.4, §7.1, §8.2, Table 8) | C18–C21: p7:72; Table 8 (p20) now 5 columns |
| A8: zero LLM calls; 2 s guard makes every decision direct | p12:64, p18:71, p35:73 |
| A1: L2/L3 disabled; L1 and L4 still run | p18:68 |
| llm_bandit: retrieved episodes (any outcome) + LinUCB suggestion; no op-stats in prompt | p9:61 (Table 2); p8:68; p32:84 |
| llm_retrieval evidence: any outcome | §4.5/§4.6 (p8) |
| bandit_only: UCB1 replicate, memory ignored | p9:58 (Table 2); "linucb + memory" absent |
| "budget-matched" removed | absent (C9, C54) |
| Table 1 LADDER: 73% without TTRL, 90% with TTRL | p5 (flat) |
| Table "5b" reference renders as Table 5 (matched IID/OOD) | p14 (flat) |
| 18 flagged instances: six both, six L2-only, six L4-only; seed table | p10:77, p10:68 (§5.3), Table 4 p11 (rendered, fits page) |
| §5.2 scope qualifier (one audit seed per instance) | p1 (abstract), p9–10 |
| "1,871 are an open residual" kept | p10 (flat) |
| AI-use statement and author contributions, both [TO CONFIRM] | p28:62 and p28:68 |
| Availability: "will be released upon acceptance" (Declarations, checklist) | p28:60; p36:90 |
| "language correction only" removed | absent (C3) |
| Bibliography: Newell & Simon 1972 book; Meta-LADDER note removed; AlphaIntegrator arXiv prefix removed; LADDER TTRL note | p30:80; p31:55; C44, C45 absent |
| λ symbol: present, renders as U+1D706 | p25:87 (earlier "absent" was an extraction artifact) |
| Duplicate label sec:5.3 and old "Why this matters" subsection removed | build log clean |
| Protocol erratum in separate dated file | docs/EXPERIMENTAL_PROTOCOL_ERRATUM_20261230.md (E1–E9, arm-by-arm learning table) |

## NOT DONE (not changed in this batch)
- Appendix labels: prompt-schema material is A.2 but its items are B.1–B.4; benchmark strata A.4 with items D.2–D.5. Needs a structure decision.
- §8.3 IID band (full-family IID 89.0–93.2, OOD 81.7–93.5), §8.4 "363/500 = 72.6%", §6.1–6.2 "every template in exactly one split", §11 "train_selected weakest" (false on OOD), §9.1 raw vs adjusted retention deltas, Appendix C7 mismatched families, "41/41 reference audit", §10 verifier-scope FR statement. Not checked in this turn.
- E9: whether the `full` and `retrieval` retention cells differ at all (prompt evidence is identical in code); retention runner not checked.
- Figure-number mapping in `make_figures.py` header (not in PDF).

## BLOCKED (needs user input)
- AI tool name, version, provider, and model (placeholder in Declarations).
- Scope of each AI use and the author-role statements (see the AI-use message; repository history shows autonomous-agent work on the audit, manuscript, benchmark, runners, and monitoring).
