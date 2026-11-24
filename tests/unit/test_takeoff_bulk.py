"""PLAN 5.7b, the takeoff learns the bulk types (ruled 2026-11-22, second set, ruling 4).

``takeoff check`` takes the eight bulk types, their ``from``/``to`` and ``material``, and a
``materials:`` list, and catches in the takeoff's words what lint E105 to E109 and W218 would
catch in the scene. ``scaffold`` places them and ``layout`` stands each link under or beside what
it names (docs/layout.md, "Bulk items"). The sample, tests/takeoffs/flour-feed.takeoff.yaml, is
made up for the tests, from no customer drawing."""

from __future__ import annotations

import copy
from pathlib import Path

import pytest
import yaml

from openfactory import takeoff as tk
from openfactory.components._bulk import inlet_point, outlet_point
from openfactory.core import footprints as fp
from openfactory.core.loader import build, load
from openfactory.core.schema import BULK_LINK_TYPES, BULK_TYPES, parse_scene
from openfactory.lint import lint_scene
from openfactory.scaffold import LAID_OUT, scaffold

FIXTURES = Path(__file__).resolve().parents[1] / "takeoffs"
SAMPLE = FIXTURES / "flour-feed.takeoff.yaml"
SCRIPT = FIXTURES / "flour-feed.py"
DT = 0.02


def sample() -> dict:
    return yaml.safe_load(SAMPLE.read_text(encoding="utf-8"))


def write(tmp_path: Path, data: dict) -> Path:
    path = tmp_path / "t.takeoff.yaml"
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    return path


def eq(data: dict, tag: str) -> dict:
    return next(r for r in data["equipment"] if r["tag"] == tag)


def findings(tmp_path: Path, data: dict) -> list[tk.Finding]:
    return tk.check(tk.load(write(tmp_path, data)))


def scene_of(tmp_path: Path, data: dict | None = None):
    loaded = tk.load(write(tmp_path, data) if data is not None else SAMPLE)
    result = scaffold(loaded)
    path = tmp_path / "flour-feed.yaml"
    path.write_text(result.text, encoding="utf-8")
    return result, path


# --- check --------------------------------------------------------------------------------------


def test_the_sample_takes_every_bulk_type_and_passes_check() -> None:
    loaded = tk.load(SAMPLE)
    assert loaded.model is not None, loaded.findings
    # every bulk type but the dryer (PLAN 5.8c), whose sample is grain-dryer.takeoff.yaml
    assert {e.type for e in loaded.model.equipment} == BULK_TYPES - {"dryer"}
    assert [str(f) for f in tk.check(loaded)] == []


def test_the_materials_list_is_in_the_rows_digest_only_when_given() -> None:
    data = sample()
    with_materials = tk.rows_digest(data)
    data["materials"][0]["bulk_density"] = 550
    assert tk.rows_digest(data) != with_materials  # a changed density makes the mark stale
    data.pop("materials")
    rows = {k: data.get(k) or [] for k in ("connections", "drawings", "equipment", "io")}
    import hashlib
    import json

    old = hashlib.sha256(json.dumps(rows, sort_keys=True, separators=(",", ":"),
                                    ensure_ascii=False).encode()).hexdigest()[:16]  # fmt: skip
    assert tk.rows_digest(data) == old  # a takeoff with no materials keeps its digest


