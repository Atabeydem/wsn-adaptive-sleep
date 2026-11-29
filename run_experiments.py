"""Sweep scenarios x policies x seeds and write one CSV row per run.

    python run_experiments.py --seeds 20 --sim-time 1800 --out results.csv
"""
import argparse
import csv
from multiprocessing import Pool

from sim.config import SimConfig
from sim.policies import make_policies
from sim.simulator import run
from sim.traffic import SCENARIOS, generate


def _job(args):
    scenario, seed, sim_time = args
    cfg = SimConfig(sim_time=sim_time)
    arrivals = generate(scenario, cfg.n_nodes, cfg.sim_time, seed)
    rows = []
    for policy in make_policies(cfg):           # same arrivals for every policy
        m, _ = run(cfg, policy, arrivals)
        rows.append({"scenario": scenario, "seed": seed, **m})
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=20)
    ap.add_argument("--sim-time", type=float, default=1800.0)
    ap.add_argument("--scenarios", nargs="+", default=list(SCENARIOS))
    ap.add_argument("--out", default="results.csv")
    ap.add_argument("--workers", type=int, default=None)
    a = ap.parse_args()

    jobs = [(s, seed, a.sim_time) for s in a.scenarios for seed in range(a.seeds)]
    with Pool(a.workers) as pool:
        rows = [row for batch in pool.imap_unordered(_job, jobs) for row in batch]

    rows.sort(key=lambda r: (r["scenario"], r["policy"], r["seed"]))
    with open(a.out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} runs -> {a.out}")


if __name__ == "__main__":
    main()
