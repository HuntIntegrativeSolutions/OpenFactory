"""Scene lint (PLAN 2.20): ``openfactory lint SCENE... [--script FILE.py]``.

Behavior spec
-------------
:func:`lint_scene` returns :class:`Finding` objects, each an error or a warning with a stable code:

Errors (``openfactory lint`` exits 1):

- ``E100`` the scene does not load. That covers YAML, schema, and component build errors, and an
  unbound required port, which the schema reports as ``Field required`` with the port's path.
- ``E101`` a Modbus address lockfile conflicts with the scene (ADR-0004).
- ``E102`` a tank nozzle declared in ``nozzles:`` that no link uses (PLAN 3.2, ADR-0005 decision
  9; the default ``bottom`` and ``top`` may stay unused).
- ``E103`` a part of the flow network with no node of known head (no tank, supply or open drain):
  its heads are undefined and nothing can flow in it.
- ``E105`` to ``E109`` the solids network (PLAN 5.7a, ADR-0006): ``E105`` a bulk link end (an
  airlock's, a screw's or a slide gate's ``from`` or ``to``) that names no component, or one that
  is not in the solids network; ``E106`` a bin or bulk supply with no ``material``; ``E107`` a
  material no ``materials:`` entry declares; ``E108`` a bulk end joined to a liquid component
  (a tank's nozzle, a pipe, a pump; a liquid link that names a bulk component does not load,
  E100); ``E109`` a link that would carry one material into a bin of another (a bin holds one
  material in 5.7a). These are found before the scene is built, and a scene with any of them is
  reported without the findings that need it built.
- ``E110`` a part of the air network (PLAN 5.8b, ADR-0007 decision 15) with no ``air_inlet`` or
  no ``air_outlet``: air could neither come in nor go out, so nothing flows. An air end that
  names a liquid or bulk component, a liquid end that names an air one, and an exchanger side
  whose ends lie in different networks do not load (E100); the message says which.
- ``E104`` a component ``mesh`` (PLAN 2.15) whose file resolves outside the scene's folder once
  symlinks are followed (``../``, an absolute path, or a link out). The loader never reads such a
  file and the editor never serves it; this makes the editor's preview say so and its save refuse
  it (PLAN 4.1c fix 7). The scene's folder lies within its project root (PLAN 4.1c fix 5), so a
  mesh is always inside the project.

Warnings (exit 0 unless there are errors):

- ``W219`` a fan (PLAN 5.8b, ADR-0007 decision 15, the pump's rule) whose shutoff pressure is
  below the pressure its run of ducts, dampers (open) and exchanger air sides drops at the fan's
  design flow, at standard air: it cannot deliver its design flow. Only a run end to end (each
  junction on it joining two links) is summed, as W210 sums a pump's.

- ``W201`` a DO/AO tag that no PLC side can write: it is in none of the scene's lockfiles (so no
  Modbus PLC has an address for it) and no ``--script`` writes it.
- ``W202`` a DI/AI tag that nothing reads: in no lockfile and read by no ``--script``.
- ``W203`` retired 2026-11-12: replaced by W212 (PLAN 4.1d, ruled 2026-11-10 decision 7).
- ``W204`` a component outside the floor, the viewer's 40 m × 40 m plane centred on the origin
  (``|x|`` or ``|z|`` over 20 m).
- ``W205`` two conveyors whose footprints overlap at the same belt height (within 5 cm). Conveyors
  joined end to end by a connection are allowed to touch. A conveyor expanded from a composite
  (PLAN 2.16) is checked like any other and named with its instance and type, so two instances
  placed over each other, or a composite whose own parts overlap, are caught.
- ``W206`` a pusher plate whose top is below the centre of mass of a part the scene emits, resting
  on the belt the plate sweeps: the plate hits the part low and tips it. The same check covers a
  ``stopper``'s raised blade top and a ``diverter_arm``'s arm top (their ``height``, above the belt
  they stand on).
- ``W207`` a pusher stroke that leaves a pushed part straddling a seam. With no belt beyond, or one
  that starts right at the swept belt's far edge, the stroke must reach that far edge. When a gap
  separates the swept belt from the belt beyond (PLAN 2.5b), it must reach the beyond belt's near
  edge plus half the deepest emitted part's depth along the stroke: the stroke that puts the
  whole part on the belt beyond, not balanced on the seam.

W206 and W207 use :func:`openfactory.components.pusher.push_path`, the first belt along the plate's
centre line, and the plate height after the loader's default.

- ``W209`` a component ``mesh`` (PLAN 2.15) whose file has no license record: neither a sidecar
  ``<file>.license.txt`` beside it nor an entry in a ``THIRD_PARTY.md`` in the mesh's folder or
  any folder above it, up to the scene's project root, that names the mesh's path relative to
  that file. A mesh in a scene is a
  third-party asset until someone says whose it is and under what terms.

- ``W210`` a pump whose design head is below the static lift it faces (PLAN 3.2, ADR-0005
  decision 9): the head of the node its discharge reaches minus the head of the node its suction
  reaches, following runs of links joined end to end (junctions with two links), at the initial
  levels. It cannot deliver its design flow there, and may deliver nothing.
- ``W211`` a tank whose level would move faster than 10 ticks can follow (PLAN 3.2, ADR-0005
  decision 9): its time constant, area over the slope of its flow against level through the
  resistances (pipes, valves) that join it directly to a node of known head, at its initial
  level, is under 10 ticks of 50 Hz. The explicit level update stays stable, but the level jumps
  tick to tick; make the tank larger or its connection tighter.

- ``W212`` two conveyor ends that meet with no connection (PLAN 4.1d; it replaces W203): an end
  that parts leave and an end that parts arrive at, from the conveyors' ``load`` snap ports
  (:mod:`openfactory.core.snaps`), within 2 cm in the floor plane and in height, at any heading
  (as W203: a handoff through a turn needs a connection too). A turntable counts at rest and
  turned; a lift at the bottom and the top.
- ``W213`` a connection whose ends do not meet: the ``from`` conveyor's nearest end that parts
  leave and the ``to`` conveyor's end they arrive at are more than 1 cm apart in the floor plane
  or in height, or more than 1 degree from facing each other (PLAN 4.1d). The kinematic model
  hands parts across any gap; this says the scene may not mean one.

- ``W214`` a device on a belt or roller conveyor that does not reach across it (PLAN 4.1g1,
  ruled 2026-11-14): a ``photo_eye``'s beam or a ``stopper``'s blade (its ``width``, or the
  belt's when unset) that stops more than 1 mm short of either rail, or a ``diverter_arm``'s tip
  at ``swing_deg`` short of the rail across from its pivot (it swings off the belt, or not far
  enough). The belt is the highest whose footprint, widened by 0.1 m across the flow, holds the
  device's origin with the belt top 0 to 1 m below it
  (:func:`openfactory.core.mounts.short_of_belt`).
  Turntable and lift decks are not checked; pushers are W207's.
- ``W215`` a half-mapped scene (PLAN 5.3a, ruled 2026-11-15, decision 2(a)): some bindings give
  the plant's name (``plc_tag``) and this one does not, so the Logix path would look for the
  scene's tag in the plant's controller. One warning per binding without one; none in a scene
  where no binding has a ``plc_tag``, and none for a well-formed ``plc_tag`` outside the HIS
  pattern (a malformed or duplicate one is a load error). The heartbeat is not a binding: its
  plant name is ``plc.heartbeat_plc_tag``.

- ``W217`` two components whose bodies overlap, or a run of a link (a pipe, or a valve's or
  pump's runs to its ends) that passes through a body (PLAN 5.5, ruled 2026-11-19: the overlap
  lint covers every component, not only conveyors). Bodies are
  :mod:`openfactory.core.footprints`' boxes, in three dimensions, sharing more than 1 mm in each
  axis. Not a finding: two conveyors (W205), a component that works on a conveyor touching one
  (eyes, sensors, pushers, stoppers, arms, emitters, removers, pick-and-place; their fit is
  W206, W207 and W214's), a panel device (button, light, selector, counter) on a scenery body or
  a drive cabinet, two ``scenery`` bodies (any two: a plain box as well as a surrounding with a
  ``shape``, so a beam on a column or a box stacked on a box is not a finding), and a component
  touching what it names (a link's ``from`` and ``to``, a transmitter's ``measures``, a
  heater's ``tank``, a drive's ``drives``).

- ``W218`` a bulk link (an airlock, a gate, a carrier) rated above the carrier it drops into
  (ruled 2026-11-22, ruling 2): at full speed it brings more than the carrier's inlet takes, so
  it is blocked and its ``plugged`` switch reads true whenever it runs flat out (ADR-0006
  decision 3). Rate it at or below the carrier, or run it slower.

- ``E111`` a scene with a ``burner`` whose ``scene.description`` lacks the sentence "This scene
  models no burner management and no combustion safety." (PLAN 5.8c, ADR-0007 decision 9).
- ``E112`` a ``dryer`` whose ``air_from`` or ``air_to`` names no component, or one outside the air
  network (PLAN 5.8c, ADR-0007 decision 15): its air side is not joined.
- ``W220`` a ``burner`` that no fan can move air through: no fan in its part of the air network
  (PLAN 5.8c, ADR-0007 decision 15).
- ``W221`` a ``burner`` whose full fire on its minimum air raises that air more than 500 K,
  ``max_kw / (min_air_kg_s × cp_air)`` (ADR-0007 decision 9, ruled 2026-11-22). Not clamped.

- ``W222`` a ``filter`` whose ``dp_switch_kpa`` is at or below its clean drop at its design flow
  (PLAN 5.9): its ``dp_hi`` switch reads true on a clean element.
- ``W223`` a ``relief_valve`` whose ``set_bar`` is at or above the most its part of the flow
  network could put across it: its highest head (a full tank, a supply) plus every pump's shutoff
  head, less its downstream end's (PLAN 5.9). It never lifts.

- ``W224`` a ``belt_conveyor`` whose ``incline_deg`` is steeper than the scene's friction holds,
  ``tan θ > μ`` (PLAN 5.10): a real part would slide back down it, and the core carries it anyway.

- ``W225`` a surrounding (``scenery`` with a ``shape``, PLAN 5.11) standing in a part's path: inside
  the space above a conveyor, turntable or lift, from its top up to the tallest part the scene
  emits plus 0.1 m (0.5 m with no emitter). Parts pass through scenery, so nothing stops them;
  the picture would show a part going through a wall. A body overlapping a component is W217's.
- ``W226`` a ``scenery`` body in an ISA-101 status colour (PLAN 5.11, ``docs/look.md``): colour
  is kept for status; a surrounding would read as running, stopped or in alarm.

- ``W216`` a file that a plant includes (PLAN 5.4c) with a Modbus lockfile beside it: run alone it
  has its own address map, which is not the plant's; ``--area`` runs it at the plant's.

Info (never changes the exit code):

- ``I216`` once per file a plant includes (PLAN 5.4c): its own ``scene``, ``plc`` and ``checks``
  are kept for running it alone and are not the plant's.

Linting a plant file lints the plant as one scene (PLAN 5.4c), so the checks above run across the
areas (W205 finds two belts of two areas overlapping, which neither area alone has).

- ``W208`` a composite type (PLAN 2.16) that exposes no I/O: its ``io:`` block is empty, so no
  PLC can command or read any instance of it.

Scripts are scanned as text, not run: ``io["TAG"] = ...`` counts as a write and any other
``io["TAG"]`` as a read (the ``openfactory.pyplc`` convention).
"""

