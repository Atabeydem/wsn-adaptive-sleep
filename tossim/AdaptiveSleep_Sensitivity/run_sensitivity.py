import os
import sys
import csv
import re
import subprocess

if len(sys.argv) != 3:
    print("Usage: python run_sensitivity.py NUM_SEEDS OUTPUT_DIR")
    sys.exit(1)

NUM_SEEDS = int(sys.argv[1])
OUTPUT_DIR = sys.argv[2]

if not 1 <= NUM_SEEDS <= 20:
    raise RuntimeError("NUM_SEEDS must be between 1 and 20")

DURATION = 60
DEADLINE = 1.0

os.environ["SIM_SECONDS"] = str(DURATION)

import analyze_results as performance
import analyze_energy as energy
import validate_traffic as validation

REFERENCE = "../AdaptiveSleep_Experiments/results_batch"

SEEDS = range(42, 42 + NUM_SEEDS)

SLEEP_VALUES = [128, 256, 512, 1024]

SCENARIOS = {
    0: "low",
    1: "high",
    2: "bursty"
}

TOLERANCE_NS = validation.TOLERANCE_NS + 20

if os.path.exists(OUTPUT_DIR):
    raise RuntimeError("Output directory already exists")

os.makedirs(OUTPUT_DIR)

total_runs = 3 * len(SLEEP_VALUES) * NUM_SEEDS
completed = 0

headers = [
    "seed",
    "traffic",
    "fixed_sleep_ticks",
    "fixed_sleep_s",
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
    "duty_cycle_pct",
    "wakeups",
    "total_energy_mj",
    "energy_per_packet_mj",
    "energy_saving_pct"
]

csv_path = os.path.join(
    OUTPUT_DIR, "sensitivity.csv"
)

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

                    if timestamp >= DURATION * 1000000000:
                        continue

                target.write(line)

    if not finished:
        raise RuntimeError("Incomplete simulation")


with open(csv_path, "wb") as output:

    writer = csv.writer(output)
    writer.writerow(headers)

    for traffic in range(3):

        scenario = SCENARIOS[traffic]

        for sleep_ticks in SLEEP_VALUES:

            with open("PolicyConfig.h", "w") as config:

                config.write(
                    "#ifndef POLICY_CONFIG_H\n"
                    "#define POLICY_CONFIG_H\n"
                    "#define SCHED_POLICY 1\n"
                    "#define TRAFFIC_SCENARIO %d\n"
                    "#define FIXED_SLEEP_TICKS %d\n"
                    "#endif\n"
                    % (traffic, sleep_ticks)
                )

            build_path = os.path.join(
                OUTPUT_DIR,
                "build_%s_%d.log" % (
                    scenario, sleep_ticks
                )
            )

            run_command(
                ["make", "micaz", "sim"],
                build_path
            )

            for seed in SEEDS:

                os.environ["SIM_SEED"] = str(seed)

                name = "%s_sleep%d_seed%d" % (
                    scenario, sleep_ticks, seed
                )

                raw_path = os.path.join(
                    OUTPUT_DIR, name + "_raw.log"
                )

                log_path = os.path.join(
                    OUTPUT_DIR, name + ".log"
                )

                run_command(
                    [sys.executable, "run_sim.py"],
                    raw_path
                )

                filter_log(raw_path, log_path)

                # Verify the actual sleep decisions
                decisions = []

                with open(log_path, "r") as log:

                    for line in log:

                        if "SLEEP_DECISION:" in line:

                            match = re.search(
                                r"sleep=(\d+)", line
                            )

                            if match:
                                decisions.append(
                                    int(match.group(1))
                                )

                if not decisions or set(decisions) != set([sleep_ticks]):
                    raise RuntimeError(
                        "Incorrect sleep configuration: " + name
                    )

                # Compare traffic with original Always-on
                reference_path = os.path.join(
                    REFERENCE,
                    "seed_%d" % seed,
                    scenario,
                    "policy_0.log"
                )

                baseline = validation.get_generated(
                    reference_path
                )

                current = validation.get_generated(
                    log_path
                )

                if not baseline or set(baseline) != set(current):

                    raise RuntimeError(
                        "Packet identity mismatch: " + name
                    )

                max_diff = max(
                    abs(baseline[key] - current[key])
                    for key in baseline
                )

                if max_diff > TOLERANCE_NS:

                    raise RuntimeError(
                        "Traffic timing mismatch: %s (%d ns)"
                        % (name, max_diff)
                    )

                # Calculate performance and energy
                p = performance.analyze(
                    log_path, DEADLINE
                )

                e = energy.analyze(log_path)

                reference_energy = energy.analyze(
                    reference_path
                )["total_energy"]

                if int(p[1]) != e["delivered"]:
                    raise RuntimeError("Delivery count mismatch")

                saving = 100.0 * (
                    1.0 - e["total_energy"] / reference_energy
                )

                writer.writerow([
                    seed,
                    scenario,
                    sleep_ticks,
                    sleep_ticks / 1024.0,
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
                    e["duty_cycle"],
                    e["wakeups"],
                    e["total_energy"],
                    e["energy_per_packet"],
                    saving
                ])

                output.flush()

                completed += 1

                print(
                    "[%d/%d] %s | Sleep=%.3f s | "
                    "Seed=%d | PDR=%s%% | Latency=%s s | "
                    "Energy=%.2f mJ | PASS"
                    % (
                        completed,
                        total_runs,
                        scenario,
                        sleep_ticks / 1024.0,
                        seed,
                        p[3],
                        p[4],
                        e["total_energy"]
                    )
                )

                sys.stdout.flush()

print("\n===== SENSITIVITY ANALYSIS COMPLETED =====")
print("Completed simulations: %d" % completed)
print("CSV file: %s" % csv_path)
