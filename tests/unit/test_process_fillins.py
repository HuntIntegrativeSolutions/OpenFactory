"""PLAN 5.9, process fill-ins: ``check_valve``, ``relief_valve`` and ``filter`` (links of the flow
network, ADR-0005) and ``agitator`` (a tank fitting, as ``heater``), with the transmitter kinds
that were missing (a liquid link's temperature, a tank's pressure, a filter's differential
pressure). Every number is worked by hand from the type's docstring."""

from __future__ import annotations

import math
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from openfactory.core.component import REGISTRY
from openfactory.core.flownet import BAR_HEAD, DENSITY, SPECIFIC_HEAT
from openfactory.core.iotable import Writer
from openfactory.core.loader import build
from openfactory.core.schema import Scene
from openfactory.lint import lint_scene


def sup(cid: str, bar: float, x: float = 0.0, temp: float = 15.0) -> dict:
    return {"id": cid, "type": "supply", "description": "Supply", "position": [x, 0, 0],
            "pressure_bar": bar, "temperature_c": temp}  # fmt: skip


def drain(cid: str = "DR_01", x: float = 3.0) -> dict:
    return {"id": cid, "type": "drain", "description": "Open Drain", "position": [x, 0, 0]}


def scene(*components: dict) -> dict:
    return {"openfactory": "0.1", "scene": {"name": "fillins", "description": "Fill-ins."},
            "plc": {"protocol": "none"}, "components": list(components)}  # fmt: skip


def sim(*components: dict):  # type: ignore[no-untyped-def]
    return build(Scene.model_validate(scene(*components)))


def run(s, seconds: float, dt: float = 0.02) -> None:  # type: ignore[no-untyped-def]
    for _ in range(round(seconds / dt)):
        s.step(dt)


def flow(s, cid: str) -> float:  # type: ignore[no-untyped-def]
    return s.component(cid).state()["flow_m3h"]


# -- check_valve ---------------------------------------------------------------------------------

CV = {"id": "CV_01", "type": "check_valve", "description": "Pump Discharge Check Valve",
      "position": [1.5, 0, 0], "from": "SUP_A", "to": "DR_01", "kv": 4.0,
      "cracking_bar": 0.02}  # fmt: skip


def test_a_check_valve_passes_forward_kv_times_root_dp_above_its_cracking_pressure():
    s = sim(sup("SUP_A", 1.0), drain(), CV)
    run(s, 0.1)
    assert flow(s, "CV_01") == pytest.approx(4.0 * math.sqrt(1.0 - 0.02), rel=1e-4)
    assert s.component("CV_01").state()["open"] is True


def test_a_check_valve_holds_below_its_cracking_pressure_and_shuts_against_reverse_flow():
    s = sim(sup("SUP_A", 0.015), drain(), CV)  # under the 0.02 bar it cracks at
    run(s, 0.1)
    assert flow(s, "CV_01") == 0.0 and s.component("CV_01").state()["open"] is False
    back = {**CV, "from": "DR_01", "to": "SUP_A"}  # the supply now pushes against it
    s = sim(sup("SUP_A", 1.0), drain(), back)
    run(s, 0.1)
    assert flow(s, "CV_01") == 0.0


def test_a_passing_check_valve_lets_factor_of_its_kv_back_and_heals_when_cleared():
    back = {**CV, "from": "DR_01", "to": "SUP_A"}
    s = sim(sup("SUP_A", 1.0), drain(), back)
    run(s, 0.1)
    s.component("CV_01").fault_inject("passing", factor=0.2)
    run(s, 0.1)
    assert flow(s, "CV_01") == pytest.approx(-0.2 * 4.0 * math.sqrt(1.0), rel=1e-4)
    s.component("CV_01").clear_fault()
    run(s, 0.1)
    assert flow(s, "CV_01") == 0.0


def test_a_check_valve_takes_cv_or_kv_but_not_both():
    with pytest.raises(ValidationError, match="give cv or kv, not both"):
        Scene.model_validate(scene(sup("SUP_A", 1.0), drain(), {**CV, "cv": 5}))


