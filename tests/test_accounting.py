"""Packet accounting, overflow, warm-up and simulated horizon."""
import pytest

from sim.config import SimConfig
from sim.policies import AlwaysOn, Fixed, make_policies
from sim.simulator import run
from sim.traffic import SCENARIOS, generate


@pytest.mark.parametrize("scenario", list(SCENARIOS))
def test_every_packet_is_delivered_dropped_or_pending(scenario):
    cfg = SimConfig(sim_time=300.0)
    arr = generate(scenario, cfg.n_nodes, cfg.sim_time, seed=0)
    for p in make_policies(cfg):
        m, _ = run(cfg, p, arr)
        assert m["generated"] == m["delivered"] + m["dropped"] + m["pending_at_end"], p.name
        assert m["late"] <= m["delivered"]
        g = max(m["generated"], 1)
        assert m["delivery_ratio"] == pytest.approx(m["delivered"] / g)
        assert m["overflow_ratio"] == pytest.approx(m["dropped"] / g)
        assert m["deadline_miss_ratio"] == pytest.approx((m["late"] + m["dropped"]) / g)


def test_overflow_drops_and_counts_packets():
    """q_max = 2 and 10 packets before the only wake-up: 8 dropped, 2 sent."""
    cfg = SimConfig(n_nodes=1, slot=0.25, sim_time=2.0, warmup=0.0, q_max=2)
    arrivals = [[0.05 * i for i in range(1, 11)]]               # 0.05 .. 0.5 s
    m, _ = run(cfg, Fixed(cfg, 4), arrivals)                    # wakes at 0 s and 1 s
    assert m["generated"] == 10
    assert m["dropped"] == 8
    assert m["delivered"] == 2
    assert m["overflow_ratio"] == pytest.approx(0.8)


def test_no_overflow_with_large_queue():
    cfg = SimConfig(n_nodes=1, slot=0.25, sim_time=2.0, warmup=0.0, q_max=30)
    m, _ = run(cfg, Fixed(cfg, 4), [[0.05 * i for i in range(1, 11)]])
    assert m["dropped"] == 0 and m["delivered"] == 10


def test_packets_beyond_slot_capacity_wait_for_next_wake():
    """5 packets, capacity 3 per slot: 3 go at the 40 ms wake-up, 2 are still
    queued when the run ends."""
    cfg = SimConfig(n_nodes=1, slot=0.010, sim_time=0.05, warmup=0.0)   # 5 frames, wakes at 0 and 40 ms
    assert cfg.batch == 3
    m, _ = run(cfg, Fixed(cfg, 4), [[0.001 * i for i in range(1, 6)]])
    assert m["delivered"] == 3
    assert m["pending_at_end"] == 2


def test_warm_up_packets_are_not_counted():
    cfg = SimConfig(n_nodes=1, slot=0.25, sim_time=2.0, warmup=1.0)
    m, _ = run(cfg, AlwaysOn(cfg), [[0.1, 0.2, 1.1, 1.2]])
    assert m["generated"] == 2
    assert m["delivered"] == 2


def test_always_on_matches_fixed_k1_delay():
    cfg = SimConfig(sim_time=300.0)
    arr = generate("high", cfg.n_nodes, cfg.sim_time, seed=1)
    a, _ = run(cfg, AlwaysOn(cfg), arr)
    f1, _ = run(cfg, Fixed(cfg, 1), arr)
    assert a["mean_delay_s"] == pytest.approx(f1["mean_delay_s"], abs=1e-12)
    assert a["avg_power_mW"] > f1["avg_power_mW"]


def test_horizon_is_one_frame_short_for_default_settings():
    """Documents a known quirk: int(1800 // 0.2) == 8999, not 9000.

    0.2 has no exact binary form, so floor division loses one frame. The
    last 0.2 s is not simulated and arrivals in it are not counted. Power
    is still correct because it divides by the simulated time.
    """
    cfg = SimConfig()
    assert int(cfg.sim_time // cfg.frame) == 8999
