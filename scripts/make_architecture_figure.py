#!/usr/bin/env python3
"""Figure 1 of the manuscript: LASD architecture, drawn to match the code.

Components and labels are taken from:
  problems.py   (instance x = family, goal, rhs, var; 22-d feature vector)
  strategist.py / policies.py (policy arms: LLM strategist, bandits, fixed)
  operators.py  (19 operators, 4 families; preconditions mask A(s))
  dag.py        (plan DAG, budgets, executor, memory write at episode end)
  verify.py     (L1 plan, L2 leaf, L3 reconstruction, L4 root; no SymPy import,
                 shares the parser lasd.expr with the solver)
  memory.py     (records every episode; retrieval has no outcome filter)
Writes figures/fig00_architecture.png (300 dpi).
"""
import os
os.environ.setdefault("MPLCONFIGDIR", "/tmp/mplcache")
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "figures", "fig00_architecture.png")

fig, ax = plt.subplots(figsize=(12.5, 7.6))
ax.set_xlim(-1.5, 100)
ax.set_ylim(0, 74)
ax.axis("off")

BOX = {"edge": "#2F4F6F", "fill": "#EEF3F9"}


def box(x, y, w, h, title, body, fill=BOX["fill"], edge=BOX["edge"]):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.4,rounding_size=1.2",
                                linewidth=1.6, edgecolor=edge, facecolor=fill, zorder=2))
    ax.text(x + w / 2, y + h - 2.6, title, ha="center", va="center",
            fontsize=9.4, fontweight="bold", color="#14213D", zorder=3)
    ax.text(x + w / 2, y + h / 2 - 1.8, body, ha="center", va="center",
            fontsize=8.2, color="#14213D", linespacing=1.35, zorder=3)


def arrow(p, q, style="-", color="#2F4F6F", lw=1.8):
    ax.annotate("", xy=q, xytext=p,
                arrowprops=dict(arrowstyle="-|>", color=color, lw=lw, linestyle=style,
                                shrinkA=0, shrinkB=0, mutation_scale=14), zorder=1)


def label(x, y, text, ha="left", rot=0):
    ax.text(x, y, text, fontsize=7.8, color="#4A4A4A", style="italic",
            ha=ha, va="center", rotation=rot, zorder=4)


def polyline(points, color="#6A4C93", lw=1.5):
    xs, ys = zip(*points)
    ax.plot(xs, ys, linestyle="--", color=color, lw=lw, zorder=1)


# geometry: columns, rows
TOP, MID, BOT, H = 50, 26, 5, 15
X1, W1 = 0.5, 20      # problem, answer
X2, W2 = 24, 24       # policy, verifier, memory
X3, W3 = 52, 20       # operators, solver
X4, W4 = 76, 22       # plan, executor

box(X1, TOP, W1, H, "Problem x",
    "family, goal, rhs, variable\nfeatures φ(x) ∈ ℝ²²",
    fill="#F7F1E5", edge="#8B6B2E")
box(X2, TOP, W2, H, "Policy π",
    "LLM strategist (schema-constrained\nfunction call; Qwen2.5-1.5B)\nor bandit / fixed arm",
    fill="#DCE8F7")
box(X3, TOP, W3, H, "Operators A(s)",
    "19 operators, 4 families\nmasked by preconditions")
box(X4, TOP, W4, H, "Plan DAG G = (V, E)",
    "children + reconstruction\nobligations C")

box(X4, MID, W4, H, "Executor (budgets)",
    "wall · depth 4 · 64 subgoals\n3 attempts/node · 5 s per leaf\n4 LLM calls")
box(X3, MID, W3, H, "Solver (leaves)",
    "SymPy-backed operators\n(solver layer only)")
box(X2, MID, W2, H, "Verifier (no SymPy import)",
    "L1 plan · L2 leaf\nL3 reconstruction · L4 root\nshares parser lasd.expr with solver",
    fill="#FBE9E9", edge="#9B2C2C")
box(X1, MID, W1, H, "Answer + status",
    "verified · rejected\nunsupported · budget\nabstain · error",
    fill="#E7F4E8", edge="#2E7D32")

box(X2, BOT, W2, 11, "Experience memory M",
    "every episode, written at episode end,\nwith its verifier status",
    fill="#EFE8F6", edge="#6A4C93")

# forward flow (solid)
arrow((X1 + W1 + 0.4, TOP + H / 2), (X2 - 0.4, TOP + H / 2))
arrow((X2 + W2 + 0.4, TOP + H / 2), (X3 - 0.4, TOP + H / 2))
arrow((X3 + W3 + 0.4, TOP + H / 2), (X4 - 0.4, TOP + H / 2))
arrow((X4 + W4 / 2, TOP - 0.4), (X4 + W4 / 2, MID + H + 0.4))
arrow((X4 - 0.4, MID + H / 2), (X3 + W3 + 0.4, MID + H / 2))
arrow((X3 - 0.4, MID + H / 2), (X2 + W2 + 0.4, MID + H / 2))
arrow((X2 - 0.4, MID + H / 2), (X1 + W1 + 0.4, MID + H / 2))

# verifier -> memory: every status is recorded
arrow((X2 + W2 / 2, MID - 0.4), (X2 + W2 / 2, BOT + 11.4), color="#6A4C93", lw=1.6)
label(X2 + W2 / 2 + 1.2, (MID + BOT + 11) / 2, "record: all statuses")

# verifier verdict -> policy: bandit update (dashed)
arrow((X2 + 16, MID + H + 0.4), (X2 + 16, TOP - 0.4), style="--", color="#9B2C2C", lw=1.5)
label(X2 + 17.2, (MID + H + TOP) / 2, "verdict → bandit update")

# memory -> policy: retrieved episodes into LLM prompts (dashed loop on the left)
polyline([(X2 + 2, BOT + 5.5), (-0.6, BOT + 5.5), (-0.6, 44.6), (X2 + 4, 44.6), (X2 + 4, TOP - 0.4)])
ax.annotate("", xy=(X2 + 4, TOP - 0.4), xytext=(X2 + 4, 44.7),
            arrowprops=dict(arrowstyle="-|>", color="#6A4C93", lw=1.5, mutation_scale=14))
ax.text(X1 + 0.2, 47.6, "retrieved episodes (any status)\n→ LLM prompt",
        fontsize=7.8, color="#4A4A4A", style="italic", ha="left", va="center", zorder=4)

ax.text(50, 0.4, "solid: episode flow · dashed: feedback from verifier and memory",
        ha="center", va="center", fontsize=8.4, color="#4A4A4A", style="italic")

fig.savefig(OUT, dpi=300, bbox_inches="tight", pad_inches=0.15)
plt.close(fig)
print("fig00 written:", OUT)
