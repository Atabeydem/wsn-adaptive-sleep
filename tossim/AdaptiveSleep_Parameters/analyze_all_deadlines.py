import os
import csv
import re

import validate_traffic as validation

BASE = "../AdaptiveSleep_Experiments/results_batch"
FIXED = "../AdaptiveSleep_Sensitivity/results_sensitivity_batch"
PARAM = "results_parameters_batch/parameters.csv"

HORIZON_NS = 60 * 1000000000
DEADLINE_NS = 1000000000

RX_PATTERN = re.compile(
    r"^(\d+:\d+:\d+\.\d+).*?"
    r"RX: sink=0 source=(\d+) seq=(\d+)"
)

def analyze(path):

    generated = validation.get_generated(path)
    received = {}

    with open(path, "r") as f:
        for line in f:

            match = RX_PATTERN.search(line)

            if not match:
                continue

            timestamp = validation.parse_time_ns(
                match.group(1)
            )

            if timestamp >= HORIZON_NS:
                continue

            key = (
                int(match.group(2)),
                int(match.group(3))
            )

            if key not in received:
                received[key] = timestamp

    if not set(received).issubset(generated):
        raise RuntimeError("Unknown received packet")

    eligible = [
        key for key, timestamp in generated.items()
        if timestamp + DEADLINE_NS < HORIZON_NS
    ]

    on_time = sum(
        1 for key in eligible
        if key in received
        and 0 <= received[key] - generated[key]
        <= DEADLINE_NS
    )

    missed = len(eligible) - on_time

    return {
        "generated": len(generated),
        "delivered": len(received),
        "eligible_packets": len(eligible),
        "eligible_on_time": on_time,
        "eligible_missed": missed,
        "deadline_miss_rate_pct":
            100.0 * missed / len(eligible)
    }


# Existing parameter baseline for cross-check

reference = {}

with open(PARAM, "rb") as f:
    for row in csv.DictReader(f):

        if row["experiment_type"] == "baseline":

            key = (
                row["seed"],
                row["traffic"],
                row["policy_id"]
            )

            reference[key] = row


results = []
cross_checks = 0

# Original 240 experiments

with open(os.path.join(BASE, "experiments.csv"), "rb") as f:

    for row in csv.DictReader(f):

        seed = row["seed"]
        traffic = row["traffic"]
        policy_id = row["policy_id"]

        path = os.path.join(
            BASE,
            "seed_" + seed,
            traffic,
            "policy_" + policy_id + ".log"
        )

        dm = analyze(path)

        for metric in ["generated", "delivered"]:

            if dm[metric] != int(row[metric]):
                raise RuntimeError(
                    "Packet count mismatch: " + path
                )

        key = (seed, traffic, policy_id)

        if key in reference:

            for metric in [
                "eligible_packets",
                "eligible_on_time",
                "eligible_missed"
            ]:

                if dm[metric] != int(reference[key][metric]):
                    raise RuntimeError(
                        "Baseline mismatch: " + path
                    )

            cross_checks += 1

        policy = row["policy"]

        if policy_id == "1":
            policy = "Fixed 2000 ms"

        if policy_id == "3":
            policy = "Proposed"

        dm.update({
            "seed": seed,
            "traffic": traffic,
            "policy": policy
        })

        results.append(dm)


# Additional 240 Fixed Sleep experiments

with open(os.path.join(FIXED, "sensitivity.csv"), "rb") as f:

    for row in csv.DictReader(f):

        seed = row["seed"]
        traffic = row["traffic"]
        ticks = int(row["fixed_sleep_ticks"])

        name = "%s_sleep%d_seed%s.log" % (
            traffic, ticks, seed
        )

        path = os.path.join(FIXED, name)

        dm = analyze(path)

        for metric in ["generated", "delivered"]:

            if dm[metric] != int(row[metric]):
                raise RuntimeError(
                    "Packet count mismatch: " + path
                )

        dm.update({
            "seed": seed,
            "traffic": traffic,
            "policy": "Fixed %d ms" % (
                ticks * 1000 // 1024
            )
        })

        results.append(dm)


# Verify complete experimental matrix

policies = [
    "Always-on",
    "Fixed 125 ms",
    "Fixed 250 ms",
    "Fixed 500 ms",
    "Fixed 1000 ms",
    "Fixed 2000 ms",
    "Queue-aware",
    "Proposed"
]

expected = set(
    (str(seed), traffic, policy)
    for seed in range(42, 62)
    for traffic in ["low", "high", "bursty"]
    for policy in policies
)

actual = set(
    (r["seed"], r["traffic"], r["policy"])
    for r in results
)

if len(results) != 480 or actual != expected:
    raise RuntimeError("Incomplete experiment matrix")

if cross_checks != 120:
    raise RuntimeError("Incomplete baseline validation")


headers = [
    "seed",
    "traffic",
    "policy",
    "generated",
    "delivered",
    "eligible_packets",
    "eligible_on_time",
    "eligible_missed",
    "deadline_miss_rate_pct"
]

output = "deadline_miss_all_480.csv"

if os.path.exists(output):
    raise RuntimeError("Output already exists")

with open(output, "wb") as f:

    writer = csv.DictWriter(f, fieldnames=headers)
    writer.writeheader()
    writer.writerows(results)

print("===== DEADLINE ANALYSIS COMPLETED =====")
print("Analyzed experiments: %d" % len(results))
print("Baseline cross-checks: %d" % cross_checks)
print("CSV file: " + output)
print("No simulations were rerun.")
