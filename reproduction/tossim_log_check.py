"""Independent check of TOSSIM V1 metrics from raw radio logs (Python 3).

Written from the metric definitions in tossim/README.md and the log format
produced by RadioTestC.nc, without reusing the original analysis scripts,
so it can be used to cross-check them.

Definitions used
  generated   ENQUEUE + OVERFLOW events of sensors before the horizon
  delivered   unique (source, seq) RX events at the sink before the horizon,
              for packets that were generated
  latency     first sink RX time - generation time (delivered packets only)
  P95         nearest rank
  eligible    generated packets whose deadline (gen + D) is <= the horizon
  DMR         100 * (eligible - eligible delivered within D) / eligible
  energy (mJ) sum over sensors (sink excluded) of
              60 * ON_s + 0.06 * OFF_s + 0.1 * radio starts
              Each sensor is OFF from its boot message, then follows its
              RADIO_ON / RADIO_OFF events up to the horizon. Wake-ups are
              radio starts minus the initial start.

Usage
  python reproduction/tossim_log_check.py LOG [--duration 60] [--deadline 1.0]
  python reproduction/tossim_log_check.py --batch RESULTS_DIR --reference CSV
      RESULTS_DIR is a run_batch.py output folder (seed_*/<traffic>/raw_<p>.log).
      Every run is compared with the matching row of the reference CSV.
"""
import argparse
import csv
import math
import re
import sys
from pathlib import Path

LINE = re.compile(r"^(\d+):(\d+):(\d+)\.(\d+)\s+DEBUG \((\d+)\): (.*)$")
FIELD = re.compile(r"(\w+)=(\d+)")

P_ON_MW, P_OFF_MW, E_START_MJ = 60.0, 0.06, 0.1
POLICIES = {0: "Always-on", 1: "Fixed Sleep", 2: "Queue-aware", 3: "Queue + Delay-aware"}
# Names used for the same policies in combined_480_with_deadline.csv
ALIASES = {"Fixed Sleep": ("Fixed 2000 ms",), "Queue + Delay-aware": ("Proposed",)}


def parse_ns(h, m, s, frac):
    """TOSSIM time string -> integer nanoseconds (no float rounding)."""
    frac = (frac + "000000000")[:9]
    return ((int(h) * 60 + int(m)) * 60 + int(s)) * 1_000_000_000 + int(frac)


def events(lines):
    """Yield (time_ns, node_id, message) for every DEBUG line."""
    for line in lines:
        m = LINE.match(line.rstrip("\n"))
        if m:
            yield parse_ns(*m.group(1, 2, 3, 4)), int(m.group(5)), m.group(6)


def nearest_rank_p95(values):
    if not values:
        return None
    v = sorted(values)
    return v[math.ceil(0.95 * len(v)) - 1]


def analyze(lines, duration_s=60.0, deadline_s=1.0, sink=0):
    horizon = round(duration_s * 1e9)
    deadline = round(deadline_s * 1e9)

    gen_time = {}            # (node, seq) -> ns
    overflow = 0
    first_rx = {}            # (node, seq) -> ns
    radio = {}               # node -> {"on": bool, "since": ns, "on_ns", "off_ns", "starts"}

    def advance(st, t):
        span = t - st["since"]
        st["on_ns" if st["on"] else "off_ns"] += span
        st["since"] = t

    for t, node, msg in events(lines):
        if t >= horizon:
            continue
        kind = msg.split(":", 1)[0]
        f = {k: int(v) for k, v in FIELD.findall(msg)}

        if node != sink and msg.startswith(f"Node {node} booted"):
            radio[node] = {"on": False, "since": t, "on_ns": 0, "off_ns": 0, "starts": 0}
        elif kind in ("ENQUEUE", "OVERFLOW") and node != sink:
            gen_time.setdefault((f["node"], f["seq"]), t)
            overflow += kind == "OVERFLOW"
        elif kind == "RX" and node == sink:
            first_rx.setdefault((f["source"], f["seq"]), t)
        elif kind in ("RADIO_ON", "RADIO_OFF") and node != sink:
            st = radio.setdefault(node, {"on": False, "since": t, "on_ns": 0,
                                         "off_ns": 0, "starts": 0})
            advance(st, t)
            st["on"] = kind == "RADIO_ON"
            st["starts"] += kind == "RADIO_ON"

    for st in radio.values():
        advance(st, horizon)

    lat = {k: first_rx[k] - g for k, g in gen_time.items() if k in first_rx}
    generated, delivered = len(gen_time), len(lat)
    lat_s = [v / 1e9 for v in lat.values()]
    late = sum(v > deadline for v in lat.values())
    on_time = delivered - late

    eligible = [k for k, g in gen_time.items() if g + deadline <= horizon]
    eligible_on_time = sum(1 for k in eligible if k in lat and lat[k] <= deadline)

    on_s = sum(st["on_ns"] for st in radio.values()) / 1e9
    off_s = sum(st["off_ns"] for st in radio.values()) / 1e9
    starts = sum(st["starts"] for st in radio.values())
    energy = P_ON_MW * on_s + P_OFF_MW * off_s + E_START_MJ * starts

    def pct(a, b):
        return 100.0 * a / b if b else None

    return {
        "generated": generated,
        "delivered": delivered,
        "overflow": overflow,
        "delivery_rate_pct": pct(delivered, generated),
        "mean_latency_s": sum(lat_s) / delivered if delivered else None,
        "p95_latency_s": nearest_rank_p95(lat_s),
        "deadline_violation_pct": pct(late, delivered),
        "on_time_delivery_pct": pct(on_time, generated),
        "radio_on_time_s": on_s,
        "radio_off_time_s": off_s,
        "duty_cycle_pct": pct(on_s, on_s + off_s),
        "wakeups": sum(max(0, st["starts"] - 1) for st in radio.values()),
        "total_energy_mj": energy,
        "eligible_packets": len(eligible),
        "eligible_on_time": eligible_on_time,
        "eligible_missed": len(eligible) - eligible_on_time,
        "deadline_miss_rate_pct": pct(len(eligible) - eligible_on_time, len(eligible)),
    }


