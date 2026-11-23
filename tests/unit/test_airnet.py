"""The air network (PLAN 5.8b, ADR-0007 decisions 2 to 7), against hand-worked cases.

- air mass (dry air and its water) balances at every junction and end to end, every tick;
- a fan's flow, pressure and power follow the affinity laws at two speeds;
- a hot duct and a cold duct at one fan speed move the same volume, so their mass flows stand in
  the ratio of their densities (the fan's pressure scales with its inlet density);
- a damper's characteristic, linear and equal-percentage, with its leakage;
- a coil heats air from a hot-water loop with energy balanced across both networks;
- no flow on either side passes no heat.
"""

from __future__ import annotations

import math

import pytest

from openfactory.core import flownet as fn
from openfactory.core.iotable import Writer
from openfactory.core.loader import build
from openfactory.core.schema import Scene

DT = 0.02


def scene(components: list[dict], ambient: float = 20.0) -> Scene:
    return Scene.model_validate({
        "openfactory": "0.1",
        "scene": {"name": "air-test", "description": "Air network.", "ambient_c": ambient},
        "plc": {"protocol": "none"}, "components": components,
    })  # fmt: skip


def inlet(cid: str, x: float, temperature: float | None = None, rh: float = 50.0) -> dict:
    out = {"id": cid, "type": "air_inlet", "description": "Outside Air Inlet",
           "position": [x, 1, 0], "humidity_pct": rh}  # fmt: skip
    if temperature is not None:
        out["temperature_c"] = temperature
    return out


def outlet(cid: str, x: float, z: float = 0.0) -> dict:
    return {"id": cid, "type": "air_outlet", "description": "Exhaust Outlet",
            "position": [x, 1, z]}  # fmt: skip


def fan(cid: str, frm: str, to: str, x: float, **extra) -> dict:
    return {"id": cid, "type": "fan", "description": "Supply Fan", "position": [x, 1, 0],
            "from": frm, "to": to, "design_flow_m3h": 2000, "design_pressure_pa": 400,
            "io": {"run": f"{cid}_RUN_DO", "speed": f"{cid}_SPD_AO"}, **extra}  # fmt: skip


def duct(cid: str, frm: str, to: str, x: float, **extra) -> dict:
    return {"id": cid, "type": "duct", "description": "Supply Duct", "position": [x, 1, 0],
            "from": frm, "to": to, "length": 10.0, "diameter": 0.3, "fittings_k": 1.5,
            **extra}  # fmt: skip


def run(loaded, seconds: float, outputs: dict, each=None) -> None:
    for tag, value in outputs.items():
        loaded.io.set(tag, value, Writer.PLC)
    for _ in range(round(seconds / DT)):
        loaded.step(DT)
        if each is not None:
            each(loaded)


def series(temperature: float | None = None, rh: float = 50.0) -> list[dict]:
    """Inlet -> fan -> duct -> outlet."""
    return [inlet("AI_01", 0, temperature, rh), fan("FAN_01", "AI_01", "DU_01", 1),
            duct("DU_01", "FAN_01", "AO_01", 2), outlet("AO_01", 3)]  # fmt: skip


# --- properties --------------------------------------------------------------------------------


def test_moist_air_properties_against_hand_values():
    # dry air at 20 C, 101.325 kPa: p / (R T) with R = 8.314462618 / 0.0289586
    assert fn.moist_density(20.0, 0.0) == pytest.approx(101325 / (287.117 * 293.15), rel=1e-4)
    # Alduchov and Eskridge (1996): 6.1094 exp(17.625 T / (T + 243.04)) hPa; 23.37 hPa at 20 C
    assert fn.saturation_pressure(20.0) == pytest.approx(2337.0, rel=2e-3)
    w = fn.humidity_ratio(20.0, 50.0)
    assert fn.relative_humidity(20.0, w) == pytest.approx(50.0, rel=1e-9)
    assert w == pytest.approx(0.62198 * 1168.5 / (101325 - 1168.5), rel=2e-3)  # 7.3 g/kg
    with pytest.raises(ValueError, match="more water than air holds"):
        fn.humidity_ratio(200.0, 50.0)  # its vapour pressure would exceed the atmosphere


# --- mass ----------------------------------------------------------------------------------------


