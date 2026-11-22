"""PLAN 5.7a/5.7b, ruled 2026-11-22 (ruling 1): a `plugged` switch means its outlet cannot take
what the link brings, so a shipped scene never holds one true in normal running. Every shipped
scene with a bulk type runs 60 s under its stand-in script, through the same tick loop as
`openfactory run --script` (the script's scan, then the scene's step), and no link of its solids
network is blocked or plugged on any tick, whether or not its `plugged` port is bound."""

from __future__ import annotations

from pathlib import Path

import pytest

from openfactory.core.loader import build
from openfactory.core.schema import BULK_TYPES, parse_scene
from openfactory.pyplc import ScriptPlc

REPO = Path(__file__).resolve().parents[2]
DT = 0.02


def bulk_scenes() -> list[Path]:
    out = []
    for path in sorted((REPO / "scenes").glob("*.yaml")):
        if ".modbus." in path.name:
            continue
        scene = parse_scene(path.read_text(encoding="utf-8"), path.parent)
        if any(c.type in BULK_TYPES for c in scene.components):
            out.append(path)
    return out


def test_there_is_a_shipped_bulk_scene():
    assert bulk_scenes(), "no shipped scene has a bulk type: the test below checks nothing"


@pytest.mark.parametrize("path", bulk_scenes(), ids=lambda p: p.stem)
def test_no_plug_switch_is_ever_true_in_normal_running(path: Path):
    loaded = build(parse_scene(path.read_text(encoding="utf-8"), path.parent))
    plc = ScriptPlc(REPO / "examples" / "pyplc" / f"{path.stem}.py", loaded.io)
    net = loaded.solidsnet
    first: dict[str, float] = {}
    count: dict[str, int] = {}
    for _ in range(round(60 / DT)):
        plc.scan(loaded.time)
        loaded.step(DT)
        for lid, lk in net.links.items():
            if lk.blocked or lk.plugged:
                first.setdefault(lid, loaded.time)
                count[lid] = count.get(lid, 0) + 1
    report = {lid: f"blocked on {count[lid]} ticks, first at {first[lid]:.2f} s" for lid in first}
    assert report == {}


# -- the intake line teaches something only if a wrong program fails (PLAN 5.7b) ---------------


def graded(path: Path, script: Path, seconds: float) -> dict[str, bool]:
    from openfactory.checks import evaluate

    scene = parse_scene(path.read_text(encoding="utf-8"), path.parent)
    loaded = build(scene)
    plc = ScriptPlc(script, loaded.io)
    for _ in range(round(seconds / DT)):
        plc.scan(loaded.time)
        loaded.step(DT)
    return {r.name.split(":")[0]: r.passed for r in evaluate(scene.checks, loaded)}


def variant(tmp_path: Path, old: str, new: str) -> Path:
    src = (REPO / "examples" / "pyplc" / "silo-batch-weigh.py").read_text(encoding="utf-8")
    assert src.count(old) == 1, old
    out = tmp_path / "variant.py"
    out.write_text(src.replace(old, new), encoding="utf-8")
    return out


SCENE = REPO / "scenes" / "silo-batch-weigh.yaml"


def test_a_program_that_never_runs_the_intake_empties_the_silo(tmp_path):
    gate = 'io["SG_01_OPEN_DO"] = '
    script = variant(tmp_path, gate + "intake", gate + "False and intake")
    assert graded(SCENE, script, 300.0)["never_empty SILO_01"] is False


def test_a_program_that_stops_the_intake_with_no_preact_overfills_the_silo(tmp_path):
    script = variant(tmp_path, "INTAKE_PREACT_KG = 330.0", "INTAKE_PREACT_KG = 0.0")
    assert graded(SCENE, script, 300.0)["never_full SILO_01"] is False


def test_the_stand_in_passes_every_check_at_300_s():
    assert all(graded(SCENE, REPO / "examples" / "pyplc" / "silo-batch-weigh.py", 300.0).values())
