"""PLAN 4.15-0: tools/look_shots.py's fixed views name real scenes, real components and real
cameras, and the style document they are checked against is in the docs site. Taking a view end
to end is tests/integration/test_look_shots_taken.py."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("look_shots", REPO / "tools" / "look_shots.py")
look_shots = importlib.util.module_from_spec(spec)
sys.modules["look_shots"] = look_shots  # its dataclass looks its module up by name
spec.loader.exec_module(look_shots)  # type: ignore[union-attr]


def test_each_view_names_a_shipped_scene_and_a_component_or_a_camera():
    names = [v.name for v in look_shots.VIEWS]
    assert len(names) == len(set(names)) >= 10
    for v in look_shots.VIEWS:
        scene = look_shots.scene_path(v)
        assert scene.is_file(), v.name
        assert (v.view is None) != (v.look is None), v.name  # one camera, of one kind
        if v.look:
            ids = {c["id"] for c in yaml.safe_load(scene.read_text(encoding="utf-8"))["components"]}
            assert v.look in ids, v.name
        elif v.view != "top":
            numbers = [float(x) for x in v.view.split(",")]
            assert len(numbers) == 6, v.name
        assert v.labels in ("ids", "tags", "off") and v.seconds > 0 and v.purpose


def test_the_set_covers_the_kinds_of_plant_and_both_label_states():
    scenes = {v.scene for v in look_shots.VIEWS}
    assert {"sorting-by-height", "transfer-filter-mix", "air-heating-coil", "silo-batch-weigh",
            "carton-check-line"} <= scenes  # fmt: skip
    assert {v.labels for v in look_shots.VIEWS} >= {"ids", "off"}


def test_the_style_document_is_in_the_site_and_names_what_a_reviewer_checks():
    nav = (REPO / "mkdocs.yml").read_text(encoding="utf-8")
    assert "- look.md" in nav
    text = " ".join((REPO / "docs" / "look.md").read_text(encoding="utf-8").split())
    for words in ("The setting", "The light", "The palette", "Two views: status and realistic",
                  "Detail by kind of body", "What counts as a defect", "#22C55E", "Floating",
                  "A status colour that changed", "Unreadable text"):  # fmt: skip
        assert words in text, words


def test_each_picture_names_the_view_it_shows(tmp_path, monkeypatch):
    """PLAN 4.15a item d: the file name says light or dark and status (realistic once it exists),
    and views.json carries the same; the default is the light view."""
    taken = []

    def fake_main(args):
        out = Path(args[args.index("--out") + 1])
        taken.append((out.name, args[args.index("--setting") + 1]))
        out.write_bytes(b"")
        return 0

    import screenshot

    monkeypatch.setattr(screenshot, "main", fake_main)
    assert look_shots.main(["--only", "sorter-overview", "--out", str(tmp_path)]) == 0
    assert look_shots.main(["--only", "sorter-overview", "--setting", "dark", "--out",
                            str(tmp_path)]) == 0  # fmt: skip
    assert taken == [("sorter-overview.light-status.png", "light"),
                     ("sorter-overview.dark-status.png", "dark")]  # fmt: skip
    import json

    shown = json.loads((tmp_path / "views.json").read_text(encoding="utf-8"))
    # PLAN 4.15b: a second run into the same folder keeps the first run's pictures listed
    assert [e["file"] for e in shown] == ["sorter-overview.light-status.png",
                                          "sorter-overview.dark-status.png"]  # fmt: skip
    assert shown[1]["setting"] == "dark" and shown[1]["belts"] == "status"


def test_the_belt_view_is_chosen_and_named(tmp_path, monkeypatch):
    """PLAN 4.15b item a: --belts realistic reaches the viewer and names the picture."""
    taken = []

    def fake_main(args):
        out = Path(args[args.index("--out") + 1])
        taken.append((out.name, args[args.index("--belts") + 1]))
        out.write_bytes(b"")
        return 0

    import json

    import screenshot

    monkeypatch.setattr(screenshot, "main", fake_main)
    assert look_shots.main(["--only", "sorter-pusher", "--belts", "realistic", "--out",
                            str(tmp_path)]) == 0  # fmt: skip
    assert taken == [("sorter-pusher.light-realistic.png", "realistic")]
    shown = json.loads((tmp_path / "views.json").read_text(encoding="utf-8"))
    assert shown == [{**shown[0], "file": "sorter-pusher.light-realistic.png",
                      "belts": "realistic"}]  # fmt: skip


def test_the_set_shows_surroundings():
    """PLAN 5.11 with 4.15a item f: two views of a scene with surroundings."""
    hall = [v for v in look_shots.VIEWS if v.scene == "sorting-hall"]
    assert len(hall) == 2 and len(look_shots.VIEWS) == 14