def test_air_mass_balances_at_every_junction_and_end_to_end_every_tick():
    comps = [
        inlet("AI_01", 0, 10.0, 60.0), inlet("AI_02", 0, 30.0, 30.0),
        duct("DU_01", "AI_01", "AJ_01", 1), duct("DU_02", "AI_02", "AJ_01", 1),
        {"id": "AJ_01", "type": "air_junction", "description": "Mixing Plenum",
         "position": [2, 1, 0]},
        fan("FAN_01", "AJ_01", "AJ_02", 3),
        {"id": "AJ_02", "type": "air_junction", "description": "Supply Plenum",
         "position": [4, 1, 0]},
        duct("DU_03", "AJ_02", "AO_01", 5), duct("DU_04", "AJ_02", "AO_02", 5, diameter=0.2),
        outlet("AO_01", 6), outlet("AO_02", 6, 1),
    ]  # fmt: skip
    loaded = build(scene(comps))
    net = loaded.airnet
    worst = [0.0, 0.0]

    def each(ld):
        for j in net.junctions:
            into = sum(
                abs(lk.flow)
                for lk in net.links
                if lk.flow != 0
                and (lk.end[0] is j) == (lk.flow > 0)
                and j in (lk.start[0], lk.end[0])
            )
            out = sum(
                abs(lk.flow)
                for lk in net.links
                if lk.flow != 0
                and (lk.start[0] is j) == (lk.flow > 0)
                and j in (lk.start[0], lk.end[0])
            )
            worst[0] = max(worst[0], abs(into - out) / max(into, 1e-12))  # fmt: skip
        ins = sum(n.mass_delivered for n in net.fixed)
        outs = sum(n.mass_received for n in net.fixed)
        worst[1] = max(worst[1], abs(ins - outs) / max(ins, 1e-12))

    run(loaded, 5.0, {"FAN_01_RUN_DO": True, "FAN_01_SPD_AO": 100.0}, each)
    assert net.links[0].flow > 0.1  # it moves air
    assert worst[0] < 1e-12  # continuity, to rounding
    assert worst[1] < 1e-12  # what entered left, to rounding
    water_in = sum(n.water_delivered for n in net.fixed)
    water_out = sum(n.water_received for n in net.fixed)
    assert water_out == pytest.approx(water_in, rel=1e-12)
    mixed = net.junctions[0].humidity  # the mixing plenum: by dry-air mass flow
    w1, w2 = fn.humidity_ratio(10.0, 60.0), fn.humidity_ratio(30.0, 30.0)
    m1, m2 = abs(loaded.component("DU_01").link.flow), abs(loaded.component("DU_02").link.flow)
    assert mixed == pytest.approx((m1 * w1 + m2 * w2) / (m1 + m2), rel=1e-12)


# --- the fan -------------------------------------------------------------------------------------


def test_a_fan_follows_the_affinity_laws_at_two_speeds():
    got = {}
    for speed in (50.0, 100.0):
        loaded = build(scene(series(20.0)))
        run(loaded, 1.0, {"FAN_01_RUN_DO": True, "FAN_01_SPD_AO": speed})
        f = loaded.component("FAN_01")
        st = f.state()
        got[speed] = (st["flow_m3h"], st["pressure_pa"], st["power_kw"])
    (q1, p1, w1), (q2, p2, w2) = got[50.0], got[100.0]
    assert q1 / q2 == pytest.approx(0.5, rel=1e-5)
    assert p1 / p2 == pytest.approx(0.25, rel=1e-5)
    assert w1 / w2 == pytest.approx(0.125, rel=1e-5)
    assert q2 > 1000  # a working fan, not a near-zero flow


def test_a_hot_duct_and_a_cold_duct_move_the_volume_their_densities_predict():
    got = {}
    for t in (20.0, 200.0):
        loaded = build(scene(series(t, rh=0.0), ambient=20.0))  # dry: 50 %RH cannot be at 200 C
        run(loaded, 1.0, {"FAN_01_RUN_DO": True, "FAN_01_SPD_AO": 100.0})
        f = loaded.component("FAN_01")
        got[t] = (f.link.flow, f.state()["flow_m3h"])
    rho_cold, rho_hot = fn.moist_density(20.0, 0.0), fn.moist_density(200.0, 0.0)
    # the same volume; the dry-air mass flows in the ratio of dry-air densities
    assert got[200.0][1] == pytest.approx(got[20.0][1], rel=1e-5)
    assert got[200.0][0] / got[20.0][0] == pytest.approx(rho_hot / rho_cold, rel=1e-5)
    assert rho_hot / rho_cold == pytest.approx(0.6, abs=0.03)  # about 0.6 times as dense