CASES = [  # (level, row, sheet, fragment, edit): each in the takeoff's words, at the row at fault
    ("error", "EQ-5", "P-1", "SI-1 is a bin and names no material",
     lambda d: eq(d, "SI-1")["params"].pop("material")),
    ("error", "EQ-1", "P-1", "TRK-1 gives material 'sugar', which materials: does not list",
     lambda d: eq(d, "TRK-1")["params"].update(material="sugar")),
    ("error", "EQ-6", "P-1", "RV-1 to: SC-9 is not an equipment tag",
     lambda d: eq(d, "RV-1")["params"].update(to="SC-9")),
    ("error", "EQ-6", "P-1", "RV-1 needs from: and to:",
     lambda d: eq(d, "RV-1")["params"].pop("from")),
    ("error", "EQ-9", "P-1", "HV-2 to: TK-9 is a tank, a liquid component; the solids network "
     "meets no liquid one",
     lambda d: (eq(d, "HV-2")["params"].update(to="TK-9"), d["equipment"].append(
         {"row": "EQ-11", "tag": "TK-9", "type": "tank", "description": "Test Water Tank",
          "ref": [{"sheet": "P-1"}], "confidence": "read"}))),
    ("error", "EQ-9", "P-1", "HV-2 to: CV-9 is a belt_conveyor, not in the solids network",
     lambda d: (eq(d, "HV-2")["params"].update(to="CV-9"), d["equipment"].append(
         {"row": "EQ-11", "tag": "CV-9", "type": "belt_conveyor", "description": "Test Belt",
          "ref": [{"sheet": "P-1"}], "confidence": "read"}))),
    ("error", "EQ-9", "P-1", "HV-2 to: MX-1.inlet names a port; a bulk end names an item",
     lambda d: eq(d, "HV-2")["params"].update(to="MX-1.inlet")),
    ("error", "EQ-7", "P-1", "SC-1 carries flour into WH-1, which holds sugar; a bin holds one "
     "material",
     lambda d: (eq(d, "WH-1")["params"].update(material="sugar"),
                d["materials"].append({"name": "sugar", "bulk_density": 800}))),
    ("error", "materials", "DS-1", "material 'flour' is listed twice",
     lambda d: d["materials"].append(copy.deepcopy(d["materials"][0]))),
    ("error", "CN-1", "P-1", "SI-1 is a bulk item; bulk items are joined by their own from: "
     "and to:, not by a connection row",
     lambda d: d.setdefault("connections", []).append(
         {"row": "CN-1", "from": "SI-1", "to": "RV-1", "ref": [{"sheet": "P-1"}],
          "confidence": "read"})),
    ("warning", "EQ-6", "P-1", "RV-1 is rated 12 kg/s into SC-1, rated 10 kg/s",
     lambda d: eq(d, "RV-1")["params"].update(capacity_kg_s=12)),
]  # fmt: skip


@pytest.mark.parametrize(("level", "rid", "sheet", "fragment", "edit"), CASES,
                         ids=[c[3][:40] for c in CASES])  # fmt: skip
def test_check_catches_what_lint_would_in_the_takeoffs_words(
    tmp_path, level, rid, sheet, fragment, edit
) -> None:
    data = copy.deepcopy(sample())
    edit(data)
    found = findings(tmp_path, data)
    hits = [f for f in found if fragment in f.message]
    assert hits, [str(f) for f in found]
    assert (hits[0].level, hits[0].row, hits[0].sheet) == (level, rid, sheet), str(hits[0])


# --- scaffold and layout ------------------------------------------------------------------------


def test_the_sample_scaffolds_to_a_scene_that_loads_lints_clean_and_runs(tmp_path) -> None:
    result, path = scene_of(tmp_path)
    assert not result.overlaps, result.overlaps
    assert {o.outcome for o in result.outcomes} == {"laid out", "placed"}
    scene = parse_scene(path.read_text(encoding="utf-8"), path.parent)
    assert [(m.name, m.bulk_density) for m in scene.materials] == [("flour", 600.0)]
    found = [str(f) for f in lint_scene(path, [SCRIPT])]
    assert found == [], found


def test_the_scaffolded_sample_runs_60_s_with_mass_conserved(tmp_path) -> None:
    _, path = scene_of(tmp_path)
    from openfactory.pyplc import ScriptPlc

    loaded = build(parse_scene(path.read_text(encoding="utf-8"), path.parent))
    plc = ScriptPlc(SCRIPT, loaded.io)  # everything runs, both gates open
    net = loaded.solidsnet
    start = net.held()
    worst = 0.0
    for _ in range(round(60 / DT)):
        plc.scan(loaded.time)
        loaded.step(DT)
        worst = max(worst, abs(net.held() - (start + net.supplied() - net.discharged())))
    assert worst < 1e-6, worst
    assert net.supplied() > 100 and net.discharged() > 100  # material went the whole way


def _points(scene):
    by_id = {c.id: c for c in scene.components}
    return by_id, [
        (c.id, outlet_point(by_id[c.config.from_]), inlet_point(c), outlet_point(c),
         inlet_point(by_id[c.config.to]))
        for c in scene.components if c.type in BULK_LINK_TYPES
    ]  # fmt: skip


