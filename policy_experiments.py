"""Scheduling-policy experiments added for the final report (Section 6).

Uses only sim/extensions.py on top of the original simulator; no existing file
is modified.

    python policy_experiments.py --seeds 20 --out policy_experiments.csv

Families (all on the same traffic per scenario/seed, 1800 s, 60 s warm-up):
  main       the original 9 policies, re-run to add the censoring-aware DMR
  ablation   queue_only / age_only / joint / joint_no_arrival / queue_only_fair,
             at D = 1 s and D = 2 s
  batch      per-slot batch limit B in {1, 2, 3} for queue_only, joint,
             joint_no_arrival (D = 2 s)
  threshold  queue threshold q_th in {2, 3, 6, 12, 24} for queue_only and
             joint (Q = 30, D = 2 s)
  capacity   Q in {10, 30, 60} with q_th fixed at 6 vs scaled to Q/5
             (queue_only and joint, D = 2 s)
"""
import argparse
import csv
from multiprocessing import Pool

from sim.extensions import AgeOnly, ExtConfig as SimConfig, JointNoArrival, run
from sim.policies import Joint, QueueOnly, fair_k_max, make_policies
from sim.traffic import generate


def _row(family, scenario, seed, cfg, policy, arrivals, **extra):
    m, _ = run(cfg, policy, arrivals)
    return {"family": family, "scenario": scenario, "seed": seed,
            "deadline": cfg.deadline, "q_max": cfg.q_max,
            "batch": cfg.batch, "q_th": getattr(policy, "q_th", ""),
            **extra, **m}


def _job(args):
    scenario, seed, sim_time = args
    rows = []
    base = SimConfig(sim_time=sim_time)
    arrivals = generate(scenario, base.n_nodes, base.sim_time, seed)

    for p in make_policies(base):
        rows.append(_row("main", scenario, seed, base, p, arrivals))

    for D in (1.0, 2.0):
        cfg = SimConfig(sim_time=sim_time, deadline=D)
        for p in (QueueOnly(cfg), AgeOnly(cfg), Joint(cfg), JointNoArrival(cfg),
                  QueueOnly(cfg, k_max=fair_k_max(cfg), name="queue_only_fair")):
            rows.append(_row("ablation", scenario, seed, cfg, p, arrivals))

    for B in (1, 2, 3):
        cfg = SimConfig(sim_time=sim_time, batch_limit=B)
        for p in (QueueOnly(cfg), Joint(cfg), JointNoArrival(cfg)):
            rows.append(_row("batch", scenario, seed, cfg, p, arrivals))

    for q_th in (2, 3, 6, 12, 24):
        for p in (QueueOnly(base, q_th=q_th), Joint(base, q_th=q_th)):
            rows.append(_row("threshold", scenario, seed, base, p, arrivals))

    for Q in (10, 30, 60):
        cfg = SimConfig(sim_time=sim_time, q_max=Q)
        for mode, q_th in (("fixed", 6), ("scaled", max(1, round(Q / 5)))):
            for p in (QueueOnly(cfg, q_th=q_th), Joint(cfg, q_th=q_th)):
                rows.append(_row("capacity", scenario, seed, cfg, p, arrivals,
                                 th_mode=mode))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=20)
    ap.add_argument("--sim-time", type=float, default=1800.0)
    ap.add_argument("--scenarios", nargs="+", default=["low", "high", "bursty"])
    ap.add_argument("--out", default="policy_experiments.csv")
    a = ap.parse_args()

    jobs = [(s, seed, a.sim_time) for s in a.scenarios for seed in range(a.seeds)]
    with Pool() as pool:
        rows = [r for batch in pool.imap_unordered(_job, jobs) for r in batch]
    keys = []
    for r in rows:
        for k in r:
            if k not in keys:
                keys.append(k)
    rows.sort(key=lambda r: (r["family"], r["scenario"], r["policy"], r["seed"]))
    with open(a.out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} runs -> {a.out}")


if __name__ == "__main__":
    main()