# -- relief_valve --------------------------------------------------------------------------------

PSV = {"id": "PSV_01", "type": "relief_valve", "description": "Pump Discharge Relief Valve",
       "position": [1.5, 0, 0], "from": "SUP_A", "to": "DR_01", "set_bar": 2.0, "kv": 5.0,
       "io": {"lifted": "PSV_01_ZSO_DI"}}  # fmt: skip


def test_a_relief_valve_stays_shut_below_its_set_pressure():
    s = sim(sup("SUP_A", 1.5), drain(), PSV)
    run(s, 0.1)
    assert flow(s, "PSV_01") == 0.0 and s.io.get("PSV_01_ZSO_DI") is False


def test_above_its_set_a_relief_valve_passes_kv_times_the_root_of_the_excess():
    s = sim(sup("SUP_A", 3.0), drain(), PSV)
    run(s, 0.1)
    assert flow(s, "PSV_01") == pytest.approx(5.0 * math.sqrt(3.0 - 2.0), rel=1e-4)
    assert s.io.get("PSV_01_ZSO_DI") is True


def test_a_weeping_relief_valve_passes_factor_of_its_kv_below_its_set_and_that_flow_more_above():
    s = sim(sup("SUP_A", 1.5), drain(), PSV)
    s.component("PSV_01").fault_inject("weeping", factor=0.02)
    run(s, 0.1)
    assert flow(s, "PSV_01") == pytest.approx(0.02 * 5.0 * math.sqrt(1.5), rel=1e-4)
    assert s.io.get("PSV_01_ZSO_DI") is False  # weeping, not lifted
    s = sim(sup("SUP_A", 3.0), drain(), PSV)
    s.component("PSV_01").fault_inject("weeping", factor=0.02)
    run(s, 0.1)
    weep_at_set = 0.02 * 5.0 * math.sqrt(2.0)
    assert flow(s, "PSV_01") == pytest.approx(weep_at_set + 5.0 * math.sqrt(1.0), rel=1e-4)


def test_a_relief_valve_lifts_in_the_solve_not_a_tick_late_so_it_does_not_chatter():
    """A pump dead-headed against a shut valve: the relief valve's flow is the same every tick
    (no open-shut cycle) and the same at a tenth of the tick."""

    def plant() -> list[dict]:
        return [
            {"id": "TK_01", "type": "tank", "description": "Feed Tank", "position": [0, 0, 0],
             "shape": "box", "length": 2.0, "width": 2.0, "height": 3.0, "initial_level": 2.0,
             "nozzles": {"bottom": 0.0, "ret": 2.5}},
            {"id": "P_01", "type": "pump", "description": "Transfer Pump", "position": [1, 0, 0],
             "from": "TK_01.bottom", "to": "J_01", "design_flow_m3h": 6, "design_head_m": 30,
             "io": {"run": "P_01_RUN_DO"}},
            {"id": "J_01", "type": "junction", "description": "Pump Discharge Header",
             "position": [2, 0, 0]},
            {"id": "XV_01", "type": "valve_onoff", "description": "Discharge Valve",
             "position": [3, 0, 0], "from": "J_01", "to": "DR_01", "kv": 4,
             "io": {"open": "XV_01_OPEN_DO"}},
            drain("DR_01", 4.0),
            {**PSV, "from": "J_01", "to": "TK_01.ret", "set_bar": 2.5, "kv": 3.0},
        ]  # fmt: skip

    seen = {}
    for dt in (0.02, 0.002):
        s = sim(*plant())
        s.io.set("P_01_RUN_DO", True, Writer.PLC)
        run(s, 3.0, dt)
        flows = []
        for _ in range(round(1.0 / dt)):
            s.step(dt)
            flows.append(flow(s, "PSV_01"))
        assert min(flows) > 0.5 and max(flows) - min(flows) < 1e-3 * max(flows)
        seen[dt] = flows[-1]
    assert seen[0.02] == pytest.approx(seen[0.002], rel=1e-3)


