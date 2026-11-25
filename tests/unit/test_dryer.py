"""PLAN 5.8c (ADR-0007 decisions 9 to 11): the burner, the dryer, and moisture and heat carried by
the solids network. Written before the code (ruled 2026-11-23: test-first), against hand-worked
cases:

- a burner's rise is ``Q / (ṁ·(cp_a + w·cp_v))``: 10 kW on 0.5 kg/s of dry air at w = 0.005 rises
  19.696 K; with no air (or less than its minimum) it adds nothing and the zone holds;
- water balances across the solids and the air every tick, and energy across the burner, the air,
  the solids, the zone and evaporation, to rounding;
- the dryer zone's implicit update is stable far above its design flow, at the largest tick the
  scheduler allows (0.02 s, its only rate) and at a tenth of it, with the same end state;
- lint: the burner's sentence, the rise warning, a burner no fan can move, a dryer's ends;
- a moisture transmitter and ``moisture_within``.
"""

from __future__ import annotations

import math
from pathlib import Path

import pytest
import yaml

from openfactory.checks import evaluate
from openfactory.core import flownet
from openfactory.core.iotable import Writer
from openfactory.core.loader import build
from openfactory.core.schema import parse_scene
from openfactory.lint import lint_scene

SENTENCE = "This scene models no burner management and no combustion safety."
DT = 0.02


def line(**over) -> dict:  # noqa: ANN003
    """A wet feed, a screw into a dryer, the dryer out to a discharge; a fan pushing outside air
    through a burner into the dryer's air side and out of a stack."""
    data = {
        "openfactory": "0.1",
        "scene": {
            "name": "dryer-line",
            "description": f"Dryer test line. {SENTENCE}",
            "ambient_c": 20,
        },
        "materials": [
            {
                "name": "corn",
                "bulk_density": 720,
                "moisture": 25,
                "specific_heat": 1.6,
                "equilibrium_moisture": 12,
                "drying_constant_per_s": 0.02,
            }
        ],
        "components": [
            {
                "id": "SUP",
                "type": "bulk_supply",
                "description": "Wet Corn Feed",
                "position": [-4, 2, 0],
                "material": "corn",
            },
            {
                "id": "SC",
                "type": "screw_conveyor",
                "description": "Dryer Feed Screw",
                "position": [-3, 1.5, 0],
                "from": "SUP",
                "to": "DR",
                "capacity_kg_s": 0.5,
                "travel_s": 2,
                "io": {"run": "SC_RUN_DO"},
            },
            {
                "id": "DR",
                "type": "dryer",
                "description": "Rotary Dryer",
                "position": [0, 1, 0],
                "from": "SC",
                "to": "OUT",
                "air_from": "BN",
                "air_to": "EX",
                "capacity_kg_s": 1.0,
                "travel_s": 20,
                "design_air_c": 100,
                "zone_heat_capacity_kj_per_k": 20,
                "ua_w_per_k": 10,
                "io": {"run": "DR_RUN_DO", "temp": "DR_TT_AI", "moisture": "DR_MT_AI"},
            },
            {
                "id": "OUT",
                "type": "bulk_discharge",
                "description": "Dried Corn Out",
                "position": [6, 0.5, 0],
            },
            {
                "id": "AI",
                "type": "air_inlet",
                "description": "Outside Air",
                "position": [-6, 3, 2],
                "temperature_c": 20,
                "humidity_pct": 50,
            },
            {
                "id": "FN",
                "type": "fan",
                "description": "Dryer Air Fan",
                "position": [-4, 3, 2],
                "from": "AI",
                "to": "BN",
                "design_flow_m3h": 3000,
                "design_pressure_pa": 800,
                "io": {"run": "FN_RUN_DO"},
            },
            {
                "id": "BN",
                "type": "burner",
                "description": "Dryer Air Heater",
                "position": [-2, 3, 2],
                "from": "FN",
                "to": "DR",
                "max_kw": 120,
                "min_air_kg_s": 0.5,
                "light_off_s": 2,
                "io": {"run": "BN_RUN_DO", "firing_rate": "BN_FR_AO", "flame": "BN_FL_DI"},
            },
            {
                "id": "EX",
                "type": "air_outlet",
                "description": "Dryer Exhaust Stack",
                "position": [2, 4, 2],
            },
        ],
    }
    for key, value in over.items():
        if key == "components":
            continue
        data[key] = value
    for cid, changes in over.get("components", {}).items():
        comp = next(c for c in data["components"] if c["id"] == cid)
        for k, v in changes.items():
            if v is None:
                comp.pop(k, None)
            else:
                comp[k] = v
    return data


