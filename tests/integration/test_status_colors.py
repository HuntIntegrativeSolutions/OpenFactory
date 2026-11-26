"""PLAN 4.14 item 1: status colors are exact at every quality level.

In headless Chromium (SwiftShader), at low, standard and high, the test samples the rendered
pixels on a running belt and a stopped belt (sorting-by-height, CONV_01 forced on) and on a lit
pilot light (``tests/scenes/operator-devices-only.yaml``, amber, and a copy of it with the lamp
red) and on a pressed green pushbutton (the same scene, ruled 2026-11-12), and finds each
within ``TOLERANCE`` of its hex value in the style table (``web/src/isa101.ts``).

The sample is the per-channel median of a 9 x 9 pixel patch around the projected point, so a
belt slat line or an antialiased edge inside the patch does not decide it.

Tolerance: 2 levels (of 255) per channel. A status material is unlit and not tone mapped, so
the only change between its hex value and the screen is three's colour management: the sRGB
hex is converted to linear on the CPU, written to the framebuffer through the sRGB output
transform in the shader, and quantised to 8 bits, which can move a channel by 1. One more level
covers SwiftShader's float precision. A lit or tone-mapped material misses by far more: before
4.14 the running belt rendered #24B457 against #22C55E (19 levels on green), and the reverted
spike's tone mapping gave #8BDC93. Measured on 2026-11-11: every sample, at every level,
was off by 0.
"""

from __future__ import annotations

import importlib.util
import statistics
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
TOOL = REPO / "tools" / "screenshot.py"
spec = importlib.util.spec_from_file_location("screenshot_tool", TOOL)
screenshot = importlib.util.module_from_spec(spec)
spec.loader.exec_module(screenshot)

SORTER = REPO / "scenes" / "sorting-by-height.yaml"
DEVICES = REPO / "tests" / "scenes" / "operator-devices-only.yaml"

#: ISA-101 style table (web/src/isa101.ts, ~/.claude/rules ignition-conventions "Style Standards").
RUNNING = 0x22C55E
STOPPED = 0x9CA3AF
ALARM_HIGH = 0xEF4444
ALARM_MEDIUM = 0xFACC15

TOLERANCE = 2
LEVELS = ("low", "standard", "high")
#: The viewer's two settings (PLAN 4.15a, web/src/setting.ts); light is the default.
SETTINGS = ("light", "dark")
#: The light view's concrete as it renders at every level (web/src/setting.ts PALETTE.light.floor)
#: and how far a level may stray from it: the floor is lit and shaded, not a status surface.
LIGHT_FLOOR = 0xC8C4BD
FLOOR_TOLERANCE = 14


@pytest.fixture(autouse=True)
def _viewer_built(prerequisite):
    prerequisite(
        (REPO / "web" / "dist" / "index.html").is_file(), "viewer not built (npm run build)"
    )


def _rgb(hex_value: int) -> tuple[int, int, int]:
    return (hex_value >> 16) & 0xFF, (hex_value >> 8) & 0xFF, hex_value & 0xFF


def _patch_median(png: Path, x: float, y: float, half: int = 4) -> tuple[int, int, int]:
    width, height, channels, pixels = screenshot.read_png(png)
    cx, cy = round(x), round(y)
    assert half <= cx < width - half and half <= cy < height - half, f"({cx}, {cy}) off screen"
    starts = [
        ((cy + dy) * width + cx + dx) * channels
        for dy in range(-half, half + 1)
        for dx in range(-half, half + 1)
    ]
    rows = [pixels[i : i + 3] for i in starts]
    return tuple(int(statistics.median(p[i] for p in rows)) for i in range(3))  # type: ignore[return-value]


