import os
import re
import sys
import math

POLICIES = {
    0: "Always-on",
    1: "Fixed Sleep",
    2: "Queue-aware",
    3: "Queue + Delay-aware"
}

def parse_time(value):
    h, m, s = value.split(":")
    return int(h) * 3600 + int(m) * 60 + float(s)

def percentile95(values):
    if not values:
        return None

    values = sorted(values)
    index = int(math.ceil(0.95 * len(values))) - 1
    return values[index]

def fmt(value):
    if value is None:
        return "N/A"
    return "%.4f" % value

def analyze(path, deadline):

    generated = {}
    received = {}
    overflow = set()

    with open(path, "r") as f:

        for line in f:

            match = re.match(
                r"^(\d+:\d+:\d+\.\d+)\s+DEBUG \(\d+\): (.*)",
                line
            )

            if not match:
                continue

            timestamp = parse_time(match.group(1))
            message = match.group(2)

            if timestamp >= float(os.environ.get("SIM_SECONDS", "15")):
                continue

            fields = dict(re.findall(
                r"(\w+)=(\d+)", message
            ))

            if message.startswith("ENQUEUE:"):

                key = (
                    int(fields["node"]),
                    int(fields["seq"])
                )

                generated[key] = timestamp

            elif message.startswith("OVERFLOW:"):

                key = (
                    int(fields["node"]),
                    int(fields["seq"])
                )

                generated[key] = timestamp
                overflow.add(key)

            elif message.startswith("RX:"):

                key = (
                    int(fields["source"]),
                    int(fields["seq"])
                )

                if key not in received:
                    received[key] = timestamp

    n_generated = len(generated)

    latencies = []

    for key, rx_time in received.items():

        if key in generated:

            latency = rx_time - generated[key]

            latencies.append(latency)

    n_delivered = len(latencies)

    n_overflow = len(overflow)

    if latencies:

        mean_latency = (
            sum(latencies) / float(n_delivered)
        )

        p95_latency = percentile95(latencies)

        late = sum(
            1 for value in latencies
            if value > deadline
        )

        violation_rate = (
            100.0 * late / n_delivered
        )

    else:

        mean_latency = None
        p95_latency = None
        violation_rate = None
        late = 0

    on_time = n_delivered - late

    delivery_rate = (
        100.0 * n_delivered / n_generated
        if n_generated else None
    )

    on_time_rate = (
        100.0 * on_time / n_generated
        if n_generated else None
    )

    return [
        n_generated,
        n_delivered,
        n_overflow,
        fmt(delivery_rate),
        fmt(mean_latency),
        fmt(p95_latency),
        fmt(violation_rate),
        fmt(on_time_rate)
    ]


if __name__ == "__main__":
    if len(sys.argv) != 3:

        print("Usage:")
        print("python analyze_results.py RESULTS_DIR DEADLINE")
        sys.exit(1)

    results_dir = sys.argv[1]
    deadline = float(sys.argv[2])

    print("Deadline: %.2f seconds" % deadline)
    print("=" * 55)

    for policy in range(4):

        path = os.path.join(
            results_dir,
            "policy_%d.log" % policy
        )

        values = analyze(path, deadline)

        print("\nPolicy: %s" % POLICIES[policy])
        print("Generated: %s" % values[0])
        print("Delivered: %s" % values[1])
        print("Overflow: %s" % values[2])
        print("Delivery Rate (%%): %s" % values[3])
        print("Mean Latency (s): %s" % values[4])
        print("P95 Latency (s): %s" % values[5])
        print("Deadline Violation (%%): %s" % values[6])
        print("On-time Delivery (%%): %s" % values[7])

    print("\nAnalysis completed.")
