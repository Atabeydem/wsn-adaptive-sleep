import os
import csv
import math

BASE = "results_batch"
INPUT = os.path.join(BASE, "experiments.csv")

SCENARIOS = ["low", "high", "bursty"]
SEEDS = range(42, 62)

POLICIES = {
    0: "Always-on",
    1: "Fixed Sleep",
    2: "Queue-aware",
    3: "Queue + Delay-aware"
}

METRICS = [
    "delivered",
    "overflow",
    "delivery_rate_pct",
    "mean_latency_s",
    "p95_latency_s",
    "deadline_violation_pct",
    "on_time_delivery_pct",
    "duty_cycle_pct",
    "wakeups",
    "total_energy_mj",
    "energy_per_packet_mj",
    "energy_saving_pct"
]

T_CRITICAL = 2.093024054

data = {}

# Read and validate experiment matrix
with open(INPUT, "rb") as f:

    for row in csv.DictReader(f):

        key = (
            row["traffic"],
            int(row["policy_id"]),
            int(row["seed"])
        )

        if key in data:
            raise RuntimeError(
                "Duplicate experiment: %s" % str(key)
            )

        if float(row["duration_s"]) != 60:
            raise RuntimeError("Invalid duration")

        if float(row["deadline_s"]) != 1:
            raise RuntimeError("Invalid deadline")

        data[key] = row

expected = set(
    (traffic, policy, seed)
    for traffic in SCENARIOS
    for policy in range(4)
    for seed in SEEDS
)

if set(data) != expected:
    raise RuntimeError("Incomplete experiment matrix")

print("Experiment matrix validated: %d rows" % len(data))


def statistics(values):

    n = len(values)

    if n != 20:
        raise RuntimeError("Expected 20 observations")

    mean = sum(values) / float(n)

    variance = sum(
        (x - mean) ** 2 for x in values
    ) / (n - 1)

    sd = math.sqrt(variance)

    se = sd / math.sqrt(n)

    margin = T_CRITICAL * se

    return [
        n,
        mean,
        sd,
        se,
        mean - margin,
        mean + margin,
        min(values),
        max(values)
    ]


STAT_HEADERS = [
    "n",
    "mean",
    "std",
    "se",
    "ci95_lower",
    "ci95_upper",
    "min",
    "max"
]

# =====================================
# Group statistics
# =====================================

summary_path = os.path.join(
    BASE, "summary_statistics.csv"
)

with open(summary_path, "wb") as f:

    writer = csv.writer(f)

    writer.writerow(
        ["traffic", "policy_id", "policy", "metric"]
        + STAT_HEADERS
    )

    for traffic in SCENARIOS:

        for policy in range(4):

            for metric in METRICS:

                values = [
                    float(data[
                        (traffic, policy, seed)
                    ][metric])
                    for seed in SEEDS
                ]

                writer.writerow([
                    traffic,
                    policy,
                    POLICIES[policy],
                    metric
                ] + statistics(values))


# =====================================
# Paired comparisons
# Proposed minus Queue-aware
# =====================================

paired_path = os.path.join(
    BASE, "paired_comparison.csv"
)

with open(paired_path, "wb") as f:

    writer = csv.writer(f)

    writer.writerow(
        ["traffic", "comparison", "metric"]
        + STAT_HEADERS
    )

    for traffic in SCENARIOS:

        for metric in METRICS:

            differences = []

            for seed in SEEDS:

                queue = float(
                    data[(traffic, 2, seed)][metric]
                )

                proposed = float(
                    data[(traffic, 3, seed)][metric]
                )

                differences.append(proposed - queue)

            writer.writerow([
                traffic,
                "Proposed - Queue-aware",
                metric
            ] + statistics(differences))


# =====================================
# Console summary
# =====================================

for traffic in SCENARIOS:

    print("\n" + "=" * 65)
    print("TRAFFIC: %s" % traffic.upper())
    print("=" * 65)

    for policy in range(4):

        print("\nPolicy: %s" % POLICIES[policy])

        for metric in METRICS:

            values = [
                float(data[
                    (traffic, policy, seed)
                ][metric])
                for seed in SEEDS
            ]

            s = statistics(values)

            print(
                "%-26s Mean=%10.4f | SD=%9.4f | "
                "95%% CI=[%.4f, %.4f]"
                % (
                    metric,
                    s[1],
                    s[2],
                    s[4],
                    s[5]
                )
            )

print("\n===== STATISTICAL ANALYSIS COMPLETED =====")
print("Experiments: %d" % len(data))
print("Group statistics: %s" % summary_path)
print("Paired comparisons: %s" % paired_path)
