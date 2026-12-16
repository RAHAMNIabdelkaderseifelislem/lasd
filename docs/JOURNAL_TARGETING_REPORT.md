# JOURNAL_TARGETING_REPORT — LASD v4

Prepared: 2026-12-15/16 · Status: FINAL (pre-submission analysis only — no
manuscript is submitted, no declaration signed, no fee paid; per mission Rule 5)

## 1. Evaluation framework (official DGRSDT rules — not Scopus quartiles)

Source: DGRSDT (Direction Générale de la Recherche Scientifique et du
Développement Technologique), official site `dgrsdt.dz`.

- **Category A = Web of Science (SCIE) indexed** journals on the official
  DGRSDT A list; Category B = Scopus-indexed list. Quartiles (Q1–Q4) are
  *not* the DGRSDT criterion and are reported here only as secondary color.
- **Current list**: “Liste des revues scientifiques de catégorie A”,
  effective for articles **submitted from 30 July 2026** (edition published
  July 2026; download link `dgrsdt.dz/storage/revue/A/2025/A.pdf`).
  Verified in this audit: PDF sha256 computed locally, **437 pages,
  1,766 journals**, full text extracted to
  `references/dgrsdt_A_2025.txt`.
- **Eligibility rules (verbatim from the DGRSDT page)**: must not be
  predatory nor published by a predatory publisher; must not exclusively
  publish conference proceedings; must not be pay-to-publish / must not
  require publication fees — **except** journals indexed in Web of Science
  (category A) or Scopus (category B). The separate DGRSDT predatory
  journal/publisher lists are an exclusion filter applied at the
  **submission date**; publication later found predatory is rejected
  retroactively for thesis/habilitation purposes.
- Consequence for venue choice (mission constraint: *prefer venues without
  mandatory APCs*): among Cat A venues, prefer **Diamond-OA / no-fee
  subscription-route** journals; a Cat A journal with an APC remains
  DGRSDT-legal but violates the project’s own preference and is ranked
  lower.

## 2. Verification procedure

1. Downloaded the official current Category A PDF from `dgrsdt.dz`
   (not a university mirror); parsed all 437 pages with `pypdf`.
2. Candidate journals were searched **by exact title in the official
   list text**; the listing line (No · title · ISSN · eISSN · publisher)
   is quoted in the table below — this is an on-list verification by
   ISSN, not a title guess.
3. APC policy verified on the **publisher’s own pages** (JAIR official
   about/submissions/FAQ + DOAJ; JMLR official author-info; Springer
   *Machine Learning* submission guidelines; ACM TIST open-access page).
4. Indexing claims (WoS/Scopus) taken from the DGRSDT list membership
   itself (Cat A ⇒ WoS by definition) plus journalindexes/OpenAlex where
   noted as secondary.
5. Negative checks recorded honestly (e.g., TMLR is **not** on the list).

## 3. Candidate venues (all on the current official Cat A list)

Ranking = scope fit for LASD (LLM-guided symbolic decomposition,
independent verification, 12k benchmark, bandit/memory systems) ×
no-APC preference × reproducibility/data-availability culture.