def load(data: dict):  # noqa: ANN201
    return build(parse_scene(yaml.safe_dump(data, sort_keys=False), Path(".")))


def drive(sc, seconds: float, outs: dict, dt: float = DT, every=None) -> None:  # noqa: ANN001
    for _ in range(round(seconds / dt)):
        for tag, value in outs.items():
            sc.io.set(tag, value, Writer.PLC)
        sc.step(dt)
        if every is not None:
            every(sc)


ALL = {"FN_RUN_DO": True, "BN_RUN_DO": True, "BN_FR_AO": 100.0, "SC_RUN_DO": True,
       "DR_RUN_DO": True}  # fmt: skip


# -- the burner --------------------------------------------------------------------------------


def test_a_burner_raises_its_air_by_its_heat_over_the_airs_capacity():
    """Hand-worked: 10 kW into 0.5 kg/s of dry air at w = 0.005 is 10000 / (0.5 × (1006.1 +
    0.005 × 1864)) = 19.696 K. In the scene: whatever the fan moves, the rise is Q / (ṁ·cp)."""
    assert 10000 / (0.5 * flownet.air_cp(0.005)) == pytest.approx(19.696, abs=5e-4)
    sc = load(line(components={"SC": {"capacity_kg_s": 0.5}}))
    drive(sc, 6.0, {**ALL, "SC_RUN_DO": False, "DR_RUN_DO": False, "BN_FR_AO": 50.0})
    bn = sc.component("BN")
    m, w = bn.link.flow, bn.link.humidity
    assert m > 0.5 and sc.io.get("BN_FL_DI") is True
    rise = bn.link.temperature - 20.0
    assert rise == pytest.approx(0.5 * 120e3 / (m * flownet.air_cp(w)), rel=1e-12)


def test_a_burner_fires_at_its_turndown_at_least_and_lights_after_its_light_off_time():
    sc = load(line(components={"BN": {"min_fire_pct": 25}}))
    drive(sc, 1.0, {**ALL, "BN_FR_AO": 5.0})
    assert sc.io.get("BN_FL_DI") is False  # 1 s of its 2 s light-off
    drive(sc, 3.0, {**ALL, "BN_FR_AO": 5.0})
    bn = sc.component("BN")
    assert sc.io.get("BN_FL_DI") is True
    assert bn.state()["firing_pct"] == pytest.approx(25.0)  # held at min_fire_pct
    assert bn.state()["heat_kw"] == pytest.approx(30.0)


def test_with_no_air_a_firing_burner_adds_nothing_and_the_zone_holds():
    """The no-flow rule: the fan stopped and the burner commanded to full fire; no flame, no heat,
    every temperature holds at ambient, nothing runs away."""
    sc = load(line())
    drive(sc, 30.0, {**ALL, "FN_RUN_DO": False})
    bn, dr = sc.component("BN"), sc.component("DR")
    assert sc.io.get("BN_FL_DI") is False and bn.state()["heat_kw"] == 0.0
    assert bn.link.temperature == 20.0 and dr.air.temperature == pytest.approx(20.0, abs=1e-9)
    assert bn.heat_added == 0.0


def test_a_flame_out_takes_the_heat_away():
    sc = load(line())
    drive(sc, 10.0, ALL)
    assert sc.component("BN").state()["heat_kw"] > 0
    sc.component("BN").fault_inject("flame_out")
    drive(sc, 1.0, ALL)
    assert sc.io.get("BN_FL_DI") is False and sc.component("BN").state()["heat_kw"] == 0.0


# -- the dryer: balances -----------------------------------------------------------------------


