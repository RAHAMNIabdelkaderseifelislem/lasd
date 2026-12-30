#!/usr/bin/env bash
# Build the JAIR LaTeX manuscript (latex/main.tex) with the explicit sequence.
# latexmk fails on the acmart country check in this environment, so it is not used.
# Usage: scripts/build_jair_latex.sh  -> latex/main.pdf, logs/jair_latex_v5.log
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
export PATH="$HOME/.TinyTeX/bin/x86_64-linux:$PATH"
cd "$ROOT/latex" || exit 2
LOG="$ROOT/logs/jair_latex_v5.log"
: > "$LOG"
run() { echo "== $*" >> "$LOG"; "$@" -interaction=nonstopmode -halt-on-error main.tex >> "$LOG" 2>&1 </dev/null || { echo "FAILED: $*" >&2; exit 1; }; }
run pdflatex
echo "== biber main" >> "$LOG"; biber main >> "$LOG" 2>&1 </dev/null || { echo "FAILED: biber" >&2; exit 1; }
run pdflatex
run pdflatex
echo "errors=$(grep -c '^!' "$LOG") overfull=$(grep -c Overfull "$LOG") undefined=$(grep -ci 'undefined' main.log)"
