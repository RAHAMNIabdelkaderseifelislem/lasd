"""Sweep-record effects of the 18 flagged direct-solver instances (read-only).
For each flagged pid, every test-phase record in results/sweeps/ that names it.
Writes flagged_sweep_effects.json and prints a compact table."""
import json, glob, os, collections

FLAGGED = {
    "ood-diff-00030": "L4", "ood-diff-00084": "L4", "ood-diff-00096": "L4", "ood-diff-00120": "L4",
    "ood-diff-00162": "L2", "ood-diff-00174": "L2", "ood-diff-00246": "L2", "ood-diff-00252": "L2",
    "ood-diff-00300": "L4", "ood-diff-00312": "L2", "ood-diff-00408": "L4",
    "preq-01420": "L4", "preq-01474": "L2+L4",
    "train-diff-00994": "L2",
    "train-int-00141": "L2+L4", "train-int-00498": "L2+L4", "train-int-00621": "L2+L4", "train-int-01104": "L2+L4",
}
# Sweep pids for preq use the stream's id; map both spellings.
ALIASES = {"preq-01420": "prequential-01420", "preq-01474": "prequential-01474"}

rows = []
for path in sorted(glob.glob("results/sweeps/*__*.jsonl")):
    arm = os.path.basename(path).split("__")[0]
    split = os.path.basename(path).split("__")[1].split(".")[0]
    with open(path) as f:
        for line in f:
            if line.startswith("#META") or not line.strip():
                continue
            r = json.loads(line)
            pid = r.get("pid", "")
            if pid in FLAGGED or any(pid == ALIASES.get(k, "") for k in FLAGGED):
                rows.append(dict(arm=arm, split=split, pid=pid, phase=r.get("phase"),
                                 status=r.get("status"), error=r.get("error", ""),
                                 policy=r.get("policy")))

test = [r for r in rows if r["phase"] in ("test", None)]
print("records naming flagged pids:", len(rows), "test-phase:", len(test))
print("\n== status by arm (test phase), flagged pids only")
by_arm = collections.defaultdict(collections.Counter)
for r in test:
    by_arm[r["arm"]][r["status"] + ("/" + r["error"] if r["error"] else "")] += 1
for arm in sorted(by_arm):
    print(f"{arm:16s}", dict(by_arm[arm]))
print("\n== per pid, test-phase status counts across arms")
by_pid = collections.defaultdict(collections.Counter)
for r in test:
    by_pid[r["pid"]][r["status"]] += 1
for pid in FLAGGED:
    key = pid if pid in by_pid else ALIASES.get(pid, pid)
    print(f"{pid:18s} {FLAGGED[pid]:6s}", dict(by_pid.get(key, {})))
json.dump(dict(records=rows, flagged=FLAGGED), open("analysis/step3/flagged_sweep_effects.json", "w"), indent=1)