from __future__ import annotations

import math
import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, get_args

from pydantic import ValidationError

from openfactory.components.pusher import beyond_path, push_depth, push_path
from openfactory.core.composite import project_root
from openfactory.core.heartbeat import HEARTBEAT_TAG
from openfactory.core.loader import build
from openfactory.core.mounts import short_of_belt
from openfactory.core.schema import (
    CARRIER_TYPES,
    LINK_TYPES,
    PLC_WRITES,
    load_scene,
    parse_scene,
    read_scene_text,
)
from openfactory.core.sizing import belt_under, emitted_parts, tallest_part
from openfactory.core.snaps import misjoined, unjoined
from openfactory.protocols.modbus import (
    AddressError,
    Encoding,
    lockfile_path,
    read_lock,
    scene_register_map,
)

#: Types whose ``height`` is a top above the belt they stand on (W206), and what it is called.
HEIGHT_TOPS = {"stopper": "raised blade top", "diverter_arm": "arm top"}
#: How far beside a belt a component's origin may sit and still stand on it (a diverter's pivot).
BESIDE_BELT_M = 0.1
FLOOR_HALF_M = 20.0  # web/src/main.ts draws a 40 m x 40 m floor centred on the origin
SAME_HEIGHT_M = 0.05
_WRITE = re.compile(r"""io\[\s*["']([A-Z][A-Z0-9_]*)["']\s*\]\s*=(?!=)""")
_ACCESS = re.compile(r"""io\[\s*["']([A-Z][A-Z0-9_]*)["']\s*\]""")


