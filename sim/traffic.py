"""Traffic generators.

Arrival times depend only on (seed, scenario, node), never on the policy, so
every policy sees exactly the same traffic for a given seed.
"""
import numpy as np

SCENARIOS = {
    "low":    {"type": "poisson", "rate": 0.2},           # pkt/s per node
    "high":   {"type": "poisson", "rate": 4.0},
    "bursty": {"type": "onoff", "rate_on": 10.0, "rate_off": 0.1,
               "mean_on": 2.0, "mean_off": 18.0},         # s
}


def _poisson(rng, rate, t0, t1):
    n = rng.poisson(rate * (t1 - t0))
    return np.sort(rng.uniform(t0, t1, n))


def _onoff(rng, spec, sim_time):
    p_on = spec["mean_on"] / (spec["mean_on"] + spec["mean_off"])
    on = rng.random() < p_on
    t, parts = 0.0, []
    while t < sim_time:
        t1 = min(t + rng.exponential(spec["mean_on"] if on else spec["mean_off"]), sim_time)
        parts.append(_poisson(rng, spec["rate_on"] if on else spec["rate_off"], t, t1))
        t, on = t1, not on
    return np.concatenate(parts)


def generate(scenario: str, n_nodes: int, sim_time: float, seed: int):
    """Return a list with one sorted array of arrival times per node."""
    spec = SCENARIOS[scenario]
    sid = list(SCENARIOS).index(scenario)
    out = []
    for node in range(n_nodes):
        rng = np.random.default_rng([seed, sid, node])
        if spec["type"] == "poisson":
            out.append(_poisson(rng, spec["rate"], 0.0, sim_time))
        else:
            out.append(_onoff(rng, spec, sim_time))
    return out
