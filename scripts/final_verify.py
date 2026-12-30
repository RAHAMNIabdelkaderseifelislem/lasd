#!/usr/bin/env python3
"""Independent verification of every experiment output (30 Dec 2026 pass).

Recomputes counts and rates from RAW per-episode records (not from the
summary files), checks each cell's #META header, duplicate pids, phase
counts, the expected size from protocol section 2, and writes
results/final_verification.json.
"""
import glob, json, os, collections, hashlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SW = os.path.join(ROOT, "results", "sweeps")
RT = os.path.join(ROOT, "results", "retention")

EXPECT = {"val": 2000, "iid": 2000, "ood": 2000, "stress": 400}  # protocol §2


def read(path):
    meta, recs = None, []
    with open(path) as f:
        for line in f:
            if not line.strip():
                continue
            if line.startswith("#META"):
                meta = json.loads(line[6:])
                continue
            recs.append(json.loads(line))
    return meta, recs


def summarize(path):
    meta, recs = read(path)
    test = [r for r in recs if r.get("phase") == "test"]
    warm = [r for r in recs if r.get("phase") == "train"]
    pids = [r["pid"] for r in test]
    st = collections.Counter(r.get("status", "?") for r in test)
    return {
        "file": os.path.relpath(path, ROOT),
        "meta_n": (meta or {}).get("n"),
        "meta_seed": (meta or {}).get("seed"),
        "meta_wall": (meta or {}).get("wall"),
        "meta_memory": (meta or {}).get("memory"),
        "test_records": len(test),
        "unique_test_pids": len(set(pids)),
        "duplicate_test_pids": len(pids) - len(set(pids)),
        "warmup_records": len(warm),
        "status": dict(st),
        "verified": st.get("verified", 0),
        "verified_rate": round(st.get("verified", 0) / len(test), 4) if test else None,
        "summary_exists": os.path.exists(path + ".summary.json"),
    }


def main():
    out = {"main": {}, "ablation": {}, "prequential": {}, "retention": {}, "problems": []}
    for path in sorted(glob.glob(os.path.join(SW, "*.jsonl"))):
        base = os.path.basename(path)
        if ".bak" in base or base == "llm_trace.jsonl":
            continue
        s = summarize(path)
        parts = base[:-6].split("__")
        if "__A" in base:
            out["ablation"][base] = s
            if s["test_records"] != 500:
                out["problems"].append(f"{base}: ablation test records {s['test_records']} != 500")
        elif len(parts) == 2 and parts[1] == "prequential":
            out["prequential"][base] = s
        elif len(parts) == 2 and parts[1] in EXPECT:
            out["main"][base] = s
            exp = EXPECT[parts[1]]
            if s["test_records"] != exp:
                out["problems"].append(f"{base}: test records {s['test_records']} != expected {exp}")
        else:
            out["problems"].append(f"{base}: unrecognized name")
        if s["duplicate_test_pids"]:
            out["problems"].append(f"{base}: {s['duplicate_test_pids']} duplicate pids")
        if s["test_records"] and not s["summary_exists"] and not base.startswith("llm_retrieval__iid"):
            out["problems"].append(f"{base}: no summary file")

    for path in sorted(glob.glob(os.path.join(RT, "*.jsonl"))):
        if "probe.jsonl" == os.path.basename(path):
            continue
        out["retention"][os.path.basename(path)] = summarize(path)

    out["counts"] = {
        "main_cells": len(out["main"]),
        "ablation_cells": len(out["ablation"]),
        "prequential_cells": len(out["prequential"]),
        "retention_files": len(out["retention"]),
    }
    p = os.path.join(ROOT, "results", "final_verification.json")
    json.dump(out, open(p, "w"), indent=1, sort_keys=True)
    print(json.dumps(out["counts"]))
    print("problems:", len(out["problems"]))
    for x in out["problems"]:
        print("  -", x)


if __name__ == "__main__":
    main()