def test_a_tripped_fan_stops_and_a_slipping_one_turns_slower_with_running_true():
    loaded = build(scene([inlet("AI_01", 0), fan("FAN_01", "AI_01", "DU_01", 1, io={
        "run": "FAN_01_RUN_DO", "speed": "FAN_01_SPD_AO", "running": "FAN_01_RUN_DI",
        "flow_sw": "FAN_01_FSL_DI"}), duct("DU_01", "FAN_01", "AO_01", 2),
        outlet("AO_01", 3)]))  # fmt: skip
    run(loaded, 0.5, {"FAN_01_RUN_DO": True, "FAN_01_SPD_AO": 100.0})
    full = loaded.component("FAN_01").link.flow
    assert loaded.io.get("FAN_01_RUN_DI") and loaded.io.get("FAN_01_FSL_DI")
    loaded.component("FAN_01").fault_inject("slipping", factor=0.5)
    run(loaded, 0.5, {})
    assert loaded.component("FAN_01").link.flow == pytest.approx(full / 2, rel=1e-5)
    assert loaded.io.get("FAN_01_RUN_DI")
    loaded.component("FAN_01").clear_fault()
    loaded.component("FAN_01").fault_inject("trip")
    run(loaded, 0.5, {})
    assert loaded.component("FAN_01").link.flow == 0.0
    assert not loaded.io.get("FAN_01_RUN_DI") and not loaded.io.get("FAN_01_FSL_DI")


# --- the damper ----------------------------------------------------------------------------------


def test_a_dampers_characteristic_and_leakage():
    from openfactory.components.damper import capacity

    assert capacity("linear", 50, 0.02, 0.0) == pytest.approx(0.02)
    assert capacity("linear", 50, 0.02, 1.0) == pytest.approx(1.0)
    assert capacity("linear", 50, 0.02, 0.5) == pytest.approx(0.02 + 0.98 * 0.5)
    assert capacity("equal_percentage", 50, 0.02, 0.5) == pytest.approx(0.02 + 0.98 * 50**-0.5)
    # in a network: at one pressure drop the flow scales with the capacity
    flows = {}
    for opening in (100.0, 30.0):
        comps = [
            inlet("AI_01", 0, 20.0), fan("FAN_01", "AI_01", "DMP_01", 1),
            {"id": "DMP_01", "type": "damper", "description": "Supply Damper",
             "position": [2, 1, 0], "from": "FAN_01", "to": "AO_01", "diameter": 0.3,
             "opening": opening, "characteristic": "linear"},
            outlet("AO_01", 3),
        ]  # fmt: skip
        loaded = build(scene(comps))
        run(loaded, 0.5, {"FAN_01_RUN_DO": True, "FAN_01_SPD_AO": 100.0})
        d = loaded.component("DMP_01")
        drop = loaded.airnet._end_head(d.link.start) - loaded.airnet._end_head(d.link.end)
        flows[opening] = d.link.flow / math.sqrt(drop)
    assert flows[30.0] / flows[100.0] == pytest.approx(0.02 + 0.98 * 0.3, rel=1e-5)


# --- the coil: liquid to air ---------------------------------------------------------------------


