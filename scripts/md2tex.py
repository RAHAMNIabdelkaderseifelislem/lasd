#!/usr/bin/env python3
"""Convert the filled markdown manuscript parts into LaTeX body fragments
for the JAIR (jair.cls) template.

Inputs : docs/manuscript_v4_draft.md + docs/manuscript_v4_draft_part2.md
         (the FILL OUTPUT, with tables populated)
Outputs: latex/body.tex    (sections 1-14; references section dropped —
                            the bibliography comes from biblatex)
         latex/appendix.tex (section 16 content, to be placed after \\appendix)
         latex/abstract.txt (abstract + keywords for the preamble)

Conventions handled: numbered headings -> \\section/\\subsection with
\\label{sec:N}/sec:N.M; in-text §N.M -> \\S\\ref{...}; Table N / Figure N
cross-refs -> \\ref{tab:N}/\\ref{fig:N}; bracketed citations [..] ->
\\cite{refN,...}; markdown tables -> booktabs tabular; images -> figure
environments; inline code/bold/italic; common Unicode math -> LaTeX.
The mathematical-formulation block of §3 is replaced by a hand-written
LaTeX block (%%MATHBLOCK%% marker).
"""
from __future__ import annotations
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P1 = os.path.join(ROOT, "docs", "manuscript_v4_draft.md")
P2 = os.path.join(ROOT, "docs", "manuscript_v4_draft_part2.md")
OUT_BODY = os.path.join(ROOT, "latex", "body.tex")
OUT_APPX = os.path.join(ROOT, "latex", "appendix.tex")
OUT_ABS = os.path.join(ROOT, "latex", "abstract.txt")

MATHBLOCK = r"""
\subsection*{Mathematical formulation}
An instance is $x = (\mathit{family}, g, \mathit{rhs}, \mathit{var},
\phi(x) \in \mathbb{R}^{22})$ drawn from split
$D \in \{\mathit{train}, \mathit{val}, \mathit{iid}, \mathit{ood},
\mathit{stress}\}$. An episode under policy $\pi$ runs for decision
steps $t = 1, \dots, T$ with state $s_t$, applicable set
$A(s_t) \subseteq \mathcal{O}$ (the 19-operator portfolio), and
remaining budget
\[
  B_t = (\mathit{wall}, \mathit{depth}, \mathit{subgoals},
  \mathit{attempts}, \mathit{leaf\text{-}time}, \mathit{calls},
  \mathit{tokens}), \qquad
  B_0 = (8\,\mathrm{s},\ 4,\ 64,\ 3,\ 5\,\mathrm{s},\ 4,\ 4000).
\]
The objective is to maximize verified success under the frozen budget,
\[
  \pi^{*} = \operatorname*{arg\,max}_{\pi}\;
  \mathbb{E}_{x \sim D}\big[\, V(x, \pi) \,\big]
  \quad \text{subject to} \quad \mathit{cost}(\pi, x) \le B_0 ,
\]
where $V(x, \pi) \in \{0,1\}$ is 1 iff the episode's final answer passes
the four-layer verifier, and cost is measured componentwise (wall time,
calls, tokens; Table~\ref{tab:7}). Operator selection is a contextual-bandit
problem: context $c_t = \phi(x) \oplus s_t$, action
$a_t \in A(s_t)$ (masked), reward $r_t = V$ after verification only;
linear policies score $c_t^{\top} \hat{w}_a$ and Thompson sampling draws
$\hat{w}_a \sim \mathrm{posterior}(D_{<t}, a)$. Regret is reported
against the best fixed operator in hindsight (Figure~\ref{fig:9}).

A selected action returns plan $P_t = (G_t, C_t)$ with DAG
$G_t = (V_t, E_t)$ of subgoals and reconstruction obligations $C_t$ ---
a typed substitution $\sigma : \mathit{children} \to \mathit{parent}$
such that $\big(\bigwedge_{u \in \mathit{children}}
\mathit{verified}(u)\big) \wedge \sigma \Rightarrow
\mathit{goal}(\mathit{parent})$; the executor accepts an answer $y$
only if $V(x, y) = \mathrm{L1} \wedge \mathrm{L2} \wedge \mathrm{L3}
\wedge \mathrm{L4}$ holds, with each layer evaluated by code that never
imports SymPy. The LLM strategist is a schema-constrained stochastic
kernel
\[
  \pi_\theta(a_t, z_t \mid s_t, M_t, B_t, T)
  \longrightarrow \text{one permitted function call},
\]
whose arguments $z_t$ are validated against preconditions and budget
before execution; $\theta$ fixes model, prompt hash, and decoding
(temperature 0, seed 1234). Memory $M_t$ stores
\[
  (\phi(x),\ a_t,\ \mathit{DAG\ shape},\ \mathit{verifier\ outcome},
   \ \mathit{runtime},\ \mathit{failure\ category})
\]
and is written \textbf{after} verification only, so prequential
evaluation never leaks current or future labels.
""".strip("\n")

