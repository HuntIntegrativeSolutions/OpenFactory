"""PLAN 5.8a, the takeoff learns the heat exchanger: a connection row names a side
(``HX-1.hot``), each side needs one connection in and one out, and scaffold joins each side to
what its rows name, directly (a side is itself a resistance, so no pipe is made for it). The
sample, tests/takeoffs/hot-water-exchanger.takeoff.yaml, is made up for the tests, from no
customer drawing."""

from __future__ import annotations

import copy
from pathlib import Path

import pytest
import yaml

from openfactory import takeoff as tk
from openfactory.core.iotable import Writer
from openfactory.core.loader import build
from openfactory.core.schema import parse_scene
from openfactory.scaffold import scaffold

SAMPLE = Path(__file__).resolve().parents[1] / "takeoffs" / "hot-water-exchanger.takeoff.yaml"
DT = 0.02


def sample() -> dict:
    return yaml.safe_load(SAMPLE.read_text(encoding="utf-8"))


def write(tmp_path: Path, data: dict) -> Path:
    path = tmp_path / "t.takeoff.yaml"
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    return path


def conn(data: dict, row: str) -> dict:
    return next(r for r in data["connections"] if r["row"] == row)


def test_the_sample_passes_check() -> None:
    loaded = tk.load(SAMPLE)
    assert loaded.model is not None, loaded.findings
    assert [str(f) for f in tk.check(loaded)] == []


CASES = [  # (row, fragment, edit)
    ("CN-3", "HX-1 is a heat exchanger; name a side (HX-1.hot or HX-1.cold)",
     lambda d: conn(d, "CN-3").update(to="HX-1")),
    ("EQ-4", "HX-1's cold side has no connection out of it",
     lambda d: d["connections"].remove(conn(d, "CN-6"))),
    ("CN-5", "HX-1's hot side already has a connection into it (CN-3)",
     lambda d: conn(d, "CN-5").update(to="HX-1.hot")),
]  # fmt: skip


@pytest.mark.parametrize(("rid", "fragment", "edit"), CASES, ids=[c[0] for c in CASES])
def test_check_says_what_is_wrong_with_a_side(tmp_path, rid, fragment, edit) -> None:
    data = copy.deepcopy(sample())
    edit(data)
    found = tk.check(tk.load(write(tmp_path, data)))
    hits = [f for f in found if fragment in f.message]
    assert hits, [str(f) for f in found]
    assert (hits[0].level, hits[0].row) == ("error", rid), str(hits[0])


def test_scaffold_joins_each_side_to_what_its_rows_name(tmp_path) -> None:
    result = scaffold(tk.load(SAMPLE))
    path = tmp_path / "hot-water-exchanger.yaml"
    path.write_text(result.text, encoding="utf-8")
    raw = {c["id"]: c for c in yaml.safe_load(result.text)["components"]}
    hx = raw["HX_1"]
    assert hx["hot"]["from"] == "TV_1" and raw["TV_1"]["to"] == "HX_1.hot"
    assert hx["hot"]["to"] == "TK_1.top"
    assert (hx["cold"]["from"], hx["cold"]["to"]) == ("SUP_1", "TK_2.top")
    assert hx["hot"]["design_flow_m3h"] == 3.0 and hx["cold"]["design_drop_kpa"] == 20
    assert not any(c["type"] == "pipe" and "HX_1" in (c["from"] + c["to"]) for c in raw.values())
    assert not result.overlaps, result.overlaps
    loaded = build(parse_scene(result.text, tmp_path))
    loaded.io.set("P_1_RUN_DO", True, Writer.PLC)
    loaded.io.set("TV_1_POS_AO", 100.0, Writer.PLC)
    for _ in range(round(10 / DT)):
        loaded.step(DT)
    assert loaded.component("HX_1").exchanger.duty_w > 1000  # it heats