# Columns compared in --batch mode, with the tolerance for each.
# CSV values are rounded to 4 decimals for some columns, so allow 5e-5.
INT_COLS = ["generated", "delivered", "overflow", "wakeups",
            "eligible_packets", "eligible_on_time", "eligible_missed"]
FLOAT_COLS = {"delivery_rate_pct": 5e-5, "mean_latency_s": 5e-5, "p95_latency_s": 5e-5,
              "deadline_violation_pct": 5e-5, "on_time_delivery_pct": 5e-5,
              "radio_on_time_s": 1e-6, "radio_off_time_s": 1e-6,
              "total_energy_mj": 1e-4, "deadline_miss_rate_pct": 5e-5}


def compare_batch(results_dir, reference_csv, duration, deadline):
    ref = {}
    with open(reference_csv) as fh:
        for row in csv.DictReader(fh):
            ref[(int(row["seed"]), row["traffic"], row["policy"])] = row

    checked, mismatches = 0, []
    for log in sorted(Path(results_dir).glob("seed_*/*/raw_*.log")):
        seed = int(log.parent.parent.name.split("_")[1])
        traffic = log.parent.name
        policy = POLICIES[int(log.stem.split("_")[1])]
        row = next((ref[(seed, traffic, name)] for name in (policy, *ALIASES.get(policy, ()))
                    if (seed, traffic, name) in ref), None)
        if row is None:
            mismatches.append((seed, traffic, policy, "missing in reference", "", ""))
            continue
        with open(log) as fh:
            mine = analyze(fh, duration, deadline)
        checked += 1
        for col in INT_COLS:
            if col in row and row[col] != "" and int(float(row[col])) != mine[col]:
                mismatches.append((seed, traffic, policy, col, row[col], mine[col]))
        for col, tol in FLOAT_COLS.items():
            if col not in row or row[col] in ("", "N/A") or mine[col] is None:
                continue
            if abs(float(row[col]) - mine[col]) > tol * max(1.0, abs(float(row[col]))):
                mismatches.append((seed, traffic, policy, col, row[col], mine[col]))

    print(f"runs checked: {checked}")
    print(f"mismatching values: {len(mismatches)}")
    for m in mismatches[:50]:
        print("  seed=%s traffic=%s policy=%s %s: reference=%s mine=%s" % m)
    return 1 if mismatches or checked == 0 else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("log", nargs="?", help="one raw TOSSIM log")
    ap.add_argument("--batch", help="run_batch.py output folder")
    ap.add_argument("--reference", help="CSV to compare with in --batch mode")
    ap.add_argument("--duration", type=float, default=60.0)
    ap.add_argument("--deadline", type=float, default=1.0)
    a = ap.parse_args(argv)

    if a.batch:
        if not a.reference:
            ap.error("--batch needs --reference")
        return compare_batch(a.batch, a.reference, a.duration, a.deadline)
    if not a.log:
        ap.error("give a LOG file or --batch")
    with open(a.log) as fh:
        for k, v in analyze(fh, a.duration, a.deadline).items():
            print(f"{k:24s} {v}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
