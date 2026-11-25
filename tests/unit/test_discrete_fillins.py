"""PLAN 5.10, discrete fill-ins: a curve, an incline, a checkweigher (a ``scale`` under a belt), a
``code_reader``, a stack light and an emergency-stop station. The scale and the code reader are
new types; the incline is a belt's ``incline_deg``; the curve, the checkweigher, the stack light
and the e-stop station are library composites (``scenes/_library``). Every number is worked by
hand from the docstrings."""

from __future__ import annotations

import math
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from openfactory.core.component import REGISTRY
from openfactory.core.iotable import Writer
from openfactory.core.loader import build
from openfactory.core.schema import parse_scene
from openfactory.lint import lint_scene

REPO = Path(__file__).resolve().parents[2]
SCENES = REPO / "scenes"


def scene(*components: dict, composites: list[str] = (), connections: list[dict] = ()) -> dict:
    data: dict = {"openfactory": "0.1", "scene": {"name": "fillins", "description": "Fill-ins."},
                  "plc": {"protocol": "none"}, "components": list(components)}  # fmt: skip
    if composites:
        data["composites"] = [{"library": n} for n in composites]
    if connections:
        data["connections"] = list(connections)
    return data


def sim(*components: dict, **kw):  # type: ignore[no-untyped-def]
    return build(parse_scene(yaml.safe_dump(scene(*components, **kw)), SCENES))


def run(s, seconds: float, dt: float = 0.02) -> None:  # type: ignore[no-untyped-def]
    for _ in range(round(seconds / dt)):
        s.step(dt)


def belt(cid: str, x: float, length: float = 2.0, y: float = 0.0, **extra) -> dict:
    return {"id": cid, "type": "belt_conveyor", "description": "Belt", "position": [x, y, 0],
            "length": length, "width": 0.5, "speed_mps": 0.5,
            "io": {"run": f"{cid}_RUN_DO"}, **extra}  # fmt: skip


# -- the incline (a belt's incline_deg) ---------------------------------------------------------


def test_a_part_rides_an_incline_up_its_slope_at_the_belt_speed_and_hands_off_level():
    """A 2 m belt at 15°: its discharge is 2·sin 15° = 0.5176 m up and 2·cos 15° along. A part
    put on its infeed rises by x·sin 15° as it travels x along the slope, and hands off to a flat
    belt whose infeed is at the discharge, at that height."""
    up = belt("CONV_01", 0.0, incline_deg=15.0)
    top = belt("CONV_02", 2 * math.cos(math.radians(15)), y=2 * math.sin(math.radians(15)))
    s = sim(up, top, connections=[{"from": "CONV_01", "to": "CONV_02"}])
    for cid in ("CONV_01", "CONV_02"):
        s.io.set(f"{cid}_RUN_DO", True, Writer.PLC)
    run(s, 1.0)  # up to speed
    at = (0.2 * math.cos(math.radians(15)), 0.2 * math.sin(math.radians(15)) + 0.1, 0.0)
    part = s.world.spawn("box", (0.2, 0.2, 0.2), at)
    run(s, 0.3)  # landed and up to the belt's speed (it slips for v / (μ·g), 64 ms)
    assert part.carrier == "CONV_01"
    x0 = part.position[0]
    run(s, 1.0)
    along = (part.position[0] - x0) / math.cos(math.radians(15))
    assert along == pytest.approx(0.5, rel=1e-3)  # 0.5 m along the slope in 1 s
    assert part.position[1] == pytest.approx(
        part.position[0] * math.tan(math.radians(15)) + 0.1, abs=1e-9
    )
    run(s, 3.5)
    assert part.carrier == "CONV_02"
    assert part.position[1] == pytest.approx(2 * math.sin(math.radians(15)) + 0.1, abs=1e-9)


