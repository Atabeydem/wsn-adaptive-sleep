"""Internal consistency of the published TOSSIM V1 CSVs.

These need no raw logs: they check that the derived columns agree with
the counts and with the documented energy model in tossim/README.md.
"""
import csv
from pathlib import Path

import pytest

RESULTS = Path(__file__).resolve().parents[1] / "tossim" / "published_results"
N_SENSORS = 20
# Sensor i boots at 0.1 + 0.02 * (i - 1) s (run_sim.py); radio time runs to 60 s.
SENSOR_TIME_S = sum(60 - (0.1 + 0.02 * i) for i in range(N_SENSORS))


def _rows(name):
    with open(RESULTS / name) as fh:
        return list(csv.DictReader(fh))


EXPERIMENTS = _rows("experiments.csv")
COMBINED = _rows("combined_480_with_deadline.csv")


def _id(r):
    return f"{r['traffic']}-{r['policy']}-{r['seed']}"


def test_row_counts():
    assert len(EXPERIMENTS) == 240          # 4 policies x 3 traffic x 20 seeds
    assert len(COMBINED) == 480             # + 240 fixed-sleep runs


@pytest.mark.parametrize("r", EXPERIMENTS, ids=_id)
def test_energy_follows_documented_model(r):
    on, off = float(r["radio_on_time_s"]), float(r["radio_off_time_s"])
    starts = int(r["wakeups"]) + N_SENSORS  # wake-ups exclude each sensor's first start
    expected = 60 * on + 0.06 * off + 0.1 * starts
    assert float(r["total_energy_mj"]) == pytest.approx(expected, rel=1e-9)


@pytest.mark.parametrize("r", EXPERIMENTS, ids=_id)
def test_radio_time_covers_every_sensor_from_boot_to_horizon(r):
    total = float(r["radio_on_time_s"]) + float(r["radio_off_time_s"])
    assert total == pytest.approx(SENSOR_TIME_S, abs=1e-3)
    assert float(r["duty_cycle_pct"]) == pytest.approx(100 * float(r["radio_on_time_s"]) / total)


@pytest.mark.parametrize("r", EXPERIMENTS, ids=_id)
def test_delivery_columns(r):
    g, d, o = int(r["generated"]), int(r["delivered"]), int(r["overflow"])
    assert 0 <= o <= g - d
    assert float(r["delivery_rate_pct"]) == pytest.approx(100 * d / g, abs=5e-5)
    assert float(r["energy_per_packet_mj"]) == pytest.approx(float(r["total_energy_mj"]) / d)


@pytest.mark.parametrize("r", COMBINED, ids=_id)
def test_eligible_deadline_columns(r):
    el, ot, ms = (int(r[k]) for k in ("eligible_packets", "eligible_on_time", "eligible_missed"))
    assert el == ot + ms
    assert el <= int(r["generated"])
    assert float(r["deadline_miss_rate_pct"]) == pytest.approx(100 * ms / el)
    assert float(r["energy_j"]) * 1000 == pytest.approx(float(r["total_energy_mj"]))
