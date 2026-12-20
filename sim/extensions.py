"""Extensions for the scheduling-policy analysis (added; existing files unchanged).

Contents
  ExtConfig        SimConfig with an optional per-slot batch limit
  AgeOnly          packet-age bound only, no queue-length rule
  JointNoArrival   QDA (Joint) without arrival rescheduling
  run              copy of sim.simulator.run that also reports dmr_eligible,
                   the censoring-aware deadline miss rate used by TOSSIM

With batch_limit=0 and the original policies, run() gives exactly the same
metrics as sim.simulator.run (the extra keys are only added).
"""
import math
from dataclasses import dataclass

import numpy as np

from sim.config import SimConfig
from sim.policies import Joint, Policy
from sim.simulator import Node


@dataclass
class ExtConfig(SimConfig):
    batch_limit: int = 0        # 0 = slot-limited (default); >0 caps packets per slot

    @property
    def batch(self) -> int:
        b = SimConfig.batch.fget(self)
        return min(b, self.batch_limit) if self.batch_limit > 0 else b


class JointNoArrival(Joint):
    """Ablation: Joint without arrival rescheduling.

    The deadline bound is applied only when the node wakes up (as in TOSSIM V1);
    a packet arriving during sleep cannot pull the wake-up earlier, and neither
    can the queue-threshold rule.
    """
    name = "joint_no_arrival"

    def on_arrival(self, node, f):
        return node.next_wake


class AgeOnly(Policy):
    """Ablation: packet-age signal only, no queue-length rule.

    An idle node sleeps k_max frames. Whenever packets are queued, the next
    wake-up is the last frame in which the oldest packet has waited at most
    alpha * D (the same bound Joint uses). Queue length is ignored, so this
    isolates what the waiting-time signal contributes on its own.
    """
    name = "age_only"

    def __init__(self, cfg, k_max=16, alpha=0.75, name=None):
        super().__init__(cfg)
        self.k_max, self.alpha = k_max, alpha
        if name:
            self.name = name

    def init_node(self, node):
        node.k = self.k_max
        node.next_wake = 0

    def _deadline_frame(self, node):
        if not node.queue:
            return math.inf
        budget = node.queue[0] + self.alpha * self.cfg.deadline - node.offset
        return math.floor(budget / self.cfg.frame)

    def on_arrival(self, node, f):
        return min(node.next_wake, max(f, self._deadline_frame(node)))

    def on_wake(self, node, f, q_before, q_after):
        return min(f + self.k_max, max(f + 1, self._deadline_frame(node)))


def run(cfg, policy, arrivals, trace_node=None, return_delays=False):
    """Same as sim.simulator.run, plus the censoring-aware DMR (dmr_eligible)."""
    r, T, B, V = cfg.radio, cfg.frame, cfg.batch, cfg.radio.voltage
    t_pkt, n_frames = r.t_pkt, int(cfg.sim_time // T)

    nodes = [Node(i, i * cfg.slot, arrivals[i]) for i in range(cfg.n_nodes)]
    for nd in nodes:
        policy.init_node(nd)

    e_sleep_frame = V * r.i_sleep * T
    e_on_frame = V * r.i_rx * T
    delays, generated, dropped, trace = [], 0, 0, []
    ontime_arrivals = []   # arrival times of packets delivered within D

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
                        if t_done - a <= cfg.deadline:
                            ontime_arrivals.append(a)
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

    # Censoring-aware deadline miss rate (same definition as TOSSIM DMR):
    # only packets whose deadline expired before the horizon H are eligible;
    # lost, late and still-queued eligible packets all count as misses.
    H = n_frames * T
    eligible = 0
    for nd in nodes:
        processed = np.asarray(nd.arr[:nd.ptr], dtype=float)
        eligible += int(((processed >= cfg.warmup) &
                         (processed + cfg.deadline < H)).sum())
    ontime = int((np.asarray(ontime_arrivals) + cfg.deadline < H).sum()) if ontime_arrivals else 0
    dmr_eligible = 1.0 - ontime / eligible if eligible else float("nan")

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
        "dmr_eligible": dmr_eligible,
        "eligible": eligible,
    }
    if return_delays:
        return metrics, trace, delays
    return metrics, trace
