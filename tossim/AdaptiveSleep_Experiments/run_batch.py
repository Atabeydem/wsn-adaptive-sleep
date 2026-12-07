import os
import sys
import re
import csv
import subprocess

if len(sys.argv) != 4:

    print("Usage:")
    print("python run_batch.py NUM_SEEDS DURATION OUTPUT_DIR")
    sys.exit(1)

NUM_SEEDS = int(sys.argv[1])
DURATION = int(sys.argv[2])
OUTPUT_DIR = sys.argv[3]

if NUM_SEEDS <= 0 or DURATION <= 0:
    raise RuntimeError("Invalid experiment parameters")

SEEDS = list(range(42, 42 + NUM_SEEDS))

DEADLINE = 1.0

os.environ["SIM_SECONDS"] = str(DURATION)

import analyze_results as performance
import analyze_energy as energy
import validate_traffic as validation

TRAFFIC = {
    0: "low",
    1: "high",
    2: "bursty"
}

POLICIES = {
    0: "Always-on",
    1: "Fixed Sleep",
    2: "Queue-aware",
    3: "Queue + Delay-aware"
}

if os.path.exists(OUTPUT_DIR):
    raise RuntimeError(
        "Output directory already exists: " + OUTPUT_DIR
    )

os.makedirs(OUTPUT_DIR)

BUILD_DIR = os.path.join(
    OUTPUT_DIR,
    "builds"
)

os.makedirs(BUILD_DIR)

TOTAL_RUNS = (
    len(TRAFFIC)
    * len(POLICIES)
    * NUM_SEEDS
)

completed = 0

print("===== EXPERIMENT CONFIGURATION =====")
print("Sensors: 20")
print("Deadline: %.2f s" % DEADLINE)
print("Duration: %d s" % DURATION)
print("Seeds: %s" % SEEDS)
print("Total simulations: %d" % TOTAL_RUNS)


def write_config(traffic, policy):

    with open("PolicyConfig.h", "w") as f:

        f.write(
            "#ifndef POLICY_CONFIG_H\n"
            "#define POLICY_CONFIG_H\n"
            "#define SCHED_POLICY %d\n"
            "#define TRAFFIC_SCENARIO %d\n"
            "#endif\n"
            % (policy, traffic)
        )


def run_command(command, log_path):

    with open(log_path, "w") as log:

        subprocess.check_call(
            command,
            stdout=log,
            stderr=subprocess.STDOUT
        )


def filter_log(raw_path, filtered_path):

    horizon_ns = (
        DURATION * 1000000000
    )

    finished = False

    with open(raw_path, "r") as source:

        with open(filtered_path, "w") as target:

            for line in source:

                if "Radio simulation finished" in line:
                    finished = True

                match = re.match(
                    r"^(\d+:\d+:\d+\.\d+)",
                    line
                )

                if match:

                    timestamp = (
                        validation.parse_time_ns(
                            match.group(1)
                        )
                    )

                    if timestamp >= horizon_ns:
                        continue

                target.write(line)

    if not finished:
        raise RuntimeError(
            "Incomplete simulation: " + raw_path
        )


# =====================================
# Stage 1: Compile and simulate
# =====================================

for traffic in range(3):

    scenario = TRAFFIC[traffic]

    for policy in range(4):

        write_config(traffic, policy)

        build_log = os.path.join(
            BUILD_DIR,
            "%s_policy_%d.log"
            % (scenario, policy)
        )

        print(
            "\nBuilding: %s | %s"
            % (scenario, POLICIES[policy])
        )

        sys.stdout.flush()

        run_command(
            ["make", "micaz", "sim"],
            build_log
        )

        for seed in SEEDS:

            directory = os.path.join(
                OUTPUT_DIR,
                "seed_%d" % seed,
                scenario
            )

            if not os.path.isdir(directory):
                os.makedirs(directory)

            os.environ["SIM_SEED"] = str(seed)

            raw_path = os.path.join(
                directory,
                "raw_%d.log" % policy
            )

            filtered_path = os.path.join(
                directory,
                "policy_%d.log" % policy
            )

            run_command(
                [sys.executable, "run_sim.py"],
                raw_path
            )

            filter_log(
                raw_path,
                filtered_path
            )

            completed += 1

            print(
                "[%d/%d] %s | %s | Seed=%d"
                % (
                    completed,
                    TOTAL_RUNS,
                    scenario,
                    POLICIES[policy],
                    seed
                )
            )

            sys.stdout.flush()


# =====================================
# Stage 2: Validate traffic
# =====================================

print("\n===== TRAFFIC VALIDATION =====")

for seed in SEEDS:

    for traffic in range(3):

        scenario = TRAFFIC[traffic]

        directory = os.path.join(
            OUTPUT_DIR,
            "seed_%d" % seed,
            scenario
        )

        print(
            "\nSeed=%d | Traffic=%s"
            % (seed, scenario)
        )

        if not validation.validate_scenario(directory):

            raise RuntimeError(
                "Traffic validation failed: "
                + directory
            )


# =====================================
# Stage 3: Analyze and export CSV
# =====================================

csv_path = os.path.join(
    OUTPUT_DIR,
    "experiments.csv"
)

headers = [
    "seed",
    "traffic",
    "policy_id",
    "policy",
    "duration_s",
    "deadline_s",
    "generated",
    "delivered",
    "overflow",
    "delivery_rate_pct",
    "mean_latency_s",
    "p95_latency_s",
    "deadline_violation_pct",
    "on_time_delivery_pct",
    "radio_on_time_s",
    "radio_off_time_s",
    "duty_cycle_pct",
    "wakeups",
    "total_energy_mj",
    "energy_per_packet_mj",
    "energy_saving_pct"
]

with open(csv_path, "wb") as csv_file:

    writer = csv.writer(csv_file)

    writer.writerow(headers)

    for seed in SEEDS:

        for traffic in range(3):

            scenario = TRAFFIC[traffic]

            directory = os.path.join(
                OUTPUT_DIR,
                "seed_%d" % seed,
                scenario
            )

            baseline_energy = None

            for policy in range(4):

                path = os.path.join(
                    directory,
                    "policy_%d.log" % policy
                )

                p = performance.analyze(
                    path,
                    DEADLINE
                )

                e = energy.analyze(path)

                if int(p[1]) != e["delivered"]:

                    raise RuntimeError(
                        "Delivery count mismatch: "
                        + path
                    )

                if policy == 0:

                    baseline_energy = (
                        e["total_energy"]
                    )

                saving = (
                    100.0
                    * (baseline_energy - e["total_energy"])
                    / baseline_energy
                )

                writer.writerow([
                    seed,
                    scenario,
                    policy,
                    POLICIES[policy],
                    DURATION,
                    DEADLINE,
                    p[0],
                    p[1],
                    p[2],
                    p[3],
                    p[4],
                    p[5],
                    p[6],
                    p[7],
                    e["on_time"],
                    e["off_time"],
                    e["duty_cycle"],
                    e["wakeups"],
                    e["total_energy"],
                    e["energy_per_packet"],
                    saving
                ])

print("\n===== EXPERIMENTS COMPLETED =====")
print("Completed simulations: %d" % completed)
print("CSV file: %s" % csv_path)
