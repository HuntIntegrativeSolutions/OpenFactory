"""Review of 2026-11-22, Part 3: the bulk scene in the editor. Each bulk type's form shows its
parameters, Save with no change writes nothing, and moving a bin or a link redraws the chutes
(the editor's preview asks the core for the scene's geometry again, chute points included).
Checked, nothing was broken; this holds it."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from test_editor_laid_out import drag_x, editing, select

from openfactory.core.schema import COMPONENT_MODELS

REPO = Path(__file__).resolve().parents[2]
SCENE = REPO / "scenes" / "silo-batch-weigh.yaml"
COMMON = {"id", "type", "description", "position", "rotation_deg", "mesh", "laid_out", "io",
          "composite"}  # fmt: skip


@pytest.fixture(autouse=True)
def _viewer_built(prerequisite):
    prerequisite(
        (REPO / "web" / "dist" / "index.html").is_file(), "viewer not built (npm run build)"
    )


def test_each_bulk_form_shows_its_parameters_and_an_unchanged_save_writes_nothing(tmp_path):
    scene = tmp_path / SCENE.name
    shutil.copy(SCENE, scene)
    before = scene.read_bytes()
    types = {"LN_01": "bulk_supply", "SG_01": "slide_gate", "BB_01": "bulk_belt",
             "BE_01": "bucket_elevator", "SILO_01": "bin", "RV_01": "rotary_airlock",
             "SC_01": "screw_conveyor", "MX_01": "bulk_discharge"}  # fmt: skip
    with editing(scene) as page:
        for cid, kind in types.items():
            select(page, cid)
            shown = set(page.evaluate(
                "() => [...document.querySelectorAll('[data-field]')]"
                ".map(e => e.dataset.field.split('.')[0])"
            ))  # fmt: skip
            model = COMPONENT_MODELS[kind]
            params = {f.alias or n for n, f in model.model_fields.items()} - COMMON
            assert params <= shown, (cid, params - shown)
        assert page.evaluate("() => window.__openfactory.editor.ops") == 0
        assert not page.locator("#editor-save").is_enabled()
    assert scene.read_bytes() == before


def test_moving_a_bin_or_a_link_redraws_the_chutes(tmp_path):
    scene = tmp_path / SCENE.name
    shutil.copy(SCENE, scene)
    with editing(scene) as page:
        for cid, arrow in (("SILO_01", "xArrow"), ("SC_01", "zArrow")):
            select(page, cid)
            seen = page.evaluate("() => window.__openfactory.editor.previews")
            drag_x(page, 1.0, arrow)
            page.wait_for_function(f"() => window.__openfactory.editor.previews > {seen}")
            assert page.evaluate("() => window.__openfactory.editor.errors") == 0
