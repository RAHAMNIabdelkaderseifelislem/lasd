import sys, re
txt = open(sys.argv[1]).read()
pages = re.split(r"\n=====PAGE (\d+)=====\n", txt)
# pages = ['', '1', text1, '2', text2, ...]
pg = {int(pages[i]): pages[i+1] for i in range(1, len(pages), 2)}
for pat in sys.argv[2:]:
    hits = []
    for n, t in pg.items():
        flat = re.sub(r"\s+", " ", t)
        for m in re.finditer(re.escape(pat), flat):
            hits.append((n, flat[max(0, m.start()-60): m.end()+60]))
    print(f"## {pat!r}: {len(hits)} hit(s)")
    for n, s in hits[:6]:
        print(f"   p{n}: ...{s}...")
