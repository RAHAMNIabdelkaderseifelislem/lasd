import sys
sys.path.insert(0, "/home/user/lasd/analysis/step1")
from load import *

files = sorted(glob.glob(SW + "/*.jsonl"))
for p in files:
    name = os.path.basename(p)[:-6]
    if not any(k in name for k in ["llm_", "sd_"]):
        continue
    meta, recs = load(p)
    if meta is None:
        print(name, "NO META")
        continue
    b = meta.get("budget", {})
    print(f"{name:45s} policy={meta.get('policy')} memory={meta.get('memory')} "
          f"wall={meta.get('wall')} budget_wall={b.get('wall_s')} depth={b.get('max_depth')} "
          f"attempts={b.get('max_node_attempts')} llm_calls={b.get('max_llm_calls')} "
          f"n={meta.get('n')} warmup={meta.get('warmup')} seed={meta.get('seed')}")
