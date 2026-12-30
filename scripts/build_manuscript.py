#!/usr/bin/env python3
"""Build LASD_MANUSCRIPT_v5.docx and .pdf from the markdown draft parts.

Usage:
  python3 scripts/build_manuscript.py            # docx + pdf
  python3 scripts/build_manuscript.py --docx     # docx only
  python3 scripts/build_manuscript.py --pdf      # pdf only

Sources (in order):
  docs/manuscript_v4_draft.md
  docs/manuscript_v4_draft_part2.md
  docs/MANUSCRIPT_v3_original_backup.md  (references section extracted)

Output: LASD_MANUSCRIPT_v5.docx / .pdf in project root.
PDF: markdown -> styled HTML -> chromium headless print-to-pdf.
"""
from __future__ import annotations

import argparse
import html
import os
import re
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCX_OUT = os.path.join(ROOT, "LASD_MANUSCRIPT_v5.docx")
PDF_OUT = os.path.join(ROOT, "LASD_MANUSCRIPT_v5.pdf")
SOURCES = [
    os.path.join(ROOT, "docs", "manuscript_v4_draft.md"),
    os.path.join(ROOT, "docs", "manuscript_v4_draft_part2.md"),
]
V3_BACKUP = os.path.join(ROOT, "docs", "MANUSCRIPT_v3_original_backup.md")

# ---------------------------------------------------------------- markdown --

def load_markdown() -> str:
    parts = []
    for p in SOURCES:
        if not os.path.exists(p):
            raise SystemExit(f"missing source: {p}")
        parts.append(open(p).read())
    md = "\n\n".join(parts)
    # pull the audited 41-reference list from the v3 backup (Rule 5:
    # original untouched; we only read it)
    if os.path.exists(V3_BACKUP):
        v3 = open(V3_BACKUP).read()
        m = re.search(r"(^## 18\. References\s*\n)(.*?)(?=^## 19\.)",
                      md, flags=re.M | re.S)
        m3 = re.search(r"# \*\*References\*\*\s*\n+(.*)$", v3, re.S)
        if m and m3:
            md = md[: m.end(2)] + m3.group(1).strip() + "\n\n" + md[m.end(2):]
    # part headers that would duplicate in a merged doc
    md = re.sub(r"^# LASD v4 manuscript — part 2 of 2.*$", "", md, flags=re.M)
    md = re.sub(r"^\(Part 1 = `manuscript_v4_draft\.md`.*?\)\n", "", md,
                flags=re.S | re.M)
    return md.strip() + "\n"


def md_blocks(md: str):
    """Yield (kind, payload) blocks: h1..h4, p, bullet, numbered, table,
    hr, image-placeholder, code."""
    lines = md.split("\n")
    i, n = 0, len(lines)
    while i < n:
        ln = lines[i]
        if not ln.strip():
            i += 1
            continue
        if ln.startswith("|") and i + 1 < n and re.match(r"^\|[\s:|-]+\|$", lines[i + 1].strip()):
            rows = []
            while i < n and lines[i].startswith("|"):
                rows.append(lines[i])
                i += 1
            yield ("table", rows)
            continue
        m = re.match(r"^(#{1,4})\s+(.*)$", ln)
        if m:
            yield (f"h{len(m.group(1))}", m.group(2).strip())
            i += 1
            continue
        if ln.startswith("---"):
            yield ("hr", None)
            i += 1
            continue
        if re.match(r"^[-*]\s+", ln):
            items = []
            while i < n and re.match(r"^[-*]\s+", lines[i]):
                items.append(re.sub(r"^[-*]\s+", "", lines[i]))
                i += 1
            yield ("ul", items)
            continue
        if re.match(r"^\d+\.\s+", ln):
            items = []
            while i < n and re.match(r"^\d+\.\s+", lines[i]):
                items.append(re.sub(r"^\d+\.\s+", "", lines[i]))
                i += 1
            yield ("ol", items)
            continue
        m = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)\s*$", ln)
        if m:
            yield ("image", (m.group(1), m.group(2)))
            i += 1
            continue
        buf = []
        while i < n and lines[i].strip() and not re.match(
                r"^(#|\||[-*]\s|\d+\.\s|---)", lines[i]):
            if re.match(r"^!\[([^\]]*)\]\(([^)]+)\)\s*$", lines[i]):
                break
            buf.append(lines[i])
            i += 1
        yield ("p", " ".join(x.strip() for x in buf))


INLINE = re.compile(r"(\*\*.+?\*\*|\*[^*]+?\*|`[^`]+?`)")