def _sample(
    tmp_path: Path,
    scene: Path,
    forces: list[str],
    level: str,
    points: dict,
    before=None,
    setting: str = "light",
) -> dict:
    """Run `scene` at `level`, wait for state frames, call `before(page)` if given, and sample
    each `points` entry ({name: (component id, local point)}) as an RGB triple."""
    copy = tmp_path / scene.name  # `run` writes files next to the scene: run a copy
    copy.write_text(scene.read_text(encoding="utf-8"), encoding="utf-8")
    png = tmp_path / f"{scene.stem}-{level}-{setting}.png"
    with screenshot.running_viewer(copy, forces=forces, quality=level, setting=setting) as (
        page,
        _port,
        console,
    ):
        screenshot.wait_for_viewer(page, console, seconds=1.0, min_sensor_events=0, timeout=60.0)
        assert page.evaluate("() => window.__openfactory.quality") == level
        assert page.evaluate("() => window.__openfactory.setting") == setting
        if before is not None:
            before(page)
        page.wait_for_timeout(300)  # the last state frame painted
        where = {
            name: page.evaluate("([id, p]) => window.__openfactoryScreenOf(id, p)", [cid, local])
            for name, (cid, local) in points.items()
        }
        page.screenshot(path=str(png))
    return {name: _patch_median(png, *xy) for name, xy in where.items()}


def _hex(rgb: tuple[int, int, int]) -> str:
    return "#" + "".join(f"{c:02X}" for c in rgb)


def _assert_exact(measured: dict, wanted: dict, level: str) -> None:
    for name, rgb in measured.items():
        target = _rgb(wanted[name])
        worst = max(abs(a - b) for a, b in zip(rgb, target, strict=True))
        print(f"{level:8s} {name:13s} {_hex(rgb)} vs #{wanted[name]:06X}: {worst}")
        assert worst <= TOLERANCE, f"{level} {name}: {_hex(rgb)} vs #{wanted[name]:06X}"


@pytest.mark.parametrize("setting", SETTINGS)
@pytest.mark.parametrize("level", LEVELS)
def test_belts_render_their_exact_status_colors(tmp_path, level, setting):
    """In both settings (PLAN 4.15a): the light floor and sky change nothing on a status surface."""
    points = {
        # on the belt surface, clear of the emitter outline (x 0.2), the eye's beam (x 1.5) and
        # the remover outline at the far end
        "running belt": ("CONV_01", [1.0, 0.0, 0.1]),
        "stopped belt": ("CONV_02", [0.9, 0.0, 0.0]),
    }
    if setting == "light":  # the floor beside the line, on the sunny side (no shadow at high)
        points["floor"] = ("CONV_01", [0.5, -0.75, 1.25])
    measured = _sample(tmp_path, SORTER, ["CONV_01_RUN_DO=1"], level, points, setting=setting)
    floor = measured.pop("floor", None)
    _assert_exact(
        measured, {"running belt": RUNNING, "stopped belt": STOPPED}, f"{level} {setting}"
    )
    if floor is not None:
        # PLAN 4.15a: the concrete is the same pale warm grey at every level (docs/look.md, "The
        # light") and stays well clear of the stopped grey a belt shows
        off = max(abs(a - b) for a, b in zip(floor, _rgb(LIGHT_FLOOR), strict=True))
        print(f"{level:8s} light floor   {_hex(floor)} vs #{LIGHT_FLOOR:06X}: {off}")
        assert off <= FLOOR_TOLERANCE, f"{level}: the light floor renders {_hex(floor)}"
        apart = sum((a - b) ** 2 for a, b in zip(floor, _rgb(STOPPED), strict=True)) ** 0.5
        assert apart > 40, f"{level}: the floor {_hex(floor)} is near stopped grey"


#: The belt status a realistic view's label plate shows, as CSS gives it back (PLAN 4.15b).
CSS_RUNNING = "rgb(34, 197, 94)"
CSS_STOPPED = "rgb(156, 163, 175)"


