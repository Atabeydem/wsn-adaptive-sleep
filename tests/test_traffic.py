"""Traffic generator: reproducible, independent of policy, right rates."""
import numpy as np
import pytest

from sim.config import SimConfig
from sim.policies import make_policies
from sim.simulator import run
from sim.traffic import SCENARIOS, generate


@pytest.mark.parametrize("scenario", list(SCENARIOS))
def test_same_seed_gives_identical_arrivals(scenario):
    a = generate(scenario, 20, 300.0, seed=7)
    b = generate(scenario, 20, 300.0, seed=7)
    assert all(np.array_equal(x, y) for x, y in zip(a, b))


@pytest.mark.parametrize("scenario", list(SCENARIOS))
def test_different_seeds_give_different_arrivals(scenario):
    a = generate(scenario, 20, 300.0, seed=1)
    b = generate(scenario, 20, 300.0, seed=2)
    assert not all(np.array_equal(x, y) for x, y in zip(a, b))


@pytest.mark.parametrize("scenario", list(SCENARIOS))
def test_arrivals_sorted_and_inside_horizon(scenario):
    for node in generate(scenario, 20, 300.0, seed=3):
        assert np.all(np.diff(node) >= 0)
        assert node.size == 0 or (node[0] >= 0 and node[-1] <= 300.0)


@pytest.mark.parametrize("scenario", list(SCENARIOS))
def test_every_policy_sees_the_same_traffic(scenario):
    """generated counts must agree across policies for the same seed."""
    cfg = SimConfig(sim_time=300.0)
    arr = generate(scenario, cfg.n_nodes, cfg.sim_time, seed=4)
    generated = {run(cfg, p, arr)[0]["generated"] for p in make_policies(cfg)}
    assert len(generated) == 1


@pytest.mark.parametrize("scenario, rate", [("low", 0.2), ("high", 4.0)])
def test_poisson_rate(scenario, rate):
    """Mean rate over 20 nodes x 5 seeds x 1800 s is within 2% of nominal."""
    counts = [len(n) for s in range(5) for n in generate(scenario, 20, 1800.0, seed=s)]
    measured = np.sum(counts) / (len(counts) * 1800.0)
    assert measured == pytest.approx(rate, rel=0.02)


def test_bursty_long_run_rate():
    """ON/OFF: 10 pkt/s for mean 2 s, 0.1 pkt/s for mean 18 s -> 1.09 pkt/s."""
    expected = (10.0 * 2 + 0.1 * 18) / 20
    counts = [len(n) for s in range(10) for n in generate("bursty", 20, 1800.0, seed=s)]
    measured = np.sum(counts) / (len(counts) * 1800.0)
    assert measured == pytest.approx(expected, rel=0.10)


def test_bursty_is_burstier_than_poisson():
    """Variance-to-mean ratio of per-second counts is ~1 for Poisson, >>1 for ON/OFF."""
    def dispersion(times):
        c = np.histogram(times, bins=np.arange(0, 1801))[0]
        return c.var() / c.mean()
    low = np.mean([dispersion(n) for n in generate("low", 20, 1800.0, seed=0)])
    bursty = np.mean([dispersion(n) for n in generate("bursty", 20, 1800.0, seed=0)])
    assert low == pytest.approx(1.0, abs=0.15)
    assert bursty > 3.0
