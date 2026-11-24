"""PLAN 5.8c (ruled 2026-11-23): the takeoff, scaffold and layout learn the burner, the dryer and
solids moisture. A burner is an air link joined by connection rows (``BU-1.inlet``); a dryer's
product side is a bulk link (``params.from``, ``params.to``) and its air side a line end of its
own, ``DR-1.air``, with one connection in and one out, as a heat exchanger's side has; a
material may give its moisture, specific heat, equilibrium moisture and drying constant. A scene
scaffolded with a burner carries the burner's sentence in its description and header. The sample,
tests/takeoffs/grain-dryer.takeoff.yaml, is made up for the tests, from no customer drawing."""

from __future__ import annotations

import copy
from pathlib import Path

import yaml

from openfactory import takeoff as tk
from openfactory.core.iotable import Writer
from openfactory.core.loader import build
from openfactory.core.schema import BURNER_SENTENCE, parse_scene
from openfactory.lint import lint_scene
from openfactory.scaffold import scaffold

SAMPLE = Path(__file__).resolve().parents[1] / "takeoffs" / "grain-dryer.takeoff.yaml"
DT = 0.02


def sample() -> dict:
    return yaml.safe_load(SAMPLE.read_text(encoding="utf-8"))


def check(tmp_path: Path, data: dict) -> list:
    path = tmp_path / "t.takeoff.yaml"
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    return tk.check(tk.load(path))


def test_the_sample_passes_check() -> None:
    loaded = tk.load(SAMPLE)
    assert loaded.model is not None, loaded.findings
    assert [str(f) for f in tk.check(loaded)] == []


def test_a_connection_to_a_dryer_names_its_air_side(tmp_path) -> None:
    data = copy.deepcopy(sample())
    data["connections"][2]["to"] = "DR-1"
    found = [f for f in check(tmp_path, data) if f.row == "CN-3"]
    assert found and "DR-1.air" in found[0].message, [str(f) for f in found]


def test_a_dryers_air_side_takes_one_connection_in_and_one_out(tmp_path) -> None:
    data = copy.deepcopy(sample())
    data["connections"].append({"row": "CN-5", "from": "SF-1.outlet", "to": "DR-1.air",
                                "ref": [{"sheet": "P-1"}], "confidence": "read"})  # fmt: skip
    found = [str(f) for f in check(tmp_path, data)]
    assert any("already has a connection into it" in f for f in found), found


def test_scaffold_joins_the_burner_and_the_dryers_air_and_the_scene_dries(tmp_path) -> None:
    result = scaffold(tk.load(SAMPLE))
    data = yaml.safe_load(result.text)
    raw = {c["id"]: c for c in data["components"]}
    assert BURNER_SENTENCE in data["scene"]["description"]
    assert f"# {BURNER_SENTENCE}" in result.text
    assert raw["BU_1"]["from"] == "SF_1" and raw["BU_1"]["to"] == "DR_1"
    # as an exchanger's side does, the dryer's air side is a resistance joined to the node directly
    assert raw["DR_1"]["air_from"] == "BU_1" and raw["DR_1"]["air_to"] == "ST_1"
    assert raw["SF_1"]["from"] == "OA_1"  # a fan, too, takes its node directly: no duct here
    assert not any(c["type"] == "duct" for c in raw.values())
    assert data["materials"][0]["moisture"] == 22
    assert not result.overlaps, result.overlaps
    path = tmp_path / "grain-dryer.yaml"
    path.write_text(result.text, encoding="utf-8")
    errors = [f for f in lint_scene(path) if f.level == "error"]
    assert errors == [], [str(f) for f in errors]
    loaded = build(parse_scene(result.text, tmp_path))
    for tag, value in (("SF_1_RUN_DO", True), ("BU_1_RUN_DO", True), ("BU_1_FIRING_RATE_AO", 60.0),
                       ("DR_1_RUN_DO", True), ("RV_1_RUN_DO", True)):  # fmt: skip
        loaded.io.set(tag, value, Writer.PLC)
    for _ in range(round(60 / DT)):
        loaded.step(DT)
    assert loaded.component("DR_1").air.temperature > 40.0
    assert sum(n.water_received for n in loaded.airnet.fixed) > 0.1  # it dried