CODE_SPAN = re.compile(r"`([^`]+)`")
CITE = re.compile(r"\[(\d+(?:\s*[,–-]\s*\d+)*)\]")
SEC_REF = re.compile(r"§(\d+(?:\.\d+)?)")


def expand_cites(inner: str) -> str:
    keys = []
    for part in inner.split(","):
        part = part.strip()
        m = re.match(r"^(\d+)\s*[-–]\s*(\d+)$", part)
        if m:
            a, b = int(m.group(1)), int(m.group(2))
            keys += [f"ref{i}" for i in range(min(a, b), max(a, b) + 1)]
        else:
            keys.append(f"ref{part}")
    return "\\cite{" + ",".join(keys) + "}"


def inline(s: str, is_caption: bool = False) -> str:
    # author-correspondence star: park it before italic pairing
    s = s.replace("(1,2,3)*", "(1,2,3)\x02")
    # protect code spans
    codes = []
    def _code(m):
        codes.append(m.group(1))
        return f"\x00{len(codes)-1}\x00"
    s = CODE_SPAN.sub(_code, s)

    # v3 section references (mean v3's sections, not ours)
    s = s.replace("(v3 §4.5, §7.3)", "(v3 \\S4.5, \\S7.3)")
    s = s.replace("(v3 §3)", "(v3 \\S3)")

    # citations
    s = CITE.sub(lambda m: expand_cites(m.group(1)), s)

    # section cross-refs
    s = SEC_REF.sub(lambda m: f"\\S\\ref{{sec:{m.group(1)}}}", s)

    # table / figure cross-refs (captions handled elsewhere)
    s = re.sub(r"Tables (\d+) and (\d+)",
               r"Tables~\\ref{tab:\1} and~\\ref{tab:\2}", s)
    s = re.sub(r"(?<!\\ref\{tab:)\bTable (\d+)", r"Table~\\ref{tab:\1}", s)
    s = re.sub(r"\bFigures (\d+)–(\d+)",
               r"Figures~\\ref{fig:\1}–\\ref{fig:\2}", s)
    s = re.sub(r"\bFigure (\d+)", r"Figure~\\ref{fig:\1}", s)
    # undo accidental double-prefix (Table~\ref{tab:} inside already-replaced)
    s = s.replace("Table~\\ref{tab:", "Table~\\ref{tab:")  # no-op guard

    # URLs -> \url{} so they get break points at slashes
    s = re.sub(r"https?://[^\s,;)]+",
               lambda m: "\\url{" + m.group(0).rstrip(".") + "}"
               + ("." if m.group(0).endswith(".") else ""), s)
    # escape specials (outside math: no $ yet introduced except $^{*}$)
    # split on existing math bits we inserted
    parts = re.split(r"(\$[^$]*\$)", s)
    for i in range(0, len(parts), 2):
        parts[i] = (parts[i].replace("%", r"\%").replace("&", r"\&")
                    .replace("#", r"\#").replace("_", r"\_"))
    s = "".join(parts)

    # math-mode underscores we inserted are safe ($^{*}$ has none)

    # inline styles
    s = re.sub(r"\*\*(.+?)\*\*", r"\\textbf{\1}", s, flags=re.S)
    s = re.sub(r"(?<![\w*])\*([^*\n]+)\*(?![\w*])", r"\\emph{\1}", s)
    s = s.replace("\x02", "$^{*}$")

    # unicode -> LaTeX
    repl = [
        ("≈", r"$\approx$"), ("≥", r"$\geq$"), ("≤", r"$\leq$"),
        ("≠", r"$\neq$"), ("×", r"$\times$"), ("→", r"$\rightarrow$"),
        ("∈", r"$\in$"), ("∧", r"$\wedge$"), ("∨", r"$\vee$"),
        ("ℝ", r"$\mathbb{R}$"), ("𝔼", r"$\mathbb{E}$"),
        ("π", r"$\pi$"), ("σ", r"$\sigma$"), ("θ", r"$\theta$"),
        ("φ", r"$\phi$"), ("α", r"$\alpha$"), ("λ", r"$\lambda$"),
        ("Δ", r"$\Delta$"), ("Ω", r"$\Omega$"), ("μ", r"$\mu$"),
        ("−", "-"), ("—", "---"), ("’", "'"),
        ("“", "``"), ("”", "''"), ("…", r"$\ldots$"),
        ("⊤", r"$\top$"), ("⊕", r"$\oplus$"), ("∼", r"$\sim$"),
        ("·", r"$\cdot$"),
        ("ℚ", r"$\mathbb{Q}$"),
        ("∫", r"$\int$"),
        ("⇒", r"$\Rightarrow$"),
        ("∧", r"$\wedge$"),
        ("∨", r"$\vee$"),
        ("∞", r"$\infty$"),
        ("σ", r"$\sigma$"),
        ("⁰", r"$^0$"), ("¹", r"$^1$"), ("²", r"$^2$"),
        ("³", r"$^3$"), ("⁴", r"$^4$"), ("⁵", r"$^5$"),
        ("⁶", r"$^6$"), ("⁷", r"$^7$"), ("⁸", r"$^8$"),
        ("⁹", r"$^9$"),
        ("ᵏ", r"$^k$"),
    ]
    # targeted expressions first
    s = s.replace("\u221a(x\u2074+1)", r"$\sqrt{x^{4}+1}$")
    # targeted integral expressions first
    s = s.replace("∫e^{−x²}", r"$\int e^{-x^{2}}$")
    s = s.replace("∫sin x/x", r"$\int \sin x / x$")
    for a, b in repl:
        s = s.replace(a, b)
    # restore code spans as \texttt (escape _ inside)
    def _restore(m):
        inner = (codes[int(m.group(1))].replace("_", r"\_\allowbreak{}")
                 .replace("%", r"\%").replace("#", r"\#")
                 .replace("&", r"\&").replace("/", r"/\allowbreak{}")
                 .replace("\u2026", "..."))
        return f"\\texttt{{{inner}}}"
    s = re.sub(r"\x00(\d+)\x00", _restore, s)
    return s


