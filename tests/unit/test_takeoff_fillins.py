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
    assert raw["STR_1"]["from"] == "J_1" and raw["PSV_1"]["to"] == "PIPE_102"  # a branch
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


def _laid(tmp_path):  # type: ignore[no-untyped-def]
    result = scaffold(tk.load(SAMPLE))
    raw = {c["id"]: c for c in yaml.safe_load(result.text)["components"]}
    path = tmp_path / "strainer-relief-mix.yaml"
    path.write_text(result.text, encoding="utf-8")
    return result, raw, path


def test_a_branch_off_a_junction_is_laid_on_a_line_of_its_own(tmp_path):
    """Round of 2026-11-25, part 1b: J-1 branches to the relief valve and to the strainer. The
    second branch gets a line of its own beside the first, so no link's run passes through the
    other branch's bodies."""
    result, raw, path = _laid(tmp_path)
    psv, strainer = raw["PSV_1"]["position"], raw["STR_1"]["position"]
    assert psv[2] != strainer[2]  # two lines
    assert raw["CHK_1"]["position"][2] == strainer[2]  # the branch goes on along its own line
    assert not result.overlaps, result.overlaps
    assert not [f for f in lint_scene(path) if f.code == "W217"]


def test_a_pipe_into_a_tanks_top_comes_down_onto_it_from_above(tmp_path):
    """Round of 2026-11-25, part 1b: the relief valve's return into TK-1's top is routed over
    the tank and drops onto the top; no run before that drop enters the tank's body."""
    from types import SimpleNamespace

    from openfactory.core import footprints as fp

    result, raw, _ = _laid(tmp_path)
    tank = raw["TK_1"]
    pipe = next(c for c in raw.values() if c["type"] == "pipe" and c["to"] == "TK_1.top")
    tx, ty, tz = tank["position"]
    top = ty + tank["height"]
    points = [pipe["position"], *pipe.get("path", []), [tx, top, tz]]
    last = points[-2]  # the point the drop starts from
    assert (last[0], last[2]) == (tx, tz) and last[1] > top
    shell = fp.boxes(SimpleNamespace(**{**tank, "rotation_deg": 0.0}), "tank")
    runs = fp.runs([tuple(p) for p in points[:-1]], 0.015)  # every run but the drop
    assert not [r for r in runs for b in shell if fp.overlap(r, b)]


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