def balances(sc) -> tuple[float, float]:  # noqa: ANN001
    """(water, energy) held plus what left less what came in; constant over a run."""
    solids, air = sc.solidsnet, sc.airnet
    water = solids.water_held() + solids.water_discharged() - solids.water_supplied()
    energy = solids.heat_held() + solids.heat_discharged() - solids.heat_supplied()
    for node in air.fixed:
        water += node.water_received - node.water_delivered
        energy += node.heat_received - node.heat_delivered
    for comp in sc.components:
        if comp.type == "burner":
            energy -= comp.heat_added
        if comp.type == "dryer":
            energy += comp.zone_heat() + comp.heat_lost
            water -= comp.water_injected
            energy -= comp.heat_injected
    return water, energy


def test_water_and_energy_balance_every_tick_through_starts_stops_and_a_wet_feed():
    sc = load(line())
    w0, e0 = balances(sc)
    worst_w = worst_e = 0.0

    def check(s) -> None:  # noqa: ANN001
        nonlocal worst_w, worst_e
        w, e = balances(s)
        worst_w, worst_e = max(worst_w, abs(w - w0)), max(worst_e, abs(e - e0))

    drive(sc, 40.0, ALL, every=check)
    sc.component("DR").fault_inject("wet_feed", factor=1.5)
    drive(sc, 20.0, {**ALL, "BN_FR_AO": 40.0}, every=check)
    sc.component("DR").clear_fault()
    drive(sc, 10.0, {**ALL, "SC_RUN_DO": False}, every=check)
    drive(sc, 10.0, {**ALL, "FN_RUN_DO": False}, every=check)
    drive(sc, 10.0, {**ALL, "DR_RUN_DO": False}, every=check)
    water_out = sum(n.water_received for n in sc.airnet.fixed)
    heat_in = sc.component("BN").heat_added
    assert water_out > 0.5 and heat_in > 1e6  # it dried, and it fired
    assert worst_w < 1e-12 * max(1.0, sc.solidsnet.water_supplied())
    assert worst_e < 1e-9 * heat_in


def test_the_product_leaves_drier_and_at_the_zone_temperature():
    sc = load(line())
    drive(sc, 120.0, ALL)
    dr = sc.component("DR")
    out = sc.component("OUT").node
    moist = out.water_total / (out.total + out.water_total) * 100
    assert 12.0 < moist < 25.0
    assert sc.io.get("DR_MT_AI") == pytest.approx(dr.state()["moisture_pct"])
    assert sc.io.get("DR_TT_AI") == pytest.approx(dr.air.temperature)
    assert dr.air.temperature > 40.0
    # the stack's air carries the water: its humidity above the inlet's
    assert dr.air.w_out > dr.air.humidity


def test_evaporation_follows_the_first_order_rate_at_the_zone_temperature():
    """One solve's water off equals ``Σ (W_i − X_e·D_i) · k_d · dt · (T − T_amb) / (T_d −
    T_amb)`` at the zone temperature the solve found (the rate is linear in the rise)."""
    sc = load(line())
    drive(sc, 60.0, ALL)
    dr = sc.component("DR")
    ring = dr.link
    xe = 12 / 88
    excess = sum(max(w - xe * d, 0.0) for w, d in zip(ring.water, ring.slots, strict=True))
    before = sum(ring.water)
    sc.step(DT)
    t = dr.air.temperature
    expect = excess * 0.02 * DT * (t - 20.0) / (100.0 - 20.0)
    assert dr.evaporated_last == pytest.approx(expect, rel=1e-9)
    assert before > dr.evaporated_last > 0.0


def test_with_no_product_the_zone_settles_at_the_air_it_is_given_less_its_loss():
    """No solids flow: the zone's steady state is ``(ṁ·cp·T_in + UA·T_amb) / (ṁ·cp + UA)``."""
    sc = load(line())
    drive(sc, 300.0, {**ALL, "SC_RUN_DO": False})  # 19 zone time constants (C / (ṁ·cp + UA))
    dr = sc.component("DR")
    g = dr.air.flow * flownet.air_cp(dr.air.humidity)
    t_in = sc.component("BN").link.temperature
    assert dr.air.temperature == pytest.approx((g * t_in + 10 * 20.0) / (g + 10), abs=1e-5)