def md_table_to_tex(rows: list[str], caption: str, label: str) -> str:
    parsed = []
    for r in rows:
        cells = [c.strip() for c in r.strip().strip("|").split("|")]
        parsed.append(cells)
    # drop separator row
    body = [r for r in parsed
            if not all(re.fullmatch(r":?-{2,}:?", c or "-") for c in r)]
    ncols = max(len(r) for r in body)
    # width estimate per column: longest unbreakable token (TeX breaks
    # at spaces, hyphens, slashes) blended with the longest cell so
    # prose columns still get room to wrap
    def _tokens(cell):
        return [t for t in re.split(r"[\s\-/;,]+", cell) if t]
    colw = []
    for i in range(ncols):
        cells = [r[i] if i < len(r) else "" for r in body]
        longest_tok = max((max(len(t) for t in _tokens(c)) if _tokens(c)
                           else 0) for c in cells)
        longest_cell = max(len(c) for c in cells)
        colw.append(max(longest_tok, longest_cell / 3.0, 4))
    wide = ncols >= 5 or max(colw) > 24
    if wide:
        # proportional p-columns with ragged-right text so prose cells
        # wrap instead of overflowing the text block (tabcolsep ~14%)
        tot = sum(colw) or 1
        fr = [max(w / tot, 0.06) for w in colw]
        ssum = sum(fr)
        # usable width with \tabcolsep=3pt (2*3pt per col ~0.012*ncols)
        usable = max(0.55, 1 - 0.012 * ncols - 0.01)
        fr = [f * usable / ssum for f in fr]
        align = "".join(
            f">{{\\raggedright\\arraybackslash}}p{{{f:.3f}\\linewidth}}"
            for f in fr)
        size = r"\footnotesize"
    else:
        align = "l" + "c" * (ncols - 1)
        size = r"\small" if ncols <= 5 else r"\footnotesize"
    if len(body) > 20:
        # A float cannot break across pages, so a long table overflows the
        # page. Emit a longtable (repeats the header, breaks across pages).
        def _row(r):
            cells = [inline(c) for c in r]
            if wide:
                cells = [c.replace("/", "/\\allowbreak{}") for c in cells]
            cells += [""] * (ncols - len(cells))
            return " & ".join(cells) + r" \\"
        hdr = _row(body[0])
        lines = [r"{\footnotesize"] + ([r"\setlength{\tabcolsep}{3pt}"] if wide else []) + [r"\begin{longtable}{" + align + "}",
                 f"\\caption{{{caption}}}\\label{{{label}}}\\\\",
                 r"\toprule", hdr, r"\midrule", r"\endfirsthead",
                 r"\toprule", hdr, r"\midrule", r"\endhead",
                 r"\midrule \multicolumn{" + str(ncols) + r"}{r}{\itshape continued on next page} \\",
                 r"\endfoot", r"\bottomrule", r"\endlastfoot"]
        lines += [_row(r) for r in body[1:]]
        lines += [r"\end{longtable}}", ""]
        return "\n".join(lines) + "\n"
    lines = [r"\begin{table}[t]", r"\centering", size,
             f"\\caption{{{caption}}}", f"\\label{{{label}}}"]
    if wide:
        lines.append(r"\setlength{\tabcolsep}{3pt}")
    lines += [f"\\begin{{tabular}}{{{align}}}", r"\toprule"]
    for i, r in enumerate(body):
        cells = [inline(c) for c in r]
        if wide:
            # TeX cannot break normal text at "/"; allow it so header
            # words like "Adaptation/memory" wrap inside p-columns
            cells = [c.replace("/", "/\\allowbreak{}") for c in cells]
        cells += [""] * (ncols - len(cells))
        lines.append(" & ".join(cells) + (r" \\" if i < len(body) - 1 else r" \\"))
        if i == 0:
            lines.append(r"\midrule")
    lines += [r"\bottomrule", r"\end{tabular}", r"\end{table}", ""]
    return "\n".join(lines) + "\n"