@pytest.mark.parametrize("setting", SETTINGS)
@pytest.mark.parametrize("level", LEVELS)
def test_realistic_belts_show_exact_status_on_the_drive_lamp(tmp_path, level, setting):
    """PLAN 4.15b: in the realistic view a belt is dark rubber, and its status is on the lamp at
    its drive, exact and unlit, and on its label plate; in both settings, at every level. Each
    lamp is looked at from 0.4 m, so the 9 x 9 patch lies inside it."""
    copy = tmp_path / SORTER.name
    copy.write_text(SORTER.read_text(encoding="utf-8"), encoding="utf-8")
    view = {"labels": "ids"}
    measured, plates, rubber = {}, {}, None
    with screenshot.running_viewer(
        copy, forces=["CONV_01_RUN_DO=1"], quality=level, setting=setting, belts="realistic",
        view=view,
    ) as (page, _port, console):  # fmt: skip
        screenshot.wait_for_viewer(page, console, seconds=1.0, min_sensor_events=0, timeout=60.0)
        assert page.evaluate("() => window.__openfactory.belts") == "realistic"
        for name, cid in (("running lamp", "CONV_01"), ("stopped lamp", "CONV_02")):
            lamp = page.evaluate("([id]) => window.__openfactoryWorldOf(id, 'drive lamp')", [cid])
            assert lamp is not None, f"{cid} has no drive lamp"
            eye = [lamp[0] + 0.15, lamp[1] + 0.35, lamp[2] + 0.15]
            page.evaluate("([a, b]) => window.__openfactoryAim(a, b)", [eye, lamp])
            page.wait_for_timeout(600)
            xy = page.evaluate("(p) => window.__openfactoryProject(p[0], p[1], p[2])", lamp)
            png = tmp_path / f"{cid}-{level}-{setting}.png"
            page.screenshot(path=str(png))
            measured[name] = _patch_median(png, *xy)
            plates[name] = page.evaluate(
                "(id) => getComputedStyle(document.querySelector(`[data-label-id='${id}']`))"
                ".borderLeftColor",
                cid,
            )
            if cid == "CONV_01":  # the running belt's own surface, beside the lamp: rubber
                belt = page.evaluate("() => window.__openfactoryScreenOf('CONV_01', [3.2, 0, 0])")
                rubber = (
                    _patch_median(png, *belt) if 4 < belt[0] < 1276 and 4 < belt[1] < 716 else None
                )
    _assert_exact(
        measured, {"running lamp": RUNNING, "stopped lamp": STOPPED}, f"{level} {setting}"
    )
    assert plates == {"running lamp": CSS_RUNNING, "stopped lamp": CSS_STOPPED}
    if rubber is not None:  # dark rubber, nowhere near the running green
        assert max(rubber) < 90, f"{level} {setting}: the running belt renders {_hex(rubber)}"


@pytest.mark.parametrize("level", LEVELS)
@pytest.mark.parametrize(("color", "hex_value"), [("amber", ALARM_MEDIUM), ("red", ALARM_HIGH)])
def test_a_lit_pilot_light_renders_its_exact_alarm_color(tmp_path, level, color, hex_value):
    scene = tmp_path / "src" / DEVICES.name
    scene.parent.mkdir()
    text = DEVICES.read_text(encoding="utf-8")
    assert "color: amber" in text  # the scene's own lamp; the red case recolors a copy
    scene.write_text(text.replace("color: amber", f"color: {color}"), encoding="utf-8")
    measured = _sample(tmp_path, scene, ["PL_01_DO=1"], level, {"lamp": ("PL_01", [0.0, 0.0, 0.0])})
    _assert_exact(measured, {"lamp": hex_value}, level)


def _press(page) -> None:
    """Click PB_01's cap in the viewer (a maintained button stays pressed); wait for the state."""
    x, y = page.evaluate("() => window.__openfactoryScreenOf('PB_01', [0, 0, 0])")
    page.mouse.click(x, y)
    for _ in range(100):
        state = page.evaluate("() => fetch('/api/state').then((r) => r.json())")
        if state["components"]["PB_01"].get("pressed") is True:
            return
        page.wait_for_timeout(100)
    raise AssertionError("PB_01 did not report pressed after a click")


