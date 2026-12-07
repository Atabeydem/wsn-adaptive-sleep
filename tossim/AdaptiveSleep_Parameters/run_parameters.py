import os
import sys
import csv
import re
import subprocess

if len(sys.argv) != 3:
    print("Usage: python run_parameters.py NUM_SEEDS OUTPUT_DIR")
    sys.exit(1)

NUM_SEEDS = int(sys.argv[1])
OUTPUT_DIR = sys.argv[2]

if not 1 <= NUM_SEEDS <= 20:
    raise RuntimeError("Invalid number of seeds")

DURATION = 60
HORIZON_NS = DURATION * 1000000000

os.environ["SIM_SECONDS"] = str(DURATION)

import analyze_results as performance
import analyze_energy as energy
import validate_traffic as validation

REFERENCE = "../AdaptiveSleep_Experiments/results_batch"

SEEDS = range(42, 42 + NUM_SEEDS)

TRAFFIC = ["low", "high", "bursty"]

POLICIES = {
    2: "Queue-aware",
    3: "Proposed"
}

TOLERANCE_NS = validation.TOLERANCE_NS + 20

# experiment_type, deadline_ticks, queue_capacity

CONFIGS = [
    ("baseline", 1024, 4),

    ("deadline", 512, 4),
    ("deadline", 2048, 4),
    ("deadline", 3072, 4),

    ("queue", 1024, 2),
    ("queue", 1024, 8),
    ("queue", 1024, 16)
]

if os.path.exists(OUTPUT_DIR):
    raise RuntimeError("Output directory already exists")

os.makedirs(OUTPUT_DIR)

TOTAL_ROWS = len(CONFIGS) * 3 * 2 * NUM_SEEDS

completed = 0
new_runs = 0
reused_runs = 0


def run_command(command, path):

    with open(path, "w") as log:

        subprocess.check_call(
            command,
            stdout=log,
            stderr=subprocess.STDOUT
        )


def filter_log(raw_path, output_path):

    finished = False

    with open(raw_path, "r") as source:
        with open(output_path, "w") as target:

            for line in source:

                if "Radio simulation finished" in line:
                    finished = True

                match = re.match(
                    r"^(\d+:\d+:\d+\.\d+)", line
                )

                if match:

                    timestamp = validation.parse_time_ns(
                        match.group(1)
                    )

                    if timestamp >= HORIZON_NS:
                        continue

                target.write(line)

    if not finished:
        raise RuntimeError("Incomplete simulation")


def reference_log(seed, scenario, policy):

    return os.path.join(
        REFERENCE,
        "seed_%d" % seed,
        scenario,
        "policy_%d.log" % policy
    )


def verify_config(path, policy, deadline, capacity):

    configs = []

    pattern = (
        r"CONFIG: policy=(\d+) "
        r"deadline=(\d+) capacity=(\d+)"
    )

    with open(path, "r") as f:

        for line in f:

            match = re.search(pattern, line)

            if match:
                configs.append(tuple(
                    int(x) for x in match.groups()
                ))

    expected = (policy, deadline, capacity)

    if len(configs) != 21 or set(configs) != set([expected]):
        raise RuntimeError(
            "Incorrect simulation configuration: " + path
        )


def verify_traffic(path, reference):

    baseline = validation.get_generated(reference)
    current = validation.get_generated(path)

    if not baseline or set(baseline) != set(current):
        raise RuntimeError("Packet identity mismatch")

    max_diff = max(
        abs(baseline[key] - current[key])
        for key in baseline
    )

    if max_diff > TOLERANCE_NS:

        raise RuntimeError(
            "Traffic timing mismatch: %d ns" % max_diff
        )

    return max_diff


def deadline_metrics(path, deadline_ticks):

    generated = validation.get_generated(path)
    received = {}

    deadline_ns = (
        deadline_ticks * 1000000000 // 1024
    )

    pattern = (
        r"^(\d+:\d+:\d+\.\d+).*?"
        r"RX: sink=0 source=(\d+) seq=(\d+)"
    )

    with open(path, "r") as f:

        for line in f:

            match = re.search(pattern, line)

            if not match:
                continue

            timestamp = validation.parse_time_ns(
                match.group(1)
            )

            key = (
                int(match.group(2)),
                int(match.group(3))
            )

            if timestamp >= HORIZON_NS:
                continue

            if key not in received:
                received[key] = timestamp

    eligible = [
        key for key, timestamp in generated.items()
        if timestamp + deadline_ns < HORIZON_NS
    ]

    on_time = sum(
        1 for key in eligible
        if key in received
        and 0 <= received[key] - generated[key] <= deadline_ns
    )

    missed = len(eligible) - on_time

    miss_rate = (
        100.0 * missed / len(eligible)
        if eligible else None
    )

    return len(eligible), on_time, missed, miss_rate