# -- filter --------------------------------------------------------------------------------------

FT = {"id": "F_01", "type": "filter", "description": "Transfer Line Basket Strainer",
      "position": [1.5, 0, 0], "from": "SUP_A", "to": "HV_01", "design_flow_m3h": 6.0,
      "clean_drop_kpa": 20.0, "dp_switch_kpa": 60.0,
      "io": {"dp_hi": "F_01_PDSH_DI"}}  # fmt: skip
HV = {
    "id": "HV_01",
    "type": "valve_control",
    "description": "Outlet Hand Valve",
    "position": [2.5, 0, 0],
    "from": "F_01",
    "to": "DR_01",
    "kv": 6.0 * math.sqrt(100 / 20.0),
}  # equal to the clean filter's: half the drop each


def test_a_clean_filter_drops_its_design_drop_at_its_design_flow_squared():
    s = sim(sup("SUP_A", 1.0), drain(), {**FT, "to": "DR_01"})
    run(s, 0.1)
    assert flow(s, "F_01") == pytest.approx(6.0 * math.sqrt(100 / 20.0), rel=1e-4)


def test_a_blinding_filter_rises_with_the_volume_through_it_and_trips_its_dp_switch():
    s = sim(sup("SUP_A", 1.0), drain(), FT, HV)
    run(s, 0.1)
    f = s.component("F_01")
    assert f.state()["dp_kpa"] == pytest.approx(50.0, rel=1e-4)  # half of the bar
    assert s.io.get("F_01_PDSH_DI") is False
    f.fault_inject("blinding", per_m3=0.5)
    run(s, 120.0)
    passed = f.state()["blinded_m3"]
    assert passed > 0.2
    assert f.link.r == pytest.approx(f.r_clean * (1 + 0.5 * passed), rel=1e-6)
    # in series with the valve's fixed r: dp = 1 bar × r_f / (r_f + r_v), r_v = r_clean
    share = (1 + 0.5 * passed) / (2 + 0.5 * passed)
    assert f.state()["dp_kpa"] == pytest.approx(100 * share, rel=1e-3)
    run(s, 600.0)
    assert s.io.get("F_01_PDSH_DI") is True  # above 60 kPa once r_f > 1.5 r_clean
    f.clear_fault()  # a clean element
    run(s, 0.1)
    assert f.state()["dp_kpa"] == pytest.approx(50.0, rel=1e-4)


def test_the_dp_switch_reads_the_size_of_the_drop_whichever_way_the_flow_goes():
    # flow from `to` to `from`: the supply on the filter's `to` side, the drain on its `from`
    s = sim(sup("SUP_A", 1.0, x=3.0), drain(x=0.0),
            {**FT, "from": "DR_01", "to": "SUP_A", "dp_switch_kpa": 60.0})  # fmt: skip
    run(s, 0.1)
    f = s.component("F_01")
    assert flow(s, "F_01") < 0
    assert f.state()["dp_kpa"] == pytest.approx(-100.0, rel=1e-4)  # signed, from `from` to `to`
    assert s.io.get("F_01_PDSH_DI") is True  # the size, 100 kPa, is above the 60 kPa switch


def test_blinding_is_by_volume_so_a_tenth_of_the_tick_ends_in_the_same_place():
    ends = []
    for dt in (0.02, 0.002):
        s = sim(sup("SUP_A", 1.0), drain(), FT, HV)
        s.component("F_01").fault_inject("blinding", per_m3=0.5)
        run(s, 20.0, dt)
        ends.append(s.component("F_01").state()["blinded_m3"])
    assert ends[0] == pytest.approx(ends[1], rel=2e-3)


# -- agitator ------------------------------------------------------------------------------------

TK = {"id": "TK_01", "type": "tank", "description": "Mix Tank", "position": [0, 0, 0],
      "shape": "box", "length": 1.0, "width": 1.0, "height": 2.0, "initial_level": 1.0,
      "initial_temperature_c": 20.0}  # fmt: skip
