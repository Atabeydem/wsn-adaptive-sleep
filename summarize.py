"""Print mean and 95% CI over seeds for each scenario/policy.

    python summarize.py results.csv
"""
import csv
import sys
from collections import defaultdict

import numpy as np

METRICS = ["avg_power_mW", "mean_delay_s", "p95_delay_s", "delivery_ratio",
           "overflow_ratio", "deadline_miss_ratio"]
ORDER = ["always_on", "fixed_1", "fixed_2", "fixed_4", "fixed_8", "fixed_16",
         "queue_only", "queue_only_fair", "joint"]


def main(path):
    groups = defaultdict(list)
    with open(path) as fh:
        for row in csv.DictReader(fh):
            groups[(row["scenario"], row["policy"])].append(row)

    for scenario in sorted({s for s, _ in groups}):
        print(f"\n=== {scenario} ===")
        print(f"{'policy':<16}" + "".join(f"{m:>24}" for m in METRICS))
        for pol in ORDER:
            rows = groups.get((scenario, pol))
            if not rows:
                continue
            cells = []
            for m in METRICS:
                v = np.array([float(r[m]) for r in rows])
                ci = 1.96 * v.std(ddof=1) / np.sqrt(len(v)) if len(v) > 1 else 0.0
                cells.append(f"{v.mean():.4f} ± {ci:.4f}")
            print(f"{pol:<16}" + "".join(f"{c:>24}" for c in cells))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "results.csv")
