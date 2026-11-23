"""PLAN 5.8b, the takeoff learns the air network: the six air types as rows (a duct comes from a
connection row, as a pipe does), a coil's air side named as a line end, a connection between an
air item and a liquid one refused, and scaffold making each air connection a duct sized from its
line number (``400x300-SA-1`` a rectangle, ``315-SA-3`` round, in mm). The sample,
tests/takeoffs/air-handler.takeoff.yaml, is made up for the tests, from no customer drawing."""

from __future__ import annotations

import copy
from pathlib import Path

import yaml

from openfactory import takeoff as tk
from openfactory.core.iotable import Writer
from openfactory.core.loader import build
from openfactory.core.schema import parse_scene
from openfactory.scaffold import scaffold

SAMPLE = Path(__file__).resolve().parents[1] / "takeoffs" / "air-handler.takeoff.yaml"
DT = 0.02


def sample() -> dict:
    return yaml.safe_load(SAMPLE.read_text(encoding="utf-8"))


def test_the_sample_passes_check() -> None:
    loaded = tk.load(SAMPLE)
    assert loaded.model is not None, loaded.findings
    assert [str(f) for f in tk.check(loaded)] == []


def test_check_refuses_a_connection_from_the_air_network_to_the_liquid_one(tmp_path) -> None:
    data = copy.deepcopy(sample())
    data["connections"].append({"row": "CN-11", "from": "SF-1.outlet", "to": "TK-1.top",
                                "ref": [{"sheet": "M-1"}], "confidence": "read"})  # fmt: skip
    path = tmp_path / "t.takeoff.yaml"
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    found = [f for f in tk.check(tk.load(path)) if f.row == "CN-11"]
    assert found and found[0].level == "error", [str(f) for f in found]
    assert "joins the air network to the liquid one" in found[0].message


def test_scaffold_makes_ducts_from_the_air_connections_and_the_scene_runs(tmp_path) -> None:
    result = scaffold(tk.load(SAMPLE))
    raw = {c["id"]: c for c in yaml.safe_load(result.text)["components"]}
    ducts = {c["id"]: c for c in raw.values() if c["type"] == "duct"}
    # a connection into a damper, a fan or a side joins it directly: three ducts, not six
    assert sorted(ducts) == ["DUCT_101", "DUCT_102", "DUCT_103"]
    assert (ducts["DUCT_101"]["width"], ducts["DUCT_101"]["height"]) == (0.5, 0.4)
    assert (ducts["DUCT_101"]["from"], ducts["DUCT_101"]["to"]) == ("SF_1", "PL_1")
    assert ducts["DUCT_103"]["diameter"] == 0.315
    assert raw["D_1"]["from"] == "OA_1"
    assert raw["HC_1"]["cold"]["from"] == "D_1" and raw["HC_1"]["cold"]["to"] == "SF_1"
    assert raw["D_1"]["to"] == "HC_1.cold" and raw["SF_1"]["from"] == "HC_1.cold"
    assert raw["HC_1"]["cold"]["design_drop_pa"] == 120
    assert not any(c["type"] == "pipe" and c["id"].startswith("DUCT") for c in raw.values())
    assert not result.overlaps, result.overlaps
    loaded = build(parse_scene(result.text, tmp_path))
    for tag, value in (("P_1_RUN_DO", True), ("TV_1_POS_AO", 50.0), ("SF_1_RUN_DO", True),
                       ("D_1_POS_AO", 100.0)):  # fmt: skip
        loaded.io.set(tag, value, Writer.PLC)
    for _ in range(round(10 / DT)):
        loaded.step(DT)
    air = loaded.airnet
    taken = sum(n.mass_delivered for n in air.fixed)
    assert taken > 5.0  # it moves air
    assert sum(n.mass_received for n in air.fixed) == __import__("pytest").approx(taken, rel=1e-12)
    assert loaded.component("HC_1").state()["duty_kw"] > 1.0
