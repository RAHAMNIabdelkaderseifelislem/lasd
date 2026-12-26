# Discarded retention baseline probe (wall 8 s, harness error)

Launched 26 Dec 2026 ~12:30 UTC by `scripts/run_retention.py` before the fix.
`run_retention.py` omitted `--wall 30`, so `run_policy.py` used its default
`--wall 8.0`, contrary to EXPERIMENTAL_PROTOCOL.md ADDENDUM A (LLM arms wall 30 s,
identical for all LLM arms). The last 100 probe episodes were all `eq` items
ending in `budget`/`wall`. This partial (600 test records) is excluded from
every analysis and kept only for provenance. The retention chain was killed
at 600/1000 and restarted with `--wall 30` on every call.
