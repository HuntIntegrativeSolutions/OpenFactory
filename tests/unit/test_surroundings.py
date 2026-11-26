"""PLAN 5.11: plant surroundings, the parametric shapes of ``scenery``.

Each shape is drawn from parts (a unit box or cylinder, a finish, a colour, a centre, a size and a
turn) made by ``openfactory.core.surroundings``; the viewer draws exactly those parts as instances
and the footprints and the lint read the same parts."""

from __future__ import annotations

import math

import pytest
import yaml
from pydantic import ValidationError

from openfactory.components.scenery import Scenery
from openfactory.core import footprints as fp
from openfactory.core import surroundings as sr
from openfactory.core.loader import build
from openfactory.core.schema import COMPONENT_MODELS, Scene
from openfactory.lint import lint_scene

SHAPES = ("column", "beam", "platform", "wall", "pipe_rack", "cabinet", "motor", "building")
STATUS = ("#22C55E", "#9CA3AF", "#FACC15", "#EF4444", "#60A5FA")


def piece(shape: str | None = None, **fields) -> dict:
    out = {"id": "SCN_01", "type": "scenery", "description": "A surrounding", "position": [0, 0, 0]}
    if shape:
        out["shape"] = shape
    return {**out, **fields}


def model(shape: str | None = None, **fields):
    return COMPONENT_MODELS["scenery"].model_validate(piece(shape, **fields))


def scene(*components: dict) -> dict:
    return {"openfactory": "0.1", "scene": {"name": "s", "description": "Surroundings."},
            "components": list(components)}  # fmt: skip


def corners(part: sr.Part) -> list[tuple[float, float, float]]:
    """The eight corners of a part's box (a cylinder's bounding box) in the piece's frame."""
    m = sr.rotation(part.turn)
    out = []
    for sx in (-0.5, 0.5):
        for sy in (-0.5, 0.5):
            for sz in (-0.5, 0.5):
                v = (sx * part.size[0], sy * part.size[1], sz * part.size[2])
                out.append(
                    tuple(part.at[i] + sum(m[i][j] * v[j] for j in range(3)) for i in range(3))
                )
    return out


@pytest.mark.parametrize("shape", SHAPES)
def test_every_shape_is_parts_inside_its_size_standing_on_its_origin(shape: str) -> None:
    cfg = model(shape)
    parts = sr.parts(cfg)
    assert parts, shape
    sx, sy, sz = cfg.size
    pts = [p for part in parts for p in corners(part)]
    tol = 1e-6
    assert min(p[1] for p in pts) == pytest.approx(0.0, abs=1e-6), "stands on its origin"
    assert max(p[1] for p in pts) <= sy + (sr.HANDRAIL_M if shape == "platform" else 0) + tol
    assert max(abs(p[0]) for p in pts) <= sx / 2 + tol or shape == "platform"
    assert max(abs(p[2]) for p in pts) <= sz / 2 + tol or shape == "platform"
    for part in parts:
        assert part.kind in ("box", "cylinder") and part.finish in sr.FINISHES
        assert all(v > 0 for v in part.size) and len(part.color) == 7


def test_a_platform_stair_reaches_the_floor_outside_the_deck_and_rails_stand_at_1_1_m() -> None:
    cfg = model("platform", size=[3.0, 2.0, 2.0], stair="+x")
    parts = sr.parts(cfg)
    stair = [p for p in parts if p.role == "stair"]
    assert stair and min(c[0] for p in stair for c in corners(p)) >= 1.5 - 1e-6
    assert max(c[0] for p in stair for c in corners(p)) > 1.5 + 2.0  # a run of 0.25 m a rise
    rails = [p for p in parts if p.role == "handrail"]
    assert max(c[1] for p in rails for c in corners(p)) == pytest.approx(2.0 + 1.1, abs=1e-6)
    none = sr.parts(model("platform", size=[3.0, 2.0, 2.0], stair="none"))
    assert not [p for p in none if p.role == "stair"]
    turned = sr.parts(model("platform", size=[3.0, 2.0, 2.0], stair="-z"))
    assert max(c[2] for p in turned if p.role == "stair" for c in corners(p)) <= -1.0 + 1e-6


def test_a_building_is_columns_and_beams_on_its_outline_not_the_space_inside() -> None:
    cfg = model("building", size=[24.0, 6.0, 12.0], bay_m=6.0)
    parts = sr.parts(cfg)
    plates = [p for p in parts if p.role == "column" and p.at[1] < 0.05]
    columns = {(round(p.at[0], 3), round(p.at[2], 3)) for p in plates}
    # 5 on each long side, one more on each short side between the corners
    assert len(columns) == 12
    assert all(abs(abs(x) - 12) < 0.3 or abs(abs(z) - 6) < 0.3 for x, z in columns)
    walls = sr.parts(model("building", size=[24.0, 6.0, 12.0], wall_m=1.2))
    assert [p for p in walls if p.role == "wall"]
    boxes = fp.boxes(cfg, "scenery")
    assert len(boxes) == len(parts)
    assert not any(b[0] < -1 < 1 < b[1] and b[4] < -1 < 1 < b[5] for b in boxes)


