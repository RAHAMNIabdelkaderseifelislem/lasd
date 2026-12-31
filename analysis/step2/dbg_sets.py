import sys, collections
sys.path.insert(0, "/home/user/lasd/analysis/step2")
from s1_selection import BM, prescribed, applicable, feats
c = collections.Counter(); ex = {}
for pid, inst in BM.items():
    if inst["family"] != "diff" or pid.split("-")[0] not in ("val","iid","ood"):
        continue
    P = prescribed(inst)
    k = tuple(sorted(P)) if P else ("<empty>",)
    c[k] += 1
    ex.setdefault(k, (inst["goal"], {x: feats(inst).get(x) for x in ["is_sum","is_product","composition","n_terms"]}))
for k, v in c.most_common():
    print(v, k, ex[k])
