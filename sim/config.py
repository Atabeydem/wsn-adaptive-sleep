"""Simulation parameters.

Radio values are approximate CC2420 datasheet figures -- verify them against
the datasheet before reporting results, and list them in a table in the paper.
"""
from dataclasses import dataclass, field


@dataclass
class RadioParams:
    voltage: float = 3.0        # V
    i_tx: float = 17.4e-3       # A, TX at 0 dBm
    i_rx: float = 18.8e-3       # A, RX / idle listening
    i_sleep: float = 20e-6      # A, power-down
    t_wake: float = 1.0e-3      # s, oscillator start-up before the slot (charged at i_rx)
    t_guard: float = 1.0e-3     # s, listening at slot start (sync / beacon)
    t_ack: float = 0.5e-3       # s, turnaround + ACK reception per packet (at i_rx)
    bitrate: float = 250e3      # bit/s (IEEE 802.15.4)
    packet_bytes: int = 60      # payload + headers

    @property
    def t_pkt(self) -> float:
        return self.packet_bytes * 8 / self.bitrate


@dataclass
class SimConfig:
    n_nodes: int = 20
    slot: float = 0.010         # s, one TDMA slot per node
    sim_time: float = 1800.0    # s
    warmup: float = 60.0        # s, statistics ignore this initial period
    deadline: float = 2.0       # s, D
    q_max: int = 30             # packets, finite queue
    radio: RadioParams = field(default_factory=RadioParams)

    @property
    def frame(self) -> float:
        """TDMA frame length T: every node gets one slot per frame."""
        return self.n_nodes * self.slot

    @property
    def batch(self) -> int:
        """Max packets a node can send in its slot (B)."""
        r = self.radio
        return max(1, int((self.slot - r.t_guard) // (r.t_pkt + r.t_ack)))
