"""Sleep scheduling policies.

A node wakes only in its own TDMA slot, once every k frames. Policies differ
only in how they choose the next wake-up frame.

Hooks (both return the node's next wake-up frame):
  on_arrival(node, f): a packet was just queued; the coming slot is frame f.
      The MCU is awake to generate the packet, so the node may pull its next
      wake-up earlier (never earlier than f).
  on_wake(node, f, q_before, q_after): the node just used its slot in frame f.
"""
import math


class Policy:
    name = "base"
    always_on = False

    def __init__(self, cfg):
        self.cfg = cfg

    def init_node(self, node):
        node.k = 1
        node.next_wake = 0

    def on_arrival(self, node, f):
        return node.next_wake

    def on_wake(self, node, f, q_before, q_after):
        raise NotImplementedError


class AlwaysOn(Policy):
    name = "always_on"
    always_on = True

    def on_wake(self, node, f, q_before, q_after):
        return f + 1


class Fixed(Policy):
    def __init__(self, cfg, k):
        super().__init__(cfg)
        self.k = k
        self.name = f"fixed_{k}"

    def init_node(self, node):
        node.k = self.k
        node.next_wake = 0

    def on_wake(self, node, f, q_before, q_after):
        return f + self.k


class QueueOnly(Policy):
    """Adapts k from queue length only (baseline close to Byun & Yu)."""
    name = "queue_only"

    def __init__(self, cfg, q_th=6, k_min=1, k_max=16, name=None):
        super().__init__(cfg)
        self.q_th, self.k_min, self.k_max = q_th, k_min, k_max
        if name:
            self.name = name

    def init_node(self, node):
        node.k = self.k_max
        node.next_wake = 0

    def on_arrival(self, node, f):
        if len(node.queue) >= self.q_th:
            return min(node.next_wake, f)          # wake as soon as possible
        return node.next_wake

    def on_wake(self, node, f, q_before, q_after):
        if q_after > 0 or q_before >= self.q_th:
            node.k = max(self.k_min, node.k // 2)  # busy: sleep less
        elif q_before == 0:
            node.k = min(self.k_max, node.k * 2)   # idle wake-up: sleep more
        return f + node.k


class Joint(QueueOnly):
    """Queue-only rule + waiting-time signal (the proposed policy).

    Additionally, the next wake-up is never later than the last slot in which
    the oldest queued packet still has waited at most alpha * D.
    """
    name = "joint"

    def __init__(self, cfg, q_th=6, k_min=1, k_max=16, alpha=0.75, name=None):
        super().__init__(cfg, q_th, k_min, k_max, name)
        self.alpha = alpha

    def _deadline_frame(self, node):
        if not node.queue:
            return math.inf
        budget = node.queue[0] + self.alpha * self.cfg.deadline - node.offset
        return math.floor(budget / self.cfg.frame)

    def on_arrival(self, node, f):
        nw = super().on_arrival(node, f)
        return min(nw, max(f, self._deadline_frame(node)))

    def on_wake(self, node, f, q_before, q_after):
        nw = super().on_wake(node, f, q_before, q_after)
        return min(nw, max(f + 1, self._deadline_frame(node)))


def fair_k_max(cfg):
    """Largest power-of-two k whose sleep period k*T does not exceed D."""
    k = 1
    while 2 * k * cfg.frame <= cfg.deadline:
        k *= 2
    return k


def make_policies(cfg):
    kf = fair_k_max(cfg)
    return [AlwaysOn(cfg)] + [Fixed(cfg, k) for k in (1, 2, 4, 8, 16)] + [
        QueueOnly(cfg),                                   # k_max = 16 (sleep up to 3.2 s)
        QueueOnly(cfg, k_max=kf, name="queue_only_fair"),  # k_max tuned so k_max*T <= D
        Joint(cfg),
    ]