def test_an_incline_is_at_most_30_degrees_and_lint_warns_when_friction_cannot_carry_it(tmp_path):
    with pytest.raises(ValidationError, match="incline_deg"):
        parse_scene(yaml.safe_dump(scene(belt("CONV_01", 0, incline_deg=35.0))), SCENES)
    path = tmp_path / "steep.yaml"
    data = scene(belt("CONV_01", 0, incline_deg=25.0))
    data["scene"]["friction"] = 0.4  # tan 25° = 0.466 > 0.4: a part would slide back
    path.write_text(yaml.safe_dump(data), encoding="utf-8")
    assert "W224" in [f.code for f in lint_scene(path)]
    data["scene"]["friction"] = 0.8
    path.write_text(yaml.safe_dump(data), encoding="utf-8")
    assert "W224" not in [f.code for f in lint_scene(path)]


# -- scale and the checkweigher composite --------------------------------------------------------

SCALE = {"id": "WT_01", "type": "scale", "description": "Checkweigher Load Cell",
         "position": [1.0, 0.0, 0.0], "length": 0.6, "width": 0.5, "capacity_kg": 10.0,
         "tare_kg": 1.5, "io": {"weight": "WT_01_WT_AI"}}  # fmt: skip


def test_a_scale_reads_its_tare_plus_the_mass_of_the_parts_whose_centre_is_over_it():
    s = sim(belt("CONV_01", 0.0), SCALE)
    run(s, 0.02)
    assert s.io.get("WT_01_WT_AI") == pytest.approx(1.5)
    s.world.spawn("box", (0.2, 0.2, 0.2), (1.1, 0.1, 0.0), mass_kg=2.5)
    s.world.spawn("box", (0.2, 0.2, 0.2), (0.6, 0.1, 0.0), mass_kg=4.0)  # off the platform
    run(s, 0.04)
    assert s.io.get("WT_01_WT_AI") == pytest.approx(1.5 + 2.5)
    s.world.spawn("box", (0.2, 0.2, 0.2), (0.9, 0.1, 0.1), mass_kg=1.25)
    run(s, 0.02)
    assert s.io.get("WT_01_WT_AI") == pytest.approx(1.5 + 2.5 + 1.25)
    assert s.component("WT_01").state()["weight_kg"] == pytest.approx(5.25)


def test_a_part_with_no_mass_given_weighs_one_kilogram_and_a_lag_settles_the_reading():
    s = sim(belt("CONV_01", 0.0), {**SCALE, "tare_kg": 0.0, "lag_s": 0.2})
    s.world.spawn("box", (0.2, 0.2, 0.2), (1.0, 0.1, 0.0))
    run(s, 0.2)
    assert s.io.get("WT_01_WT_AI") == pytest.approx(1 - math.exp(-1), abs=0.03)
    run(s, 2.0)
    assert s.io.get("WT_01_WT_AI") == pytest.approx(1.0, abs=1e-3)


def test_a_checkweigher_is_a_belt_and_a_scale_from_the_library():
    cw = {"id": "CW_01", "type": "checkweigher", "description": "Checkweigher",
          "position": [0, 0, 0], "length": 0.8,
          "io": {"run": "CW_01_RUN_DO", "running": "CW_01_RUN_DI",
                 "weight": "CW_01_WT_AI"}}  # fmt: skip
    s = sim(cw, composites=["checkweigher"])
    assert {c.type for c in s.components} >= {"belt_conveyor", "scale"}
    s.io.set("CW_01_RUN_DO", True, Writer.PLC)
    s.world.spawn("box", (0.2, 0.2, 0.2), (0.4, 0.1, 0.0), mass_kg=3.0)
    run(s, 0.1)
    assert s.io.get("CW_01_RUN_DI") is True
    assert s.io.get("CW_01_WT_AI") == pytest.approx(3.0)


# -- code reader ---------------------------------------------------------------------------------

READER = {"id": "BCR_01", "type": "code_reader", "description": "Carton Code Reader",
          "position": [1.0, 0.5, 0.0], "io": {"read": "BCR_01_RD_DI", "code": "BCR_01_CODE_AI",
                                               "no_read": "BCR_01_NR_DI"}}  # fmt: skip