headers = [
    "experiment_type",
    "seed",
    "traffic",
    "policy_id",
    "policy",
    "deadline_s",
    "queue_capacity",
    "duration_s",
    "source",
    "generated",
    "delivered",
    "overflow",
    "delivery_rate_pct",
    "mean_latency_s",
    "p95_latency_s",
    "deadline_violation_pct",
    "on_time_delivery_pct",
    "eligible_packets",
    "eligible_on_time",
    "eligible_missed",
    "deadline_miss_rate_pct",
    "duty_cycle_pct",
    "wakeups",
    "total_energy_mj",
    "energy_per_packet_mj",
    "energy_saving_pct",
    "max_traffic_diff_ns"
]

csv_path = os.path.join(
    OUTPUT_DIR, "parameters.csv"
)

with open(csv_path, "wb") as output:

    writer = csv.writer(output)
    writer.writerow(headers)

    for experiment_type, deadline, capacity in CONFIGS:

        deadline_s = deadline / 1024.0

        for traffic_id, scenario in enumerate(TRAFFIC):

            for policy in [2, 3]:

                reuse = (
                    experiment_type == "baseline"
                    or (
                        experiment_type == "deadline"
                        and policy == 2
                    )
                )

                name = "%s_d%d_q%d_p%d" % (
                    scenario, deadline, capacity, policy
                )

                if not reuse:

                    with open("PolicyConfig.h", "w") as config:

                        config.write(
                            "#ifndef POLICY_CONFIG_H\n"
                            "#define POLICY_CONFIG_H\n"
                            "#define SCHED_POLICY %d\n"
                            "#define TRAFFIC_SCENARIO %d\n"
                            "#define CONFIG_DEADLINE_TICKS %d\n"
                            "#define CONFIG_QUEUE_CAPACITY %d\n"
                            "#endif\n"
                            % (
                                policy,
                                traffic_id,
                                deadline,
                                capacity
                            )
                        )

                    run_command(
                        ["make", "micaz", "sim"],
                        os.path.join(
                            OUTPUT_DIR,
                            "build_" + name + ".log"
                        )
                    )

                for seed in SEEDS:

                    if reuse:

                        path = reference_log(
                            seed, scenario, policy
                        )

                        source = "reused"
                        reused_runs += 1

                    else:

                        os.environ["SIM_SEED"] = str(seed)

                        run_name = (
                            name + "_seed%d" % seed
                        )

                        raw_path = os.path.join(
                            OUTPUT_DIR,
                            run_name + "_raw.log"
                        )

                        path = os.path.join(
                            OUTPUT_DIR,
                            run_name + ".log"
                        )

                        run_command(
                            [sys.executable, "run_sim.py"],
                            raw_path
                        )

                        filter_log(raw_path, path)

                        verify_config(
                            path, policy, deadline, capacity
                        )

                        source = "new"
                        new_runs += 1

                    ref = reference_log(
                        seed, scenario, 0
                    )

                    max_diff = verify_traffic(path, ref)

                    p = performance.analyze(
                        path, deadline_s
                    )

                    e = energy.analyze(path)

                    baseline_energy = energy.analyze(
                        ref
                    )["total_energy"]

                    if int(p[1]) != e["delivered"]:
                        raise RuntimeError(
                            "Delivery count mismatch"
                        )

                    dm = deadline_metrics(
                        path, deadline
                    )

                    if dm[1] > int(p[1]):
                        raise RuntimeError(
                            "Deadline accounting mismatch"
                        )

                    saving = 100.0 * (
                        1.0 - e["total_energy"] / baseline_energy
                    )

                    writer.writerow([
                        experiment_type,
                        seed,
                        scenario,
                        policy,
                        POLICIES[policy],
                        deadline_s,
                        capacity,
                        DURATION,
                        source,
                        p[0],
                        p[1],
                        p[2],
                        p[3],
                        p[4],
                        p[5],
                        p[6],
                        p[7],
                        dm[0],
                        dm[1],
                        dm[2],
                        dm[3],
                        e["duty_cycle"],
                        e["wakeups"],
                        e["total_energy"],
                        e["energy_per_packet"],
                        saving,
                        max_diff
                    ])

                    output.flush()

                    completed += 1

                    print(
                        "[%d/%d] %s | D=%.2f | Q=%d | "
                        "%s | Seed=%d | PDR=%s%% | "
                        "DMR=%.2f%% | %s"
                        % (
                            completed,
                            TOTAL_ROWS,
                            scenario,
                            deadline_s,
                            capacity,
                            POLICIES[policy],
                            seed,
                            p[3],
                            dm[3],
                            source.upper()
                        )
                    )

                    sys.stdout.flush()

print("\n===== PARAMETER ANALYSIS COMPLETED =====")
print("New simulations: %d" % new_runs)
print("Reused simulations: %d" % reused_runs)
print("Total analysis rows: %d" % completed)
print("CSV file: %s" % csv_path)
