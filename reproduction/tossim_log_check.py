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
  eligible    generated packets whose deadline (gen + D) is strictly before
              the horizon, as in analyze_all_deadlines.py
  on time     delivered with latency <= D (inclusive)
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
      Every reference row in scope must have a log; a missing log, or a log
      with no reference row, fails the check. Scope: the four primary
      policies, optionally narrowed with --seeds and --traffic.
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

    eligible = [k for k, g in gen_time.items() if g + deadline < horizon]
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


# Columns compared in --batch mode, with an ABSOLUTE tolerance for each.
# The first five are written rounded to 4 decimals ("%.4f"), so the true value
# may differ from the CSV by at most half a unit in the last place (5e-5).
# The others are stored at full precision and must agree to float rounding.
INT_COLS = ["generated", "delivered", "overflow", "wakeups",
            "eligible_packets", "eligible_on_time", "eligible_missed"]
ROUNDED_4DP_TOL = 5e-5 + 1e-12
ABS_TOL = {
    "delivery_rate_pct": ROUNDED_4DP_TOL,
    "mean_latency_s": ROUNDED_4DP_TOL,
    "p95_latency_s": ROUNDED_4DP_TOL,
    "deadline_violation_pct": ROUNDED_4DP_TOL,
    "on_time_delivery_pct": ROUNDED_4DP_TOL,
    "radio_on_time_s": 1e-9,
    "radio_off_time_s": 1e-9,
    "duty_cycle_pct": 1e-9,
    "total_energy_mj": 1e-6,
    "deadline_miss_rate_pct": 1e-9,
}
NAME_TO_ID = {name: pid for pid, name in POLICIES.items()}
for _name, _aliases in ALIASES.items():
    for _alias in _aliases:
        NAME_TO_ID[_alias] = NAME_TO_ID[_name]


def value_matches(col, reference, mine):
    """True when a reproduced value agrees with the reference CSV value."""
    if col in INT_COLS:
        return int(float(reference)) == mine
    return abs(float(reference) - mine) <= ABS_TOL[col]


def compare_batch(results_dir, reference_csv, duration, deadline,
                  seeds=None, traffics=None, out=print):
    """Compare every run in scope; return 0 only if all match and none is missing."""
    def in_scope(seed, traffic):
        return (seeds is None or seed in seeds) and (traffics is None or traffic in traffics)

    expected = {}                                   # (seed, traffic, policy_id) -> row
    with open(reference_csv) as fh:
        for row in csv.DictReader(fh):
            pid = NAME_TO_ID.get(row["policy"])
            seed, traffic = int(row["seed"]), row["traffic"]
            if pid is None or not in_scope(seed, traffic):
                continue                            # e.g. "Fixed 125 ms" sweep rows
            key = (seed, traffic, pid)
            if key in expected:
                raise SystemExit(f"{reference_csv}: duplicate row for {key}")
            expected[key] = row

    found = {}
    for log in Path(results_dir).glob("seed_*/*/raw_*.log"):
        seed = int(log.parent.parent.name.split("_")[1])
        traffic = log.parent.name
        pid = int(log.stem.split("_")[1])
        if in_scope(seed, traffic):
            found[(seed, traffic, pid)] = log

    missing = sorted(set(expected) - set(found))
    unexpected = sorted(set(found) - set(expected))
    mismatches = []
    for key in sorted(set(expected) & set(found)):
        row = expected[key]
        with open(found[key]) as fh:
            mine = analyze(fh, duration, deadline)
        for col in INT_COLS + list(ABS_TOL):
            if col not in row or row[col] in ("", "N/A"):
                continue
            if mine[col] is None or not value_matches(col, row[col], mine[col]):
                mismatches.append((*key, col, row[col], mine[col]))

    checked = len(set(expected) & set(found))
    out(f"runs expected: {len(expected)}")
    out(f"runs checked: {checked}")
    out(f"missing logs: {len(missing)}")
    for seed, traffic, pid in missing[:50]:
        out(f"  missing seed_{seed}/{traffic}/raw_{pid}.log ({POLICIES[pid]})")
    out(f"logs without a reference row: {len(unexpected)}")
    for seed, traffic, pid in unexpected[:50]:
        out(f"  unexpected seed_{seed}/{traffic}/raw_{pid}.log")
    out(f"mismatching values: {len(mismatches)}")
    for m in mismatches[:50]:
        out("  seed=%s traffic=%s policy=%s %s: reference=%s mine=%s" % m)
    ok = checked > 0 and not (missing or unexpected or mismatches)
    out("RESULT: " + ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("log", nargs="?", help="one raw TOSSIM log")
    ap.add_argument("--batch", help="run_batch.py output folder")
    ap.add_argument("--reference", help="CSV to compare with in --batch mode")
    ap.add_argument("--duration", type=float, default=60.0)
    ap.add_argument("--deadline", type=float, default=1.0)
    ap.add_argument("--seeds", type=int, nargs="+",
                    help="limit --batch scope to these seeds (e.g. 42 43)")
    ap.add_argument("--traffic", nargs="+", choices=["low", "high", "bursty"],
                    help="limit --batch scope to these traffic scenarios")
    a = ap.parse_args(argv)

    if a.batch:
        if not a.reference:
            ap.error("--batch needs --reference")
        return compare_batch(a.batch, a.reference, a.duration, a.deadline,
                             seeds=set(a.seeds) if a.seeds else None,
                             traffics=set(a.traffic) if a.traffic else None)
    if not a.log:
        ap.error("give a LOG file or --batch")
    with open(a.log) as fh:
        for k, v in analyze(fh, a.duration, a.deadline).items():
            print(f"{k:24s} {v}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
