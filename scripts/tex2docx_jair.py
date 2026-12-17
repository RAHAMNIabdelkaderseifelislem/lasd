#!/usr/bin/env python3
"""Build LASD_MANUSCRIPT_v4_JAIR.docx — a Word rendering of the JAIR
LaTeX package (latex/main.tex + body.tex + appendix.tex), same text,
same structure, author-year citations, JAIR-style title page.

Pipeline:
  1. flatten main.tex + body.tex + appendix.tex
  2. resolve \\S\\ref / Table~\\ref / Figure~\\ref to literal numbers
  3. pandoc (latex -> docx) with citeproc + custom ACM-author-date CSL
     (bibliography from latex/references.bib)
  4. python-docx post-pass: JAIR title page (title/authors/affiliations/
     emails/abstract/keywords from the filled draft — identical text),
     appendix subsection numbering to match the PDF (A.1..A.4),
     cosmetic citation fix, serif fonts.
Usage:  python3 scripts/tex2docx_jair.py
"""
from __future__ import annotations

import os
import re
import shutil
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LATEX = os.path.join(ROOT, "latex")
MD = os.path.join(ROOT, "docs", "manuscript_v4_draft.md")
OUT = os.path.join(ROOT, "LASD_MANUSCRIPT_v4_JAIR.docx")

CSL = r"""<?xml version="1.0" encoding="utf-8"?>
<style xmlns="http://purl.org/net/xbiblio/csl" class="in-text" version="1.0"
       demote-non-dropping-particle="sort-only">
  <info>
    <title>JAIR-like author-date (ACM)</title>
    <id>http://example.org/jair-like</id>
    <link href="http://example.org/jair-like" rel="self"/>
    <category citation-format="author-date"/>
    <category field="generic-base"/>
    <updated>2026-12-17T00:00:00+00:00</updated>
    <rights license="http://creativecommons.org/licenses/by-sa/3.0/">CC BY-SA 3.0</rights>
  </info>
  <citation et-al-min="3" et-al-use-first="1" disambiguate-add-year-suffix="false">
    <layout prefix="(" suffix=")" delimiter="; ">
      <group delimiter=", ">
        <names variable="author">
          <name form="short" and="text" delimiter=", "/>
          <substitute>
            <names variable="editor"><name form="short" and="text"/></names>
            <text variable="title"/>
          </substitute>
        </names>
        <date variable="issued"><date-part name="year"/></date>
      </group>
    </layout>
  </citation>
  <bibliography hanging-indent="true" entry-spacing="0">
    <layout>
      <group delimiter=" ">
        <names variable="author">
          <name and="text" delimiter=", " initialize="true" initialize-with=". "/>
          <substitute>
            <names variable="editor"><name and="text" initialize="true" initialize-with=". "/></names>
          </substitute>
        </names>
        <date variable="issued" prefix="(" suffix=").">
          <date-part name="year"/>
        </date>
      </group>
      <group prefix=" " delimiter=". ">
        <text variable="title" text-case="capitalize-first"/>
        <group delimiter=", ">
          <text variable="container-title" font-style="italic"/>
          <text variable="volume"/>
          <text variable="page"/>
        </group>
        <text variable="publisher"/>
      </group>
    </layout>
  </bibliography>
</style>
"""


def title_block_from_md():
    """Extract title / authors / abstract / keywords from the filled md
    (identical text to the JAIR PDF's hand-transcribed blocks)."""
    lines = open(MD, encoding="utf-8").read().splitlines()
    title = lines[0].lstrip("# ").strip()
    # authors paragraph: from '**Authors:**' to the '---' rule
    authors_raw = []
    i = 1
    while i < len(lines) and not lines[i].startswith("---"):
        if lines[i].startswith("**Authors:") or authors_raw:
            authors_raw.append(lines[i])
        i += 1
    authors = " ".join(authors_raw).strip()
    authors = authors.replace("**Authors:**", "").strip()
    # abstract: after '## Abstract' until '**Keywords:**'
    abst = []
    j = i + 1
    in_abs = False
    keywords = ""
    while j < len(lines):
        if lines[j].startswith("## Abstract"):
            in_abs = True
            j += 1
            continue
        if lines[j].startswith("**Keywords:**"):
            keywords = lines[j][len("**Keywords:**"):].strip()
            break
        if in_abs and lines[j].strip():
            abst.append(lines[j].strip())
        j += 1
    abstract = " ".join(abst)
    return title, authors, abstract, keywords


