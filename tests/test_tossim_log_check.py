"""reproduction/tossim_log_check.py on a hand-written log with known answers.

Scenario (10 s horizon, 1 s deadline, sink 0, sensors 1 and 2):

  node 1 seq 1  gen 1.0  RX 1.2 (+ a duplicate RX)  on time, latency 0.2
  node 1 seq 2  gen 3.0  RX 4.5                     late, latency 1.5
  node 2 seq 1  gen 5.0  RX 5.5                     on time, latency 0.5
  node 2 seq 2  gen 5.0  OVERFLOW                   lost
  node 2 seq 3  gen 6.0  never received             lost
  node 2 seq 4  gen 9.5  RX 9.8                     deadline after horizon:
                                                    delivered but not eligible
  node 1 seq 3  gen 10.0                            at the horizon: ignored

Radio: node 1 ON 0.1-2.1, OFF 2.1-3.1, ON 3.1-10  -> 8.9 s ON, 1.0 s OFF, 2 starts
       node 2 ON 0.12-9.9, OFF 9.9-10             -> 9.78 s ON, 0.1 s OFF, 1 start
       the sink's radio events are not counted.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "reproduction"))
import tossim_log_check as tlc  # noqa: E402

LOG = """\
Radio simulation started
0:0:0.000000001 DEBUG (0): Node 0 booted.
0:0:0.000000010 DEBUG (0): RADIO_ON: node=0 queue=0
0:0:0.100000000 DEBUG (1): Node 1 booted.
0:0:0.100000000 DEBUG (1): RADIO_ON: node=1 queue=0
0:0:0.120000000 DEBUG (2): Node 2 booted.
0:0:0.120000000 DEBUG (2): RADIO_ON: node=2 queue=0
0:0:1.000000000 DEBUG (1): ENQUEUE: node=1 seq=1 queue=1 radio=1
0:0:1.200000000 DEBUG (0): RX: sink=0 source=1 seq=1
0:0:1.300000000 DEBUG (0): RX: sink=0 source=1 seq=1
0:0:2.100000000 DEBUG (1): RADIO_OFF: node=1 queue=0
0:0:3.000000000 DEBUG (1): ENQUEUE: node=1 seq=2 queue=1 radio=0
0:0:3.100000000 DEBUG (1): RADIO_ON: node=1 queue=1
0:0:4.500000000 DEBUG (0): RX: sink=0 source=1 seq=2
0:0:5.000000000 DEBUG (2): ENQUEUE: node=2 seq=1 queue=4 radio=1
0:0:5.000000000 DEBUG (2): OVERFLOW: node=2 seq=2 queue=4
0:0:5.500000000 DEBUG (0): RX: sink=0 source=2 seq=1
0:0:6.000000000 DEBUG (2): ENQUEUE: node=2 seq=3 queue=4 radio=1
0:0:9.500000000 DEBUG (2): ENQUEUE: node=2 seq=4 queue=4 radio=1
0:0:9.800000000 DEBUG (0): RX: sink=0 source=2 seq=4
0:0:9.900000000 DEBUG (2): RADIO_OFF: node=2 queue=3
0:0:10.000000000 DEBUG (1): ENQUEUE: node=1 seq=3 queue=1 radio=1
0:0:10.500000000 DEBUG (0): RX: sink=0 source=1 seq=3
Radio simulation finished
"""


@pytest.fixture
def result():
    return tlc.analyze(LOG.splitlines(keepends=True), duration_s=10.0, deadline_s=1.0)


def test_packet_counts(result):
    assert result["generated"] == 6
    assert result["overflow"] == 1
    assert result["delivered"] == 4          # duplicate RX counted once


def test_delivery_and_latency(result):
    assert result["delivery_rate_pct"] == pytest.approx(400 / 6)
    assert result["mean_latency_s"] == pytest.approx((0.2 + 1.5 + 0.5 + 0.3) / 4)
    assert result["p95_latency_s"] == pytest.approx(1.5)    # nearest rank of 4 -> 4th


def test_legacy_deadline_metrics(result):
    assert result["deadline_violation_pct"] == pytest.approx(25.0)   # 1 late of 4 delivered
    assert result["on_time_delivery_pct"] == pytest.approx(50.0)     # 3 on time of 6 generated


def test_eligible_deadline_miss_rate(result):
    assert result["eligible_packets"] == 5
    assert result["eligible_on_time"] == 2
    assert result["eligible_missed"] == 3     # late + overflow + lost
    assert result["deadline_miss_rate_pct"] == pytest.approx(60.0)


def test_radio_time_and_energy(result):
    assert result["radio_on_time_s"] == pytest.approx(8.9 + 9.78)
    assert result["radio_off_time_s"] == pytest.approx(1.0 + 0.1)
    assert result["wakeups"] == 1             # node 1's second start only
    expected_mj = 60 * 18.68 + 0.06 * 1.1 + 0.1 * 3
    assert result["total_energy_mj"] == pytest.approx(expected_mj)   # 1121.166 mJ
    assert result["duty_cycle_pct"] == pytest.approx(100 * 18.68 / 19.78)


def test_eligibility_boundary_matches_original():
    """Eligible only if the deadline is strictly before the horizon.

    The original analyze_all_deadlines.py uses
    `generation_time + deadline < horizon`. Horizon 10 s, deadline 1 s:
    a packet generated at 8.999999999 s is eligible; one generated at exactly
    9.000000000 s (deadline == horizon) is not, nor is one at 9.000000001 s.
    None is received, so every eligible packet is a miss.
    """
    log = ("0:0:8.999999999 DEBUG (1): ENQUEUE: node=1 seq=1 queue=1 radio=0\n"
           "0:0:9.000000000 DEBUG (1): ENQUEUE: node=1 seq=2 queue=2 radio=0\n"
           "0:0:9.000000001 DEBUG (1): ENQUEUE: node=1 seq=3 queue=3 radio=0\n")
    r = tlc.analyze(log.splitlines(), duration_s=10.0, deadline_s=1.0)
    assert r["generated"] == 3
    assert r["eligible_packets"] == 1
    assert r["eligible_missed"] == 1
    assert r["deadline_miss_rate_pct"] == pytest.approx(100.0)


def test_packet_with_deadline_at_horizon_is_excluded_even_if_on_time():
    """Deadline == horizon: not eligible, though it is delivered on time."""
    log = ("0:0:9.000000000 DEBUG (1): ENQUEUE: node=1 seq=1 queue=1 radio=1\n"
           "0:0:9.500000000 DEBUG (0): RX: sink=0 source=1 seq=1\n")
    r = tlc.analyze(log.splitlines(), duration_s=10.0, deadline_s=1.0)
    assert r["delivered"] == 1
    assert r["eligible_packets"] == 0
    assert r["deadline_miss_rate_pct"] is None


def test_on_time_boundary_is_inclusive():
    """Latency exactly equal to the deadline is on time; 1 ns more is late."""
    log = ("0:0:1.000000000 DEBUG (1): ENQUEUE: node=1 seq=1 queue=1 radio=1\n"
           "0:0:1.000000000 DEBUG (1): ENQUEUE: node=1 seq=2 queue=2 radio=1\n"
           "0:0:2.000000000 DEBUG (0): RX: sink=0 source=1 seq=1\n"
           "0:0:2.000000001 DEBUG (0): RX: sink=0 source=1 seq=2\n")
    r = tlc.analyze(log.splitlines(), duration_s=10.0, deadline_s=1.0)
    assert r["eligible_on_time"] == 1
    assert r["deadline_violation_pct"] == pytest.approx(50.0)


def test_off_time_between_boot_and_first_radio_start():
    log = ("0:0:0.100000000 DEBUG (1): Node 1 booted.\n"
           "0:0:0.100000020 DEBUG (1): RADIO_ON: node=1 queue=0\n")
    r = tlc.analyze(log.splitlines(), duration_s=1.0)
    assert r["radio_off_time_s"] == pytest.approx(20e-9)
    assert r["radio_on_time_s"] == pytest.approx(0.9 - 20e-9)


def test_empty_log_gives_no_division_errors():
    r = tlc.analyze([], duration_s=60.0)
    assert r["generated"] == 0 and r["delivery_rate_pct"] is None
    assert r["deadline_miss_rate_pct"] is None and r["total_energy_mj"] == 0


@pytest.mark.parametrize("values, expected", [
    ([0.7], 0.7),
    ([float(i) for i in range(1, 21)], 19.0),     # ceil(0.95 * 20) = 19th
    ([float(i) for i in range(1, 101)], 95.0),    # 95th of 100
    ([float(i) for i in range(1, 22)], 20.0),     # ceil(19.95) = 20th of 21
    ([3.0, 1.0, 2.0], 3.0),                       # unsorted input
])
def test_p95_nearest_rank(values, expected):
    assert tlc.nearest_rank_p95(values) == expected


def test_p95_of_nothing_is_none():
    assert tlc.nearest_rank_p95([]) is None


@pytest.mark.parametrize("text, ns", [
    (("0", "0", "1", "5"), 1_500_000_000),
    (("0", "0", "59", "999999999"), 59_999_999_999),
    (("1", "2", "3", "000000004"), 3_723_000_000_004),
])
def test_time_parsing_is_exact(text, ns):
    assert tlc.parse_ns(*text) == ns


def test_cli_single_log(tmp_path, capsys):
    p = tmp_path / "raw_3.log"
    p.write_text(LOG)
    assert tlc.main([str(p), "--duration", "10", "--deadline", "1"]) == 0
    assert "deadline_miss_rate_pct   60.0" in capsys.readouterr().out