def coil_scene(fan_on_tank: bool = True) -> list[dict]:
    return [
        {"id": "TK_01", "type": "tank", "description": "Hot Water Tank", "position": [0, 0, -2],
         "diameter": 1.0, "height": 1.6, "initial_level": 1.2, "initial_temperature_c": 70},
        {"id": "P_01", "type": "pump", "description": "Hot Water Pump", "position": [1, 0.2, -2],
         "from": "TK_01.bottom", "to": "HC_01.hot", "design_flow_m3h": 2.0,
         "design_head_m": 10.0, "io": {"run": "P_01_RUN_DO"}},
        {"id": "HC_01", "type": "heat_exchanger", "description": "Heating Coil",
         "position": [2, 0, 0], "ua_w_per_k": 800,
         "hot": {"from": "P_01", "to": "TK_01.top", "design_flow_m3h": 2.0,
                 "design_drop_kpa": 20},
         "cold": {"from": "AI_01", "to": "FAN_01", "design_flow_m3h": 2000,
                  "design_drop_pa": 120}},
        inlet("AI_01", 0, 5.0, 80.0),
        fan("FAN_01", "HC_01.cold", "AO_01", 3), outlet("AO_01", 4),
    ]  # fmt: skip


def enthalpy_tanks(loaded) -> float:
    return sum(fn.RHO_CP * t.volume * t.temperature for t in loaded.flownet.tanks)


def test_a_coil_heats_air_from_a_hot_water_loop_with_energy_balanced_across_both():
    loaded = build(scene(coil_scene()))
    h0 = enthalpy_tanks(loaded)
    worst = [0.0]

    def each(ld):
        air = ld.airnet
        air_net = sum(n.heat_received - n.heat_delivered for n in air.fixed)
        change = enthalpy_tanks(ld) - h0
        added = sum(t.heat_added for t in ld.flownet.tanks)
        worst[0] = max(worst[0], abs(change - added + air_net) / max(abs(air_net), 1.0))

    run(loaded, 20.0, {"P_01_RUN_DO": True, "FAN_01_RUN_DO": True, "FAN_01_SPD_AO": 100.0}, each)
    hx = loaded.component("HC_01")
    st = hx.state()
    assert st["duty_kw"] > 5  # it heats the air
    assert 5.0 < st["cold_out_c"] < 70.0
    assert worst[0] < 1e-9  # the tank lost what the air took, every tick, to rounding
    # the air side's duty from its own stream
    air = hx.exchanger.cold
    c = abs(air.flow) * fn.air_cp(air.humidity)
    assert c * (air.temperature - 5.0) / 1000 == pytest.approx(st["duty_kw"], rel=1e-9)


def test_no_flow_on_either_side_passes_no_heat():
    loaded = build(scene(coil_scene()))
    run(loaded, 2.0, {"P_01_RUN_DO": True})  # water flows, no air
    hx = loaded.component("HC_01")
    assert hx.exchanger.cold.flow == 0.0 and hx.state()["duty_kw"] == 0.0
    assert hx.exchanger.cold.temperature == 20.0  # kept from the start, at ambient
    assert loaded.component("TK_01").node.temperature == pytest.approx(70.0, abs=1e-9)
    loaded = build(scene(coil_scene()))
    run(loaded, 2.0, {"FAN_01_RUN_DO": True, "FAN_01_SPD_AO": 100.0})  # air flows, no water
    hx = loaded.component("HC_01")
    assert hx.exchanger.hot.flow == 0.0 and hx.state()["duty_kw"] == 0.0
    assert hx.exchanger.cold.temperature == pytest.approx(5.0, abs=1e-12)


def test_a_duct_losing_heat_to_ambient_counts_what_it_loses():
    comps = [inlet("AI_01", 0, 60.0), fan("FAN_01", "AI_01", "DU_01", 1),
             duct("DU_01", "FAN_01", "AO_01", 2, ua_w_per_k=50.0), outlet("AO_01", 3)]  # fmt: skip
    loaded = build(scene(comps, ambient=20.0))
    run(loaded, 2.0, {"FAN_01_RUN_DO": True, "FAN_01_SPD_AO": 100.0})
    d = loaded.component("DU_01")
    m, c = d.link.flow, fn.air_cp(d.link.humidity)
    expect = 20.0 + 40.0 * math.exp(-50.0 / (m * c))
    assert d.link.temperature == pytest.approx(expect, rel=1e-12)
    air = loaded.airnet
    balance = sum(n.heat_delivered - n.heat_received for n in air.fixed) - d.link.heat_lost
    assert balance == pytest.approx(0.0, abs=1e-6 * d.link.heat_lost)


# --- transmitters and the scene's rules ----------------------------------------------------------