# -- the dryer: stability ----------------------------------------------------------------------


@pytest.mark.parametrize("dt", [0.02, 0.002])
def test_the_zone_is_monotone_far_above_design_flow_at_the_largest_tick_and_a_tenth(dt):
    """A tiny zone (10 J/K, no product) on a fan far above the dryer's design air (500 m³/h):
    explicit Euler would oscillate (``ṁ·cp·dt/C`` far above 2); the implicit update never
    overshoots."""
    data = line(components={"DR": {"zone_heat_capacity_kj_per_k": 0.01, "design_air_m3h": 500,
                                   "design_drop_pa": 1, "travel_s": 4},
                            "FN": {"design_flow_m3h": 12000, "design_pressure_pa": 600},
                            "BN": {"max_kw": 400}})  # fmt: skip
    sc = load(data)
    temps: list[float] = []
    outs = {**ALL, "SC_RUN_DO": False}
    drive(sc, 30.0, outs, dt=dt, every=lambda s: temps.append(s.component("DR").air.temperature))
    dr = sc.component("DR")
    assert dr.air.flow * 3600 / flownet.RHO_STD > 5 * 500  # far above its design air
    if dt == 0.02:  # at the largest tick explicit Euler would oscillate (it would not at 0.002)
        assert dr.air.flow * flownet.air_cp(0.0) * dt / 10 > 2
    t_in = [sc.component("BN").link.temperature]
    assert max(temps) <= t_in[0] + 1e-9
    rises = [b - a for a, b in zip(temps, temps[1:], strict=False)]
    assert sum(1 for r in rises if r < -1e-6) < 0.01 * len(rises)  # no ringing
    test_the_zone_is_monotone_far_above_design_flow_at_the_largest_tick_and_a_tenth.ends[dt] = (
        dr.air.temperature
    )


test_the_zone_is_monotone_far_above_design_flow_at_the_largest_tick_and_a_tenth.ends = {}


def test_the_two_ticks_end_in_the_same_state():
    ends = test_the_zone_is_monotone_far_above_design_flow_at_the_largest_tick_and_a_tenth.ends
    if len(ends) < 2:
        pytest.skip("runs after the two stability runs")
    assert ends[0.02] == pytest.approx(ends[0.002], abs=0.05)


def test_a_zone_whose_quadratic_has_no_root_is_a_flow_net_error_naming_the_dryer():
    """Review of 5.8c (2026-11-24): the zone's quadratic takes a square root. Far outside any
    dryer (a 1 J/K zone, 50 kg/s of air at 50,000 °C onto wet product) its discriminant is
    negative; the solve says which dryer and what air, not a math domain error."""
    from types import SimpleNamespace

    zone = flownet.DryerAir(id="DRY_9", from_ref="a", to_ref="b", capacity=1.0, zone_old=20.0,
                            design_c=80.0, drying=1.0, ambient=20.0)  # fmt: skip
    zone.ring = SimpleNamespace(slots=[1.0], water=[1.0], heat=[(1500.0 + 4186.0) * 20.0])
    zone.flow = 50.0
    zone.prepare_zone()
    with pytest.raises(flownet.FlowNetError, match=r"DRY_9.*50000\.0 °C"):
        zone.solve_zone(50000.0, 0.02)


# -- lint --------------------------------------------------------------------------------------


def lint(tmp_path: Path, data: dict) -> list:
    path = tmp_path / "dryer.yaml"
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    return lint_scene(path)


def codes(found: list) -> list[str]:
    return [
        f.code for f in found if f.level in ("error", "warning") and f.code[1:3] in ("11", "22")
    ]


def test_lint_a_burner_scene_without_the_sentence_is_an_error(tmp_path):
    assert "E111" not in codes(lint(tmp_path, line()))
    data = line(scene={"name": "dryer-line", "description": "A dryer line.", "ambient_c": 20})
    found = [f for f in lint(tmp_path, data) if f.code == "E111"]
    assert len(found) == 1 and SENTENCE in found[0].message


