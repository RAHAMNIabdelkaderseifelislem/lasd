# LASD — LLM-Guided Adaptive Symbolic Problem Decomposition with Verifier-Backed Tool Use

Implementation, benchmark, experiments, and manuscript for the LASD
system: an LLM strategist selects typed symbolic decomposition
operators under frozen budgets; a four-layer independent verifier
backs every stored outcome; bandit and memory policies adapt across
episodes.

## Repository layout

| Path | Contents |
|---|---|
| `src/lasd/` | Core system: trusted expression layer (`expr.py`), 19-operator portfolio (`operators.py`), DAG executor with reconstruction obligations (`dag.py`), four-layer verifier (`verify.py`), post-verification experience memory (`memory.py`), policies/bandits (`policies.py`), schema-constrained LLM strategist (`strategist.py`). |
| `tests/` | Test suite (91 tests, all passing). |
| `benchmark/` | v1.1 template-split benchmark generator + validator + six splits (train 6000, val 2000, IID 2000, OOD 2000, stress 400, prequential 1600; seed 20261215). |
| `scripts/` | Experiment runners (`run_sweeps.py`, `run_cells.py`, `run_retention.py`, `run_policy.py`), analysis (`analyze_results.py`, `make_figures.py`, `audit_verifier.py`), and the manuscript toolchain (`fill_manuscript.py`, `build_manuscript.py`, `md2tex.py`, `mk_bib.py`). |
| `results/` | Executed experiment outputs, analysis summaries, verifier audit. |
| `tables/`, `figures/` | Generated tables and figures cited by the manuscript. |
| `docs/` | Ledger, protocol (FROZEN budgets), methodology, audits, journal targeting, manuscript templates. |
| `references/` | Reference audit (41/41 web-verified), novelty notes, DGRSDT Category-A list. |
| `latex/` | JAIR submission package: `main.tex`, `references.bib`, compiled `main.pdf` (29 pp), official JAIR kit classes. |
| `LASD_MANUSCRIPT_v4.docx` | Latest rendered manuscript (audit-passed). |

## Quick start

```bash
# tests
python3 -m pytest tests/ -q

# validate the benchmark
python3 benchmark/validate_benchmark.py

# regenerate the manuscript (docx) from templates + results
python3 scripts/fill_manuscript.py
python3 scripts/build_manuscript.py --docx

# regenerate the LaTeX body and compile (requires TeX + biber)
python3 scripts/md2tex.py
cd latex && pdflatex main && biber main && pdflatex main && pdflatex main
```

## Reproducibility facts

- Model evaluated: Qwen2.5-1.5B-Instruct GGUF `q4_k_m`
  (sha256 `6a1a2eb6…407e`), llama-cpp-python 0.3.38, temperature 0,
  seed 1234, n_ctx 2048, two CPU threads.
- System prompt: 838 characters, sha256 `e0374d65…da55c5`, frozen
  before confirmatory runs.
- Protocol: `docs/EXPERIMENTAL_PROTOCOL.md` (FROZEN; LLM wall 30 s
  per ADDENDUM A).
- Verifier audit: 0 false accepts / 0 false rejects, n = 200 per
  family (`results/verifier_audit.json`).

## License / submission status

Manuscript authored by AbdElKader Seif El Islem Rahmani and
co-authors (see Declarations in the manuscript). Not submitted to any
venue from this repository.
