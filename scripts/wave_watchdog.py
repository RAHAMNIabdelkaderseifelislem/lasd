#!/usr/bin/env python3
"""Watchdog for Wave B: detects livelocked/stalled run_sweeps+run_policy
and kills them so the arena wrapper respawns a fresh instance.

Livelock signature (seen repeatedly on 17-18 Dec 2026): process alive,
high CPU, stack parked in LlamaContext.decode, but neither
llm_trace.jsonl nor any sweep output is written for STALL_MAX minutes.
"""
import os
import subprocess
import time

SWEEPS = "/home/user/lasd/results/sweeps"
TRACE = os.path.join(SWEEPS, "llm_trace.jsonl")
STALL_MAX = 3600       # 60 min without ANY write -> kill (post-reboot
                       # cold model load observed up to ~50 min, so the
                       # threshold must clear honest loads; livelocks
                       # previously spun for hours with zero writes)
CHECK_EVERY = 60
PROCS = ("scripts/run_sweeps.py", "scripts/run_policy.py")


def wave_pids():
    out = subprocess.run(["pgrep", "-f", "scripts/run_s"],
                         capture_output=True, text=True).stdout.split()
    pids = set()
    for l in subprocess.run(["ps", "-eo", "pid,args"],
                            capture_output=True, text=True).stdout.splitlines():
        if any(p in l for p in PROCS) and "watchdog" not in l:
            pids.add(int(l.split()[0]))
    return pids


def last_progress():
    newest = 0.0
    for root, _dirs, files in os.walk(SWEEPS):
        for fn in files:
            if fn.endswith((".jsonl", ".log")):
                try:
                    newest = max(newest,
                                 os.path.getmtime(os.path.join(root, fn)))
                except OSError:
                    pass
    try:
        newest = max(newest, os.path.getmtime(TRACE))
    except OSError:
        pass
    return newest


def main():
    print(f"[watchdog] start stall_max={STALL_MAX}s", flush=True)
    while True:
        time.sleep(CHECK_EVERY)
        pids = wave_pids()
        if not pids:
            print("[watchdog] no wave procs (wrapper should respawn)",
                  flush=True)
            continue
        gap = time.time() - last_progress()
        if gap > STALL_MAX:
            print(f"[watchdog] STALL {gap:.0f}s > {STALL_MAX}s — "
                  f"killing {sorted(pids)} for respawn", flush=True)
            for pid in sorted(pids):
                try:
                    os.kill(pid, 9)
                except ProcessLookupError:
                    pass
            time.sleep(10)
        else:
            print(f"[watchdog] ok gap={gap:.0f}s pids={sorted(pids)}",
                  flush=True)


if __name__ == "__main__":
    main()