@dataclass(frozen=True)
class Finding:
    level: str  # "error" | "warning" | "info"
    code: str
    message: str

    def __str__(self) -> str:
        word = {"error": "ERROR", "warning": "WARN ", "info": "INFO "}[self.level]
        return f"{word} {self.code} {self.message}"


def script_tags(paths: list[Path]) -> tuple[set[str], set[str]]:
    """``(written, read)`` tag names found in stand-in PLC scripts."""
    written: set[str] = set()
    read: set[str] = set()
    for path in paths:
        text = path.read_text(encoding="utf-8")
        for m in _ACCESS.finditer(text):
            (written if _WRITE.match(text, m.start()) else read).add(m.group(1))
    return written, read


def _footprint(comp) -> tuple[float, float, float, float]:
    """World-axis XZ bounds of a conveyor's belt: (x0, x1, z0, z1)."""
    cfg = comp.config
    r = math.radians(cfg.rotation_deg)
    corners = []
    start = -cfg.length / 2 if comp.type == "turntable" else 0.0  # a deck's origin is its centre
    for lx in (start, start + cfg.length):
        for lz in (-cfg.width / 2, cfg.width / 2):
            corners.append(
                (cfg.position[0] + lx * math.cos(r) + lz * math.sin(r),
                 cfg.position[2] - lx * math.sin(r) + lz * math.cos(r))
            )  # fmt: skip
    xs, zs = [c[0] for c in corners], [c[1] for c in corners]
    return min(xs), max(xs), min(zs), max(zs)


#: Types that work on a conveyor: touching one is how they are used, not an overlap (W217).
ON_A_CONVEYOR = frozenset({
    "photo_eye", "distance_sensor", "color_sensor", "pusher", "stopper", "diverter_arm",
    "box_emitter", "part_remover", "pick_and_place", "code_reader", "scale",
})  # fmt: skip
#: Panel devices, mounted on a face: touching a body or a cabinet is how they are fitted (W217).
PANEL_TYPES = frozenset({"pushbutton", "pilot_light", "selector_switch", "counter_display"})
#: What a panel device is fitted to.
PANEL_HOSTS = frozenset({"scenery", "vfd_motor"})
#: The radius each link's runs are drawn with, m (web/src/components/process.ts).
RUN_RADIUS_M = {"valve_onoff": 0.025, "valve_control": 0.025, "pump": 0.03, "check_valve": 0.025,
                "relief_valve": 0.025, "filter": 0.025}  # fmt: skip
#: An air link's run (PLAN 5.8b): a stub of duct the size of its face, out to its ends.


def _named_ends(cfg: Any) -> set[str]:
    """The components a component names as what it is joined to or works on."""
    out = set()
    for key in ("from_", "to", "measures", "tank", "drives"):
        value = getattr(cfg, key, None)
        if isinstance(value, str) and value:
            out.add(value.partition(".")[0])
    for role in ("hot", "cold"):  # a heat exchanger's sides (PLAN 5.8a)
        side = getattr(cfg, role, None)
        for value in (getattr(side, "from_", None), getattr(side, "to", None)):
            if isinstance(value, str) and value:
                out.add(value.partition(".")[0])
    return out


def overlaps(components: list[Any], named: Any = str, only: Any = None) -> list[str]:
    """W217 (PLAN 5.5): every pair of components whose bodies overlap
    (:mod:`openfactory.core.footprints`), and every run of a link that passes through a body,
    each once. Not a finding: two conveyors (W205's), a component that works on a conveyor
    touching one (:data:`ON_A_CONVEYOR`; its fit is W206, W207 and W214's), a panel device on a
    body or cabinet (:data:`PANEL_TYPES` on :data:`PANEL_HOSTS`), and a component touching what
    it names (a link's ends, a transmitter's measured component, a heater's tank,
    a drive's load), either way round. With ``only`` (a test on a component id), a pair is
    checked only when it passes for one side (layout's check of what it placed, PLAN 5.5)."""
    from openfactory.core import footprints as fp

    bodies = {c.id: fp.boxes(c.config, c.type) for c in components}
    runs: dict[str, list[Any]] = {}
    for c in components:
        points = getattr(c, "points", None)
        if c.type in LINK_TYPES and points:
            radius = max(float(c.config.diameter) / 2, 0.015) if c.type == "pipe" else (
                RUN_RADIUS_M[c.type])  # fmt: skip
            runs[c.id] = fp.runs(points, radius)
        elif c.type in ("duct", "damper") and points:
            runs[c.id] = fp.runs(points, fp.air_face(c.config) / 2)
        elif c.type == "fan" and points:
            runs[c.id] = fp.runs(points, 0.12)
    ends = {c.id: _named_ends(c.config) for c in components}
    types = {c.id: c.type for c in components}

    def related(a: str, b: str) -> bool:
        if b in ends[a] or a in ends[b]:
            return True
        ta, tb = types[a], types[b]
        if ta == tb == "scenery":
            return True  # surroundings join each other: a beam on a column (PLAN 5.11)
        if ta in CARRIER_TYPES and tb in CARRIER_TYPES:
            return True  # W205
        for x, y in ((ta, tb), (tb, ta)):
            on_belt = x in CARRIER_TYPES and y in ON_A_CONVEYOR
            if on_belt or (x in PANEL_HOSTS and y in PANEL_TYPES):
                return True
        return False

    # each component's extent, bodies and runs together: a pair whose extents miss is skipped
    # before its boxes are compared (a building is a hundred boxes; PLAN 5.11)
    extent = {c.id: fp.bounds([*bodies[c.id], *runs.get(c.id, [])]) for c in components}
    out = []
    ids = [c.id for c in components]
    for i, a in enumerate(ids):
        for b in ids[i + 1 :]:
            if related(a, b) or (only is not None and not (only(a) or only(b))):
                continue
            ea, eb = extent[a], extent[b]
            if ea is None or eb is None or fp.overlap(ea, eb) is None:
                continue
            shared = next(
                (o for x in bodies[a] for y in bodies[b] if (o := fp.overlap(x, y))), None
            )
            if shared is not None:
                dx, dy, dz = shared
                out.append(f"{named(a)} and {named(b)} overlap by {dx:.3g} m x {dy:.3g} m x "
                           f"{dz:.3g} m (x, y, z)")  # fmt: skip
                continue
            for link, other in ((a, b), (b, a)):
                if link in runs and any(
                    fp.overlap(r, y) for r in runs[link] for y in bodies[other]
                ):
                    out.append(f"the run of {named(link)} passes through {named(other)}")
                    break
    return out


