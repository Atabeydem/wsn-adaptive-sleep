"""Slot-based simulator: N nodes, single-hop TDMA to an always-awake sink."""
from collections import deque

import numpy as np


class Node:
    __slots__ = ("id", "offset", "queue", "k", "next_wake", "arr", "ptr",
                 "energy", "wakes")

    def __init__(self, node_id, offset, arrivals):
        self.id, self.offset, self.arr = node_id, offset, arrivals
        self.queue = deque()
        self.ptr = 0
        self.energy = 0.0
        self.wakes = 0
        self.k = 1
        self.next_wake = 0


def run(cfg, policy, arrivals, trace_node=None, return_delays=False):
    """Run one simulation. Returns (metrics dict, trace list[, delays array])."""
    r, T, B, V = cfg.radio, cfg.frame, cfg.batch, cfg.radio.voltage
    t_pkt, n_frames = r.t_pkt, int(cfg.sim_time // T)

    nodes = [Node(i, i * cfg.slot, arrivals[i]) for i in range(cfg.n_nodes)]
    for nd in nodes:
        policy.init_node(nd)

    e_sleep_frame = V * r.i_sleep * T
    e_on_frame = V * r.i_rx * T
    delays, generated, dropped, trace = [], 0, 0, []

    for f in range(n_frames):
        for nd in nodes:
            t_slot = f * T + nd.offset
            measuring = t_slot >= cfg.warmup

            # 1) arrivals since this node's previous slot
            arr, p = nd.arr, nd.ptr
            while p < len(arr) and arr[p] <= t_slot:
                a = arr[p]
                p += 1
                counted = a >= cfg.warmup
                generated += counted
                if len(nd.queue) >= cfg.q_max:
                    dropped += counted
                    continue
                nd.queue.append(a)
                nd.next_wake = policy.on_arrival(nd, f)
            nd.ptr = p

            # 2) own slot: wake up and transmit, or keep sleeping
            if policy.always_on or f == nd.next_wake:
                q_before = len(nd.queue)
                n_tx = min(B, q_before)
                for j in range(n_tx):
                    a = nd.queue.popleft()
                    if a >= cfg.warmup:
                        t_done = t_slot + r.t_guard + (j + 1) * t_pkt + j * r.t_ack
                        delays.append(t_done - a)
                t_tx = n_tx * t_pkt
                t_listen = r.t_guard + n_tx * r.t_ack
                if policy.always_on:
                    e = V * (r.i_tx * t_tx + r.i_rx * (T - t_tx))
                else:
                    t_active = r.t_wake + t_listen + t_tx
                    e = V * (r.i_rx * (r.t_wake + t_listen) + r.i_tx * t_tx
                             + r.i_sleep * (T - t_active))
                nd.next_wake = policy.on_wake(nd, f, q_before, len(nd.queue))
                if measuring:
                    nd.wakes += 1
                if trace_node == nd.id:
                    trace.append((t_slot, q_before, nd.k, nd.next_wake))
            else:
                e = e_on_frame if policy.always_on else e_sleep_frame
            if measuring:
                nd.energy += e

    measured_time = n_frames * T - cfg.warmup
    delays = np.asarray(delays)
    delivered = len(delays)
    late = int((delays > cfg.deadline).sum())
    pending = sum(1 for nd in nodes for a in nd.queue if a >= cfg.warmup)
    energy = np.array([nd.energy for nd in nodes])
    g = max(generated, 1)

    metrics = {
        "policy": policy.name,
        "avg_power_mW": 1e3 * energy.mean() / measured_time,
        "energy_J_per_node": energy.mean(),
        "wakeups_per_s": np.mean([nd.wakes for nd in nodes]) / measured_time,
        "mean_delay_s": float(delays.mean()) if delivered else float("nan"),
        "p95_delay_s": float(np.percentile(delays, 95)) if delivered else float("nan"),
        "delivery_ratio": delivered / g,
        "overflow_ratio": dropped / g,
        "deadline_miss_ratio": (late + dropped) / g,   # late or lost
        "generated": generated,
        "delivered": delivered,
        "dropped": dropped,
        "late": late,
        "pending_at_end": pending,
    }
    if return_delays:
        return metrics, trace, delays
    return metrics, trace
