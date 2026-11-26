"""PLAN 4.15b item b: a belt's surface pattern travels speed x time. The viewer moves the marks by
the core's ``travel_m`` (web/src/components/belts.test.ts checks the marks move by exactly the
travel_m they are given); this checks that the core's ``travel_m`` grows by the belt's speed times
the simulated time once it is up to speed, and holds while it is stopped."""

from __future__ import annotations

import pytest

CONV = {
    "id": "CONV_01",
    "type": "belt_conveyor",
    "description": "Infeed Belt Conveyor",
    "position": [0, 0, 0],
    "length": 4.0,
    "width": 0.5,
    "io": {"run": "CONV_01_RUN_DO"},
}


@pytest.mark.parametrize("speed", [0.25, 0.5, 1.2])
def test_travel_is_speed_times_time_while_running_and_holds_when_stopped(rig, speed):
    conv = rig({**CONV, "speed_mps": speed})
    belt = conv["CONV_01"]
    conv.plc("CONV_01_RUN_DO", True)
    conv.step(50)  # 1 s: past the 0.3 s ramp
    start = belt.state()["travel_m"]
    conv.step(600)  # 12 s at 50 Hz
    assert belt.state()["travel_m"] - start == pytest.approx(speed * 12.0, rel=1e-9)
    conv.plc("CONV_01_RUN_DO", False)
    conv.step(50)  # the ramp down
    held = belt.state()["travel_m"]
    conv.step(100)
    assert belt.state()["travel_m"] == held
