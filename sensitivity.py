"""Sensitivity of the results to the deadline D and the joint policy's alpha.

    python sensitivity.py --seeds 10 --out sensitivity.csv

For every D, queue_only_fair gets k_max tuned to that D, so the baseline is
always given a fair chance.
"""
import argparse
import csv
from collections import defaultdict
from multiprocessing import Pool

import numpy as np

from sim.config import SimConfig
from sim.policies import Joint, QueueOnly, fair_k_max
from sim.simulator import run
from sim.traffic import generate

DEADLINES = (1.0, 2.0, 4.0)
ALPHAS = (0.5, 0.75, 0.9)


def _job(args):
    scenario, seed, sim_time = args
    rows = []
    for D in DEADLINES:
        cfg = SimConfig(sim_time=sim_time, deadline=D)
        arrivals = generate(scenario, cfg.n_nodes, cfg.sim_time, seed)
        policies = [QueueOnly(cfg),
                    QueueOnly(cfg, k_max=fair_k_max(cfg), name="queue_only_fair")]
        policies += [Joint(cfg, alpha=a, name=f"joint_a{a}") for a in ALPHAS]
        for p in policies:
            m, _ = run(cfg, p, arrivals)
            rows.append({"scenario": scenario, "deadline": D, "seed": seed, **m})
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=10)
    ap.add_argument("--sim-time", type=float, default=1800.0)
    ap.add_argument("--scenarios", nargs="+", default=["low", "bursty", "high"])
    ap.add_argument("--out", default="sensitivity.csv")
    a = ap.parse_args()

    jobs = [(s, seed, a.sim_time) for s in a.scenarios for seed in range(a.seeds)]
    with Pool() as pool:
        rows = [r for batch in pool.imap_unordered(_job, jobs) for r in batch]
    rows.sort(key=lambda r: (r["scenario"], r["deadline"], r["policy"], r["seed"]))
    with open(a.out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    groups = defaultdict(list)
    for r in rows:
        groups[(r["scenario"], r["deadline"], r["policy"])].append(r)
    for scen in a.scenarios:
        print(f"\n=== {scen} ===   (power mW / deadline-miss %, mean over seeds)")
        pols = ["queue_only", "queue_only_fair"] + [f"joint_a{x}" for x in ALPHAS]
        print(f"{'D [s]':<8}" + "".join(f"{p:>22}" for p in pols))
        for D in DEADLINES:
            cells = []
            for p in pols:
                g = groups[(scen, D, p)]
                pw = np.mean([x["avg_power_mW"] for x in g])
                dm = 100 * np.mean([x["deadline_miss_ratio"] for x in g])
                cells.append(f"{pw:.4f} / {dm:5.2f}%")
            print(f"{D:<8}" + "".join(f"{c:>22}" for c in cells))
    print(f"\n{len(rows)} runs -> {a.out}")


if __name__ == "__main__":
    main()