def flatten():
    main = open(os.path.join(LATEX, "main.tex"), encoding="utf-8").read()
    body = open(os.path.join(LATEX, "body.tex"), encoding="utf-8").read()
    appx = open(os.path.join(LATEX, "appendix.tex"), encoding="utf-8").read()
    tex = main.replace(r"\input{body.tex}", body)
    tex = tex.replace(r"\input{appendix.tex}", appx)
    # literal cross-references (pandoc cannot resolve \ref)
    tex = re.sub(r"\\S\\ref\{sec:([\d.]+)\}", r"§\1", tex)
    tex = re.sub(r"\\S\\ref\{sec:([A-Z])\}", r"§\1", tex)
    tex = re.sub(
        r"Tables~\\ref\{tab:([A-Za-z0-9.]+)\} and~\\ref\{tab:([A-Za-z0-9.]+)\}",
        r"Tables \1 and \2", tex)
    tex = re.sub(r"Table~\\ref\{tab:([A-Za-z0-9.]+)\}", r"Table \1", tex)
    tex = re.sub(r"Figures~\\ref\{fig:(\d+)\}–\\ref\{fig:(\d+)\}",
                 r"Figures \1–\2", tex)
    tex = re.sub(r"Figure~\\ref\{fig:(\d+)\}", r"Figure \1", tex)
    tex = re.sub(r"\\ref\{tab:([A-Za-z0-9.]+)\}", r"Table \1", tex)
    tex = re.sub(r"\\ref\{fig:(\d+)\}", r"Figure \1", tex)
    tex = re.sub(r"\\ref\{sec:([\d.A-Z]+)\}", r"§\1", tex)
    tex = tex.replace(r"\ref{", r"REF{")  # any leftover -> visible flag
    leftovers = re.findall(r"REF\{[^}]*\}", tex)
    if leftovers:
        print("WARN unresolved refs:", set(leftovers))
    return tex


def pandoc_docx(tex_path):
    import pypandoc
    csl_path = os.path.join(LATEX, "_jair.csl")
    with open(csl_path, "w", encoding="utf-8") as f:
        f.write(CSL)
    tmp_out = os.path.join(LATEX, "_jair_raw.docx")
    if os.path.exists(tmp_out):
        os.remove(tmp_out)
    pypandoc.convert_file(
        tex_path, "docx", format="latex",
        extra_args=["--citeproc",
                    "--bibliography=" + os.path.abspath(
                        os.path.join(LATEX, "references.bib")),
                    "--csl=" + csl_path,
                    "--resource-path=" + LATEX],
        outputfile=tmp_out)
    return tmp_out


def postprocess(raw_path):
    from docx import Document
    from docx.shared import Pt, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml.ns import qn

    doc = Document(raw_path)
    _title, _authors_md, _abstract, keywords = title_block_from_md()

    # ---- fix citeproc cosmetic: "et al. ," -> "et al.," -----------
    for p in doc.paragraphs:
        if "et al. ," in p.text:
            for r in p.runs:
                if "et al. ," in r.text:
                    r.text = r.text.replace("et al. ,", "et al.,")

    # ---- affiliations + emails after the last Author paragraph ----
    aff_part = _authors_md.split("*Affiliations:*", 1)
    if len(aff_part) == 2:
        aff_text = ("Affiliations: " + aff_part[1]).replace("*", "").strip()
        authors = [p for p in doc.paragraphs if p.style.name == "Author"]
        anchor = authors[-1] if authors else doc.paragraphs[0]
        ap = doc.add_paragraph()
        run = ap.add_run(aff_text)
        run.font.size = Pt(10)
        ap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        ap.paragraph_format.space_after = Pt(8)
        anchor._p.addnext(ap._p)

    # ---- Keywords right after the Abstract paragraph --------------
    abstracts = [p for p in doc.paragraphs if p.style.name == "Abstract"]
    if abstracts:
        kp = doc.add_paragraph()
        run = kp.add_run("Keywords: " + keywords)
        run.bold = True
        run.font.size = Pt(10.5)
        abstracts[0]._p.addnext(kp._p)

    # ---- References heading + bibliography moved before Appendix --
    # (pandoc/citeproc appends the bibliography at the end; the JAIR
    # PDF order is: ... section 14 -> References -> Appendix -> ...)
    bib = [p for p in doc.paragraphs if p.style.name == "Bibliography"]
    if bib:
        rp = doc.add_paragraph("References", style="Heading 1")
        appx = next((p for p in doc.paragraphs
                     if p.style.name == "Heading 1"
                     and p.text.strip() == "Appendix"), None)
        if appx is not None:
            appx._p.addprevious(rp._p)
            for bp in bib:
                appx._p.addprevious(bp._p)
        else:
            bib[0]._p.addprevious(rp._p)

    # ---- heading numbering to match the LaTeX PDF -----------------
    skip_h2 = {
        "Mathematical formulation",
        "All articles:",
        "Articles containing theoretical contributions:",
        "Articles reporting on computational experiments:",
        "Articles using data sets:",
        "Explanations on any of the answers above (optional):",
    }
    sec = 0
    sub = 0
    in_appendix = False
    appx_sub = 0
    for p in doc.paragraphs:
        st = p.style.name
        if st == "Heading 1":
            t = p.text.strip()
            if t == "Appendix":
                _set_head(p, "A Appendix")
                in_appendix = True
                appx_sub = 0
                continue
            if t == "References":
                continue
            if t.startswith("Reproducibility Checklist"):
                _set_head(p, "B Reproducibility Checklist for JAIR")
                continue
            if in_appendix:
                continue
            sec += 1
            sub = 0
            _set_head(p, f"{sec} {t}")
        elif st == "Heading 2":
            t = p.text.strip()
            if t in skip_h2 or t.startswith("A.") or t.startswith("B."):
                continue
            if in_appendix:
                appx_sub += 1
                _set_head(p, f"A.{appx_sub} {t}")
                continue
            sub += 1
            _set_head(p, f"{sec}.{sub} {t}")

    # ---- caption numbering (same order as \caption in the tex) ---
    flat = open(os.path.join(LATEX, "_jair_flat.tex"),
                encoding="utf-8").read()
    caps = re.findall(
        r"\\caption\{(.*?)\}\s*\\label\{(?:tab|fig):([^}]*)\}",
        flat, re.S)
    cap_styles = {"Table Caption", "Image Caption"}
    doc_caps = [p for p in doc.paragraphs if p.style.name in cap_styles]
    if len(doc_caps) == len(caps):
        for p, (_c, num) in zip(doc_caps, caps):
            kind = "Table" if p.style.name == "Table Caption" else "Figure"
            if p.runs:
                p.runs[0].text = f"{kind} {num}. " + p.runs[0].text
            else:
                p.add_run(f"{kind} {num}. ")
    else:
        print(f"WARN caption mismatch: tex={len(caps)} "
              f"docx={len(doc_caps)} — numbering skipped")

    # ---- serif fonts (JAIR uses Linux Libertine) ------------------
    styles = doc.styles
    for sname in ("Normal", "Body Text", "First Paragraph",
                  "Bibliography", "Abstract"):
        try:
            st = styles[sname]
            st.font.name = "Linux Libertine"
            st.element.rPr.rFonts.set(qn("w:eastAsia"), "Linux Libertine")
        except Exception:
            pass
    for i in range(1, 5):
        try:
            st = styles[f"Heading {i}"]
            st.font.name = "Linux Libertine"
            st.font.color.rgb = RGBColor(0, 0, 0)
        except Exception:
            pass

    doc.save(OUT)
    return OUT