| Rank | Journal (official list line) | ISSN / eISSN | Publisher | APC policy (verified) | Scope fit | Notes |
|------|------------------------------|--------------|-----------|------------------------|-----------|-------|
| 1 | JOURNAL OF ARTIFICIAL INTELLIGENCE RESEARCH (#6779) | 1076-9757 / 1943-5037 | AI Access Foundation | **None** — “no publication fees are charged to authors” (jair.org about/submissions; DOAJ “no APC”); Diamond OA, CC BY | High — explicit scope: automated reasoning, ML, agents, knowledge representation | Reproducibility checklist required at submission; review ~8–12 weeks, max 2 rounds |
| 2 | JOURNAL OF MACHINE LEARNING RESEARCH (#7797) | 1532-4435 / 1533-7928 | Microtome Publishing | **None** — “There are no publication fees associated with this journal” (jmlr.org author-info) | High — ML methods + benchmark culture; algorithm-selection/bandit baselines native | >50 pp may be desk-rejected; LaTeX style mandatory |
| 3 | ACM TRANSACTIONS ON INTELLIGENT SYSTEMS AND TECHNOLOGY (#62) | 2157-6904 / 2157-6912 | ACM | ACM is 100% OA since 1 Jan 2026: **no APC only if** corresponding author’s institution is in ACM Open; Algeria is lower-middle income → 2026 subsidized APC $475 (member) / $725 (non-member) otherwise | High — “intelligent systems” using AI techniques; systems+evaluation papers welcome; 25-page limit | WoS SCIE + Scopus Q1 (secondary info); APC caveat vs project preference |
| 4 | MACHINE LEARNING (#9244) | 0885-6125 / 1573-0565 | Springer | **Subscription route free** — “does not charge a submission fee or publication fee”; optional OA APC €2,790 | High — ML methods, theory+practice | Mandatory 1–2 page Contribution Information Sheet; double-anonymous |
| 5 | JOURNAL OF AUTOMATED REASONING (#6807) | 0168-7433 / 1573-0670 | Springer | Subscription route free (Springer hybrid, same policy class as above) | Medium-high — independent verification/proofs angle | Narrower on LLM/agents side |
| 6 | ACM TRANSACTIONS ON MATHEMATICAL SOFTWARE (#66) | 0098-3500 / 1557-7295 | ACM | Same ACM Open rules as TIST (possible $475–1450 in 2026) | Medium-high — if framed as symbolic-computation software + benchmark artifact | Strong artifact-evaluation culture |
| 7 | JOURNAL OF SYMBOLIC COMPUTATION (#8538) | 0747-7171 / 1095-855X | Academic Press (Elsevier) | Hybrid; subscription route free | Medium — symbolic math core, weaker on LLM agents | |
| 8 | APPLIED INTELLIGENCE (#1037) | 0924-669X / 1573-7497 | Springer | Subscription route free | Medium — applied intelligent systems | Fallback |
| 9 | KNOWLEDGE-BASED SYSTEMS / INFORMATION SCIENCES / ENGINEERING APPLICATIONS OF ARTIFICIAL INTELLIGENCE / COGNITIVE COMPUTATION (all on list) | (see list) | Elsevier/Springer | Hybrid; subscription route free | Medium — applied-AI fallbacks | Higher APC only if OA chosen |

**Primary recommendation:** **JAIR** (rank 1) — best scope overlap
(automated reasoning + ML + agents), zero APC (project constraint),
DGRSDT Cat A, strong reproducibility culture matching our verifier +
benchmark + reference-audit artifacts. **Secondary:** **JMLR** (zero APC,
benchmark-centric culture) and **ACM TIST** (systems framing; APC only if
the institution is outside ACM Open — confirm with the author’s
institution before choosing).

**Explicitly excluded despite no APC:** *Transactions on Machine Learning
Research (TMLR)* — verified **absent** from the current Cat A list
(searched “TRANSACTIONS ON MACHINE LEARNING” → no hit in the official
PDF). Under DGRSDT rules a TMLR publication would not count as Category A.

## 4. Fit with the non-reproduction disclosures

- AlphaIntegrator (training-based symbolic integration policy) and
  LADDER (GRPO-trained recursive decomposition) are declared
  non-reproductions (no official code/artifacts available in this
  environment). Their positioning belongs in Related Work; no venue is
  chosen to “chase” those communities specifically.
- S&D (EMNLP 2025) is reproduced only as a transparent, clearly labeled
  *analogue* (confidence-threshold staged fallback, T=0.7) — consistent
  with any of the ranked venues’ evaluation-expectations.

## 5. Submission-readiness gates (before any submission decision)

1. All 13 final mission criteria met (`SUBMISSION_READINESS_REPORT.md`).
2. Adversarial final audit (Phase 14) closed with fixes.
3. Author input required: author list/affiliations/supervisor,
   funding/COI declarations (placeholders only until authorized —
   Rule 5: never modify or sign).
4. Institutional check: ACM Open membership (affects TIST/TOMS APC).
5. Re-check DGRSDT list status **at submission date** (lists update
   periodically; predatory-status is evaluated at submission date).

## 6. Sources (accessed 2026-12-15/16)

- DGRSDT Category A page: https://www.dgrsdt.dz/en/revues_A (rules,
  effective date 30 July 2026, count 1766, download link).
- Official A-list PDF: https://www.dgrsdt.dz/storage/revue/A/2025/A.pdf
  (local copy `references/dgrsdt_A_2025.pdf`, extracted text
  `references/dgrsdt_A_2025.txt`).
- JAIR about/submissions/FAQ: https://www.jair.org/index.php/jair/about —
  “no publication fees are charged to authors”; DOAJ record confirms.
- JMLR author info: https://jmlr.org/author-info.html — “There are no
  publication fees associated with this journal”.
- Springer Machine Learning submission guidelines:
  https://link.springer.com/journal/10994/submission-guidelines — no
  submission/publication fee; optional OA APC €2,790.
- ACM TIST open access page: https://dl.acm.org/journal/tist/open-access —
  ACM fully OA since 2026-01-01; APC waived via ACM Open institutions /
  low-income countries; 2026 subsidized rates.
- DGRSDT rules summary corroborated by institutional announcements
  (univ-soukahras.dz 2026-07-23; univ-usto.dz) — same effective date
  and fee/indexing conditions.