def para_to_tex(text: str) -> str:
    text = " ".join(text.split())
    if not text.strip():
        return ""
    return inline(text) + "\n\n"


def convert(md_parts: list[str]):
    body_lines: list[str] = []
    appendix_lines: list[str] = []
    abstract_txt = ""
    mode = "body"          # body | skip_header | abstract | skip_refs | appendix
    buf: list[str] = []
    i = 0
    lines: list[str] = []
    for part in md_parts:
        lines += part.split("\n") + ["\x01PART\x01"]

    def flush_buf():
        nonlocal buf
        if buf:
            body_lines.append(para_to_tex(" ".join(buf)))
            buf = []

    out_target = body_lines
    n = len(lines)
    while i < n:
        ln = lines[i]

        if ln == "\x01PART\x01":
            flush_buf(); i += 1; continue

        # ---- part1 header skip ----
        if mode == "skip_header":
            if ln.startswith("---"):
                mode = "pre_abstract"
            elif ln.startswith("**Table") or re.match(r"^## ", ln):
                mode = "body"   # part2 header ends at first real content
            else:
                i += 1; continue
            i += 1; continue

        if ln.startswith("# LASD:"):
            mode = "skip_header"; i += 1; continue

        # ---- abstract ----
        if ln.startswith("## Abstract"):
            mode = "abstract"; i += 1; continue
        if mode == "abstract":
            if ln.startswith("---") or ln.startswith("## 1."):
                mode = "body"
                # fall through to heading handling below
            else:
                if ln.startswith("**Keywords:**"):
                    abstract_txt += "\nKEYWORDS:" + ln[len("**Keywords:**"):].strip()
                elif ln.strip():
                    abstract_txt += (" " if abstract_txt and not abstract_txt.endswith("KEYWORDS:") else "")
                    abstract_txt += ln.strip()
                i += 1; continue

        # ---- skip references section ----
        if re.match(r"^## 15\. References", ln):
            mode = "skip_refs"; i += 1; continue
        if mode == "skip_refs":
            if re.match(r"^## 16\. Appendix", ln):
                mode = "appendix"
                out_target = appendix_lines
                # fall through
            else:
                i += 1; continue

        # ---- headings ----
        m = re.match(r"^(#{2,3}) (\d+(?:\.\d+)?|[A-Z])\.?\s*(.*)$", ln)
        if m:
            flush_buf()
            hashes, num, title = m.group(1), m.group(2), m.group(3).strip()
            cmd = "section" if len(hashes) == 2 else "subsection"
            out_target.append(f"\\{cmd}{{{inline(title)}}}")
            out_target.append(f"\\label{{sec:{num}}}\n")
            i += 1; continue
        if ln.startswith("# "):   # top title — skip
            i += 1; continue

        # ---- table caption + table ----
        m = re.match(r"^\*\*Table ([A-Za-z0-9.]+) — (.*)$", ln)
        if m:
            flush_buf()
            tnum, cap = m.group(1), m.group(2)
            # caption may wrap to a second line ending with **
            while not cap.rstrip().endswith("**") and i + 1 < n:
                i += 1
                cap += " " + lines[i].strip()
            cap = cap.rstrip()[:-2].rstrip() if cap.rstrip().endswith("**") else cap
            # collect table rows (caption and table may be blank-separated)
            i += 1
            while i < n and not lines[i].strip():
                i += 1
            rows = []
            while i < n and lines[i].startswith("|"):
                rows.append(lines[i]); i += 1
            if rows:
                out_target.append(
                    md_table_to_tex(rows, inline(cap), f"tab:{tnum}"))
            else:
                out_target.append(
                    f"\\begin{{table}}[t]\n\\centering\n"
                    f"\\caption{{{inline(cap)}}}\n\\label{{tab:{tnum}}}\n"
                    "\\end{table}\n")
                print(f"WARN: table {tnum} had no rows")
            continue

        # ---- image ----
        m = re.match(r"^!\[Figure (\d+) — ([^\]]+)\]\(([^)]+)\)\s*$", ln)
        if m:
            flush_buf()
            fnum, cap, path = m.group(1), m.group(2), m.group(3)
            out_target.append(
                "\\begin{figure}[t]\n\\centering\n"
                f"\\includegraphics[width=.88\\linewidth]{{{path}}}\n"
                f"\\caption{{{inline(cap)}}}\n\\label{{fig:{fnum}}}\n"
                "\\end{figure}\n")
            i += 1; continue

        # ---- horizontal rule / empty ----
        if ln.startswith("---"):
            flush_buf(); i += 1; continue
        if not ln.strip():
            flush_buf(); i += 1; continue

        # ---- lists (blank lines allowed between items) ----
        if re.match(r"^[-*] ", ln) or re.match(r"^\d+\. ", ln):
            flush_buf()
            numbered = bool(re.match(r"^\d+\. ", ln))
            pat = r"^\d+\. " if numbered else r"^[-*] "
            items = []
            while i < n:
                if re.match(pat, lines[i]):
                    item = (re.sub(r"^\d+\. ", "", lines[i])
                            if numbered else lines[i][2:])
                    item = item.strip()
                    i += 1
                    while i < n and lines[i].startswith(
                            "   " if numbered else "  ") and lines[i].strip() \
                            and not re.match(pat, lines[i]):
                        item += " " + lines[i].strip(); i += 1
                    items.append(item)
                elif not lines[i].strip():
                    # blank: continue only if another item follows
                    j = i + 1
                    while j < n and not lines[j].strip():
                        j += 1
                    if j < n and re.match(pat, lines[j]):
                        i = j
                        continue
                    break
                else:
                    break
            env = "enumerate" if numbered else "itemize"
            out_target.append(f"\\begin{{{env}}}\n" +
                              "".join(f"\\item {inline(it)}\n" for it in items) +
                              f"\\end{{{env}}}\n")
            continue

        # ---- paragraph accumulation ----
        buf.append(ln.strip())
        i += 1

    flush_buf()

    # §3 mathematical formulation splice
    body = "".join(body_lines)
    body = re.sub(
        r"\\textbf\{Mathematical formulation\.\}.*?(?=\\section\{|\\subsection\{)",
        lambda _m: MATHBLOCK + "\n\n", body, count=1, flags=re.S)
    # roadmap fix: references section has no \section in tex
    body = body.replace(
        "\\S\\ref{sec:15} references;", "the references;")
    # run abstract text through the inline converter (citations, unicode)
    if abstract_txt:
        ab_body, _, ab_kw = abstract_txt.partition("KEYWORDS:")
        abstract_txt = inline(ab_body.strip())
        if ab_kw.strip():
            abstract_txt += "\nKEYWORDS:" + ab_kw.strip()
    return body, "".join(appendix_lines), abstract_txt


def main():
    p1 = open(P1).read()
    p2 = open(P2).read()
    # stop part1 at the abstract end marker handled inside; part1 contains
    # sections 1-4 + roadmap; part2 contains 5-16
    body, appx, abstract = convert([p1, p2])
    os.makedirs(os.path.dirname(OUT_BODY), exist_ok=True)
    open(OUT_BODY, "w").write(body)
    open(OUT_APPX, "w").write(appx)
    open(OUT_ABS, "w").write(abstract.strip() + "\n")
    print(f"body.tex {len(body)}B, appendix.tex {len(appx)}B, abstract {len(abstract)}B")
    # sanity: no leftover markdown table pipes or images
    for name, txt in [("body", body), ("appendix", appx)]:
        assert "![Figure" not in txt, name
        assert not re.search(r"^\|", txt, re.M), name + " table leak"
        assert "§" not in txt, name + " section-sign leak"
        assert not re.search(r"\*\*", txt), name + " bold leak"
    print("sanity OK")


if __name__ == "__main__":
    main()
