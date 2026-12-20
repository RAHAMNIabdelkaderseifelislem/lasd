#!/usr/bin/env python3
"""Mirror actively-written sweep files whose inodes were unlinked from
their paths (git stash -u removed the path while run_policy keeps the
fd open). Copies /proc/<pid>/fd/<n> -> path atomically every 5 s so
cell-end merges read a complete file. Exits when no such orphan exists
for MIRROR_TARGET (final sync performed first).
"""
import os
import sys
import time

TARGET = "/home/user/lasd/results/sweeps/llm_retrieval__iid.jsonl"
TICK = 5


def find_orphan_fd():
    for pid in os.listdir("/proc"):
        if not pid.isdigit():
            continue
        fd_dir = f"/proc/{pid}/fd"
        try:
            fds = os.listdir(fd_dir)
        except OSError:
            continue
        for fd in fds:
            try:
                t = os.readlink(os.path.join(fd_dir, fd))
            except OSError:
                continue
            if t == TARGET + " (deleted)":
                return f"{fd_dir}/{fd}"
    return None


def sync(fd_path):
    try:
        with open(fd_path, "rb") as f:
            data = f.read()
    except OSError:
        return False
    try:
        if os.path.exists(TARGET):
            with open(TARGET, "rb") as f:
                if f.read() == data:
                    return True
        tmp = TARGET + ".mirror.tmp"
        with open(tmp, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, TARGET)
        print(f"[mirror] synced {len(data)} bytes", flush=True)
    except OSError as e:
        print(f"[mirror] write err {e}", flush=True)
    return True


def main():
    print(f"[mirror] watching {TARGET}", flush=True)
    misses = 0
    while True:
        fd_path = find_orphan_fd()
        if fd_path is None:
            misses += 1
            if misses >= 6:  # ~30 s gone: cell ended, final state synced
                print("[mirror] orphan gone — final sync done, exiting",
                      flush=True)
                return
        else:
            misses = 0
            sync(fd_path)
        time.sleep(TICK)


if __name__ == "__main__":
    main()