AG = {"id": "AG_01", "type": "agitator", "description": "Mix Tank Agitator",
      "position": [0, 0.3, 0], "tank": "TK_01", "impeller_diameter": 0.3, "speed_rpm": 120,
      "power_number": 5.0, "min_level": 0.4, "rated_kw": 0.5,
      "io": {"run": "AG_01_RUN_DO", "running": "AG_01_RUN_DI", "power": "AG_01_JI_AI"}}  # fmt: skip
SHAFT_W = 5.0 * DENSITY * (120 / 60) ** 3 * 0.3**5  # P = Np·ρ·N³·D⁵


def test_a_running_agitator_draws_np_rho_n3_d5_and_puts_it_into_the_tank_as_heat():
    s = sim(TK, AG)
    s.io.set("AG_01_RUN_DO", True, Writer.PLC)
    run(s, 0.04)
    start = s.component("TK_01").node.temperature
    assert s.io.get("AG_01_RUN_DI") is True
    assert s.io.get("AG_01_JI_AI") == pytest.approx(SHAFT_W / 1000, rel=1e-9)
    run(s, 100.0)
    rise = SHAFT_W * 100.0 / (DENSITY * SPECIFIC_HEAT * 1.0)
    assert s.component("TK_01").node.temperature - start == pytest.approx(rise, rel=1e-6)


def test_an_uncovered_impeller_draws_nothing_and_adds_no_heat():
    s = sim({**TK, "initial_level": 0.3}, AG)
    s.io.set("AG_01_RUN_DO", True, Writer.PLC)
    run(s, 1.0)
    assert s.io.get("AG_01_RUN_DI") is True and s.io.get("AG_01_JI_AI") == 0.0
    assert s.component("AG_01").state()["uncovered"] is True
    assert s.component("TK_01").node.temperature == 20.0


def test_a_tripped_agitator_stops_and_an_uncoupled_one_runs_with_no_load():
    s = sim(TK, AG)
    s.io.set("AG_01_RUN_DO", True, Writer.PLC)
    run(s, 0.1)
    s.component("AG_01").fault_inject("trip")
    run(s, 0.1)
    assert s.io.get("AG_01_RUN_DI") is False and s.io.get("AG_01_JI_AI") == 0.0
    s.component("AG_01").fault_inject("uncoupled")
    run(s, 0.1)
    assert s.io.get("AG_01_RUN_DI") is True and s.io.get("AG_01_JI_AI") == 0.0


def test_an_agitator_names_a_tank():
    with pytest.raises(ValidationError, match="AG_01: tank SUP_A is a supply, not a tank"):
        Scene.model_validate(scene(sup("SUP_A", 1.0), {**AG, "tank": "SUP_A"}))


# -- the transmitter kinds that were missing -----------------------------------------------------


def tt(cid: str, measures: str, rng: list[float]) -> dict:
    return {"id": cid, "type": "transmitter", "description": "Transmitter",
            "position": [1, 1, 0], "measures": measures, "range": rng,
            "io": {"pv": f"{cid}_AI"}}  # fmt: skip


def test_a_transmitter_reads_a_liquid_links_temperature_a_tanks_pressure_and_a_filters_dp():
    pipe = {"id": "L_01", "type": "pipe", "description": "Feed Line", "position": [1, 0, 0],
            "from": "SUP_A", "to": "F_01", "length": 5.0}  # fmt: skip
    s = sim(sup("SUP_A", 1.0, temp=40.0), drain(), pipe, {**FT, "from": "L_01"}, HV,
            tt("TT_01", "L_01.temperature", [0, 100]), tt("PDT_01", "F_01.differential_pressure",
            [0, 1]), TK, tt("PT_01", "TK_01.pressure", [0, 0.5]),
            tt("FT_01", "F_01.flow", [0, 20]))  # fmt: skip
    run(s, 0.2)
    assert s.io.get("TT_01_AI") == pytest.approx(40.0)
    f = s.component("F_01")
    assert s.io.get("PDT_01_AI") == pytest.approx(f.link.loss(f.link.flow) / BAR_HEAD, rel=1e-9)
    assert s.io.get("PT_01_AI") == pytest.approx(1.0 / BAR_HEAD, rel=1e-9)  # 1 m of water
    assert s.io.get("FT_01_AI") == pytest.approx(flow(s, "F_01"))


