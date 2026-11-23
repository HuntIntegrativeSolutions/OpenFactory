"""The value_within check (PLAN 5.8b, ruled 2026-11-22, fourth set, ruling 2): a transmitter's
value, graded in a band from after_s to the end. It passes a held value, fails one outside the
band, fails a run that ends before after_s, settles once it fails, and names real
transmitters at load."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from openfactory.checks import evaluate, live
from openfactory.core.iotable import Writer
from openfactory.core.loader import build
from openfactory.core.schema import Scene

COMPONENTS = [
    {"id": "TK_01", "type": "tank", "description": "Heated Tank", "position": [0, 0, 0],
     "diameter": 0.4, "height": 0.6, "initial_level": 0.5, "initial_temperature_c": 20},
    {"id": "HTR_01", "type": "heater", "description": "Tank Heater",
     "position": [0, 0.05, 0], "tank": "TK_01", "rated_kw": 20, "min_level": 0.05,
     "io": {"on": "HTR_01_ON_DO"}},
    {"id": "TT_01", "type": "transmitter", "description": "Tank Temperature Transmitter",
     "position": [0.3, 0.5, 0], "measures": "TK_01.temperature", "range": [0, 100],
     "lag_s": 1.0, "io": {"pv": "TK_01_TT_AI"}},
]  # fmt: skip


def scene(checks: dict) -> Scene:
    return Scene.model_validate({
        "openfactory": "0.1", "scene": {"name": "value-test", "description": "value_within."},
        "plc": {"protocol": "none"}, "checks": {"duration_s": 60, **checks},
        "components": COMPONENTS,
    })  # fmt: skip


def run(checks: dict, heat: bool, seconds: float):
    loaded = build(scene(checks))
    loaded.io.set("HTR_01_ON_DO", heat, Writer.PLC)
    for _ in range(round(seconds / 0.02)):
        loaded.step(0.02)
    return loaded, {r.name.split(":")[0]: r for r in evaluate(loaded.scene.checks, loaded)}


def test_value_within_passes_a_held_value_and_names_its_units():
    checks = {"value_within": {"TT_01": {"band": [15, 25], "after_s": 2}}}
    _, results = run(checks, False, 10.0)
    r = results["value_within TT_01"]
    assert r.passed, r.detail
    assert r.detail == "20.00 to 20.00 °C"
    assert r.name == "value_within TT_01: 15 to 25 °C after 2 s"


def test_value_within_fails_a_value_that_leaves_its_band_and_it_settles():
    checks = {"value_within": {"TT_01": {"band": [15, 22], "after_s": 0}}}
    loaded, results = run(checks, True, 60.0)  # 20 kW into 63 L: about 0.076 K/s
    r = results["value_within TT_01"]
    assert not r.passed and r.settled
    lo, hi = (float(v) for v in r.detail.split(" °C")[0].split(" to "))
    assert lo == pytest.approx(20.0) and hi > 22
    rows = {row["name"].split(":")[0]: row for row in live(loaded.scene.checks, loaded, None)}
    assert rows["value_within TT_01"]["state"] == "failed"
    assert rows["value_within TT_01"]["subject"] == "TT_01"


def test_value_within_reads_the_lagged_value_not_the_noise_or_a_fault():
    """It grades what the instrument measures (after its lag), not its noise or an injected
    fault: a stuck transmitter fails the PLC, not the plant."""
    checks = {"value_within": {"TT_01": {"band": [15, 25], "after_s": 0}}}
    loaded = build(scene(checks))
    loaded.component("TT_01").fault_inject("stuck_on")
    for _ in range(100):
        loaded.step(0.02)
    r = {x.name.split(":")[0]: x for x in evaluate(loaded.scene.checks, loaded)}
    assert r["value_within TT_01"].passed
    assert loaded.io.get("TK_01_TT_AI") == 100.0  # the PLC sees the fault


def test_value_within_fails_a_run_that_ends_before_after_s():
    checks = {"value_within": {"TT_01": {"band": [0, 100], "after_s": 10}}}
    _, results = run(checks, False, 5.0)
    r = results["value_within TT_01"]
    assert not r.passed and not r.settled
    assert r.detail == "the run ended before 10 s"


@pytest.mark.parametrize(
    ("checks", "message"),
    [
        (
            {"value_within": {"TK_01": {"band": [0, 50]}}},
            "checks.value_within: 'TK_01' is a tank, not a transmitter",
        ),
        (
            {"value_within": {"TT_09": {"band": [0, 50]}}},
            "checks.value_within: 'TT_09' is not in the scene, not a transmitter",
        ),
        ({"value_within": {"TT_01": {"band": [60, 50]}}}, "needs lo < hi"),
    ],
)
def test_value_within_names_a_real_transmitter(checks, message):
    with pytest.raises(ValidationError, match=message):
        scene(checks)