def test_a_code_reader_reads_a_parts_code_holds_it_and_flags_a_part_with_none():
    s = sim(belt("CONV_01", 0.0), READER)
    run(s, 0.02)
    assert (s.io.get("BCR_01_RD_DI"), s.io.get("BCR_01_CODE_AI")) == (False, 0.0)
    p = s.world.spawn("box", (0.2, 0.2, 0.2), (1.0, 0.1, 0.0), code=1234)
    run(s, 0.02)
    assert (s.io.get("BCR_01_RD_DI"), s.io.get("BCR_01_CODE_AI")) == (True, 1234.0)
    s.world.remove(p.id, "test")
    run(s, 0.02)
    assert (s.io.get("BCR_01_RD_DI"), s.io.get("BCR_01_CODE_AI")) == (False, 1234.0)  # held
    s.world.spawn("box", (0.2, 0.2, 0.2), (1.0, 0.1, 0.0))  # no code on it
    run(s, 0.02)
    assert (s.io.get("BCR_01_RD_DI"), s.io.get("BCR_01_NR_DI")) == (False, True)


def test_a_code_reader_with_the_no_read_fault_misses_every_code():
    s = sim(belt("CONV_01", 0.0), READER)
    s.component("BCR_01").fault_inject("no_read")
    s.world.spawn("box", (0.2, 0.2, 0.2), (1.0, 0.1, 0.0), code=77)
    run(s, 0.04)
    assert (s.io.get("BCR_01_RD_DI"), s.io.get("BCR_01_NR_DI")) == (False, True)
    assert s.io.get("BCR_01_CODE_AI") == 0.0


def test_an_emitter_gives_its_parts_their_mass_and_code():
    em = {"id": "EM_01", "type": "box_emitter", "description": "Infeed", "position": [0.2, 0.3, 0],
          "interval_s": 5, "parts": [{"name": "carton", "size": [0.2, 0.2, 0.2], "weight": 1,
                                      "mass_kg": 2.2, "code": 501}]}  # fmt: skip
    s = sim(belt("CONV_01", 0.0), em)
    run(s, 0.04)
    (part,) = s.world.parts.values()
    assert (part.mass_kg, part.code) == (2.2, 501)


# -- composites: curve, stack light, e-stop station ----------------------------------------------


def test_a_curve_turns_a_part_through_90_degrees_on_its_segments():
    cv = {"id": "CRV_01", "type": "curve", "description": "Infeed Curve", "position": [0, 0, 0],
          "io": {"run": "CRV_01_RUN_DO", "running": "CRV_01_RUN_DI"}}  # fmt: skip
    s = sim(cv, composites=["curve"])
    segs = sorted(c.id for c in s.components if c.type == "belt_conveyor")
    assert len(segs) == 4
    s.io.set("CRV_01_RUN_DO", True, Writer.PLC)
    run(s, 0.5)
    first = s.component(segs[0]).config
    part = s.world.spawn("box", (0.15, 0.15, 0.15), (first.position[0] + 0.1, 0.075, 0.0))
    run(s, 10.0)
    last = s.component(segs[-1])
    assert part.carrier in (None, last.id) or part.id not in s.world.parts
    heading = [s.component(sid).config.rotation_deg for sid in segs]
    assert heading[-1] - heading[0] == pytest.approx(90.0)  # four segments: 0, 30, 60, 90
    # its discharge end is (radius, -radius) from its infeed: the last segment runs along -z
    assert last.config.position[0] == pytest.approx(1.0, abs=1e-3)
    assert last.config.position[2] - last.config.length == pytest.approx(-1.0, abs=1e-3)
    assert s.io.get("CRV_01_RUN_DI") is True


def test_a_stack_light_lights_each_lamp_on_its_own_command():
    sl = {"id": "SL_01", "type": "stack_light", "description": "Line Stack Light",
          "position": [0, 0, 0], "io": {"red": "SL_01_RED_DO", "amber": "SL_01_AMB_DO",
                                         "green": "SL_01_GRN_DO"}}  # fmt: skip
    s = sim(sl, composites=["stack_light"])
    lamps = {c.config.color: c for c in s.components if c.type == "pilot_light"}
    assert set(lamps) == {"red", "amber", "green"}
    assert lamps["red"].config.position[1] > lamps["amber"].config.position[1] > (
        lamps["green"].config.position[1])  # fmt: skip
    s.io.set("SL_01_AMB_DO", True, Writer.PLC)
    run(s, 0.02)
    assert [lamps[c].state()["lit"] for c in ("red", "amber", "green")] == [False, True, False]