#: ISA-101 status colours (``docs/look.md``, web/src/isa101.ts): never a surrounding's colour.
STATUS_COLORS = frozenset({"#22c55e", "#9ca3af", "#facc15", "#ef4444", "#60a5fa"})
#: Clear height above a carrier with no emitter in the scene, m (W225).
PATH_CLEAR_M = 0.5


def _surroundings_findings(scene: Any, loaded: Any, named: Any) -> list[Finding]:
    """W225 and W226 (PLAN 5.11): a surrounding in a part's path; scenery in a status colour."""
    from openfactory.core import footprints as fp

    out = []
    scenery = [c for c in loaded.components if c.type == "scenery"]
    for c in scenery:
        if str(c.config.color).lower() in STATUS_COLORS:
            out.append(Finding("warning", "W226", f"{named(c.id)}: colour {c.config.color} is "
                               "an ISA-101 status colour; scenery wears its own "
                               "(docs/look.md)"))  # fmt: skip
    tallest = tallest_part(scene)
    clear = PATH_CLEAR_M if tallest is None else tallest + 0.1
    paths = []
    for carrier in (c for c in loaded.components if c.type in CARRIER_TYPES):
        for x0, x1, _, top, z0, z1 in fp.boxes(carrier.config, carrier.type):
            paths.append((carrier.id, (x0, x1, top, top + clear, z0, z1)))
    for c in scenery:
        if c.config.shape == "box":
            continue
        boxes = fp.boxes(c.config, "scenery")
        reach = fp.bounds(boxes)
        for carrier_id, space in paths:
            if reach is None or fp.overlap(reach, space) is None:
                continue
            if any(fp.overlap(b, space) for b in boxes):
                out.append(Finding("warning", "W225", f"{named(c.id)} stands in the path of the "
                                   f"parts on {named(carrier_id)}: within {clear:.2g} m above "
                                   "its top (parts pass through scenery)"))  # fmt: skip
    return out


def _plant_findings(scene: Any) -> list[Finding]:
    """I216 and W216 for a plant's included files (PLAN 5.4c)."""
    plant = getattr(scene, "plant", None)
    if plant is None:
        return []
    out = []
    folder = plant.path.parent.resolve()
    for a in plant.areas:
        rel = a.path.relative_to(folder).as_posix()
        out.append(Finding("info", "I216", f"{rel} (area {a.name}): its own scene, plc and "
                           "checks are for running it alone; the plant's apply here"))  # fmt: skip
        for enc in get_args(Encoding):
            lock = lockfile_path(a.path, enc)
            if lock.is_file():
                out.append(Finding("warning", "W216", f"{rel} (area {a.name}) has its own lockfile "
                                   f"{lock.name}: run alone it has its own address map, not the "
                                   f"plant's; run it with --area {a.name} instead"))  # fmt: skip
    return out


