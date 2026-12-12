import os
import re
import sys

# Energy model parameters
P_ON_MW = 60.0
P_OFF_MW = 0.06
E_WAKE_MJ = 0.1

SIMULATION_SECONDS = float(os.environ.get("SIM_SECONDS", "15"))
NUM_SENSORS = 20

POLICIES = {
    0: "Always-on",
    1: "Fixed Sleep",
    2: "Queue-aware",
    3: "Queue + Delay-aware"
}


def parse_time(value):

    h, m, s = value.split(":")

    return (
        int(h) * 3600
        + int(m) * 60
        + float(s)
    )


def analyze(path):

    nodes = {}
    received = set()

    with open(path, "r") as f:

        for line in f:

            match = re.match(
                r"^(\d+:\d+:\d+\.\d+)\s+DEBUG \((\d+)\): (.*)",
                line
            )

            if not match:
                continue

            timestamp = parse_time(match.group(1))
            node_id = int(match.group(2))
            message = match.group(3)

            if timestamp >= SIMULATION_SECONDS:
                continue

            fields = dict(re.findall(
                r"(\w+)=(\d+)", message
            ))

            # Count unique packets at sink
            if message.startswith("RX:"):

                key = (
                    int(fields["source"]),
                    int(fields["seq"])
                )

                received.add(key)

            # Exclude sink from sensor energy
            if node_id == 0:
                continue

            # Initialize sensor state
            if "booted." in message:

                nodes[node_id] = {
                    "boot": timestamp,
                    "last": timestamp,
                    "state": "OFF",
                    "on_time": 0.0,
                    "off_time": 0.0,
                    "starts": 0,
                    "stops": 0
                }

                continue

            if node_id not in nodes:
                continue

            node = nodes[node_id]

            if message.startswith("RADIO_ON:"):
                new_state = "ON"

            elif message.startswith("RADIO_OFF:"):
                new_state = "OFF"

            else:
                continue

            if node["state"] == new_state:
                raise RuntimeError(
                    "Duplicate radio state for node %d"
                    % node_id
                )

            duration = timestamp - node["last"]

            if duration < 0:
                raise RuntimeError("Invalid event order")

            if node["state"] == "ON":
                node["on_time"] += duration
            else:
                node["off_time"] += duration

            if new_state == "ON":
                node["starts"] += 1
            else:
                node["stops"] += 1

            node["state"] = new_state
            node["last"] = timestamp

    if set(nodes.keys()) != set(
        range(1, NUM_SENSORS + 1)
    ):
        raise RuntimeError("Missing sensor nodes")

    total_on = 0.0
    total_off = 0.0
    total_starts = 0
    total_stops = 0
    total_wakeups = 0

    # Account for the final radio state
    for node_id, node in nodes.items():

        duration = (
            SIMULATION_SECONDS - node["last"]
        )

        if node["state"] == "ON":
            node["on_time"] += duration
        else:
            node["off_time"] += duration

        expected_time = (
            SIMULATION_SECONDS - node["boot"]
        )

        measured_time = (
            node["on_time"] + node["off_time"]
        )

        if abs(expected_time - measured_time) > 1e-6:
            raise RuntimeError(
                "Radio time mismatch: node %d"
                % node_id
            )

        total_on += node["on_time"]
        total_off += node["off_time"]

        total_starts += node["starts"]
        total_stops += node["stops"]

        # Exclude initial startup from wake-up count
        total_wakeups += max(
            0, node["starts"] - 1
        )

    total_time = total_on + total_off

    duty_cycle = (
        100.0 * total_on / total_time
    )

    energy_on = P_ON_MW * total_on

    energy_off = P_OFF_MW * total_off

    # Charge both initial startups and later wake-ups
    energy_startup = E_WAKE_MJ * total_starts

    total_energy = (
        energy_on
        + energy_off
        + energy_startup
    )

    delivered = len(received)

    energy_per_packet = (
        total_energy / delivered
        if delivered else None
    )

    return {
        "on_time": total_on,
        "off_time": total_off,
        "duty_cycle": duty_cycle,
        "starts": total_starts,
        "stops": total_stops,
        "wakeups": total_wakeups,
        "energy_on": energy_on,
        "energy_off": energy_off,
        "energy_startup": energy_startup,
        "total_energy": total_energy,
        "delivered": delivered,
        "energy_per_packet": energy_per_packet
    }



if __name__ == "__main__":
    results_dir = (
        sys.argv[1] if len(sys.argv) > 1
        else "results"
    )

    baseline = None

    print("===== RADIO ENERGY ANALYSIS =====")
    print("Sensors: %d" % NUM_SENSORS)
    print("Duration: %.1f s" % SIMULATION_SECONDS)
    print("P_ON: %.3f mW" % P_ON_MW)
    print("P_OFF: %.3f mW" % P_OFF_MW)
    print("E_START: %.3f mJ" % E_WAKE_MJ)

    for policy in range(4):

        path = os.path.join(
            results_dir,
            "policy_%d.log" % policy
        )

        r = analyze(path)

        if policy == 0:
            baseline = r["total_energy"]

        saving = (
            100.0
            * (baseline - r["total_energy"])
            / baseline
        )

        print("\nPolicy: %s" % POLICIES[policy])
        print("-" * 45)

        print("Radio ON time (s): %.4f" % r["on_time"])
        print("Radio OFF time (s): %.4f" % r["off_time"])
        print("Duty Cycle (%%): %.4f" % r["duty_cycle"])

        print("Radio starts: %d" % r["starts"])
        print("Radio stops: %d" % r["stops"])
        print("Wake-ups: %d" % r["wakeups"])

        print("Active Energy (mJ): %.4f" % r["energy_on"])
        print("Sleep Energy (mJ): %.4f" % r["energy_off"])

        print("Startup Energy (mJ): %.4f"
              % r["energy_startup"])

        print("Total Energy (mJ): %.4f"
              % r["total_energy"])

        print("Mean Energy per Sensor (mJ): %.4f"
              % (r["total_energy"] / NUM_SENSORS))

        print("Energy Saving (%%): %.4f" % saving)

        print("Delivered Packets: %d" % r["delivered"])

        if r["energy_per_packet"] is not None:

            print("Energy per Delivered Packet (mJ): %.4f"
                  % r["energy_per_packet"])

        else:

            print("Energy per Delivered Packet: N/A")

    print("\nEnergy analysis completed.")
