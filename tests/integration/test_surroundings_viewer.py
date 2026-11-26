"""PLAN 5.11: surroundings in the viewer, in headless Chromium (SwiftShader).

``scenes/sorting-hall.yaml`` with nothing running (no script, no forced output), so nothing moves:

- every surrounding's parts are drawn as a few instanced meshes, one per kind of part and finish;
- no surrounding shows a label until it is picked, and then its own does;
- at quality high the surroundings' shadows are drawn into the shadow map once and kept, so the
  shadow pass each frame draws fewer calls than with the cache off (``?staticshadows=off``, as
  before 5.11), and the picture is the same either way (below the readout): the cached depth
  is restored into the shadow map every frame, so the shadows are the ones a full pass draws.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
TOOL = REPO / "tools" / "screenshot.py"
spec = importlib.util.spec_from_file_location("screenshot_tool", TOOL)
screenshot = importlib.util.module_from_spec(spec)
spec.loader.exec_module(screenshot)

HALL = REPO / "scenes" / "sorting-hall.yaml"
SHOWN_LABELS = """(prefix) => [...document.querySelectorAll('div')]
  .filter((d) => d.textContent && d.textContent.startsWith(prefix) && d.children.length === 0
                 && d.offsetParent !== null).map((d) => d.textContent)"""


@pytest.fixture(autouse=True)
def _viewer_built(prerequisite):
    prerequisite(
        (REPO / "web" / "dist" / "index.html").is_file(), "viewer not built (npm run build)"
    )


def _copy(tmp_path: Path) -> Path:
    for f in REPO.joinpath("scenes").glob("sorting-hall*"):
        (tmp_path / f.name).write_text(f.read_text(encoding="utf-8"), encoding="utf-8")
    return tmp_path / HALL.name


def _mean_difference(a: Path, b: Path, top: int = 120) -> float:
    """Mean absolute difference per channel of two pictures below the readout (rows >= top)."""
    wa, ha, ca, pa = screenshot.read_png(a)
    wb, hb, cb, pb = screenshot.read_png(b)
    assert (wa, ha) == (wb, hb)
    total = count = 0
    for y in range(top, ha - 40):  # the controls at the bottom left are the same; skip them too
        for x in range(0, wa, 2):
            i, j = (y * wa + x) * ca, (y * wb + x) * cb
            total += sum(abs(pa[i + k] - pb[j + k]) for k in range(3))
            count += 3
    return total / count


def _frames(page, n: int = 4) -> list[dict]:
    out = []
    for _ in range(n):
        page.wait_for_timeout(1200)
        out.append(page.evaluate(
            "() => { const s = window.__openfactory; return {draw: s.drawCalls, "
            "shadow: s.shadowCalls, captures: s.shadowCaptures, surroundings: s.surroundings}; }"
        ))  # fmt: skip
    return out


def test_surroundings_are_instances_labelled_only_when_picked(tmp_path):
    scene = _copy(tmp_path)
    view = {"labels": "ids", "panels": "off", "view": "15.0,8.5,13.0,1.5,0.0,-0.5"}
    with screenshot.running_viewer(scene, forces=[], quality="low", view=view) as (page, _, log):
        screenshot.wait_for_viewer(page, log, seconds=1.0, timeout=120)
        last = _frames(page, 2)[-1]
        assert last["surroundings"]["pieces"] == 11
        assert last["surroundings"]["batches"] <= 7  # box and cylinder, five finishes at most
        assert last["surroundings"]["instances"] > 200
        assert page.evaluate(SHOWN_LABELS, "PLT_") == []  # surroundings: no label
        assert "CONV_01" in page.evaluate(SHOWN_LABELS, "CONV_")  # the plant: labelled
        x, y = page.evaluate("() => window.__openfactoryScreenOf('MCC_02', [0, 1.0, 0.25])")
        page.mouse.click(x, y)
        page.wait_for_timeout(800)
        assert page.evaluate(SHOWN_LABELS, "MCC_") == ["MCC_02"]  # picked: its own label


@pytest.mark.parametrize("cached", [True, False])
def test_static_shadows_are_drawn_once_and_kept(tmp_path, cached):
    scene = _copy(tmp_path)
    view = {"panels": "off", **({} if cached else {"staticshadows": "off"})}
    png = tmp_path / f"hall-{cached}.png"
    with screenshot.running_viewer(scene, forces=[], quality="high", view=view) as (page, _, log):
        screenshot.wait_for_viewer(page, log, seconds=1.0, timeout=180)
        frames = _frames(page)
        page.screenshot(path=str(png), timeout=180_000)
    shadow = [f["shadow"] for f in frames]
    batches = frames[-1]["surroundings"]["batches"]
    print(f"cached={cached}: shadow pass {shadow}, captures {frames[-1]['captures']}")
    mine = test_static_shadows_are_drawn_once_and_kept
    if cached:
        assert frames[-1]["captures"] == 1  # once, at load; nothing since
        mine.cached = (shadow[-1], png)
    else:
        assert frames[-1]["captures"] == 0
        if hasattr(mine, "cached"):  # with the cache every batch is gone, one restore added
            on, cached_png = mine.cached
            assert shadow[-1] == on + batches - 1
            assert _mean_difference(cached_png, png) < 1.0
    ok, summary = screenshot.check_image(png)
    assert ok, summary