def test_box_scenery_is_unchanged_its_geometry_has_no_new_keys() -> None:
    loaded = build(Scene.model_validate(scene(piece(size=[2.0, 0.4, 1.5]))))
    g = loaded.components[0].geometry()
    assert g == {"id": "SCN_01", "type": "scenery", "position": [0.0, 0.0, 0.0],
                 "rotation_deg": 0.0, "size": [2.0, 0.4, 1.5], "color": "#8b939c"}  # fmt: skip
    assert model().size == (1.0, 1.0, 1.0)


def test_a_shape_sends_its_parts_and_takes_its_own_default_size_and_colour() -> None:
    loaded = build(Scene.model_validate(scene(piece("cabinet"))))
    g = loaded.components[0].geometry()
    assert g["shape"] == "cabinet" and g["size"] == list(sr.DEFAULTS["cabinet"]["size"])
    assert g["color"] == sr.DEFAULTS["cabinet"]["color"]
    assert len(g["parts"]) == len(sr.parts(loaded.components[0].config))
    one = g["parts"][0]
    assert set(one) == {"kind", "finish", "color", "at", "size", "turn"}
    assert Scenery.describe({}, g) == "a cabinet 0.80 x 2.00 x 0.50 m, no I/O"


@pytest.mark.parametrize(
    ("shape", "field", "value"),
    [
        ("column", "stair", "+x"),
        (None, "tiers", 2),
        ("wall", "bay_m", 6.0),
        ("cabinet", "pipes", 3),
        ("beam", "wall_m", 1.0),
    ],  # fmt: skip
)
def test_a_parameter_another_shape_takes_is_refused(shape, field, value) -> None:
    with pytest.raises(ValidationError, match=field):
        model(shape, **{field: value})


@pytest.mark.parametrize("shape", SHAPES)
def test_no_default_colour_is_a_status_colour(shape: str) -> None:
    assert sr.DEFAULTS[shape]["color"].upper() not in STATUS
    for part in sr.parts(model(shape)):
        assert part.color.upper() not in STATUS


@pytest.fixture
def codes(tmp_path):
    def run(doc: dict) -> list[str]:
        path = tmp_path / "s.yaml"
        path.write_text(yaml.safe_dump(doc), encoding="utf-8")
        return [f.code for f in lint_scene(path)]

    return run


def belt(**fields) -> dict:
    return {"id": "CONV_01", "type": "belt_conveyor", "description": "Infeed Belt Conveyor",
            "position": [0, 0, 0], "length": 4.0, "width": 0.6, "speed_mps": 0.3,
            "io": {"run": "A1_CONV_01_DO"},
            **fields}  # fmt: skip


def test_lint_warns_a_surrounding_in_a_component_or_above_a_belt_in_a_parts_path(codes) -> None:
    inside = piece("column", position=[2.0, -0.75, 0.0], size=[0.3, 4.0, 0.3])
    assert "W217" in codes(scene(belt(), inside))
    low_beam = piece("beam", position=[2.0, 0.2, 0.0], size=[1.0, 0.2, 0.2], rotation_deg=90)
    assert "W225" in codes(scene(belt(), low_beam))
    clear = piece("platform", position=[2.0, -0.75, 0.0], size=[3.0, 2.5, 2.0], stair="none")
    found = codes(scene(belt(), clear))
    assert "W225" not in found and "W217" not in found
    building = piece("building", position=[2.0, -0.75, 0.0], size=[20.0, 6.0, 10.0])
    found = codes(scene(belt(), building))
    assert "W217" not in found and "W225" not in found


def test_lint_does_not_warn_surroundings_that_join_each_other(codes) -> None:
    col = piece("column", position=[0.0, 0.0, 0.0], size=[0.3, 4.0, 0.3])
    beam = {**piece("beam", position=[0.0, 3.6, 0.0], size=[6.0, 0.4, 0.2]), "id": "SCN_02"}
    assert "W217" not in codes(scene(col, beam))


def test_lint_warns_a_surrounding_in_a_status_colour(codes) -> None:
    assert "W226" in codes(scene(piece("wall", color="#22c55e")))
    assert "W226" not in codes(scene(piece("wall", color="#c9cdd2")))


def test_rotation_turns_a_part_as_the_viewer_does() -> None:
    """Order Y·Z·X (three.js Euler order 'YZX'): a pitch about z, then a turn about y."""
    m = sr.rotation((0.0, math.pi / 2, 0.0))
    assert [round(v, 9) for v in (m[0][0], m[0][2], m[2][0])] == [0.0, 1.0, -1.0]
    m = sr.rotation((0.0, 0.0, math.pi / 2))
    assert [round(v, 9) for v in (m[0][1], m[1][0])] == [-1.0, 1.0]