def test_an_estop_station_is_a_plain_input_that_reads_healthy_until_pressed_and_stays_pressed():
    es = {"id": "ES_01", "type": "estop_station", "description": "Line E-Stop Station",
          "position": [0, 0, 0],
          "io": {"healthy": "ES_01_OK_DI", "pressed": "ES_01_PB_DI"}}  # fmt: skip
    s = sim(es, composites=["estop_station"])
    run(s, 0.02)
    assert s.io.get("ES_01_OK_DI") is True
    button = next(c for c in s.components if c.type == "pushbutton")
    assert (button.config.mode, button.config.color) == ("maintained", "red")
    button.press()  # pressed in the viewer (maintained: it stays in)
    run(s, 0.04)
    assert (s.io.get("ES_01_OK_DI"), s.io.get("ES_01_PB_DI")) == (False, True)


def test_the_estop_station_says_it_is_not_safety_rated():
    text = (SCENES / "_library" / "estop_station.yaml").read_text(encoding="utf-8")
    assert "not safety-rated" in " ".join(text.split())


# -- look -------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("kind", "state", "words"),
    [
        ("scale", {"weight_kg": 2.5, "parts": 1}, "2.50 kg"),
        ("code_reader", {"code": 1234, "reading": True, "no_read": False}, "1234"),
        ("code_reader", {"code": 0, "reading": False, "no_read": True}, "no read"),
    ],
)
def test_look_describes_each(kind, state, words):
    assert words in REGISTRY.resolve(kind).describe(state, {})


def test_every_registered_type_can_be_a_composite_part():
    """Review of 5.10's build: the composite-part union (``schema.Component``) had missed the
    5.9 types; every built-in type must be in it."""
    import typing

    from openfactory.core import schema

    union = typing.get_args(typing.get_args(schema.Component)[0])
    assert set(union) == set(schema.COMPONENT_MODELS.values())


def test_parts_on_a_curve_and_an_incline_are_placed_by_the_core_and_level_belts_are_not():
    """The viewer simulates parts on level, straight runs; on a curve's segments (joined through a
    bend) and on an incline the core places them (``follows_core``, as on a turning deck)."""
    cv = {"id": "CRV_01", "type": "curve", "description": "Curve", "position": [2, 0, 0],
          "io": {"run": "CRV_01_RUN_DO"}}  # fmt: skip
    s = sim(belt("CONV_01", 0.0), cv, belt("CONV_02", 3.5, incline_deg=10.0),
            composites=["curve"], connections=[{"from": "CONV_01", "to": "CRV_01_S1"}])  # fmt: skip
    k = s.kinematics
    assert k.bends == {"CRV_01_S1", "CRV_01_S2", "CRV_01_S3", "CRV_01_S4"}
    for carrier, follows in (("CONV_01", False), ("CRV_01_S2", True), ("CONV_02", True)):
        p = s.world.spawn("box", (0.1, 0.1, 0.1), (0, 0, 0))
        p.carrier = carrier
        assert k.follows_core(p) is follows, carrier


def test_every_scene_with_an_estop_station_says_it_is_a_plain_input_not_safety_rated():
    """The order of 2026-11-24: the station's description, components.md, and every shipped
    scene with one (its header and its guide) say it is not safety-rated."""
    text = (REPO / "docs" / "components.md").read_text(encoding="utf-8")
    assert "e-stop station is a plain input, not safety-rated" in " ".join(text.split())
    for scene_path in sorted(SCENES.glob("*.yaml")):
        text = scene_path.read_text(encoding="utf-8")
        if "type: estop_station" not in text:
            continue
        header = " ".join(line.lstrip("# ") for line in text.splitlines() if line.startswith("#"))
        assert "is a plain input, not safety-rated" in header, scene_path.name
        guide = (REPO / "docs" / "guides" / f"{scene_path.stem}.md").read_text(encoding="utf-8")
        assert "is a plain input, not safety-rated" in " ".join(guide.split()), scene_path.name
