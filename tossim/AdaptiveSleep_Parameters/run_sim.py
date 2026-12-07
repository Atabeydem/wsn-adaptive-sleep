from TOSSIM import Tossim
import sys
import os

# Simulation configuration
NUM_SENSORS = 20
SINK_ID = 0
SEED = int(os.environ.get("SIM_SEED", "42"))
SIMULATION_SECONDS = int(os.environ.get("SIM_SECONDS", "15"))

t = Tossim([])
t.randomSeed(SEED)

radio = t.radio()

t.addChannel("RadioTest", sys.stdout)

# ==============================
# Network topology
# ==============================

for node_id in range(1, NUM_SENSORS + 1):

    radio.add(node_id, SINK_ID, -45.0)
    radio.add(SINK_ID, node_id, -45.0)

# Shared wireless medium
for source in range(1, NUM_SENSORS + 1):

    for destination in range(1, NUM_SENSORS + 1):

        if source != destination:

            radio.add(
                source,
                destination,
                -55.0
            )

# ==============================
# Noise model
# ==============================

noise_values = [
    -100, -99, -98, -101, -100
]

for node_id in range(NUM_SENSORS + 1):

    node = t.getNode(node_id)

    for i in range(200):

        node.addNoiseTraceReading(
            noise_values[i % len(noise_values)]
        )

    node.createNoiseModel()

# ==============================
# Boot nodes
# ==============================

ticks_per_second = t.ticksPerSecond()

t.getNode(SINK_ID).bootAtTime(1)

for node_id in range(1, NUM_SENSORS + 1):

    boot_time = (
        0.1 + (node_id - 1) * 0.02
    )

    t.getNode(node_id).bootAtTime(
        int(boot_time * ticks_per_second)
    )

# ==============================
# Run simulation
# ==============================

print("Radio simulation started")
print("Sensors: %d" % NUM_SENSORS)
print("Sink: %d" % SINK_ID)
print("Random seed: %d" % SEED)

end_time = (
    SIMULATION_SECONDS * ticks_per_second
)

event_count = 0
MAX_EVENTS = 5000000

while t.time() < end_time:

    if event_count >= MAX_EVENTS:
        raise RuntimeError("Event limit reached")

    if not t.runNextEvent():
        raise RuntimeError(
            "Simulation stopped before target time"
        )

    event_count += 1

print("Processed events: %d" % event_count)
print("Radio simulation finished")
