"""PLAN 5.9: the takeoff, scaffold and layout learn the check valve, the relief valve, the filter
and the agitator. The three valves and the filter are links of the flow network joined by
connection rows (``STR-1.inlet``), as a valve is; an agitator names its ``tank`` as a heater
does and is laid out in it. The sample, tests/takeoffs/strainer-relief-mix.takeoff.yaml, is
made up for the tests, from no customer drawing."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from openfactory import takeoff as tk
from openfactory.core.iotable import Writer
from openfactory.core.loader import build
from openfactory.core.schema import parse_scene
from openfactory.lint import lint_scene
from openfactory.scaffold import scaffold

SAMPLE = Path(__file__).resolve().parents[1] / "takeoffs" / "strainer-relief-mix.takeoff.yaml"


def test_the_sample_passes_check() -> None:
    loaded = tk.load(SAMPLE)
    assert loaded.model is not None, loaded.findings
    assert [str(f) for f in tk.check(loaded)] == []


def test_scaffold_joins_the_links_lays_the_agitator_in_its_tank_and_the_scene_runs(tmp_path):
    result = scaffold(tk.load(SAMPLE))
    data = yaml.safe_load(result.text)
    raw = {c["id"]: c for c in data["components"]}
    assert raw["PSV_1"]["from"] == "J_1" and raw["PSV_1"]["set_bar"] == 0.3
    assert raw["STR_1"]["from"] == "PSV_1"
    assert raw["CHK_1"]["type"] == "check_valve"
    ag, tank = raw["AG_1"], raw["TK_2"]
    assert ag["tank"] == "TK_2"
    assert ag["position"][0] == tank["position"][0] and ag["position"][2] == tank["position"][2]
    assert tank["position"][1] < ag["position"][1] < tank["position"][1] + 0.4  # under its level
    assert not result.overlaps, result.overlaps
    path = tmp_path / "strainer-relief-mix.yaml"
    path.write_text(result.text, encoding="utf-8")
    errors = [f for f in lint_scene(path) if f.level == "error"]
    assert errors == [], [str(f) for f in errors]
    loaded = build(parse_scene(result.text, tmp_path))
    loaded.io.set("P_1_RUN_DO", True, Writer.PLC)
    loaded.io.set("AG_1_RUN_DO", True, Writer.PLC)
    for _ in range(round(20 / 0.02)):
        loaded.step(0.02)
    assert loaded.component("CHK_1").state()["flow_m3h"] > 0
    assert loaded.component("PSV_1").state()["lifted"] is True
    assert loaded.component("AG_1").state()["power_kw"] > 0


INCLINE = Path(__file__).resolve().parents[1] / "takeoffs" / "incline-reader-scale.takeoff.yaml"


def test_layout_puts_the_belt_after_an_incline_at_its_discharge_and_devices_on_the_belt(tmp_path):
    """PLAN 5.10: a belt's `incline_deg` from the takeoff; layout puts the next belt's infeed at
    the incline's raised discharge end, and the code reader and scale on the belt they share a
    loop number with (CV-3)."""
    import math

    loaded = tk.load(INCLINE)
    assert [str(f) for f in tk.check(loaded)] == []
    result = scaffold(loaded)
    data = yaml.safe_load(result.text)
    raw = {c["id"]: c for c in data["components"]}
    up, top = raw["CV_2"], raw["CV_3"]
    assert up["incline_deg"] == 12
    assert top["position"][1] == pytest.approx(up["position"][1] + 2 * math.sin(math.radians(12)),
                                               abs=1e-3)  # fmt: skip
    assert raw["BCR_3"]["position"][1] > top["position"][1]  # over the top belt
    assert raw["WT_3"]["position"][1] == pytest.approx(top["position"][1], abs=1e-6)
    assert not result.overlaps, result.overlaps
    path = tmp_path / "incline.yaml"
    path.write_text(result.text, encoding="utf-8")
    assert [f for f in lint_scene(path) if f.level == "error"] == []