def test_a_differential_pressure_is_offered_only_on_a_filter():
    with pytest.raises(ValidationError, match="differential_pressure is measured on a filter"):
        Scene.model_validate(
            scene(
                sup("SUP_A", 1.0),
                drain(),
                {**CV},
                tt("PDT_01", "CV_01.differential_pressure", [0, 1]),
            )
        )


# -- lint and look -------------------------------------------------------------------------------


def lint_codes(tmp_path: Path, *components: dict) -> list[str]:
    path = tmp_path / "fillins.yaml"
    path.write_text(yaml.safe_dump(scene(*components), sort_keys=False), encoding="utf-8")
    return [f.code for f in lint_scene(path) if f.code in ("W222", "W223")]


def test_lint_warns_of_a_relief_valve_set_above_every_head_that_could_lift_it(tmp_path):
    assert lint_codes(tmp_path, sup("SUP_A", 3.0), drain(), PSV) == []
    assert lint_codes(tmp_path, sup("SUP_A", 1.5), drain(), PSV) == ["W223"]


def test_lint_warns_of_a_filter_whose_dp_switch_reads_high_when_clean(tmp_path):
    ok = {**FT, "to": "DR_01"}
    assert lint_codes(tmp_path, sup("SUP_A", 1.0), drain(), ok) == []
    low = {**ok, "dp_switch_kpa": 15.0}  # under the 20 kPa it drops clean at design flow
    assert lint_codes(tmp_path, sup("SUP_A", 1.0), drain(), low) == ["W222"]


@pytest.mark.parametrize(
    ("kind", "state", "words"),
    [
        ("check_valve", {"open": True, "flow_m3h": 3.96}, "open, 3.96 m3/h"),
        ("check_valve", {"open": False, "flow_m3h": 0.0}, "shut"),
        ("relief_valve", {"lifted": True, "flow_m3h": 5.0}, "lifted, 5.00 m3/h"),
        ("relief_valve", {"lifted": False, "flow_m3h": 0.0}, "shut"),
        ("filter", {"flow_m3h": 6.0, "dp_kpa": 20.0, "blinded_m3": 0.0}, "6.00 m3/h, 20.00 kPa"),
        ("agitator", {"running": True, "power_kw": 0.097, "uncovered": False}, "running"),
        ("agitator", {"running": False, "power_kw": 0.0, "uncovered": True}, "stopped"),
    ],
)
def test_look_describes_each(kind, state, words):
    assert words in REGISTRY.resolve(kind).describe(state, {})


def test_the_relief_valve_says_it_is_not_a_sizing_tool_and_models_no_safety_function():
    """The order of 2026-11-24: its docstring and components.md say so, and so does every shipped
    scene with one, in its header and its guide."""
    from openfactory.components import relief_valve

    words = "not a sizing tool and models no safety function"
    assert words in " ".join(relief_valve.__doc__.split())
    repo = Path(__file__).resolve().parents[2]
    section = (repo / "docs" / "components.md").read_text(encoding="utf-8")
    section = section.split("### `relief_valve`", 1)[1].split("\n### ", 1)[0]
    assert words in " ".join(section.split())
    for scene in sorted((repo / "scenes").glob("*.yaml")):
        text = scene.read_text(encoding="utf-8")
        if "type: relief_valve" not in text:
            continue
        header = " ".join(line.lstrip("# ") for line in text.splitlines() if line.startswith("#"))
        assert "not a sizing tool, and it models no safety function" in header, scene.name
        guide = repo / "docs" / "guides" / f"{scene.stem}.md"
        assert "not a sizing tool and models no safety function" in " ".join(
            guide.read_text(encoding="utf-8").split()
        ), guide.name
