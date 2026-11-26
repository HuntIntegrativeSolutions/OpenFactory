"""The flight (PLAN 5.12a): fly a fixed, seeded camera path through a scene in the viewer and write
its frame times, draw calls and triangles to JSON, at each quality level.

    uv run python tools/flight.py tests/scenes/load-200.yaml --out build/flight/load-200.json
    uv run python tools/flight.py scenes/transfer-filter-mix.yaml --quality high --seconds 30
    uv run python tools/flight.py tests/scenes/load-200.yaml --gpu      # the owner's GPU reading

The path comes from the scene alone (:func:`flight_path`), so it works on any scene and every run
of one scene flies the same path: an overview that circles the plant from above (30 % of the
time), a pass along the plant's longer axis (35 %), and a close stop at three components the
scene's seed picks (35 %). The viewer flies it on its own frame clock (``web/src/flight.ts``): a
slow frame skips ahead rather than slowing the path. Statistics per quality level: frames, the
median, 95th and 99th percentile and worst time between frames (ms), and the mean and the most
draw calls and triangles in a frame.

A scene with a stand-in script (``examples/pyplc/<name>.py``) runs under it; any other scene runs
with every PLC output forced on, as the tick-cost gate runs ``load-200`` (``tools/bench.py``). The
viewer warms up for ``--warmup`` simulated seconds first, so the parts are there.

By default Chromium runs headless on SwiftShader, the software renderer CI has: those numbers are
for comparing one build with the next on one machine, not frame rates a user would see. With
``--gpu`` it opens a window on the machine's GPU instead; that is the reading PLAN 2.9 asks the
owner for. CI runs a short smoke flight with no gate (``tools/ci_local.sh``).

Training and demo tool; not a safety-rated simulation.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import platform
import random
import sys
import time
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tools"))

from screenshot import CHROMIUM_ARGS, get_json, running_viewer, wait_for_viewer  # noqa: E402

QUALITIES = ("low", "standard", "high")
#: Chromium's flags for ``--gpu``: the machine's GPU, not SwiftShader.
GPU_ARGS = ["--ignore-gpu-blocklist", "--enable-gpu-rasterization"]
#: Shares of the flight: the overview, the pass along the line, the close stops.
OVERVIEW, PASS = 0.3, 0.35
#: Types the close stops never pick: no body worth a close look, or only scenery.
NOT_A_STOP = frozenset({"scenery", "junction", "air_junction", "part_remover", "supply", "drain"})


def _bounds(doc: dict[str, Any]) -> tuple[list[float], list[float]]:
    """Lowest and highest corner of the components' positions, with each conveyor's far end."""
    pts: list[list[float]] = []
    for c in doc["components"]:
        p = [float(v) for v in c["position"]]
        pts.append(p)
        length = c.get("length")
        if isinstance(length, int | float) and c["type"] in ("belt_conveyor", "roller_conveyor"):
            r = math.radians(float(c.get("rotation_deg", 0.0)))
            pts.append([p[0] + length * math.cos(r), p[1], p[2] - length * math.sin(r)])
        for q in c.get("points") or []:
            pts.append([float(v) for v in q])
    lo = [min(p[i] for p in pts) for i in range(3)]
    hi = [max(p[i] for p in pts) for i in range(3)]
    return lo, hi


def flight_path(doc: dict[str, Any], seconds: float, seed: int) -> list[dict[str, Any]]:
    """The keys of the flight through the scene document ``doc`` (``GET /api/scene``): ``{t,
    position, target}``, ``t`` from 0 to ``seconds``. The same document and seed give the same
    path."""
    lo, hi = _bounds(doc)
    centre = [(lo[i] + hi[i]) / 2 for i in range(3)]
    span = max(hi[0] - lo[0], hi[2] - lo[2], 2.0)
    keys: list[dict[str, Any]] = []

    def key(t: float, position: list[float], target: list[float]) -> None:
        keys.append({"t": round(t, 6), "position": [round(v, 6) for v in position],
                     "target": [round(v, 6) for v in target]})  # fmt: skip

    # 1. the overview: a quarter circle above the plant, looking at its centre
    t1 = OVERVIEW * seconds
    radius, height = 0.9 * span, hi[1] + 0.6 * span
    for i in range(5):
        a = math.radians(30 + 22.5 * i)
        key(t1 * i / 4, [centre[0] + radius * math.cos(a), height,
                         centre[2] + radius * math.sin(a)], centre)  # fmt: skip
    # 2. the pass: along the longer axis at 2.5 m above the highest point, 3 m to one side
    t2 = t1 + PASS * seconds
    along_x = hi[0] - lo[0] >= hi[2] - lo[2]
    y = hi[1] + 2.5
    if along_x:
        start, end = [lo[0] - 1, y, centre[2] + 3], [hi[0] + 1, y, centre[2] + 3]
        aim = [[lo[0] + 2, lo[1], centre[2]], [hi[0], lo[1], centre[2]]]
    else:
        start, end = [centre[0] + 3, y, hi[2] + 1], [centre[0] + 3, y, lo[2] - 1]
        aim = [[centre[0], lo[1], hi[2] - 2], [centre[0], lo[1], lo[2]]]
    key(t1 + 0.1 * (t2 - t1), start, aim[0])
    key(t2, end, aim[1])
    # 3. the close stops: three components the seed picks, 1.5 m off, approach then hold
    rng = random.Random(seed)
    pool = sorted(c["id"] for c in doc["components"] if c["type"] not in NOT_A_STOP)
    stops = rng.sample(pool, min(3, len(pool))) if pool else []
    by_id = {c["id"]: c for c in doc["components"]}
    leg = (seconds - t2) / max(len(stops), 1)
    for n, cid in enumerate(stops):
        p = [float(v) for v in by_id[cid]["position"]]
        bearing = rng.uniform(0, 2 * math.pi)
        eye = [p[0] + 1.5 * math.cos(bearing), p[1] + 0.8, p[2] + 1.5 * math.sin(bearing)]
        key(t2 + leg * (n + 0.4), eye, p)
        key(t2 + leg * (n + 1), eye, p)
    if keys[-1]["t"] < seconds:
        key(seconds, keys[-1]["position"], keys[-1]["target"])
    return keys


def machine() -> dict[str, Any]:
    """What ran the flight, without naming the machine: OS, architecture, CPU model and count."""
    cpu = platform.processor() or ""
    cpuinfo = Path("/proc/cpuinfo")
    if cpuinfo.is_file():
        for line in cpuinfo.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith("model name"):
                cpu = line.split(":", 1)[1].strip()
                break
    return {"os": f"{platform.system()} {platform.release()}", "arch": platform.machine(),
            "cpu": cpu, "cpus": os.cpu_count()}  # fmt: skip


def _forces(scene: Path) -> list[str]:
    """Every PLC output forced on, as tools/bench.py loads a scene with no script."""
    from openfactory.core.loader import load

    loaded = load(scene)
    return [f"{b.name}=1" for b in loaded.scene.tag_bindings() if b.port.kind == "DO"]


def fly(scene: Path, *, quality: str, seconds: float, seed: int, size: tuple[int, int],
        warmup: float, gpu: bool, setting: str = "light", belts: str = "status",
        static_shadows: bool = True) -> dict[str, Any]:  # fmt: skip
    """One flight at one quality level: the viewer's statistics, and what drew the frames."""
    script = REPO / "examples" / "pyplc" / f"{scene.stem}.py"
    use_script = script.is_file()
    forces = [] if use_script else _forces(scene)
    flags = GPU_ARGS if gpu else CHROMIUM_ARGS  # a window on the machine's GPU: no SwiftShader
    params = {"panels": "off", **({} if static_shadows else {"staticshadows": "off"})}
    viewer = running_viewer(scene, forces=forces, size=size, quality=quality,
                            script=script if use_script else None, view=params,
                            headless=not gpu, chromium_args=flags, setting=setting,
                            belts=belts)  # fmt: skip
    with viewer as (page, port, console):
        wait_for_viewer(page, console, seconds=warmup, timeout=120 + warmup * 10)
        doc = get_json(port, "/api/scene")
        keys = flight_path(doc, seconds, seed)
        page.evaluate("(keys) => window.__openfactoryFlight.start(keys)", keys)
        page.wait_for_function("() => window.__openfactory.flight !== null",
                               timeout=(seconds * 3 + 120) * 1000)  # fmt: skip
        status = page.evaluate("() => window.__openfactory")
    return {"renderer": status.get("renderer", ""), **status["flight"],
            "run": "script" if use_script else "outputs forced on"}  # fmt: skip


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Fly a seeded camera path through a scene "
                                     "(PLAN 5.12a) and write its frame times to JSON.")  # fmt: skip
    parser.add_argument("scene", type=Path)
    parser.add_argument("--seconds", type=float, default=60.0, help="length of the flight")
    parser.add_argument("--quality", choices=(*QUALITIES, "all"), default="all")
    parser.add_argument("--seed", type=int, default=None, help="default: the scene's seed")
    parser.add_argument("--size", default="1280x720", help="viewport WIDTHxHEIGHT")
    parser.add_argument(
        "--warmup",
        type=float,
        default=20.0,
        help="simulated seconds before the flight (the parts arrive)",
    )
    parser.add_argument(
        "--gpu",
        action="store_true",
        help="open a window on this machine's GPU instead of headless SwiftShader",
    )
    parser.add_argument("--setting", choices=("light", "dark"), default="light",
                        help="the view the plant stands in (PLAN 4.15a)")  # fmt: skip
    parser.add_argument("--belts", choices=("status", "realistic"), default="status",
                        help="the belt view (PLAN 4.15b)")  # fmt: skip
    parser.add_argument(
        "--no-static-shadows",
        action="store_true",
        help="draw every shadow caster every frame, as before PLAN 5.11 (for a before-and-after)",
    )
    parser.add_argument("--out", type=Path, default=None, help="JSON file (default: stdout)")
    args = parser.parse_args(argv)
    scene = args.scene.resolve()
    if args.seed is None:
        from openfactory.core.schema import parse_scene

        seed = parse_scene(scene.read_text(encoding="utf-8"), scene.parent).scene.seed or 0
    else:
        seed = args.seed
    width, height = (int(v) for v in args.size.lower().split("x"))
    levels = QUALITIES if args.quality == "all" else (args.quality,)
    started = time.time()
    results = {
        q: fly(
            scene,
            quality=q,
            seconds=args.seconds,
            seed=seed,
            size=(width, height),
            warmup=args.warmup,
            gpu=args.gpu,
            setting=args.setting,
            belts=args.belts,
            static_shadows=not args.no_static_shadows,
        )  # fmt: skip
        for q in levels
    }
    out = {
        "scene": scene.stem,
        "seconds": args.seconds,
        "seed": seed,
        "size": [width, height],
        "browser": "Chromium on the GPU" if args.gpu else "headless Chromium, SwiftShader",
        "machine": machine(),
        "setting": args.setting,
        "belts": args.belts,
        "static_shadows": not args.no_static_shadows,
        "wall_s": round(time.time() - started, 1),
        "qualities": results,
    }
    text = json.dumps(out, indent=2) + "\n"
    if args.out is None:
        sys.stdout.write(text)
    else:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
        for q, r in results.items():
            print(f"{scene.stem} {q}: {r['frames']} frames, median {r['median_ms']:.1f} ms, "
                  f"p95 {r['p95_ms']:.1f}, p99 {r['p99_ms']:.1f}, worst {r['worst_ms']:.1f}; "
                  f"draw calls {r['draw_calls']['mean']:.0f} (max {r['draw_calls']['max']}), "
                  f"triangles {r['triangles']['mean']:.0f} "
                  f"(max {r['triangles']['max']}); shadow pass "
                  f"{r.get('shadow_calls', {}).get('mean', 0):.0f} "
                  f"(max {r.get('shadow_calls', {}).get('max', 0)})")  # fmt: skip
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
