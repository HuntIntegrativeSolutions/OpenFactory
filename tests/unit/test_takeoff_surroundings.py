"""PLAN 5.11: surroundings from drawings. A takeoff's ``surroundings:`` rows become ``scenery``
pieces: a column grid, a platform, a wall line split into panels, and a building frame that
layout places round the plant."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from openfactory import takeoff as tk
from openfactory.core.schema import parse_scene
from openfactory.lint import lint_scene
from openfactory.scaffold import scaffold

REPO = Path(__file__).resolve().parents[2]
SAMPLE = REPO / "tests" / "takeoffs" / "hall-surroundings.takeoff.yaml"


def comps(text: str) -> dict[str, dict]:
    return {c["id"]: c for c in yaml.safe_load(text)["components"]}


def test_the_sample_passes_check() -> None:
    found = tk.check(tk.load(SAMPLE))
    assert not [f for f in found if f.level == "error"], found


def test_scaffold_writes_the_grid_the_platform_the_wall_line_and_the_building(tmp_path) -> None:
    out = scaffold(tk.load(SAMPLE))
    c = comps(out.text)
    grid = sorted(k for k in c if k.startswith("COL_A_"))
    assert grid == [f"COL_A_{i:02d}" for i in range(1, 7)]
    assert {tuple(c[k]["position"]) for k in grid} == {
        (x, 0.0, z) for x in (0.0, 3.0, 6.0) for z in (-6.0, -9.0)
    }
    assert all(c[k]["shape"] == "column" and c[k]["size"] == [0.25, 4.0, 0.25] for k in grid)
    assert c["PLT_1"]["shape"] == "platform" and c["PLT_1"]["stair"] == "-z"
    walls = sorted(k for k in c if k.startswith("WL_1_"))
    assert walls == ["WL_1_01", "WL_1_02"]  # 12 m in panels of at most 6 m
    assert [c[k]["position"] for k in walls] == [[1.0, 0.0, 4.0], [7.0, 0.0, 4.0]]
    assert all(c[k]["size"] == [6.0, 3.0, 0.15] for k in walls)
    building = c["BLDG_1"]
    assert building["shape"] == "building" and building["laid_out"] is True
    hx, _, hz = (v / 2 for v in building["size"])
    bx, _, bz = building["position"]
    for k in ("TK_1", "P_1", "DR_1"):
        x, _, z = c[k]["position"]
        assert bx - hx + 2 < x < bx + hx - 2 and bz - hz + 2 < z < bz + hz - 2, k
    assert building["size"][1] == 6.0
    rows = {o.row: o.outcome for o in out.outcomes}
    assert rows["SU-1"] == rows["SU-2"] == rows["SU-3"] == "placed"
    assert rows["SU-4"] == "laid out"
    report = out.report()
    assert "4 surroundings" in report and "every row accounted for" in report
    path = tmp_path / "hall.yaml"
    path.write_text(out.text, encoding="utf-8")
    parse_scene(out.text, tmp_path, source=path)
    codes = [f.code for f in lint_scene(path)]
    assert "W217" not in codes and "W225" not in codes and "E100" not in codes


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"to": {"sheet": "L-1", "x": 0, "y": 0, "elevation": 0}}, "only a wall"),
        ({"around": "plant"}, "only a building"),
        ({"layout": None, "grid": None}, "no position"),
        ({"params": {"size": [0.25, 4.0, 0.25], "stair": "+x"}}, "stair"),
    ],
)
def test_check_refuses_a_surrounding_it_cannot_place(tmp_path, change, message) -> None:
    data = yaml.safe_load(SAMPLE.read_text(encoding="utf-8"))
    data["surroundings"][0].update(change)
    path = tmp_path / "x.takeoff.yaml"
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    errors = [f for f in tk.check(tk.load(path)) if f.level == "error"]
    assert any(f.row == "SU-1" and message in f.message for f in errors), errors