def lint_scene(
    path: Path,
    scripts: list[Path] | None = None,
    *,
    text: str | None = None,
    overrides: Mapping[Path, str] | None = None,
) -> list[Finding]:
    """Lint the scene at ``path``; with ``text``, lint that text as if it were the file there
    (its lockfiles, library composites and meshes found beside ``path``), as the editor's
    preview does (PLAN 4.1a). ``overrides`` gives a plant's included file's text in place of
    the file's (the editor on a plant, PLAN 5.4e)."""
    scripts = scripts or []
    try:
        if text is None and overrides is None:
            scene = load_scene(path)
        else:
            text = read_scene_text(path) if text is None else text
            scene = parse_scene(text, path.parent, source=path, overrides=overrides)
        bulk = _bulk_findings(scene)
        if bulk:
            return bulk  # the network cannot be built (PLAN 5.7a)
        loaded = build(scene, base_dir=path.parent)
        scene_dir = path.parent  # `path` is reused below for a pusher's push path
    except (OSError, ValueError, ValidationError) as exc:
        return [Finding("error", "E100", f"{path}: does not load:\n{exc}")]
    findings: list[Finding] = _plant_findings(scene)
    locked: set[str] = set()
    encodings = [e for e in get_args(Encoding) if lockfile_path(path, e).is_file()]
    for enc in encodings:
        try:
            scene_register_map(scene, enc, scene_path=path, write=False)
        except AddressError as exc:
            findings.append(Finding("error", "E101", f"{lockfile_path(path, enc).name}: {exc}"))
        lock = read_lock(lockfile_path(path, enc))
        locked |= set(lock.addresses) if lock else set()
    written, read = script_tags(scripts)
    for tag in loaded.io.tags():
        where = f"{tag.name} ({tag.owner}, {tag.kind})"
        if tag.kind in PLC_WRITES and tag.name not in locked | written:
            findings.append(
                Finding("warning", "W201", f"{where}: no PLC side writes it (in no lockfile, "
                        "written by no --script); the component only ever sees its initial value")
            )  # fmt: skip
        if tag.kind not in PLC_WRITES and tag.name not in locked | read | {HEARTBEAT_TAG}:
            findings.append(
                Finding("warning", "W202", f"{where}: nothing reads it (in no lockfile, read by "
                        "no --script)")
            )  # fmt: skip
    findings += [Finding("warning", "W212", w) for w in unjoined(scene)]
    findings += [Finding("warning", "W213", w) for w in misjoined(scene)]
    for comp in scene.components:
        x, _, z = comp.position
        if abs(x) > FLOOR_HALF_M or abs(z) > FLOOR_HALF_M:
            findings.append(
                Finding("warning", "W204", f"{comp.id} at x {x:g}, z {z:g} is outside the "
                        f"{2 * FLOOR_HALF_M:g} m x {2 * FLOOR_HALF_M:g} m floor")
            )  # fmt: skip

    def named(cid: str) -> str:
        inst = scene.composite_of(cid)
        return f"{cid} (part of {inst}, a {scene.instance_type(inst)})" if inst else cid

    carriers = [c for c in loaded.components if c.type in CARRIER_TYPES]
    joined = {frozenset((c.from_, c.to)) for c in scene.connections}
    for i, a in enumerate(carriers):
        for b in carriers[i + 1 :]:
            if abs(a.config.position[1] - b.config.position[1]) > SAME_HEIGHT_M:
                continue
            ax0, ax1, az0, az1 = _footprint(a)
            bx0, bx1, bz0, bz1 = _footprint(b)
            overlap_x = min(ax1, bx1) - max(ax0, bx0)
            overlap_z = min(az1, bz1) - max(az0, bz0)
            if overlap_x > 1e-6 and overlap_z > 1e-6 and frozenset((a.id, b.id)) not in joined:
                findings.append(
                    Finding("warning", "W205", f"conveyors {named(a.id)} and {named(b.id)} "
                            f"overlap by {overlap_x:.3g} m x {overlap_z:.3g} m at the same height")
                )  # fmt: skip
    findings += [Finding("warning", "W217", m) for m in overlaps(loaded.components, named)]
    findings += _surroundings_findings(scene, loaded, named)
    findings += _feeds_above_carrier(scene)
    parts = emitted_parts(scene)
    for pusher in (c for c in loaded.components if c.type == "pusher"):
        cfg = pusher.config
        path = push_path(cfg, scene)
        if path is None:
            continue
        top = cfg.position[1] + cfg.plate_height / 2
        for part in parts:
            com = path.belt_y + part.size[1] / 2
            if top < com - 1e-9:
                findings.append(
                    Finding("warning", "W206", f"{pusher.id}: plate top y {top:.3g} m is below "
                            f"the centre of mass of part '{part.name}' (y {com:.3g} m on "
                            f"{path.belt_id}); the plate hits it low and can tip it. Raise the "
                            "pusher's position or plate_height, or leave plate_height unset to "
                            "size it from the parts")
                )  # fmt: skip
        beyond = beyond_path(cfg, scene, path)
        if beyond is not None and beyond.near_m > path.far_m + 1e-6:  # W207, a gap (PLAN 2.5b)
            depth = max((push_depth(cfg, part) for part in parts), default=0.0)
            need = beyond.near_m + depth / 2
            if cfg.stroke < need - 1e-9:
                findings.append(
                    Finding("warning", "W207", f"{pusher.id}: stroke {cfg.stroke:.3g} m leaves "
                            f"the part straddling the seam; {need:.3g} m puts it fully on "
                            f"{beyond.belt_id} ({beyond.near_m:.3g} m to its near edge across "
                            f"the gap after {path.belt_id}, plus half the part depth "
                            f"{depth / 2:.3g} m)")
                )  # fmt: skip
        elif cfg.stroke < path.far_m - 1e-9:  # W207
            findings.append(
                Finding("warning", "W207", f"{pusher.id}: stroke {cfg.stroke:.3g} m stops "
                        f"{path.far_m - cfg.stroke:.3g} m short of {path.belt_id}'s far edge "
                        f"({path.far_m:.3g} m from the retracted face); a pushed part is left "
                        "straddling that edge")
            )  # fmt: skip
    for comp in (c for c in loaded.components if c.type in HEIGHT_TOPS):
        belt = belt_under(comp.config.position, scene, reach=BESIDE_BELT_M)
        if belt is None:
            continue
        for part in parts:
            if comp.config.height < part.size[1] / 2 - 1e-9:
                findings.append(
                    Finding("warning", "W206", f"{comp.id}: {HEIGHT_TOPS[comp.type]} "
                            f"{comp.config.height:.3g} m above {belt.id} is below the centre of "
                            f"mass of part '{part.name}' ({part.size[1] / 2:.3g} m); it meets the "
                            "part low and can tip it. Raise height, or leave it unset to size it "
                            "from the parts")
                )  # fmt: skip
    for comp_id, message in short_of_belt([c.config for c in loaded.components]):  # W214
        findings.append(Finding("warning", "W214", f"{named(comp_id)}: {message}"))
    bindings = scene.tag_bindings()
    mapped = sum(bool(b.plc_tag) for b in bindings)
    for b in bindings if mapped else []:  # W215: the row a takeoff missed (PLAN 5.3a)
        if not b.plc_tag:
            findings.append(
                Finding("warning", "W215", f"{b.name} ({b.component_id}.io.{b.port.name}) has "
                        f"no plc_tag while {mapped} other bindings have one; the Logix path will "
                        f"look for {b.name} in the controller")
            )  # fmt: skip
    for d in scene.composites:
        if hasattr(d, "io") and not d.io:  # a {library: name} entry was checked in its file
            findings.append(
                Finding("warning", "W208", f"composite {d.type} exposes no I/O (its io: block is "
                        "empty): no PLC can command or read an instance of it; add io entries "
                        "such as `run: {to: belt.run}`")
            )  # fmt: skip
    for comp in scene.components:  # W224 (PLAN 5.10): a slope the friction cannot hold
        incline = getattr(comp, "incline_deg", 0.0)
        if incline and math.tan(math.radians(abs(incline))) > scene.scene.friction:
            findings.append(
                Finding("warning", "W224", f"{named(comp.id)}: incline_deg {incline:g} is steeper "
                        f"than the scene's friction {scene.scene.friction:g} holds (tan "
                        f"{abs(incline):g} deg = {math.tan(math.radians(abs(incline))):.3g}); a "
                        "real part would slide back, and the core carries it anyway")
            )  # fmt: skip
    findings += _flow_findings(loaded)
    findings += _air_findings(loaded)
    findings += _burner_sentence(scene)
    root = Path(scene_dir).resolve()
    for comp in (c for c in scene.components if c.mesh is not None):
        mesh = scene_dir / comp.mesh.file
        if not mesh.resolve().is_relative_to(root):
            findings.append(
                Finding("error", "E104", f"{comp.id}: mesh {comp.mesh.file} resolves outside the "
                        f"scene's folder ({mesh.resolve()}); a mesh must be a file inside "
                        f"{root.name}/ or a folder below it")
            )  # fmt: skip
            continue
        if not has_license_record(mesh, stop=project_root(root) or root):
            findings.append(
                Finding("warning", "W209", f"{comp.id}: mesh {comp.mesh.file} has no license "
                        f"record; add {mesh.name}.license.txt beside it (who made it, the license, "
                        "the source) or list it in THIRD_PARTY.md")
            )  # fmt: skip
    return findings


