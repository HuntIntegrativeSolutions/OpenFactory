"""heat_exchanger (PLAN 5.8a, ADR-0007 decision 8): a plate exchanger between two liquid streams
in a scene, read by transmitters on its sides; each side's resistance from its design point; the
``fouled`` fault; a link joined to a side by name; and the scene's one ambient (decision 18)."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from openfactory.core import flownet
from openfactory.core.footprints import boxes
from openfactory.core.loader import build
from openfactory.core.schema import Scene

RHO_CP = flownet.DENSITY * flownet.SPECIFIC_HEAT
DT = 0.02

HX = {"id": "HX_01", "type": "heat_exchanger", "description": "Process Water Plate Heat Exchanger",
      "position": [0, 0, 0], "ua_w_per_k": 4000.0,
      "hot": {"from": "SUP_H", "to": "DRN_H", "design_flow_m3h": 3.0, "design_drop_kpa": 30.0},
      "cold": {"from": "SUP_C", "to": "DRN_C", "design_flow_m3h": 2.0,
               "design_drop_kpa": 20.0}}  # fmt: skip
NODES = [
    {"id": "SUP_H", "type": "supply", "description": "Hot Water Supply", "position": [-2, 0, -1],
     "pressure_bar": 0.3, "temperature_c": 80.0},
    {"id": "DRN_H", "type": "drain", "description": "Hot Water Return", "position": [2, 0, -1]},
    {"id": "SUP_C", "type": "supply", "description": "Process Water Supply", "position": [-2, 0, 1],
     "pressure_bar": 0.2, "temperature_c": 15.0},
    {"id": "DRN_C", "type": "drain", "description": "Process Water Outlet", "position": [2, 0, 1]},
    {"id": "TT_01", "type": "transmitter", "description": "Process Water Outlet Temperature",
     "position": [2, 1, 1], "measures": "HX_01.cold.temperature", "range": [0, 100],
     "io": {"pv": "TT_01_AI"}},
    {"id": "TT_02", "type": "transmitter", "description": "Hot Water Return Temperature",
     "position": [2, 1, -1], "measures": "HX_01.hot.temperature", "range": [0, 100],
     "io": {"pv": "TT_02_AI"}},
    {"id": "FT_01", "type": "transmitter", "description": "Process Water Flow",
     "position": [-2, 1, 1], "measures": "HX_01.cold.flow", "range": [0, 5],
     "io": {"pv": "FT_01_AI"}},
]  # fmt: skip


def scene(*components: dict, **meta: object) -> dict:
    return {"openfactory": "0.1",
            "scene": {"name": "hx-test", "description": "Heat exchanger.", **meta},
            "plc": {"protocol": "none"}, "components": list(components)}  # fmt: skip


def sim(hx: dict = HX, *others: dict, **meta: object):  # type: ignore[no-untyped-def]
    return build(Scene.model_validate(scene(hx, *(others or NODES), **meta)))


def run(s, seconds: float) -> None:  # type: ignore[no-untyped-def]
    for _ in range(round(seconds / DT)):
        s.step(DT)


def test_transmitters_read_each_sides_outlet_and_the_heat_balances() -> None:
    s = sim()
    run(s, 1.0)
    hx = s.component("HX_01")
    hot, cold = hx.exchanger.hot, hx.exchanger.cold
    assert hot.flow > 0 and cold.flow > 0
    t_hot, t_cold = s.io.get("TT_02_AI"), s.io.get("TT_01_AI")
    assert 15.0 < t_cold < 80.0 and 15.0 < t_hot < 80.0  # counterflow: cold may leave hotter
    assert t_cold == pytest.approx(cold.temperature) and t_hot == pytest.approx(hot.temperature)
    assert s.io.get("FT_01_AI") == pytest.approx(cold.flow * 3600)
    gave = RHO_CP * hot.flow * (80.0 - hot.temperature)
    took = RHO_CP * cold.flow * (cold.temperature - 15.0)
    assert gave == pytest.approx(took, rel=1e-12)
    assert hx.exchanger.duty_w == pytest.approx(gave, rel=1e-12)
    state = hx.state()
    assert set(state) == {"hot_flow_m3h", "cold_flow_m3h", "hot_out_c", "cold_out_c", "duty_kw",
                          "fouled"}  # fmt: skip
    assert state["duty_kw"] == pytest.approx(gave / 1000)
    text = type(hx).describe(state, hx.geometry())
    assert text.startswith("passing ") and "kW" in text and "cold out" in text


def test_each_side_is_a_resistance_from_its_design_point() -> None:
    hx = sim().component("HX_01")
    assert hx.exchanger.hot.r == pytest.approx(flownet.design_resistance(3.0, 30.0))
    assert hx.exchanger.cold.r == pytest.approx(flownet.design_resistance(2.0, 20.0))
    assert [lk.id for lk in hx.flow_links()] == ["HX_01.hot", "HX_01.cold"]


def test_fouled_cuts_the_heat_it_passes_and_clearing_restores_it() -> None:
    s = sim()
    run(s, 0.5)
    hx = s.component("HX_01")
    clean = hx.exchanger.duty_w
    hx.fault_inject("fouled", factor=0.3)
    run(s, 0.1)
    assert hx.exchanger.factor == 0.3
    assert 0 < hx.exchanger.duty_w < 0.8 * clean
    hx.clear_fault()
    run(s, 0.1)
    assert hx.exchanger.duty_w == pytest.approx(clean, rel=1e-9)
    with pytest.raises(ValueError):
        hx.fault_inject("fouled", factor=1.5)


def test_a_link_joins_a_side_by_its_name() -> None:
    """A pipe whose ``to`` is ``HX_01.hot`` and a hot side whose ``from`` is that pipe: joined
    through an implicit junction at the exchanger, as two links are (ADR-0005 decision 3)."""
    pipe = {"id": "P_01", "type": "pipe", "description": "Hot Water Supply Pipe",
            "position": [-1, 0, -1], "from": "SUP_H", "to": "HX_01.hot",
            "diameter": 0.04}  # fmt: skip
    hx = {**HX, "hot": {**HX["hot"], "from": "P_01"}}
    s = sim(hx, *NODES, pipe)
    run(s, 0.5)
    assert s.component("P_01").link.flow == pytest.approx(s.component("HX_01").exchanger.hot.flow)
    assert s.component("P_01").link.flow > 0


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda h, n: h["hot"].update({"to": "HX_01.cold"}), "cannot end on itself"),
        (lambda h, n: h["hot"].update({"to": "NOPE"}), "names no component"),
        (
            lambda h, n: (
                h["hot"].update({"from": "P_09"})
                or n.append(
                    {
                        "id": "P_09",
                        "type": "pipe",
                        "description": "Stray Pipe",
                        "position": [0, 0, 0],
                        "from": "SUP_H",
                        "to": "DRN_H",
                    }
                )
            ),
            "must name HX_01.hot",
        ),
        (lambda h, n: n[4].update({"measures": "HX_01.temperature"}), "name a side"),
        (lambda h, n: n[4].update({"measures": "SUP_C.hot.temperature"}), "a supply"),
        (lambda h, n: n[4].update({"measures": "HX_01.hot.level"}), "level is measured on"),
    ],
    ids=["own-side", "unknown-end", "one-sided-join", "no-side", "side-on-a-supply", "level"],
)
def test_the_schema_refuses_a_bad_exchanger(change, message) -> None:
    import copy

    hx, nodes = copy.deepcopy(HX), copy.deepcopy(NODES)
    change(hx, nodes)
    with pytest.raises(ValidationError, match=message):
        Scene.model_validate(scene(hx, *nodes))


def test_the_body_is_a_box_for_w217() -> None:
    cfg = Scene.model_validate(scene(HX, *NODES)).components[0]
    (body,) = boxes(cfg, "heat_exchanger")
    assert body is not None


# --- the scene's one ambient (ADR-0007 decision 18) ------------------------------------------

TK = {"id": "TK_01", "type": "tank", "description": "Batch Tank", "position": [5, 0, 5],
      "shape": "box", "length": 1.0, "width": 1.0, "height": 2.0, "initial_level": 1.0,
      "initial_temperature_c": 60.0}  # fmt: skip
EH = {"id": "EH_01", "type": "heater", "description": "Batch Tank Immersion Heater",
      "position": [5, 0.2, 5], "tank": "TK_01", "ua_w_per_k": 100.0,
      "io": {"on": "EH_01_ON_DO"}}  # fmt: skip


def test_a_heaters_loss_is_to_the_scenes_ambient() -> None:
    cold_room = build(Scene.model_validate(scene(TK, EH, ambient_c=0.0)))
    cold_room.step(DT)
    assert cold_room.component("TK_01").node.heat_sources["EH_01"] == pytest.approx(-100 * 60.0)
    assert cold_room.world.ambient_c == 0.0


def test_a_heater_with_its_own_ambient_must_agree_with_the_scene() -> None:
    Scene.model_validate(scene(TK, {**EH, "ambient_c": 20.0}))  # the default agrees
    with pytest.raises(ValidationError, match="a scene has one ambient"):
        Scene.model_validate(scene(TK, {**EH, "ambient_c": 25.0}))


def test_junctions_start_at_the_scenes_ambient() -> None:
    j = {"id": "J_01", "type": "junction", "description": "Header Tee", "position": [5, 0, 3]}
    p = {"id": "P_01", "type": "pipe", "description": "Tank Outlet Pipe", "position": [5, 0, 4],
         "from": "TK_01.bottom", "to": "J_01"}  # fmt: skip
    s = build(Scene.model_validate(scene(TK, p, j, ambient_c=7.5)))
    assert s.component("J_01").node.temperature == 7.5
    run(s, 0.1)  # a dead end: nothing flows into it, so it keeps its start
    assert s.component("J_01").node.temperature == 7.5
