"""Sanity checks for the simulator.  python sanity_checks.py"""
from sim.config import SimConfig
from sim.policies import AlwaysOn, Fixed, Joint, make_policies
from sim.simulator import run
from sim.traffic import SCENARIOS, generate

cfg = SimConfig(sim_time=600)

for scen in SCENARIOS:
    arr = generate(scen, cfg.n_nodes, cfg.sim_time, seed=0)
    res = {p.name: run(cfg, p, arr)[0] for p in make_policies(cfg)}
    for name, m in res.items():
        # every counted packet is delivered, dropped or still queued
        assert m["generated"] == m["delivered"] + m["dropped"] + m["pending_at_end"], (scen, name)
    a, f1 = res["always_on"], res["fixed_1"]
    assert abs(a["mean_delay_s"] - f1["mean_delay_s"]) < 1e-12, "k=1 must match always-on delay"
    assert f1["avg_power_mW"] < a["avg_power_mW"], "k=1 must use less energy than always-on"
    if scen != "bursty":   # in steady Poisson traffic always-on waits at most ~1 frame
        assert a["p95_delay_s"] <= cfg.frame + cfg.slot, (scen, a["p95_delay_s"])
    print(f"{scen:7s} ok  (batch={cfg.batch} pkt/slot, frame={cfg.frame*1e3:.0f} ms)")

print("all checks passed")
