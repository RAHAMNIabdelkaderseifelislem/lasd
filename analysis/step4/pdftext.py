"""Extract per-page text from a PDF into a single file with page markers (read-only)."""
import sys
from pypdf import PdfReader
pdf, out = sys.argv[1], sys.argv[2]
r = PdfReader(pdf)
with open(out, "w") as f:
    for i, p in enumerate(r.pages, 1):
        f.write(f"\n=====PAGE {i}=====\n")
        f.write(p.extract_text() or "")
print("pages", len(r.pages))
