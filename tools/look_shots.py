"""The look's shots (PLAN 4.15-0): a fixed set of views of named scenes, taken with
``tools/screenshot.py``, for checking pictures against ``docs/look.md``.

    uv run python tools/look_shots.py --out build/look        # every view
    uv run python tools/look_shots.py --only sorter-overview --out build/look

Each view (:data:`VIEWS`) names a shipped scene, the simulated seconds to run it under its
stand-in script before the picture, and a camera: an exact one (position and target, metres) or
``look`` at a component. Every view is taken at viewer quality high, 1280 by 720, with the panels
out of the picture and the labels as the view says, in the setting ``--setting`` names (PLAN
4.15a: light, the viewer's default, or dark). The set does not change from run to run, so two
runs of the same build give pictures a reviewer can compare. ``--list`` prints the views.

The pictures go to ``--out`` (default ``tools/screenshots/look``, never committed), one PNG per
view, named for the view it shows: ``<view>.<setting>-<belts>.png``, e.g.
``sorter-overview.light-status.png`` (the belts in the status view, or ``realistic`` with ``--belts
realistic``, PLAN 4.15b). ``views.json`` beside them gives each picture's file, view, scene, camera,
setting, belt view and what it is for.

Training and demo tool; not a safety-rated simulation.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tools"))


@dataclass(frozen=True)
class View:
    name: str
    scene: str  # under scenes/, without .yaml
    seconds: float
    purpose: str
    view: str | None = None  # "px,py,pz,tx,ty,tz" or "top"
    look: str | None = None  # a component id to frame
    labels: str = "off"


#: The fixed set: an overview of a discrete line, the same at the labels, close-ups of a pusher
#: and an eye, the process scenes, the air and bulk plants, a curve and an incline, a plan view.
VIEWS: tuple[View, ...] = (
    View(
        "sorter-overview",
        "sorting-by-height",
        20,
        "the setting, the light and a running line",
        view="7.5,4.5,6.5,2.5,0.0,0.0",
    ),
    View(
        "sorter-labels",
        "sorting-by-height",
        20,
        "labels over a running line (readable, not piled)",
        view="7.5,4.5,6.5,2.5,0.0,0.0",
        labels="ids",
    ),
    View(
        "sorter-pusher",
        "sorting-by-height",
        20,
        "close detail: a pusher, a belt, cartons",
        look="CYL_01",
    ),
    View(
        "sorter-eye", "sorting-by-height", 20, "close detail: a photo eye on its rail", look="PE_01"
    ),
    View("color-arm", "sorting-by-color", 25, "a diverter arm and a colour sensor", look="DIV_01"),
    View(
        "tank-pid", "tank-level-pid", 30, "a tank with its liquid, a valve and pipes", look="TK_01"
    ),
    View(
        "transfer-mix",
        "transfer-filter-mix",
        20,
        "a process line: tanks, pump, valves, strainer",
        view="9.0,4.0,7.0,3.5,0.5,0.0",
    ),
    View(
        "hx-loop",
        "hx-temperature-loop",
        30,
        "a heat exchanger and its two loops",
        view="8.0,4.0,7.0,1.5,0.5,0.0",
    ),
    View("air-coil", "air-heating-coil", 30, "ducts, a fan, a damper, a coil", look="FAN_01"),
    View(
        "silo",
        "silo-batch-weigh",
        30,
        "bulk equipment: a silo, feeders, a weigh hopper",
        view="8.0,6.0,8.0,0.0,2.5,0.0",
    ),
    View(
        "carton-curve",
        "carton-check-line",
        16,
        "a curve and an incline with cartons on them",
        view="6.0,2.2,1.6,2.2,0.0,-1.8",
    ),
    View("carton-plan", "carton-check-line", 16, "the plan view (top)", view="top"),
    View(
        "hall-overview",
        "sorting-hall",
        20,
        "surroundings: a building frame, a platform, cabinets, pipe racks round a line",
        view="15.0,8.5,13.0,1.5,0.0,-0.5",
    ),
    View(
        "hall-platform",
        "sorting-hall",
        20,
        "surroundings close: the access platform, its stair and handrail, cabinets, a wall",
        view="7.5,2.6,1.0,3.0,0.3,-4.0",
    ),
)

#: The default belt view (docs/look.md, "Two views"; PLAN 4.15b): status, or realistic.
BELTS = "status"


def find(name: str) -> View:
    for v in VIEWS:
        if v.name == name:
            return v
    raise KeyError(f"no view {name!r} (see --list)")


def scene_path(view: View) -> Path:
    return REPO / "scenes" / f"{view.scene}.yaml"


def file_name(view: View, setting: str, belts: str = BELTS) -> str:
    """The picture's file name: the view, then which setting and belt view it shows."""
    return f"{view.name}.{setting}-{belts}.png"


def take(view: View, out: Path, setting: str = "light", belts: str = BELTS) -> Path:
    """Take one view's picture with tools/screenshot.py; returns the PNG's path."""
    import screenshot

    png = out / file_name(view, setting, belts)
    args = [str(scene_path(view)), "--seconds", str(view.seconds), "--out", str(png),
            "--quality", "high", "--size", "1280x720", "--no-panels",
            "--labels", view.labels, "--setting", setting, "--belts", belts]  # fmt: skip
    script = REPO / "examples" / "pyplc" / f"{view.scene}.py"
    if script.is_file():
        args += ["--script", str(script)]
    if view.view:
        args += ["--view", view.view]
    if view.look:
        args += ["--look-at", view.look]
    code = screenshot.main(args)
    if code != 0:
        raise RuntimeError(f"{view.name}: screenshot.py exited with {code}")
    return png


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Take the look's fixed views (PLAN 4.15-0).")
    parser.add_argument("--out", type=Path, default=REPO / "tools" / "screenshots" / "look")
    parser.add_argument("--only", action="append", default=[], help="a view's name; repeatable")
    parser.add_argument("--list", action="store_true", help="print the views and exit")
    parser.add_argument("--setting", choices=("light", "dark"), default="light",
                        help="the view the plant stands in (PLAN 4.15a)")  # fmt: skip
    parser.add_argument("--belts", choices=("status", "realistic"), default=BELTS,
                        help="the belt view (PLAN 4.15b): status or realistic")  # fmt: skip
    args = parser.parse_args(argv)
    if args.list:
        for v in VIEWS:
            print(f"{v.name}: {v.scene}, {v.purpose}")
        return 0
    views = [find(n) for n in args.only] if args.only else list(VIEWS)
    args.out.mkdir(parents=True, exist_ok=True)
    for v in views:
        print(f"{v.name}: {take(v, args.out, args.setting, args.belts)}")
    shown = [{"file": file_name(v, args.setting, args.belts), **asdict(v),
              "setting": args.setting, "belts": args.belts} for v in views]  # fmt: skip
    # pictures of another setting or belt view taken into the same folder stay listed
    listing = args.out / "views.json"
    kept: list[dict] = []
    if listing.is_file():
        new = {e["file"] for e in shown}
        kept = [
            e for e in json.loads(listing.read_text(encoding="utf-8")) if e.get("file") not in new
        ]
    listing.write_text(json.dumps(kept + shown, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
