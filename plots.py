"""Figures for the paper and poster.

    python plots.py results.csv           -> figures/tradeoff.(png|pdf)
                                             figures/delay_cdf.(png|pdf)
"""
import csv
import os
import sys
from collections import defaultdict

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker
import numpy as np

from sim.config import SimConfig
from sim.policies import Joint, QueueOnly, fair_k_max
from sim.simulator import run
from sim.traffic import generate

# Validated palette (3 categorical slots, all-pairs safe) + neutral gray for baselines.
INK, INK2, GRID, GRAY = "#191919", "#666666", "#e6e6e6", "#8c8c8c"
STYLE = {   # policy: (label, color, marker)
    "queue_only":      ("Queue-only (k_max=16)", "#f47230", "s"),
    "queue_only_fair": ("Queue-only (k_max=8, fair)", "#00b894", "D"),
    "joint":           ("Joint (proposed)", "#257de0", "o"),
}
SCEN_TITLE = {"low": "Low traffic", "bursty": "Bursty traffic", "high": "High traffic"}

plt.rcParams.update({
    "font.size": 9, "axes.edgecolor": INK2, "axes.labelcolor": INK,
    "xtick.color": INK2, "ytick.color": INK2, "axes.spines.top": False,
    "axes.spines.right": False, "axes.linewidth": 0.8,
})


def load(path):
    g = defaultdict(list)
    with open(path) as fh:
        for r in csv.DictReader(fh):
            g[(r["scenario"], r["policy"])].append(r)
    mean = lambda rows, k: float(np.mean([float(r[k]) for r in rows]))
    return {key: {"power": mean(v, "avg_power_mW"),
                  "miss": 100 * mean(v, "deadline_miss_ratio")} for key, v in g.items()}


def tradeoff(data, out):
    scens = [s for s in ("low", "bursty", "high") if (s, "joint") in data]
    fig, axes = plt.subplots(1, len(scens), figsize=(3.4 * len(scens), 3.1), sharey=True)
    axes = np.atleast_1d(axes)
    for ax, s in zip(axes, scens):
        ax.grid(True, color=GRID, linewidth=0.6, zorder=0)
        # fixed schedules: one gray curve, direct-labelled with k
        ks = [1, 2, 4, 8, 16]
        xs = [data[(s, f"fixed_{k}")]["power"] for k in ks]
        ys = [data[(s, f"fixed_{k}")]["miss"] for k in ks]
        ax.plot(xs, ys, color=GRAY, lw=2, marker="o", ms=5, mfc="white", mew=1.5,
                zorder=2, label="Fixed (k = 1…16)")
        for i, (k, x, y) in enumerate(zip(ks, xs, ys)):
            near_zero = y < 8
            off = (0, -13 - 8 * (i % 2)) if near_zero else (6, 2)
            ax.annotate(f"k={k}", (x, y), textcoords="offset points", xytext=off,
                        ha="center" if near_zero else "left", fontsize=7, color=INK2)
        for pol, (lab, col, mk) in STYLE.items():
            d = data[(s, pol)]
            ax.plot(d["power"], d["miss"], marker=mk, ms=9, color=col, ls="none",
                    mec="white", mew=2, zorder=4, label=lab)
        ax.set_xscale("log")
        ax.xaxis.set_major_locator(matplotlib.ticker.FixedLocator([0.1, 0.2, 0.3, 0.5, 1, 2]))
        ax.xaxis.set_major_formatter(matplotlib.ticker.FormatStrFormatter("%g"))
        ax.xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
        ax.set_title(SCEN_TITLE[s], color=INK, fontsize=10, loc="left")
        ax.set_xlabel("Average power per node [mW, log]")
    axes[0].set_ylabel("Deadline-miss rate [%]\n(late + dropped)")
    axes[0].set_ylim(-14, 104)
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", ncol=4, frameon=False, fontsize=8,
               bbox_to_anchor=(0.5, -0.02))
    a = data[(scens[0], "always_on")]
    fig.text(0.5, -0.06, f"Always-on radios (not shown, off-scale): about {a['power']:.0f} mW per node "
             "and 0 % deadline misses in every scenario.", ha="center", fontsize=8, color=INK2)
    fig.tight_layout(rect=(0, 0.08, 1, 1))
    for ext in ("png", "pdf"):
        fig.savefig(f"{out}.{ext}", dpi=200, bbox_inches="tight")
    plt.close(fig)


def delay_cdf(out, seed=0, sim_time=1800.0):
    """Empirical CDF of packet delay; the tail beyond D is what joint removes."""
    cfg = SimConfig(sim_time=sim_time)
    fig, axes = plt.subplots(1, 2, figsize=(7, 2.8), sharey=True)
    for ax, scen in zip(axes, ("low", "bursty")):
        arr = generate(scen, cfg.n_nodes, cfg.sim_time, seed)
        for pol in (QueueOnly(cfg), QueueOnly(cfg, k_max=fair_k_max(cfg), name="queue_only_fair"),
                    Joint(cfg)):
            m, _, d = run(cfg, pol, arr, return_delays=True)
            d = np.sort(d)
            lab, col, _ = STYLE[pol.name]
            ax.step(d, np.arange(1, len(d) + 1) / len(d), where="post", color=col, lw=2,
                    label=f"{lab}: {m['avg_power_mW']:.3f} mW")
        ax.axvline(cfg.deadline, color=INK2, lw=1, ls="--")
        ax.annotate(f"D = {cfg.deadline:g} s", (cfg.deadline, 1.0), textcoords="offset points",
                    xytext=(4, -10), fontsize=7, color=INK2)
        ax.set_xlim(0, 3.6)
        ax.grid(True, color=GRID, linewidth=0.6)
        ax.set_title(SCEN_TITLE[scen], loc="left", fontsize=10, color=INK)
        ax.set_xlabel("Packet delay [s]")
        ax.legend(frameon=False, fontsize=7, loc="lower right")
    axes[0].set_ylabel("Fraction of packets")
    fig.tight_layout()
    for ext in ("png", "pdf"):
        fig.savefig(f"{out}.{ext}", dpi=200, bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    os.makedirs("figures", exist_ok=True)
    tradeoff(load(sys.argv[1] if len(sys.argv) > 1 else "results.csv"), "figures/tradeoff")
    delay_cdf("figures/delay_cdf")
    print("figures/tradeoff.png, figures/delay_cdf.png")