def runs(text: str):
    """Yield (style, chunk) with styles: '', 'b', 'i', 'code'."""
    pos = 0
    for m in INLINE.finditer(text):
        if m.start() > pos:
            yield ("", text[pos:m.start()])
        tok = m.group(0)
        if tok.startswith("**"):
            yield ("b", tok[2:-2])
        elif tok.startswith("`"):
            yield ("code", tok[1:-1])
        else:
            yield ("i", tok[1:-1])
        pos = m.end()
    if pos < len(text):
        yield ("", text[pos:])


# -------------------------------------------------------------------- docx --

def build_docx(md: str) -> None:
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml.ns import qn
    from docx.shared import Pt, RGBColor

    doc = Document()
    # base style
    style = doc.styles["Normal"]
    style.font.name = "Times New Roman"
    style.font.size = Pt(11)
    style.paragraph_format.space_after = Pt(6)
    style.paragraph_format.line_spacing = 1.15

    def add_runs(par, text):
        for kind, chunk in runs(text):
            if not chunk:
                continue
            r = par.add_run(chunk)
            if kind == "b":
                r.bold = True
            elif kind == "i":
                r.italic = True
            elif kind == "code":
                r.font.name = "Consolas"
                r.font.size = Pt(9.5)
                r.font.color.rgb = RGBColor(0x99, 0x33, 0x33)

    for kind, payload in md_blocks(md):
        if re.fullmatch(r"h[1-4]", kind):
            lvl = int(kind[1])
            par = doc.add_heading("", level=min(lvl, 4))
            add_runs(par, payload)
            for r in par.runs:
                r.font.color.rgb = RGBColor(0, 0, 0)
        elif kind == "p":
            if payload.startswith("<!--") or payload.startswith("RESULTS-PENDING"):
                par = doc.add_paragraph()
                run = par.add_run(payload)
                run.italic = True
                run.font.color.rgb = RGBColor(0x99, 0x33, 0x33)
                continue
            par = doc.add_paragraph()
            par.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            add_runs(par, payload)
        elif kind == "ul":
            for it in payload:
                par = doc.add_paragraph(style="List Bullet")
                add_runs(par, it)
        elif kind == "ol":
            for it in payload:
                par = doc.add_paragraph(style="List Number")
                add_runs(par, it)
        elif kind == "image":
            alt, src = payload
            path = src if os.path.isabs(src) else os.path.join(ROOT, src)
            par = doc.add_paragraph()
            par.alignment = WD_ALIGN_PARAGRAPH.CENTER
            if os.path.exists(path):
                par.add_run().add_picture(path, width=Pt(450))
            else:
                r = par.add_run(f"[missing image: {src}]")
                r.italic = True; r.font.color.rgb = RGBColor(0x99, 0x33, 0x33)
            cap = doc.add_paragraph()
            cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
            rc = cap.add_run(alt)
            rc.italic = True; rc.font.size = Pt(9.5)
            rc.font.color.rgb = RGBColor(0x33, 0x33, 0x33)
        elif kind == "table":
            rows = payload
            body = [r for r in rows if not re.match(r"^\|[\s:|-]+\|$", r.strip())]
            ncols = max(len([c for c in r.split("|")[1:-1]]) for r in body)
            table = doc.add_table(rows=0, cols=ncols)
            table.style = "Table Grid"
            for ri, row in enumerate(body):
                cells = [c.strip() for c in row.split("|")[1:-1]]
                drow = table.add_row()
                for ci in range(ncols):
                    text = cells[ci] if ci < len(cells) else ""
                    par = drow.cells[ci].paragraphs[0]
                    add_runs(par, text)
                    if ri == 0:
                        for r in par.runs:
                            r.bold = True
            doc.add_paragraph()
        elif kind == "hr":
            p = doc.add_paragraph()
            pPr = p._p.get_or_add_pPr()
            from docx.oxml import OxmlElement
            pbdr = OxmlElement("w:pBdr")
            bottom = OxmlElement("w:bottom")
            bottom.set(qn("w:val"), "single")
            bottom.set(qn("w:sz"), "6")
            bottom.set(qn("w:color"), "888888")
            pbdr.append(bottom)
            pPr.append(pbdr)

    doc.save(DOCX_OUT)
    print(f"wrote {DOCX_OUT}")


# --------------------------------------------------------------------- pdf --