@pytest.mark.parametrize("level", LEVELS)
def test_a_pressed_pushbutton_renders_its_exact_status_color(tmp_path, level):
    scene = tmp_path / "src" / DEVICES.name
    scene.parent.mkdir()
    text = DEVICES.read_text(encoding="utf-8")
    assert "color: green\n" in text
    # maintained, so one click holds it pressed for the screenshot (momentary lasts 300 ms)
    scene.write_text(
        text.replace("color: green\n", "color: green\n    mode: maintained\n"), encoding="utf-8"
    )
    point = {"button": ("PB_01", [0.0, 0.0, 0.0])}
    released = _sample(tmp_path, scene, [], level, point)
    pressed = _sample(tmp_path, scene, [], level, point, before=_press)
    _assert_exact(pressed, {"button": RUNNING}, level)
    # released, the cap is shaded paint, visibly not the status color
    off = max(abs(a - b) for a, b in zip(released["button"], _rgb(RUNNING), strict=True))
    print(f"{level:8s} released      {_hex(released['button'])} vs #{RUNNING:06X}: {off}")
    assert off > TOLERANCE, (
        f"{level}: a released button reads as pressed ({_hex(released['button'])})"
    )


@pytest.mark.parametrize("level", LEVELS)
def test_edit_mode_draws_a_stopped_belt_at_its_exact_status_color(tmp_path, level):
    """Edit mode (``openfactory edit``, PLAN 4.1) never starts the simulation and binds no
    protocol, so every component shows its idle state: a belt is stopped, a lamp unlit, a button
    released. Stopped grey is the only status color edit mode can show; running green, a lit
    lamp, a pressed button and the alarm colors need a running plant (the run-mode tests above).
    Both belts of a sorter copy, at each level, from the editor's own page."""
    import shutil
    import subprocess
    import sys

    from playwright.sync_api import sync_playwright

    for f in (REPO / "scenes").glob("sorting-by-height*"):
        shutil.copy(f, tmp_path / f.name)  # the scene and its lockfiles
    web = screenshot.free_port()
    cmd = [sys.executable, "-m", "openfactory", "edit", str(tmp_path / SORTER.name), "-q"]
    proc = subprocess.Popen(
        [*cmd, "--web-port", str(web)],
        cwd=REPO,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    png = tmp_path / f"edit-{level}.png"
    try:
        screenshot.wait_for_api(web, proc, timeout=60)
        with sync_playwright() as pw:
            browser = pw.chromium.launch(args=screenshot.CHROMIUM_ARGS)
            page = browser.new_page(viewport={"width": 1280, "height": 720})
            page.goto(f"http://127.0.0.1:{web}/?quality={level}")
            page.wait_for_function("() => window.__openfactory && window.__openfactory.ready")
            page.wait_for_function("() => window.__openfactory.editor?.file !== undefined")
            assert page.evaluate("() => window.__openfactory.physics") == "off: edit"
            assert page.evaluate("() => window.__openfactory.quality") == level
            page.wait_for_timeout(300)
            where = {
                name: page.evaluate("([id, p]) => window.__openfactoryScreenOf(id, p)", [cid, p])
                for name, (cid, p) in {
                    "belt 1": ("CONV_01", [1.0, 0.0, 0.1]),
                    "belt 2": ("CONV_02", [0.9, 0.0, 0.0]),
                }.items()
            }
            page.screenshot(path=str(png))
            browser.close()
    finally:
        proc.terminate()
        proc.wait(10)
    measured = {name: _patch_median(png, *xy) for name, xy in where.items()}
    _assert_exact(measured, {"belt 1": STOPPED, "belt 2": STOPPED}, f"edit {level}")