def _set_head(p, text):
    """Replace a heading's text keeping its style/runs."""
    if p.runs:
        p.runs[0].text = text
        for r in p.runs[1:]:
            r.text = ""
    else:
        p.add_run(text)


def audit(path):
    from docx import Document
    doc = Document(path)
    text = "\n".join(p.text for p in doc.paragraphs)
    for t in doc.tables:
        for row in t.rows:
            for cell in row.cells:
                text += "\n" + cell.text
    flat = re.sub(r"\s+", " ", text)
    low = flat.lower()
    ok = True
    checks_present = [
        "LASD: LLM-Guided Adaptive Symbolic Problem Decomposition",
        "AbdElKader Seif El Islem Rahmani",
        "Abstract",
        "Keywords: adaptive decomposition",
        "1 Introduction", "A Appendix", "References",
        "14 Reproducibility checklist",
        "A.1 Algorithms",
        "A.4 Benchmark strata",
        "You are the strategy selector",
        "Table B1", "Table C5", "Table D1",
        "Reproducibility Checklist",
        "(Liu et al., 2025)",
        "Select-Then-Decompose",
        "RAHAMNIabdelkaderseifelislem/lasd",
    ]
    for probe in checks_present:
        c = flat.count(probe)
        if not c:
            ok = False
        print(f"  {probe[:56]!r}: {c}")
    for w in ["results-pending", "pending", "missing image",
              "not yet recorded", "placeholder", "REF{", r"\cite",
              "A.5 Explanations"]:
        c = low.count(w.lower())
        if c:
            ok = False
        print(f"  forbidden {w!r}: {c}")
    # author-year citation coverage: count "(..., YYYY)" patterns
    cites = re.findall(r"\([A-Z][A-Za-zÀ-ſ'’\- ]+(?: et al\.)?, \d{4}[a-z]?\)",
                       flat)
    print(f"  author-year citations: {len(cites)}")
    if len(cites) < 40:
        ok = False
    # reference entries: count '(Year).' after author lists
    refs = re.findall(r"\) \(\d{4}\)\.|\band others? \(\d{4}\)\.|\([A-Z][^)]*\) \(\d{4}\)\.",
                      flat)
    years = re.findall(r"\(\d{4}\)\. ", flat)
    print(f"  bibliography year markers: {len(years)}")
    if len(years) < 41:
        ok = False
    imgs = [r for r in doc.part.rels.values()
            if "image" in r.reltype]
    print(f"  images: {len(imgs)}")
    if len(imgs) < 9:
        ok = False
    print("JAIR DOCX AUDIT:", "PASS" if ok else "FAIL")
    return ok


def main():
    tex = flatten()
    tex_path = os.path.join(LATEX, "_jair_flat.tex")
    with open(tex_path, "w", encoding="utf-8") as f:
        f.write(tex)
    raw = pandoc_docx(tex_path)
    out = postprocess(raw)
    print("wrote", out)
    ok = audit(out)
    # keep intermediates for debugging but out of git noise
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
