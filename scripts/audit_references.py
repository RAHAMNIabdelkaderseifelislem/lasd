#!/usr/bin/env python3
"""Reference audit: resolve every manuscript reference (DOI / arXiv / URL)
and record machine-checkable metadata. Outputs references/reference_audit.md
and references/reference_audit.json. Exit 1 if any HIGH-risk ref fails.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "docs", "MANUSCRIPT_v3_original_backup.md")

CURL = ["curl", "-sL", "--max-time", "25", "-H", "Accept: application/vnd.citationstyles.csl+json"]


def load_refs():
    text = open(SRC).read()
    idx = text.index("# **References**")
    block = text[idx:]
    refs = {}
    # split on numbered entries "N. "
    parts = re.split(r"\n(?=\d+\. )", block)
    for p in parts:
        m = re.match(r"(\d+)\. (.*)", p.strip(), re.S)
        if m:
            refs[int(m.group(1))] = " ".join(m.group(2).split())
    return refs


def curl_json(url, accept=None):
    cmd = ["curl", "-sL", "--max-time", "25"]
    if accept:
        cmd += ["-H", f"Accept: {accept}"]
    cmd.append(url)
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    return r.returncode, r.stdout


def resolve_doi(doi):
    code, out = curl_json(f"https://doi.org/{doi}",
                          "application/vnd.citationstyles.csl+json")
    if code != 0 or not out.strip().startswith("{"):
        return {"ok": False, "error": (out or "curl fail")[:120]}
    try:
        j = json.loads(out)
    except Exception as ex:
        return {"ok": False, "error": f"json: {ex}"}
    return {"ok": True,
            "title": (j.get("title") or "")[:160],
            "container": (j.get("container-title") or "")[:100],
            "year": (j.get("issued", {}).get("date-parts", [[None]])[0][0]),
            "authors": [f"{a.get('family','')}" for a in (j.get("author") or [])][:6],
            "type": j.get("type")}


def resolve_arxiv(aid):
    code, out = curl_json(f"http://export.arxiv.org/api/query?id_list={aid}")
    if code != 0 or "<entry>" not in out:
        # fallback: abs page
        code2, page = curl_json(f"https://arxiv.org/abs/{aid}", None)
        m = re.search(r"<title>\s*(?:arXiv:[^<]*\s*)?([^<]+)</title>", page)
        if code2 == 0 and m:
            return {"ok": True, "title": m.group(1)[:160], "source": "abs-page"}
        return {"ok": False, "error": "arxiv api/abs failed"}
    t = re.search(r"<entry>.*?<title>(.*?)</title>", out, re.S)
    pub = re.search(r"<published>(\d{4})", out)
    return {"ok": True,
            "title": " ".join((t.group(1) if t else "").split())[:160],
            "year": int(pub.group(1)) if pub else None,
            "source": "arxiv-api"}


def resolve_arxiv_title(title):
    import urllib.parse
    q = urllib.parse.quote(f'ti:"{title.strip().rstrip(chr(46))}"')
    out = ""
    for attempt in range(3):
        time.sleep(4.5)  # arXiv rate limit: >=3s between requests
        code, out = curl_json(
            f"http://export.arxiv.org/api/query?search_query={q}&max_results=3")
        if code == 0 and "Rate exceeded" not in out:
            break
    if "Rate exceeded" in out:
        return {"ok": False, "error": "arxiv rate limited (rerun)"}
    if "<entry>" not in out:
        return {"ok": False, "error": "no arXiv match (verify by venue/search)",
                "note": "not found on arXiv by title"}
    entries = re.findall(r"<entry>.*?<title>(.*?)</title>.*?<published>(\d{4})", out, re.S)
    if not entries:
        return {"ok": False, "error": "no arXiv match"}
    t, y = entries[0]
    t = " ".join(t.split())
    # fuzzy: require significant overlap
    tl = title.lower().strip()
    ok = tl[:40] in t.lower() or t.lower()[:40] in tl
    return {"ok": ok, "title": t[:160], "year": int(y),
            "note": None if ok else "title mismatch - review manually"}


def main():
    refs = load_refs()
    retry = "--retry-failed" in sys.argv
    prev = {}
    if retry:
        jp = os.path.join(ROOT, "references", "reference_audit.json")
        if os.path.exists(jp):
            prev = json.load(open(jp))
    print(f"loaded {len(refs)} references" + (" (retry-failed)" if retry else ""))
    results = {}
    for n in sorted(refs):
        entry = refs[n]
        dois = re.findall(r"https://doi\.org/([^\s,]+)", entry)
        arx = re.findall(r"arXiv:(\d{4}\.\d{4,5})", entry)
        rec = {"ref": entry[:400], "checks": []}
        pc = (prev.get(str(n)) or {}).get("checks") or []
        if retry and pc and pc[0].get("ok") is not False:
            results[n] = prev[str(n)]
            continue
        if retry and pc and pc[0].get("kind") in ("doi", "arxiv", "url"):
            results[n] = prev[str(n)]  # don't re-hit DOI/arXiv id endpoints
            continue
        if dois:
            time.sleep(0.4)
            res = resolve_doi(dois[0].rstrip("."))
            rec["checks"].append({"kind": "doi", "id": dois[0], **res})
        elif arx:
            time.sleep(0.4)
            res = resolve_arxiv(arx[0])
            rec["checks"].append({"kind": "arxiv", "id": arx[0], **res})
        elif "researchgate.net" in entry:
            rec["checks"].append({"kind": "url", "id": "researchgate",
                                  "ok": None, "note": "verified manually in session"})
        else:
            # title search on arXiv API (most CS refs are on arXiv)
            # title = sentence right after the (year) marker
            m2 = re.search(r"\((?:19|20)\d\d[a-z]?\)\.\s*(.+?)(?:\.\s+[A-Z]|$)", entry)
            title = m2.group(1) if m2 else entry[:60]
            res = resolve_arxiv_title(title)
            rec["checks"].append({"kind": "arxiv-title", "id": title[:70], **res})
        results[n] = rec
        st = rec["checks"][0]
        print(f"[{n:2d}] {st['kind']:7s} ok={st.get('ok')} "
              f"{str(st.get('title') or st.get('error') or st.get('note') or '')[:90]}")

    with open(os.path.join(ROOT, "references", "reference_audit.json"), "w") as f:
        json.dump(results, f, indent=1, sort_keys=True)

    # markdown report
    lines = ["# Reference Audit (auto-resolved)",
             f"Source: MANUSCRIPT_v3_original_backup.md references section.",
             f"Resolved: {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}",
             "", "| # | kind | id | status | resolved title / note |",
             "|---|---|---|---|---|"]
    fails = []
    for n in sorted(results):
        c = results[n]["checks"][0]
        status = {True: "OK", False: "FAIL", None: "MANUAL"}[c.get("ok")]
        if c.get("ok") is False:
            fails.append(n)
        detail = (c.get("title") or c.get("note") or c.get("error") or "")[:120]
        detail = detail.replace("|", "/")
        lines.append(f"| {n} | {c['kind']} | {c.get('id','')} | {status} | {detail} |")
    lines += ["", f"FAILURES: {fails if fails else 'none'}",
              "", "## Full records", "```json",
              json.dumps(results, indent=1, sort_keys=True), "```"]
    with open(os.path.join(ROOT, "references", "reference_audit.md"), "w") as f:
        f.write("\n".join(lines))
    print("wrote references/reference_audit.{md,json}")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