def test_transmitters_read_air_temperature_flow_pressure_and_humidity():
    comps = [*series(20.0)]
    for q, rng in (("temperature", [0, 50]), ("flow", [0, 4000]), ("pressure", [-500, 500]),
                   ("humidity", [0, 100])):  # fmt: skip
        comps.append({"id": f"T_{q.upper()[:4]}", "type": "transmitter",
                      "description": f"Supply Air {q.title()} Transmitter",
                      "position": [2, 1.5, 0], "measures": f"DU_01.{q}" if q != "pressure"
                      else "FAN_01.pressure", "range": rng,
                      "io": {"pv": f"T_{q.upper()[:4]}_AI"}})  # fmt: skip
    loaded = build(scene(comps))
    assert loaded.scene.components[-2].units_text == "Pa"  # pressure in Pa on air points
    run(loaded, 1.0, {"FAN_01_RUN_DO": True, "FAN_01_SPD_AO": 100.0})
    f = loaded.component("FAN_01")
    assert loaded.io.get("T_TEMP_AI") == pytest.approx(20.0, abs=1e-9)
    assert loaded.io.get("T_FLOW_AI") == pytest.approx(f.state()["flow_m3h"], rel=1e-9)
    assert loaded.io.get("T_PRES_AI") > 0  # the fan's discharge, above atmosphere
    assert loaded.io.get("T_HUMI_AI") == pytest.approx(50.0, rel=1e-9)


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda c: c[1].update({"from": "TK_09"}), "FAN_01.from: 'TK_09' names no component"),
        (
            lambda c: (
                c.append(
                    {"id": "TK_09", "type": "tank", "description": "Tank", "position": [9, 0, 9]}
                )
                or c[1].update({"from": "TK_09.bottom"})
            ),
            "FAN_01.from: TK_09 is a tank, in the liquid network; an air link cannot join it",
        ),
        (lambda c: c[2].update({"diameter": None, "width": 0.4}), "give diameter, or width"),
    ],
)
def test_air_ends_stay_in_the_air_network(change, message):
    comps = series(20.0)
    change(comps)
    with pytest.raises(ValueError, match=message):
        scene(comps)


# --- never_saturated (ADR-0007 decisions 4 and 14) ----------------------------------------------


def chilled(checks: dict | None = None) -> Scene:
    comps = coil_scene()
    comps[0]["initial_temperature_c"] = 5.0  # a chilled-water tank: the coil cools
    comps[3] = inlet("AI_01", 0, 30.0, 90.0)  # humid outside air
    data = scene(comps).model_dump(by_alias=True, exclude_unset=True)
    data["checks"] = {"duration_s": 5, **(checks or {"never_saturated": True})}
    return Scene.model_validate(data)


def test_never_saturated_fails_a_coil_that_cools_humid_air_below_its_dew_point():
    from openfactory.checks import evaluate

    loaded = build(chilled())
    run(loaded, 5.0, {"P_01_RUN_DO": True, "FAN_01_RUN_DO": True, "FAN_01_SPD_AO": 100.0})
    r = {x.name: x for x in evaluate(loaded.scene.checks, loaded)}["never_saturated"]
    assert not r.passed and r.settled
    assert "above 100 %RH" in r.detail and "HC_01.cold" in r.detail
    hx = loaded.component("HC_01").exchanger.cold
    assert fn.relative_humidity(hx.temperature, hx.humidity) > 100  # kept, not condensed


def test_never_saturated_passes_air_that_is_heated_and_needs_an_air_network():
    from openfactory.checks import evaluate

    data = scene(coil_scene()).model_dump(by_alias=True, exclude_unset=True)
    data["checks"] = {"duration_s": 5, "never_saturated": True}
    loaded = build(Scene.model_validate(data))
    run(loaded, 5.0, {"P_01_RUN_DO": True, "FAN_01_RUN_DO": True, "FAN_01_SPD_AO": 100.0})
    r = {x.name: x for x in evaluate(loaded.scene.checks, loaded)}["never_saturated"]
    assert r.passed, r.detail
    with pytest.raises(ValueError, match="never_saturated: the scene has no air network"):
        Scene.model_validate({
            "openfactory": "0.1", "scene": {"name": "x", "description": "x"},
            "plc": {"protocol": "none"}, "checks": {"never_saturated": True},
            "components": [{"id": "TK_01", "type": "tank", "description": "Tank",
                            "position": [0, 0, 0]}],
        })  # fmt: skip