def _bulk_findings(scene: Any) -> list[Finding]:
    """E105 to E109 on the scene's solids network (PLAN 5.7a, ADR-0006), from the scene alone."""
    from openfactory.core.schema import BULK_LINK_TYPES, BULK_TYPES, PROCESS_TYPES

    out: list[Finding] = []
    by_id = {c.id: c for c in scene.components}
    declared = {m.name for m in scene.materials or []}
    for comp in scene.components:
        if comp.type in ("bin", "bulk_supply"):
            if comp.material is None:  # type: ignore[attr-defined]
                out.append(Finding("error", "E106", f"{comp.id}: a {comp.type} names no material; "
                                   "give `material:`, declared in `materials:`"))  # fmt: skip
            elif comp.material not in declared:  # type: ignore[attr-defined]
                listed = ", ".join(sorted(declared)) or "none"
                out.append(Finding("error", "E107", f"{comp.id}: material "
                                   f"{comp.material!r} is not declared in `materials:` "  # type: ignore[attr-defined]
                                   f"(declared: {listed})"))  # fmt: skip
        if comp.type not in BULK_LINK_TYPES:
            continue
        for side, ref in (("from", comp.from_), ("to", comp.to)):  # type: ignore[attr-defined]
            name, _, port = ref.partition(".")
            other = by_id.get(name)
            where = f"{comp.id}.{side}"
            if other is None:
                out.append(Finding("error", "E105", f"{where}: {ref!r} names no component"))
            elif other.type in PROCESS_TYPES:
                text = (f"{where}: {ref!r} is a {other.type}, a liquid component; the solids "
                        "network meets no liquid one (ADR-0006)")  # fmt: skip
                out.append(Finding("error", "E108", text))
            elif other.type not in BULK_TYPES:
                out.append(Finding("error", "E105", f"{where}: {name} is a {other.type}, not in "
                                   "the solids network"))  # fmt: skip
            elif port:
                out.append(Finding("error", "E105", f"{where}: {ref!r}: a bulk end names a "
                                   f"component, not a port ({name})"))  # fmt: skip
    from openfactory.core.schema import AIR_TYPES

    for comp in scene.components:  # E112 (PLAN 5.8c): a dryer's air side joins the air network
        if comp.type != "dryer":
            continue
        for side, ref in (("air_from", comp.air_from), ("air_to", comp.air_to)):  # type: ignore[attr-defined]
            name = ref.partition(".")[0]
            other = by_id.get(name)
            if other is None:
                out.append(Finding("error", "E112", f"{comp.id}.{side}: {ref!r} names no "
                                   "component; a dryer's air side joins the air "
                                   "network"))  # fmt: skip
            elif other.type not in AIR_TYPES or other is comp:
                out.append(Finding("error", "E112", f"{comp.id}.{side}: {name} is a "
                                   f"{other.type}, not in the air network; a dryer's air side "
                                   "joins an air inlet, outlet, junction or air link"))  # fmt: skip
    if out:
        return out

    def carried(cid: str, seen: frozenset[str] = frozenset()) -> str | None:
        """The material that reaches the end of link or node ``cid``, if one is named."""
        comp = by_id[cid]
        if comp.type in ("bin", "bulk_supply"):
            return comp.material  # type: ignore[attr-defined, no-any-return]
        if comp.type in BULK_LINK_TYPES and cid not in seen:
            return carried(comp.from_, seen | {cid})  # type: ignore[attr-defined]
        return None

    for comp in scene.components:
        if comp.type in BULK_LINK_TYPES:
            dst = by_id[comp.to]  # type: ignore[attr-defined]
            brought = carried(comp.id)
            if dst.type == "bin" and brought is not None and brought != dst.material:  # type: ignore[attr-defined]
                out.append(Finding("error", "E109", f"{comp.id}: carries {brought} into "
                                   f"{dst.id}, which holds {dst.material}; a bin holds one "  # type: ignore[attr-defined]
                                   "material (ADR-0006 decision 2)"))  # fmt: skip
    return out


