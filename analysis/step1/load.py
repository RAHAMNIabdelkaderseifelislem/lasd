import json, glob, os, collections

SW = "/home/user/lasd/results/sweeps"


def load(path):
    recs = []
    meta = None
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            if line.startswith("#META"):
                meta = json.loads(line[5:].strip())
                continue
            recs.append(json.loads(line))
    return meta, recs


def test_only(recs):
    return [r for r in recs if r.get("phase", "test") == "test"]


def pct(a, b):
    return 100.0 * a / b if b else float("nan")