def md_to_html(md: str) -> str:
    esc = html.escape
    out = []
    for kind, payload in md_blocks(md):
        if re.fullmatch(r"h[1-4]", kind):
            lvl = int(kind[1])
            out.append(f"<h{lvl}>{inline_html(payload)}</h{lvl}>")
        elif kind == "p":
            cls = ' class="pending"' if "RESULTS-PENDING" in payload else ""
            out.append(f"<p{cls}>{inline_html(payload)}</p>")
        elif kind == "ul":
            out.append("<ul>" + "".join(
                f"<li>{inline_html(i)}</li>" for i in payload) + "</ul>")
        elif kind == "ol":
            out.append("<ol>" + "".join(
                f"<li>{inline_html(i)}</li>" for i in payload) + "</ol>")
        elif kind == "image":
            alt, src = payload
            out.append(f'<figure><img src="../{src}" alt="{alt}"/>'
                       f'<figcaption>{alt}</figcaption></figure>')
        elif kind == "table":
            rows = payload
            body = [r for r in rows if not re.match(r"^\|[\s:|-]+\|$", r.strip())]
            trs = []
            for ri, row in enumerate(body):
                cells = [c.strip() for c in row.split("|")[1:-1]]
                tag = "th" if ri == 0 else "td"
                trs.append("<tr>" + "".join(
                    f"<{tag}>{inline_html(c)}</{tag}>" for c in cells) + "</tr>")
            out.append("<table>" + "".join(trs) + "</table>")
        elif kind == "hr":
            out.append("<hr>")
    body = "\n".join(out)
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8">
<title>LASD Manuscript v5</title><style>
body {{ font-family: Georgia, 'Times New Roman', serif; font-size: 11.5pt;
  line-height: 1.5; margin: 2.2cm 2.4cm; color: #111; }}
h1 {{ font-size: 19pt; margin-top: 1.4em; page-break-after: avoid; }}
h2 {{ font-size: 14.5pt; margin-top: 1.6em; border-bottom: 1px solid #ccc;
  padding-bottom: 3px; page-break-after: avoid; }}
h3 {{ font-size: 12.5pt; margin-top: 1.2em; page-break-after: avoid; }}
p {{ text-align: justify; margin: 0.5em 0; }}
img {{ max-width: 100%; height: auto; display: block; margin: 0.6em auto; }}
figure {{ margin: 1em 0; page-break-inside: avoid; }}
figcaption {{ font-size: 9.5pt; text-align: left; }}
table {{ border-collapse: collapse; width: 100%; font-size: 9.5pt;
  margin: 1em 0; page-break-inside: avoid; }}
th, td {{ border: 1px solid #999; padding: 4px 6px; text-align: left;
  vertical-align: top; }}
th {{ background: #f0f0f0; }}
.pending {{ color: #993333; font-style: italic; }}
code {{ font-family: Consolas, monospace; font-size: 9.5pt;
  color: #993333; }}
hr {{ border: none; border-top: 1px solid #888; margin: 1.6em 0; }}
ul, ol {{ margin: 0.4em 0 0.8em 1.4em; }}
li {{ margin: 0.2em 0; text-align: justify; }}
@page {{ size: A4; }}
</style></head><body>
{body}
</body></html>"""


def inline_html(text: str) -> str:
    text = html.escape(text, quote=False)
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"(?<!\*)\*([^*]+?)\*(?!\*)", r"<i>\1</i>", text)
    text = re.sub(r"`(.+?)`", r"<code>\1</code>", text)
    return text


def build_pdf(md: str) -> None:
    html_path = os.path.join(ROOT, "docs", "_manuscript_v4.html")
    with open(html_path, "w") as f:
        f.write(md_to_html(md))
    chrome = shutil.which("chromium") or shutil.which("chromium-browser") \
        or shutil.which("google-chrome") or shutil.which("chrome")
    if not chrome:
        # playwright bundled chromium
        try:
            from playwright.sync_api import sync_playwright
            with sync_playwright() as pw:
                b = pw.chromium.launch()
                pg = b.new_page()
                pg.goto(f"file://{html_path}")
                pg.pdf(path=PDF_OUT, format="A4", print_background=True)
                b.close()
            print(f"wrote {PDF_OUT} (playwright)")
            return
        except Exception as e:  # noqa: BLE001
            raise SystemExit(f"no chromium for PDF: {e}")
    subprocess.run(
        [chrome, "--headless=new", "--disable-gpu", "--no-sandbox",
         "--no-pdf-header-footer", f"--print-to-pdf={PDF_OUT}",
         f"file://{html_path}"],
        check=True, capture_output=True, timeout=120,
    )
    print(f"wrote {PDF_OUT} ({chrome})")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--docx", action="store_true")
    ap.add_argument("--pdf", action="store_true")
    args = ap.parse_args()
    only = args.docx or args.pdf
    md = load_markdown()
    if "RESULTS-PENDING" in md:
        print(f"WARNING: {md.count('RESULTS-PENDING')} RESULTS-PENDING "
              "blocks still present", file=sys.stderr)
    if not only or args.docx:
        build_docx(md)
    if not only or args.pdf:
        build_pdf(md)


if __name__ == "__main__":
    main()
