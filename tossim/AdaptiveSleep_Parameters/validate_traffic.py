import os
import re
import sys

NS_PER_SECOND = 1000000000
TICKS_PER_SECOND = 1024

# One TinyOS tick, rounded up to integer nanoseconds
TOLERANCE_NS = (
    NS_PER_SECOND + TICKS_PER_SECOND - 1
) // TICKS_PER_SECOND


def parse_time_ns(value):

    h, m, s = value.split(":")
    seconds, fraction = s.split(".")

    return (
        (int(h) * 3600
         + int(m) * 60
         + int(seconds)) * NS_PER_SECOND
        + int(fraction.ljust(9, "0"))
    )


def get_generated(path):

    packets = {}

    with open(path, "r") as f:

        for line in f:

            match = re.search(
                r"^(\d+:\d+:\d+\.\d+).*?"
                r"(?:ENQUEUE|OVERFLOW): "
                r"node=(\d+) seq=(\d+)",
                line
            )

            if not match:
                continue

            timestamp = parse_time_ns(
                match.group(1)
            )

            key = (
                int(match.group(2)),
                int(match.group(3))
            )

            if key in packets:
                raise RuntimeError(
                    "Duplicate generation: %s"
                    % str(key)
                )

            packets[key] = timestamp

    return packets


def validate_scenario(directory):

    baseline = get_generated(
        os.path.join(
            directory,
            "policy_0.log"
        )
    )

    if not baseline:
        raise RuntimeError("No generated packets")

    all_passed = True

    for policy in [1, 2, 3]:

        current = get_generated(
            os.path.join(
                directory,
                "policy_%d.log" % policy
            )
        )

        common = set(baseline) & set(current)

        missing = set(baseline) - set(current)
        extra = set(current) - set(baseline)

        differences = [
            abs(baseline[key] - current[key])
            for key in common
        ]

        max_difference = (
            max(differences)
            if differences else 0
        )

        violations = sum(
            1 for diff in differences
            if diff > TOLERANCE_NS
        )

        passed = (
            not missing
            and not extra
            and not violations
        )

        print(
            "Policy %d | Generated=%d | "
            "Missing=%d | Extra=%d | "
            "MaxDiff=%d ns | Violations=%d | %s"
            % (
                policy,
                len(current),
                len(missing),
                len(extra),
                max_difference,
                violations,
                "PASS" if passed else "FAIL"
            )
        )

        if not passed:
            all_passed = False

    return all_passed


if __name__ == "__main__":

    results_dir = (
        sys.argv[1]
        if len(sys.argv) > 1
        else "results"
    )

    print("===== TRAFFIC VALIDATION =====")

    print("Tolerance: %d ns" % TOLERANCE_NS)

    all_passed = True

    for scenario in ["low", "high", "bursty"]:

        print("\nScenario: %s" % scenario)

        passed = validate_scenario(
            os.path.join(
                results_dir,
                scenario
            )
        )

        if not passed:
            all_passed = False

    if all_passed:

        print(
            "\nAll traffic consistency checks passed."
        )

    else:

        print("\nTraffic validation failed.")
        sys.exit(1)