# --- air to air, and the air lint codes (written after the code) --------------------------------


def test_a_recuperator_passes_heat_air_to_air_with_no_liquid_network():
    comps = [
        inlet("AI_01", 0, 60.0, 10.0), fan("FAN_01", "AI_01", "HX_01.hot", 1),
        inlet("AI_02", 0, 0.0, 80.0),
        {"id": "FAN_02", "type": "fan", "description": "Supply Fan", "position": [1, 1, 3],
         "from": "AI_02", "to": "HX_01.cold", "design_flow_m3h": 2000,
         "design_pressure_pa": 400, "io": {"run": "FAN_02_RUN_DO"}},
        {"id": "HX_01", "type": "heat_exchanger", "description": "Plate Recuperator",
         "position": [2, 0, 1.5], "ua_w_per_k": 600,
         "hot": {"from": "FAN_01", "to": "AO_01", "design_flow_m3h": 2000, "design_drop_pa": 100},
         "cold": {"from": "FAN_02", "to": "AO_02", "design_flow_m3h": 2000,
                  "design_drop_pa": 100}},
        outlet("AO_01", 4), outlet("AO_02", 4, 3),
    ]  # fmt: skip
    loaded = build(scene(comps))
    assert loaded.flownet is None  # air alone: the air network solves its own energy
    worst = [0.0]
    air = loaded.airnet

    def each(ld):
        net = sum(n.heat_delivered - n.heat_received for n in air.fixed)
        worst[0] = max(worst[0], abs(net) / max(sum(n.heat_delivered for n in air.fixed), 1.0))

    run(loaded, 5.0, {"FAN_01_RUN_DO": True, "FAN_01_SPD_AO": 100.0, "FAN_02_RUN_DO": True}, each)
    hx = loaded.component("HX_01").exchanger
    hot_gave = fn.capacity_rate(hx.hot) * (60.0 - hx.hot.temperature)
    cold_took = fn.capacity_rate(hx.cold) * (hx.cold.temperature - 0.0)
    assert hot_gave > 5000  # it passes heat
    assert cold_took == pytest.approx(hot_gave, rel=1e-9)
    assert hx.duty_w == pytest.approx(hot_gave, rel=1e-12)
    assert worst[0] < 1e-12  # what came in left, every tick


def _lint(tmp_path, comps):
    import yaml

    from openfactory.lint import lint_scene

    path = tmp_path / "air.yaml"
    data = scene(comps).model_dump(by_alias=True, exclude_unset=True)
    path.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return [(f.code, f.message) for f in lint_scene(path)]


def test_lint_e110_an_air_network_with_no_outlet(tmp_path):
    comps = [inlet("AI_01", 0, 20.0), fan("FAN_01", "AI_01", "AJ_01", 1),
             {"id": "AJ_01", "type": "air_junction", "description": "Dead End Plenum",
              "position": [2, 1, 0]}]  # fmt: skip
    found = [m for c, m in _lint(tmp_path, comps) if c == "E110"]
    assert len(found) == 1 and "no air_outlet" in found[0], found
    assert not [c for c, _ in _lint(tmp_path, series(20.0)) if c == "E110"]


def test_lint_w219_a_fan_too_weak_for_its_run_but_not_on_a_branch(tmp_path):
    weak = series(20.0)
    weak[2].update({"diameter": 0.15, "length": 40.0})  # far too much drop for 2000 m3/h
    found = [m for c, m in _lint(tmp_path, weak) if c == "W219"]
    assert len(found) == 1 and found[0].startswith("FAN_01: shutoff pressure 532 Pa"), found
    branched = [*weak[:2], {**weak[2], "to": "AJ_01"},
                {"id": "AJ_01", "type": "air_junction", "description": "Plenum",
                 "position": [3, 1, 0]},
                duct("DU_02", "AJ_01", "AO_01", 4), duct("DU_03", "AJ_01", "AO_02", 4),
                outlet("AO_01", 5), outlet("AO_02", 5, 1)]  # fmt: skip
    assert not [c for c, _ in _lint(tmp_path, branched) if c == "W219"]  # a branch: not summed