def test_lint_warns_of_a_burner_whose_full_fire_on_minimum_air_rises_above_500_k(tmp_path):
    """Hand-worked: 600 kW on 1.0 kg/s is 600000 / (1.0 × 1006.1) = 596.4 K."""
    data = line(components={"BN": {"max_kw": 600, "min_air_kg_s": 1.0}})
    found = [f.message for f in lint(tmp_path, data) if f.code == "W221"]
    assert len(found) == 1 and "596" in found[0]
    assert [f for f in lint(tmp_path, line()) if f.code == "W221"] == []  # 120 kW on 0.5: 238.5 K


def test_lint_warns_of_a_burner_no_fan_can_move_air_through(tmp_path):
    data = line()
    data["components"] = [c for c in data["components"] if c["id"] != "FN"]
    data["components"].append({"id": "DU", "type": "duct", "description": "Inlet Duct",
                               "position": [-4, 3, 2], "from": "AI", "to": "BN"})  # fmt: skip
    next(c for c in data["components"] if c["id"] == "BN")["from"] = "DU"
    assert [f.code for f in lint(tmp_path, data) if f.code == "W220"] == ["W220"]


def test_lint_a_dryer_end_that_names_nothing_is_an_error(tmp_path):
    data = line(components={"DR": {"air_to": "NOPE"}})
    assert "E112" in [f.code for f in lint(tmp_path, data)]


# -- transmitters and the check ----------------------------------------------------------------


def test_a_transmitter_reads_a_streams_moisture_and_the_zone_temperature():
    data = line()
    data["components"] += [
        {"id": "MT_01", "type": "transmitter", "description": "Dryer Product Moisture",
         "position": [5, 1, 0], "measures": "DR.moisture", "range": [0, 40],
         "io": {"pv": "MT_01_AI"}},
        {"id": "TT_01", "type": "transmitter", "description": "Dryer Exhaust Temperature",
         "position": [2, 3, 2], "measures": "DR.temperature", "range": [0, 200],
         "io": {"pv": "TT_01_AI"}},
        {"id": "MT_02", "type": "transmitter", "description": "Feed Screw Moisture",
         "position": [-3, 2, 0], "measures": "SC.moisture", "range": [0, 40],
         "io": {"pv": "MT_02_AI"}},
    ]  # fmt: skip
    sc = load(data)
    drive(sc, 60.0, ALL)
    assert sc.io.get("TT_01_AI") == pytest.approx(sc.component("DR").air.temperature)
    assert sc.io.get("MT_01_AI") == pytest.approx(sc.component("DR").state()["moisture_pct"])
    assert sc.io.get("MT_02_AI") == pytest.approx(25.0)


def graded(data: dict, seconds: float, outs: dict) -> dict[str, bool]:
    text = yaml.safe_dump(data, sort_keys=False)
    scene = parse_scene(text, Path("."))
    sc = build(scene)
    drive(sc, seconds, outs)
    return {r.name.split(":")[0]: r.passed for r in evaluate(scene.checks, sc)}


def test_moisture_within_passes_a_dried_product_and_fails_a_wet_or_absent_one():
    data = line(checks={"duration_s": 120,
                        "moisture_within": {"OUT": {"band": [21, 24.5],
                                                    "after_s": 60}}})  # fmt: skip
    assert graded(data, 120.0, ALL)["moisture_within OUT"] is True
    assert graded(data, 120.0, {**ALL, "BN_RUN_DO": False})["moisture_within OUT"] is False
    assert graded(data, 120.0, {**ALL, "SC_RUN_DO": False})["moisture_within OUT"] is False
    assert graded(data, 50.0, ALL)["moisture_within OUT"] is False  # the run ended first


# -- byte identity -----------------------------------------------------------------------------


def test_a_bulk_scene_without_moisture_has_a_dry_solids_network():
    repo = Path(__file__).resolve().parents[2]
    path = repo / "scenes" / "silo-batch-weigh.yaml"
    sc = build(parse_scene(path.read_text(encoding="utf-8"), path.parent))
    assert sc.solidsnet.wet is False
    assert math.isclose(sc.solidsnet.water_held(), 0.0)