def _feeds_above_carrier(scene: Any) -> list[Finding]:
    """W218 (ruled 2026-11-22, ruling 2): a link rated above the carrier it drops into."""
    from openfactory.core.schema import BULK_CARRIER_TYPES, BULK_LINK_TYPES

    by_id = {c.id: c for c in scene.components}
    out = []
    for comp in scene.components:
        if comp.type not in BULK_LINK_TYPES:
            continue
        dst = by_id.get(comp.to)  # type: ignore[attr-defined]
        if dst is None or dst.type not in BULK_CARRIER_TYPES:
            continue
        mine, theirs = comp.capacity_kg_s, dst.capacity_kg_s  # type: ignore[attr-defined]
        if mine > theirs + 1e-9:
            out.append(Finding("warning", "W218", f"{comp.id}: rated {mine:g} kg/s into "
                               f"{dst.id}, rated {theirs:g} kg/s; at full speed it brings more "
                               f"than {dst.id} carries, so it is blocked and its plug switch "
                               f"reads true. Rate it at or below {theirs:g} kg/s, or run it "
                               "slower (ADR-0006 decision 3)"))  # fmt: skip
    return out


#: Ticks a tank's time constant must span (W211), at the default 50 Hz.
MIN_TANK_TICKS = 10
DEFAULT_DT = 0.02


def _flow_findings(loaded: Any) -> list[Finding]:
    """E102, E103 and W211 on the scene's flow network (PLAN 3.2, ADR-0005 decision 9)."""
    from openfactory.core import flownet as fn

    net = loaded.flownet
    if net is None:
        return []
    out: list[Finding] = []
    used = {(id(e[0]), e[1]) for lk in net.links for e in (lk.start, lk.end)}
    for comp in loaded.components:
        if comp.type == "tank":
            for name in comp.config.nozzles:
                if (id(comp.node), name) not in used:
                    out.append(Finding("error", "E102", f"{comp.id}: nozzle {name!r} is declared "
                                       "but no link uses it; connect it or remove it"))  # fmt: skip
    # parts of the network (nodes joined by any link, open or shut) with no node of known head
    parent = {id(n): id(n) for n in net.nodes}

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for lk in net.links:
        parent[find(id(lk.start[0]))] = find(id(lk.end[0]))
    groups: dict[int, list[Any]] = {}
    for node in net.nodes:
        groups.setdefault(find(id(node)), []).append(node)
    for members in groups.values():
        if not any(node.known_head for node in members):
            ids = ", ".join(n.id for n in members)
            text = f"flow network part {ids}: no tank, supply or open drain, so its heads are "
            out.append(Finding("error", "E103", text + "undefined and nothing flows"))
    for comp in loaded.components:
        if comp.type != "pump":
            continue
        up = _reach(net, comp.link, comp.link.start)
        down = _reach(net, comp.link, comp.link.end)
        if up is None or down is None:
            continue
        lift = net._end_head(down) - net._end_head(up)
        design = comp.config.design_head_m
        if design < lift:
            out.append(Finding("warning", "W210", f"{comp.id}: design head {design:g} m is below "
                               f"the static lift it faces, {lift:.3g} m ({up[0].id} to "
                               f"{down[0].id}); it cannot deliver its design flow"))  # fmt: skip
    for tank in net.tanks:
        slope = 0.0
        for lk in net.links:
            if not isinstance(lk, fn.Resistance) or not math.isfinite(lk.r) or lk.r <= 0:
                continue
            for mine, other in ((lk.start, lk.end), (lk.end, lk.start)):
                if mine[0] is tank and other[0].known_head:
                    drop = abs(tank.nozzle_head(mine[1]) - net._end_head(other))
                    if drop > 0:
                        slope += 1 / (2 * math.sqrt(lk.r * drop))
        if slope > 0:
            tau = tank.area / slope
            if tau < MIN_TANK_TICKS * DEFAULT_DT:
                out.append(Finding("warning", "W211", f"{tank.id}: level time constant "
                                   f"{tau:.3g} s is under {MIN_TANK_TICKS} ticks; the level jumps "
                                   "tick to tick. Make the tank larger or its connection "
                                   "tighter"))  # fmt: skip
    out += _fillin_findings(loaded, net, find)
    return out


def _fillin_findings(loaded: Any, net: Any, find: Any) -> list[Finding]:
    """W222 and W223 (PLAN 5.9): a filter's switch and a relief valve's set."""
    from openfactory.core import flownet as fn

    def top(node: Any) -> float:
        """The most head a node of known head can give: a full tank, a supply, a drain."""
        return node.elevation + node.height if isinstance(node, fn.Tank) else node.head

    def bottom(node: Any) -> float:
        return node.elevation if isinstance(node, fn.Tank) else node.head

    out: list[Finding] = []
    for comp in loaded.components:
        cfg = comp.config
        if comp.type == "filter" and cfg.dp_switch_kpa <= cfg.clean_drop_kpa:
            out.append(Finding("warning", "W222", f"{comp.id}: dp_switch_kpa "
                               f"{cfg.dp_switch_kpa:g} is at or below its clean drop at design "
                               f"flow, {cfg.clean_drop_kpa:g} kPa; dp_hi reads true on a clean "
                               "element"))  # fmt: skip
        if comp.type != "relief_valve":
            continue
        group = find(id(comp.link.start[0]))
        members = [n for n in net.nodes if find(id(n)) == group and n.known_head]
        if not members:
            continue
        pumps = sum(lk.shutoff for lk in net.links
                    if isinstance(lk, fn.Pump) and find(id(lk.start[0])) == group)  # fmt: skip
        down = _reach(net, comp.link, comp.link.end)
        low = bottom(down[0]) if down is not None else min(bottom(n) for n in members)
        most = (max(top(n) for n in members) + pumps - low) / fn.BAR_HEAD
        if cfg.set_bar >= most:
            out.append(Finding("warning", "W223", f"{comp.id}: set_bar {cfg.set_bar:g} is at or "
                               f"above the most its network could put across it, {most:.3g} "
                               "bar (its highest head and every pump's shutoff); it never "
                               "lifts"))  # fmt: skip
    return out


#: A burner's rise above this on its minimum air is warned of (W221, ADR-0007 decision 9).
BURNER_RISE_K = 500.0


