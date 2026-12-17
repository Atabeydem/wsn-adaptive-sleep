"""Energy and delay worked out by hand, checked against sim.simulator.run.

The expected values below are written out from the radio constants
(3 V, I_TX 17.4 mA, I_RX 18.8 mA, I_sleep 20 uA, 60-byte packet at
250 kbit/s = 1.92 ms, ACK 0.5 ms, guard 1 ms, wake 1 ms), not computed with
the simulator's own formulas, so a change in the energy model is caught.

Setup used by every test: one node, one 250 ms slot, so a frame is
T = 0.25 s (exact in binary floating point), 2 s of simulated time = 8
frames, no warm-up.
"""
import pytest

from sim.config import SimConfig
from sim.policies import AlwaysOn, Fixed
from sim.simulator import run

V = 3.0
I_TX, I_RX, I_SLEEP = 17.4e-3, 18.8e-3, 20e-6
T_PKT, T_ACK, T_GUARD, T_WAKE = 1.92e-3, 0.5e-3, 1e-3, 1e-3
T = 0.25
N_FRAMES = 8

# One frame spent asleep the whole time.
E_SLEEP_FRAME = V * I_SLEEP * T                                  # 1.5e-5 J

# A wake-up with an empty queue: wake + guard listening at I_RX, rest asleep.
E_IDLE_WAKE = V * (I_RX * (T_WAKE + T_GUARD)
                   + I_SLEEP * (T - T_WAKE - T_GUARD))           # 1.2768e-4 J


def _cfg():
    return SimConfig(n_nodes=1, slot=T, sim_time=N_FRAMES * T, warmup=0.0)


def test_setup_is_what_the_hand_calculation_assumes():
    cfg = _cfg()
    assert cfg.frame == T
    assert int(cfg.sim_time // cfg.frame) == N_FRAMES
    assert cfg.radio.t_pkt == pytest.approx(T_PKT)
    assert E_SLEEP_FRAME == pytest.approx(1.5e-5)
    assert E_IDLE_WAKE == pytest.approx(1.2768e-4)


def test_idle_node_fixed_k4():
    """No traffic, wake every 4th frame: wakes at frames 0 and 4, sleeps 6."""
    cfg = _cfg()
    m, _ = run(cfg, Fixed(cfg, 4), [[]])
    expected = 2 * E_IDLE_WAKE + 6 * E_SLEEP_FRAME              # 3.4536e-4 J
    assert m["energy_J_per_node"] == pytest.approx(expected, rel=1e-12)
    assert m["avg_power_mW"] == pytest.approx(1e3 * expected / (N_FRAMES * T), rel=1e-12)
    assert m["wakeups_per_s"] == pytest.approx(2 / (N_FRAMES * T))
    assert m["generated"] == m["delivered"] == 0


def test_two_packets_sent_in_one_wake_up():
    """Packets at 0.1 s and 0.2 s wait for the wake-up at frame 4 (t = 1.0 s)."""
    cfg = _cfg()
    m, _ = run(cfg, Fixed(cfg, 4), [[0.1, 0.2]])

    t_tx = 2 * T_PKT
    t_listen_rx = T_WAKE + T_GUARD + 2 * T_ACK                  # all at I_RX
    e_busy_wake = V * (I_RX * t_listen_rx + I_TX * t_tx
                       + I_SLEEP * (T - t_listen_rx - t_tx))    # 3.842376e-4 J
    assert e_busy_wake == pytest.approx(3.842376e-4)
    expected = E_IDLE_WAKE + e_busy_wake + 6 * E_SLEEP_FRAME     # 6.019176e-4 J
    assert m["energy_J_per_node"] == pytest.approx(expected, rel=1e-12)

    # First packet ends after guard + 1 packet; second after guard + 2 packets
    # + the first packet's ACK.
    d1 = 1.0 + T_GUARD + T_PKT - 0.1                             # 0.90292 s
    d2 = 1.0 + T_GUARD + 2 * T_PKT + T_ACK - 0.2                 # 0.80434 s
    assert m["delivered"] == 2
    assert m["mean_delay_s"] == pytest.approx((d1 + d2) / 2, rel=1e-12)


def test_always_on_idle_listens_every_frame():
    cfg = _cfg()
    m, _ = run(cfg, AlwaysOn(cfg), [[]])
    expected = N_FRAMES * V * I_RX * T                           # 0.1128 J
    assert m["energy_J_per_node"] == pytest.approx(expected, rel=1e-12)


def test_always_on_charges_tx_time_at_tx_current():
    """One packet at 0.1 s is sent at frame 1: 1.92 ms at I_TX, rest at I_RX."""
    cfg = _cfg()
    m, _ = run(cfg, AlwaysOn(cfg), [[0.1]])
    expected = (N_FRAMES * V * I_RX * T) - V * I_RX * T_PKT + V * I_TX * T_PKT
    assert m["energy_J_per_node"] == pytest.approx(expected, rel=1e-12)


def test_warm_up_frames_are_not_charged():
    """With a 1 s warm-up, only frames 4-7 (one wake-up, three sleeps) count."""
    cfg = SimConfig(n_nodes=1, slot=T, sim_time=N_FRAMES * T, warmup=1.0)
    m, _ = run(cfg, Fixed(cfg, 4), [[]])
    expected = E_IDLE_WAKE + 3 * E_SLEEP_FRAME
    assert m["energy_J_per_node"] == pytest.approx(expected, rel=1e-12)
    assert m["avg_power_mW"] == pytest.approx(1e3 * expected / 1.0, rel=1e-12)
