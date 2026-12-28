"""Build demo/data.js for the live demo page (demo/index.html).

Replays the unchanged Python simulator (sim/) for low traffic, seed 0, and
records every wake-up, every wake-up move on packet arrival and every packet.
The policy objects are wrapped by a recorder; no simulator file is changed.
The battery race uses the TOSSIM V2 results (tossim/v2_analysis/data).

    python demo/build_demo_data.py
"""
import json
import sys
from collections import deque
from pathlib import Path

import csv

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from sim.config import SimConfig                      # noqa: E402
from sim.extensions import JointNoArrival             # noqa: E402
from sim.policies import Joint, QueueOnly             # noqa: E402
from sim.simulator import run                         # noqa: E402
from sim.traffic import generate                      # noqa: E402

SCENARIO, SEED, WINDOW = "low", 0, 180.0              # seconds shown in the demo
BATTERY_J = 27000.0


class Recorder:
    """Passes every call to the real policy and logs what happened."""

    def __init__(self, inner, cfg):
        self.inner, self.cfg = inner, cfg
        self.name, self.always_on = inner.name, inner.always_on
        self.wakes, self.moves, self.pkts, self.shadow = [], [], [], {}

    def init_node(self, nd):
        self.inner.init_node(nd)
        self.shadow[nd.id] = deque()

    def on_arrival(self, nd, f):
        old = nd.next_wake
        new = self.inner.on_arrival(nd, f)
        a = nd.queue[-1]
        self.shadow[nd.id].append(a)
        if new != old:
            self.moves.append((nd.id, a, old, new))
        return new

    def on_wake(self, nd, f, q_before, q_after):
        new = self.inner.on_wake(nd, f, q_before, q_after)
        r, T = self.cfg.radio, self.cfg.frame
        t_slot = f * T + nd.offset
        n = q_before - q_after
        for j in range(n):
            a = self.shadow[nd.id].popleft()
            done = t_slot + r.t_guard + (j + 1) * r.t_pkt + j * r.t_ack
            self.pkts.append((nd.id, a, done))
        # node.k is the queue rule's choice, so f + k is where it alone would wake
        self.wakes.append((nd.id, f, n, nd.k, new))
        return new


def replay(cfg, policy, arrivals):
    rec = Recorder(policy, cfg)
    metrics, _, delays = run(cfg, rec, arrivals, return_delays=True)
    # check: the reconstructed packets give exactly the simulator's delays
    mine = np.sort([d - a for _, a, d in rec.pkts if a >= cfg.warmup])
    assert len(mine) == len(delays) and np.allclose(mine, np.sort(delays), atol=1e-12)
    assert sum(len(q) for q in rec.shadow.values()) >= metrics["pending_at_end"]
    for nid, q in rec.shadow.items():                 # never delivered
        rec.pkts.extend((nid, a, None) for a in q)
    return rec, metrics


def window_run(cfg, rec):
    D = cfg.deadline
    pkts = sorted((p for p in rec.pkts if p[1] <= WINDOW), key=lambda p: p[1])
    return {
        "wakes": [[n, f, k_tx, k, nw] for n, f, k_tx, k, nw in rec.wakes
                  if f * cfg.frame <= WINDOW],
        "moves": [[n, round(a, 4), old, new] for n, a, old, new in rec.moves if a <= WINDOW],
        "pkts": [[n, round(a, 4), None if d is None else round(d, 4),
                  int(d is None or d - a > D)] for n, a, d in pkts],
    }


def main():
    cfg = SimConfig()
    r, T, V = cfg.radio, cfg.frame, cfg.radio.voltage
    arrivals = generate(SCENARIO, cfg.n_nodes, cfg.sim_time, SEED)
    policies = {"queue_only": QueueOnly(cfg), "qda": Joint(cfg),
                "qda_no_arrival": JointNoArrival(cfg)}

    runs, full = {}, {}
    for key, pol in policies.items():
        rec, m = replay(cfg, pol, arrivals)
        runs[key] = window_run(cfg, rec)
        full[key] = {"dmr": round(100 * m["deadline_miss_ratio"], 3),
                     "power_mW": round(m["avg_power_mW"], 4)}
        w = runs[key]["pkts"]
        decided = [p for p in w if p[1] + cfg.deadline <= WINDOW]
        print(f"{key:15s} full run: DMR {full[key]['dmr']:6.2f}%  "
              f"{full[key]['power_mW']:.4f} mW | window: {len(decided)} packets, "
              f"DMR {100 * sum(p[3] for p in decided) / len(decided):5.2f}%, "
              f"{len(runs[key]['wakes'])} wake-ups, {len(runs[key]['moves'])} moves")

    # strip default: the node whose first late Queue-only packet comes earliest after 8 s
    first_late = {}
    for n, a, d, late in runs["queue_only"]["pkts"]:
        if late and a > 8 and n not in first_late:
            first_late[n] = a
    default_node = min(first_late, key=first_late.get)

    def e_wake(n):
        t_listen = r.t_guard + n * r.t_ack
        t_active = r.t_wake + t_listen + n * r.t_pkt
        return V * (r.i_rx * (r.t_wake + t_listen) + r.i_tx * n * r.t_pkt
                    + r.i_sleep * (T - t_active))

    # battery race: TOSSIM V2, same formula as report_additions.py
    with open(ROOT / "tossim/v2_analysis/data/v2_combined.csv", newline="") as fh:
        v2 = list(csv.DictReader(fh))
    race = {}
    for s in ("low", "high", "bursty"):
        race[s] = []
        for p in ("Always-on", "Fixed 250 ms", "Queue-aware", "QDA V2"):
            g = [x for x in v2 if x["traffic"] == s and x["policy"] == p]
            mw = np.mean([1e3 * float(x["energy_j"]) / (float(x["radio_on_time_s"])
                          + float(x["radio_off_time_s"])) for x in g])
            race[s].append({"name": p, "mW": round(mw, 3),
                            "days": round(BATTERY_J / (mw / 1e3) / 86400, 1),
                            "dmr": round(np.mean([float(x["deadline_miss_rate_pct"]) for x in g]), 2),
                            "n": len(g)})
        print(s, [(x["name"], x["days"], x["dmr"], x["n"]) for x in race[s]])

    meta = {"scenario": SCENARIO, "seed": SEED, "window": WINDOW, "n": cfg.n_nodes,
            "T": T, "slot": cfg.slot, "D": cfg.deadline, "alpha": 0.75, "B": cfg.batch,
            "eWake": [e_wake(n) for n in range(cfg.batch + 1)], "eSleep": V * r.i_sleep * T,
            "full": full, "defaultNode": default_node}
    data = {"meta": meta, "runs": runs, "race": race}
    out = Path(__file__).with_name("data.js")
    out.write_text("window.DEMO = " + json.dumps(data, separators=(",", ":")) + ";\n")
    print(f"default node {default_node}; wrote {out} ({out.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
