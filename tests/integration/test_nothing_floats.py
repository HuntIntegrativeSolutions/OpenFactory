"""PLAN 4.15c item d: nothing floats on the discrete scenes (docs/look.md, defect 1).

Each shipped scene with a conveyor is opened in the viewer, in headless Chromium, with its default
models in place and nothing running, and ``window.__openfactoryFloating()`` (web/src/floating.ts)
lists every piece of the plant that touches neither the floor nor another body: a component's
solid meshes grouped by touching boxes, each group needing the floor or another component under or
against it. Surroundings are supports, not checked (PLAN 5.11 places them on the floor). The test
tells from the drawn geometry what a reviewer would see; boxes are axis-aligned, so a piece whose
box only grazes a body passes, while one clear of everything by more than a centimetre is found.
"""

from __future__ import annotations

import importlib.util
import shutil
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
TOOL = REPO / "tools" / "screenshot.py"
spec = importlib.util.spec_from_file_location("screenshot_tool", TOOL)
screenshot = importlib.util.module_from_spec(spec)
spec.loader.exec_module(screenshot)

DISCRETE = (
    "buffer-and-release",
    "carton-check-line",
    "conveyor-start-stop",
    "inline-reject",
    "palletizer-lite",
    "sorting-by-color",
    "sorting-by-height",
    "sorting-hall",
    "two-lane-merge",
)


@pytest.fixture(autouse=True)
def _viewer_built(prerequisite):
    prerequisite(
        (REPO / "web" / "dist" / "index.html").is_file(), "viewer not built (npm run build)"
    )


@pytest.mark.parametrize("name", DISCRETE)
def test_every_device_stands_on_the_floor_or_a_body(tmp_path, name):
    for f in (REPO / "scenes").glob(f"{name}*"):  # the scene and its lockfiles: `run` writes beside
        (tmp_path / f.name).write_text(f.read_text(encoding="utf-8"), encoding="utf-8")
    shutil.copytree(REPO / "scenes" / "_library", tmp_path / "_library")  # library composites
    scene = tmp_path / f"{name}.yaml"
    with screenshot.running_viewer(scene, forces=[], view={"panels": "off"}) as (page, _, log):
        screenshot.wait_for_viewer(page, log, seconds=0.5, timeout=120)
        page.wait_for_function("() => window.__openfactory.housings.loaded > 0", timeout=60_000)
        floating = page.evaluate("() => window.__openfactoryFloating()")
    assert floating == [], f"{name}: pieces with nothing under them: {floating}"