def _burner_sentence(scene: Any) -> list[Finding]:
    """E111 (PLAN 5.8c, ADR-0007 decision 9): a scene with a burner whose description lacks the
    sentence."""
    from openfactory.core.schema import BURNER_SENTENCE

    if not any(c.type == "burner" for c in scene.components):
        return []
    if BURNER_SENTENCE in (scene.scene.description or ""):
        return []
    return [Finding("error", "E111", "the scene has a burner, so its scene.description must "
                    f'carry the sentence "{BURNER_SENTENCE}" (ADR-0007 decision 9)')]  # fmt: skip


def _air_findings(loaded: Any) -> list[Finding]:
    """E110 and W219 on the scene's air network (PLAN 5.8b, ADR-0007 decision 15)."""
    from openfactory.core import flownet as fn

    net = getattr(loaded, "airnet", None)
    if net is None:
        return []
    out: list[Finding] = []
    parent = {id(n): id(n) for n in net.nodes}

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for lk in net.links:
        parent[find(id(lk.start[0]))] = find(id(lk.end[0]))
    groups: dict[int, list[Any]] = {}
    for node in net.nodes:
        groups.setdefault(find(id(node)), []).append(node)
    for members in groups.values():
        ins = any(isinstance(n, fn.FixedHead) and n.source_only for n in members)
        outs = any(isinstance(n, fn.FixedHead) and n.sink_only for n in members)
        if not (ins and outs):
            missing = " and ".join(
                w for w, ok in (("air_inlet", ins), ("air_outlet", outs)) if not ok
            )
            ids = ", ".join(n.id for n in members)
            out.append(Finding("error", "E110", f"air network part {ids}: no {missing}, so no "
                               "air can pass through it"))  # fmt: skip
    fans = {find(id(lk.start[0])) for lk in net.links if isinstance(lk, fn.Fan)}
    for comp in loaded.components:  # PLAN 5.8c, ADR-0007 decisions 9 and 15
        if comp.type != "burner":
            continue
        if find(id(comp.link.start[0])) not in fans:
            out.append(Finding("warning", "W220", f"{comp.id}: no fan can move air through this "
                               "burner (none in its part of the air network), so it never "
                               "gets its minimum air and never gives heat"))  # fmt: skip
        rise = comp.config.rise_k()
        if rise > BURNER_RISE_K:
            out.append(Finding("warning", "W221", f"{comp.id}: full fire ({comp.config.max_kw:g} "
                               f"kW) on its minimum air ({comp.config.min_air_kg_s:g} kg/s) raises "
                               f"that air {rise:.0f} K, more than {BURNER_RISE_K:g} K: the numbers "
                               "deserve a second look (the temperature is not clamped; ADR-0007 "
                               "decision 9)"))  # fmt: skip
    for comp in loaded.components:
        if comp.type != "fan":
            continue
        cfg = comp.config
        q = cfg.design_flow_m3h / 3600
        run = _run_links(net, comp.link, comp.link.start) + _run_links(
            net, comp.link, comp.link.end
        )
        if run is None or any(r is None for r in run):
            continue
        drop = 0.0
        for lk in run:
            if isinstance(lk, fn.AirResistance | fn.HeatExchangerSide | fn.Burner | fn.DryerAir):
                cap = lk.capacity if isinstance(lk, fn.AirResistance) else 1.0
                drop += lk.r_geom * fn.RHO_STD * q * q / (cap * cap)
        shut = cfg.shutoff_pressure_pa or 1.33 * cfg.design_pressure_pa
        if shut < drop:
            out.append(Finding("warning", "W219", f"{comp.id}: shutoff pressure {shut:.0f} Pa is "
                               f"below the {drop:.0f} Pa its run drops at its design flow "
                               f"({cfg.design_flow_m3h:g} m3/h, standard air); it cannot deliver "
                               "it. Choose a larger fan or a freer run"))  # fmt: skip
    return out


def _run_links(net: Any, link: Any, end: tuple[Any, str | None]) -> list[Any]:
    """The links from ``link``'s ``end`` to a node of known head through junctions joining
    exactly two links, or [None] when the run branches."""
    seen = {id(link)}
    found: list[Any] = []
    while not end[0].known_head:
        attached = [lk for lk in net.links if end[0] in (lk.start[0], lk.end[0])]
        if len(attached) != 2:
            return [None]
        nxt = next((lk for lk in attached if id(lk) not in seen), None)
        if nxt is None:
            return [None]
        seen.add(id(nxt))
        found.append(nxt)
        end = nxt.end if nxt.start[0] is end[0] else nxt.start
    return found


def _reach(net: Any, link: Any, end: tuple[Any, str | None]) -> tuple[Any, str | None] | None:
    """The node of known head reached from ``link``'s ``end`` through junctions joining exactly
    two links (a run of links end to end), or None."""
    seen = {id(link)}
    while not end[0].known_head:
        attached = [lk for lk in net.links if end[0] in (lk.start[0], lk.end[0])]
        if len(attached) != 2:
            return None
        nxt = next((lk for lk in attached if id(lk) not in seen), None)
        if nxt is None:
            return None
        seen.add(id(nxt))
        end = nxt.end if nxt.start[0] is end[0] else nxt.start
    return end


def has_license_record(mesh: Path, stop: Path | None = None) -> bool:
    """A ``<file>.license.txt`` sidecar, or a ``THIRD_PARTY.md`` at or above the mesh's folder
    that names the mesh's path relative to it (W209), looking no higher than ``stop`` (the
    scene's project root, PLAN 4.1c fix 5; None looks up to the filesystem root)."""
    if mesh.with_name(mesh.name + ".license.txt").is_file():
        return True
    mesh = mesh.resolve()
    folders = list(mesh.parents)
    if stop is not None and stop.resolve() in folders:
        folders = folders[: folders.index(stop.resolve()) + 1]
    for folder in folders:
        record = folder / "THIRD_PARTY.md"
        if record.is_file():
            rel = mesh.relative_to(folder).as_posix()
            if rel in record.read_text(encoding="utf-8"):
                return True
    return False
