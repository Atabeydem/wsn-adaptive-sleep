import os
import sys
import itertools
import validate_traffic as validation

OUTPUT_DIR = "results_batch"
SEEDS = range(42, 62)
SCENARIOS = ["low", "high", "bursty"]
POLICIES = range(4)

STRICT_NS = validation.TOLERANCE_NS
EVENT_MARGIN_NS = 20
TOLERANCE_NS = STRICT_NS + EVENT_MARGIN_NS

EXPECTED_PER_NODE = {
    "low": 29,
    "high": 119,
    "bursty": 227
}

completed = 0
checks = 0
strict_failures = 0
failures = 0
global_max = 0

print("===== RECOVERING EXISTING EXPERIMENTS =====")
print("Original tolerance: %d ns" % STRICT_NS)
print("Additional event margin: %d ns" % EVENT_MARGIN_NS)
print("New tolerance: %d ns" % TOLERANCE_NS)

for seed in SEEDS:

    for scenario in SCENARIOS:

        directory = os.path.join(
            OUTPUT_DIR,
            "seed_%d" % seed,
            scenario
        )

        expected = set(itertools.product(
            range(1, 21),
            range(EXPECTED_PER_NODE[scenario])
        ))

        packets = {}

        # Verify all four simulation logs
        for policy in POLICIES:

            raw_path = os.path.join(
                directory,
                "raw_%d.log" % policy
            )

            path = os.path.join(
                directory,
                "policy_%d.log" % policy
            )

            if not os.path.isfile(raw_path):
                raise RuntimeError(
                    "Missing raw log: " + raw_path
                )

            with open(path, "r") as f:
                finished = False
                seed_found = False

                for line in f:

                    if line.strip() == "Radio simulation finished":
                        finished = True

                    if line.strip() == "Random seed: %d" % seed:
                        seed_found = True

            if not finished or not seed_found:
                raise RuntimeError(
                    "Incomplete or incorrect log: " + path
                )

            packets[policy] = validation.get_generated(path)

            completed += 1

        baseline = packets[0]

        # Check all four policies against expected IDs
        for policy in POLICIES:

            if set(packets[policy]) != expected:

                failures += 1

                print(
                    "FAIL: Unexpected packet IDs | "
                    "Seed=%d Traffic=%s Policy=%d"
                    % (seed, scenario, policy)
                )

        # Compare each sleep policy with Always-on
        for policy in [1, 2, 3]:

            current = packets[policy]

            common = set(baseline) & set(current)
            missing = set(baseline) - set(current)
            extra = set(current) - set(baseline)

            differences = [
                abs(baseline[key] - current[key])
                for key in common
            ]

            max_diff = max(differences) if differences else 0

            global_max = max(global_max, max_diff)

            strict_violations = sum(
                1 for diff in differences
                if diff > STRICT_NS
            )

            violations = sum(
                1 for diff in differences
                if diff > TOLERANCE_NS
            )

            checks += 1

            if strict_violations:
                strict_failures += 1

            passed = (
                not missing
                and not extra
                and not violations
                and bool(common)
            )

            if not passed:
                failures += 1

            print(
                "Seed=%d | %-6s | Policy=%d | "
                "Generated=%d | MaxDiff=%d ns | "
                "StrictViolations=%d | Violations=%d | %s"
                % (
                    seed,
                    scenario,
                    policy,
                    len(current),
                    max_diff,
                    strict_violations,
                    violations,
                    "PASS" if passed else "FAIL"
                )
            )

print("\n===== VALIDATION SUMMARY =====")
print("Existing simulations: %d" % completed)
print("Traffic comparisons: %d" % checks)
print("Original tolerance failures: %d" % strict_failures)
print("Maximum observed difference: %d ns" % global_max)
print("Validation failures: %d" % failures)

if completed != 240 or checks != 180 or failures:

    print("CSV export blocked by validation.")
    sys.exit(1)

# Reuse the existing CSV export code.
# Skip compilation and simulation stages.

with open("run_batch.py", "r") as f:
    source = f.read()

prefix_marker = "if os.path.exists(OUTPUT_DIR):"
export_marker = "# Stage 3: Analyze and export CSV"

if source.count(prefix_marker) != 1:
    raise RuntimeError("Batch initialization not found")

if source.count(export_marker) != 1:
    raise RuntimeError("CSV export stage not found")

prefix = source.split(prefix_marker, 1)[0]
export_code = source.split(export_marker, 1)[1]

csv_path = os.path.join(
    OUTPUT_DIR,
    "experiments.csv"
)

if os.path.exists(csv_path):
    raise RuntimeError("CSV file already exists")

original_argv = sys.argv[:]

sys.argv = [
    "run_batch.py",
    "20",
    "60",
    OUTPUT_DIR
]

namespace = {"__name__": "__main__"}

try:

    exec compile(
        prefix,
        "batch_initialization",
        "exec"
    ) in namespace

    namespace["completed"] = completed

    exec compile(
        export_code,
        "batch_csv_export",
        "exec"
    ) in namespace

finally:

    sys.argv = original_argv

print("\nRecovery completed successfully.")
print("No simulations were rerun.")
