"""Slot capacity, frame length and packet airtime in sim/config.py."""
import math

import pytest

from sim.config import RadioParams, SimConfig


def test_default_slot_capacity_is_three_packets():
    # floor((10 ms - 1 ms guard) / (1.92 ms packet + 0.5 ms ACK)) = floor(3.72)
    assert SimConfig().batch == 3


def test_default_frame_is_200_ms():
    assert SimConfig().frame == pytest.approx(0.2)


def test_packet_airtime():
    # 60 bytes * 8 bit / 250 kbit/s
    assert RadioParams().t_pkt == pytest.approx(1.92e-3)
    assert RadioParams(packet_bytes=125).t_pkt == pytest.approx(4.0e-3)


@pytest.mark.parametrize("slot, packet_bytes", [
    (0.010, 60), (0.020, 60), (0.005, 60), (0.010, 30), (0.010, 120), (0.050, 100),
])
def test_slot_capacity_formula(slot, packet_bytes):
    cfg = SimConfig(slot=slot, radio=RadioParams(packet_bytes=packet_bytes))
    t_pkt = packet_bytes * 8 / 250e3
    expected = max(1, math.floor((slot - 1e-3) / (t_pkt + 0.5e-3) + 1e-9))
    assert cfg.batch == expected


def test_slot_capacity_never_below_one():
    # A slot too short for even one packet still allows one.
    assert SimConfig(slot=0.002).batch == 1