def test_every_chute_runs_downhill(tmp_path) -> None:
    """Each link's chutes, from its ``from`` end's outlet to its own inlet and from its own
    outlet to its ``to`` end's inlet, fall (a feeder's inlet and outlet are one point)."""
    _, path = scene_of(tmp_path)
    _, chutes = _points(load(path))
    for cid, src_out, my_in, my_out, dst_in in chutes:
        assert src_out[1] > my_in[1] - 1e-9, (cid, "in", src_out, my_in)
        assert my_out[1] > dst_in[1] - 1e-9, (cid, "out", my_out, dst_in)


def test_the_placement_rules(tmp_path) -> None:
    """A feeder under its bin's outlet; a carrier's inlet under its feeder; a bin's top under
    the carrier's head that fills it (stepped along the carrier's heading when its wall would
    meet the carrier's body); and the plant standing on the floor."""
    _, path = scene_of(tmp_path)
    by_id, _ = _points(load(path))
    at = {k: c.config.position for k, c in by_id.items()}
    assert (at["RV_1"][0], at["RV_1"][2]) == (at["SI_1"][0], at["SI_1"][2])  # under the outlet
    assert at["RV_1"][1] < at["SI_1"][1]
    assert (at["SC_1"][0], at["SC_1"][2]) == (at["RV_1"][0], at["RV_1"][2])  # inlet under it
    assert (at["HV_2"][0], at["HV_2"][2]) == (at["WH_1"][0], at["WH_1"][2])
    head = outlet_point(by_id["SC_1"])
    top = inlet_point(by_id["WH_1"])
    # positions are rounded to 0.1 mm
    assert top[1] < head[1] and abs(top[2] - head[2]) < 1e-4 and top[0] >= head[0] - 1e-4
    bodies = [b for c in by_id.values() for b in fp.boxes(c.config, c.type)]
    assert abs(fp.bounds(bodies)[2]) < 1e-6  # the lowest body stands on the floor


def test_laid_out_bulk_items_are_marked_and_a_given_position_is_kept(tmp_path) -> None:
    data = sample()
    eq(data, "SI-1")["at"] = [20.0, 6.0, 4.0]
    result, path = scene_of(tmp_path, data)
    assert not result.overlaps, result.overlaps
    raw = {c["id"]: c for c in yaml.safe_load(path.read_text(encoding="utf-8"))["components"]}
    assert raw["SI_1"]["position"] == [20.0, 6.0, 4.0] and "laid_out" not in raw["SI_1"]
    assert all(raw[k].get("laid_out") is True for k in raw if k != "SI_1")
    assert f"{LAID_OUT}" in path.read_text(encoding="utf-8")
    # what is upstream of the silo is placed against it, downhill too
    _, chutes = _points(load(path))
    for cid, src_out, my_in, my_out, dst_in in chutes:
        assert src_out[1] > my_in[1] - 1e-9 and my_out[1] > dst_in[1] - 1e-9, cid
    at = {c.id: c.config.position for c in load(path).components}
    assert (at["RV_1"][0], at["RV_1"][2]) == (20.0, 4.0)


def test_openfactory_layout_moves_only_the_marked_bulk_items(tmp_path) -> None:
    from openfactory.layout import relayout_scene

    _, path = scene_of(tmp_path)
    text = path.read_text(encoding="utf-8")
    fixed = text.replace("laid_out: true", "laid_out: false", 1)  # the first: TRK_1
    pinned = yaml.safe_load(fixed)["components"][0]
    assert pinned["id"] == "TRK_1"
    moved_text, moved, _ = relayout_scene(fixed, path.parent)
    assert "TRK_1" not in moved
    assert set(moved) == {c["id"] for c in yaml.safe_load(fixed)["components"]} - {"TRK_1"}
    again = yaml.safe_load(moved_text)["components"]
    assert again[0]["position"] == pinned["position"]
    scene = tmp_path / "again.yaml"
    scene.write_text(moved_text, encoding="utf-8")
    assert [str(f) for f in lint_scene(scene) if f.level == "error"] == []
