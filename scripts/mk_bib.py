#!/usr/bin/env python3
"""Build latex/references.bib from references/reference_audit.json (41 refs).

Entry keys are ref1..ref41, matching the bracketed citation numbers in the
manuscript. Source strings are the APA-style `ref` fields produced by the
reference audit (Rule 2: no invented metadata — only audited strings).
"""
from __future__ import annotations
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUDIT = os.path.join(ROOT, "references", "reference_audit.json")
OUT = os.path.join(ROOT, "latex", "references.bib")

VENUE_HINTS_INPROCEEDINGS = (
    "proceedings of", "proc.", "conference", "findings", "workshop",
    "emnlp", "acl", "neurips", "icml", "iclr", "aaai", "ijcai", "aistats",
    "international conference", "workshop on",
)


def split_authors_year(rest: str):
    m = re.match(r"^(.*?)\s*\((\d{4})[^)]*\)\.\s+(.*)$", rest)
    if not m:
        return None, None, rest
    return m.group(1).strip().rstrip("."), m.group(2), m.group(3)


def split_title_venue(body: str):
    # title ends at first ". " (APA sentence-case titles rarely contain ". ")
    idx = body.find(". ")
    if idx == -1:
        return body.rstrip("."), ""
    title = body[:idx].rstrip(".")
    venue = body[idx + 2:]
    return title, venue


def apa_authors_to_biblatex(authors: str) -> str:
    """'Liu, S., Liu, Y., ..., & He, Z.' -> 'Liu, S. and Liu, Y. and ... and He, Z.'"""
    authors = authors.replace("\\&", "&").strip().rstrip(".")
    toks = [t.strip() for t in authors.split(",") if t.strip()]
    # group into (surname, initials) pairs
    pairs = []
    i = 0
    while i + 1 < len(toks):
        sur = toks[i].strip()
        ini = toks[i + 1].strip()
        for pre in ("& ", "and ", "And "):
            if sur.startswith(pre):
                sur = sur[len(pre):]
        pairs.append((sur, ini))
        i += 2
    if i < len(toks):
        rest = toks[i].strip().lower().lstrip("&").strip()
        if rest in ("et al", "et al."):
            pairs.append(("others", ""))
        else:
            # odd token: treat whole remainder as a bare surname
            pairs.append((toks[i].strip(), ""))
    out = []
    for j, (sur, ini) in enumerate(pairs):
        if sur == "others":
            out.append("others")
            continue
        name = f"{sur}, {ini}" if ini else sur
        out.append(name)
    return " and ".join(out)


def clean(s: str) -> str:
    s = s.replace("\\u2013", "\u2013").replace("\\u2014", "\u2014")
    # strip enclosing braces used by APA italics markers if any
    return s.strip()


def bib_escape(s: str) -> str:
    # protect & % # _ for bibtex/biblatex (titles rarely contain them)
    return (s.replace("&", r"\&").replace("%", r"\%")
             .replace("#", r"\#").replace("_", r"\_"))


def make_entry(n: int, rec: dict) -> str:
    ref = clean(rec.get("ref", ""))
    checks = rec.get("checks", []) or []
    # prefer clean title/year from checks when present
    ctitle = next((c.get("title") for c in checks
                   if c.get("ok") and c.get("title")), None)
    cyear = next((c.get("year") for c in checks
                  if c.get("ok") and c.get("year")), None)
    cdoi = next((c.get("id") for c in checks
                 if c.get("ok") and c.get("kind") == "doi"
                 and c.get("id", "").startswith("10.")), None)

    authors, year, body = split_authors_year(ref)
    if authors is None:
        # fallback: use checks title/year, keep whole ref as note
        authors, year, body = "Unknown", str(cyear or ""), ref
    title, venue = split_title_venue(body)
    if ctitle:
        title = ctitle
    if cyear:
        year = str(cyear)
    # DOI / arXiv extraction
    doi = cdoi
    m = re.search(r"https://doi\.org/(10\.[^\s,;]+)", ref)
    if m:
        doi = m.group(1).rstrip(".")
    arx = re.search(r"arXiv:(\d{4}\.\d{4,5})", ref)
    url = None
    mu = re.search(r"(https?://[^\s,;]+)", ref)
    if mu and "doi.org" not in mu.group(1):
        url = mu.group(1).rstrip(".")

    key = f"ref{n}"
    entries = []
    vlow = venue.lower()
    is_proceedings = any(h in vlow for h in VENUE_HINTS_INPROCEEDINGS)
    is_arxiv = arx is not None or "arxiv" in vlow or "arxiv" in ref.lower()

    authors = apa_authors_to_biblatex(authors)
    fields = [f"    author    = {{{bib_escape(authors)}}}",
              f"    title     = {{{bib_escape(title)}}}",
              f"    year      = {{{year}}}"]
    if is_arxiv and not is_proceedings:
        etype = "misc"
        if arx:
            fields.append(f"    eprint    = {{{arx.group(1)}}}")
            fields.append("    archivePrefix = {arXiv}")
        if url:
            fields.append(f"    url       = {{{url}}}")
        fields.append("    note      = {arXiv preprint}")
    elif is_proceedings:
        etype = "inproceedings"
        fields.append(f"    booktitle = {{{bib_escape(venue or 'Proceedings')}}}")
        if doi:
            fields.append(f"    doi       = {{{doi}}}")
        if url:
            fields.append(f"    url       = {{{url}}}")
    else:
        etype = "article"
        fields.append(f"    journal   = {{{bib_escape(venue or 'Unpublished')}}}")
        if doi:
            fields.append(f"    doi       = {{{doi}}}")
        if url:
            fields.append(f"    url       = {{{url}}}")
        if not venue and not doi and not url:
            etype = "misc"
            fields = [f for f in fields if not f.strip().startswith("journal")]
            fields.append(f"    howpublished = {{{bib_escape(ref)}}}")

    entries.append(f"@{etype}{{{key},")
    entries.append(",\n".join(fields))
    entries.append("}")
    return "\n".join(entries)


def main():
    A = json.load(open(AUDIT))
    parts = ["% LASD manuscript bibliography — generated from",
             "% references/reference_audit.json (41 audited references).",
             "% Keys ref1..ref41 match the bracketed citation numbers.",
             ""]
    for n in range(1, 42):
        rec = A.get(str(n))
        if not rec:
            raise SystemExit(f"missing audit record {n}")
        parts.append(make_entry(n, rec))
        parts.append("")
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w") as f:
        f.write("\n".join(parts))
    print(f"wrote {OUT} (41 entries)")


if __name__ == "__main__":
    main()
