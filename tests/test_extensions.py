import math
import unittest

import numpy as np

from sim.config import RadioParams
from sim.extensions import AgeOnly, ExtConfig, JointNoArrival, run
from sim.policies import AlwaysOn, Fixed, make_policies
from sim.simulator import Node, run as original_run
from sim.traffic import generate


class TestExtensions(unittest.TestCase):
    def test_list_and_array(self):
        cfg = ExtConfig(n_nodes=1, slot=.25, sim_time=2, warmup=0,
                        deadline=.5)
        a, _ = run(cfg, AlwaysOn(cfg), [[.125, .5]])
        b, _ = run(cfg, AlwaysOn(cfg), [np.array([.125, .5])])
        self.assertEqual(a, b)
        self.assertEqual(a['eligible'], 2)

    def test_age_only(self):
        cfg = ExtConfig(n_nodes=1, slot=.25, deadline=1)
        p = AgeOnly(cfg)
        node = Node(0, 0, [])
        node.next_wake = 16
        node.queue.append(.25)
        self.assertEqual(p.on_arrival(node, 1), 4)
        node.queue.extend([.25] * 7)
        self.assertEqual(p.on_arrival(node, 1), 4)
        node.next_wake = 3
        self.assertEqual(p.on_arrival(node, 1), 3)

    def test_no_arrival_hook(self):
        cfg = ExtConfig(n_nodes=1, slot=.25, deadline=1)
        p = JointNoArrival(cfg)
        node = Node(0, 0, [])
        node.next_wake = 16
        node.queue.extend([.25] * 8)
        self.assertEqual(p.on_arrival(node, 1), 16)

    def test_batch_limits(self):
        for limit, expected in [(0, 3), (1, 1), (2, 2), (3, 3), (4, 3)]:
            self.assertEqual(ExtConfig(batch_limit=limit).batch, expected)

    def test_eligibility_boundary_and_warmup(self):
        cfg = ExtConfig(n_nodes=1, slot=.25, sim_time=2, warmup=.5,
                        deadline=.5)
        m, _ = run(cfg, Fixed(cfg, 8), [[.125, .625, 1.5, 1.8125]])
        self.assertEqual(m['generated'], 2)
        self.assertEqual(m['eligible'], 1)
        self.assertEqual(m['dmr_eligible'], 1.0)

    def test_unprocessed_arrivals(self):
        cfg = ExtConfig(n_nodes=1, slot=.25, sim_time=2, warmup=0,
                        deadline=.125)
        m, _ = run(cfg, AlwaysOn(cfg), [[1.8125]])
        self.assertEqual(m['generated'], 0)
        self.assertEqual(m['eligible'], 0)
        self.assertTrue(math.isnan(m['dmr_eligible']))

    def test_late_overflow_and_pending(self):
        cfg = ExtConfig(n_nodes=1, slot=.25, sim_time=2, warmup=0,
                        deadline=.25, q_max=1)
        m, _ = run(cfg, Fixed(cfg, 4), [[.125, .375, 1.125]])
        self.assertEqual(m['eligible'], 3)
        self.assertEqual(m['late'], 1)
        self.assertEqual(m['dropped'], 1)
        self.assertEqual(m['pending_at_end'], 1)
        self.assertEqual(m['dmr_eligible'], 1.0)

    def test_on_time_boundary(self):
        radio = RadioParams(t_guard=0, t_ack=0, packet_bytes=1, bitrate=64)
        cfg = ExtConfig(n_nodes=1, slot=.25, sim_time=2, warmup=0,
                        deadline=.25, radio=radio)
        m, _ = run(cfg, AlwaysOn(cfg), [[.125]])
        self.assertEqual(m['mean_delay_s'], .25)
        self.assertEqual(m['eligible'], 1)
        self.assertEqual(m['dmr_eligible'], 0)

    def test_original_metrics(self):
        cfg = ExtConfig(sim_time=120)
        for scenario in ('low', 'high', 'bursty'):
            arrivals = generate(scenario, cfg.n_nodes, cfg.sim_time, seed=0)
            for p in make_policies(cfg):
                a, _ = run(cfg, p, arrivals)
                b, _ = original_run(cfg, p, arrivals)
                for key, value in b.items():
                    if isinstance(value, float) and math.isnan(value):
                        self.assertTrue(math.isnan(a[key]))
                    else:
                        self.assertEqual(a[key], value)
                self.assertLessEqual(a['eligible'], a['generated'])


if __name__ == '__main__':
    unittest.main()
