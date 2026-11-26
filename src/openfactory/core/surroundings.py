"""Plant surroundings (PLAN 5.11): the parametric shapes of ``scenery``, drawn from parts.

Behavior spec
-------------
A ``scenery`` component with a ``shape`` other than ``box`` is a surrounding: a column, a beam, a
platform with handrail and stair, a wall panel, a pipe rack bay, a cabinet, a motor, or a
building outline made of columns, beams and (optionally) low wall panels. :func:`parts` turns its
configuration into a list of :class:`Part`: each a unit box or a unit cylinder (axis along y,
diameter 1, height 1) scaled to ``size``, turned by ``turn`` and centred at ``at``, all in the
piece's own frame (metres; x along its length, y up, z across; the origin is the centre of its
base, on the floor). The viewer draws exactly these parts, one instanced mesh for every kind of
part and finish across the whole scene (``web/src/surroundings.ts``); the footprints
(:mod:`openfactory.core.footprints`) and the lint read the same parts, so what is drawn, what is
checked and what is described are one thing.

``turn`` is (x, y, z) in radians applied as y·z·x (three.js Euler order ``"YZX"``): a part is
pitched about its own z first (a stair stringer, a sloped rail), then turned about y (a stair on
another side). :func:`rotation` gives the matrix.

Surroundings have no I/O, no physics and no behaviour (:class:`~openfactory.components.scenery.
Scenery`); parts pass through them. Every shape is our own, drawn from plain proportions: no
model file, and no shape is named after a product.

Training and demo tool; not a safety-rated simulation.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

#: How each kind of part is finished; the viewer has one material per finish.
FINISHES = ("paint", "metal", "cladding", "concrete", "dark")

#: The shapes, with their default size [x, y, z] m, colour and own parameters.
DEFAULTS: dict[str, dict[str, Any]] = {
    "column": {"size": (0.3, 6.0, 0.3), "color": "#5f6b78"},
    "beam": {"size": (6.0, 0.4, 0.2), "color": "#5f6b78"},
    "platform": {"size": (3.0, 2.0, 2.0), "color": "#5f6b78", "stair": "+x"},
    "wall": {"size": (6.0, 4.0, 0.15), "color": "#b0a58f"},
    "pipe_rack": {"size": (6.0, 4.0, 1.5), "color": "#5f6b78", "tiers": 2, "pipes": 3},
    "cabinet": {"size": (0.8, 2.0, 0.5), "color": "#7a8794"},
    "motor": {"size": (0.5, 0.35, 0.3), "color": "#4f5d6b"},
    "building": {"size": (24.0, 6.0, 12.0), "color": "#5f6b78", "bay_m": 6.0, "wall_m": 0.0},
}
#: Every shape-only parameter, and the shapes that take it.
PARAMETERS = {"stair": ("platform",), "tiers": ("pipe_rack",), "pipes": ("pipe_rack",),
              "bay_m": ("building",), "wall_m": ("building",)}  # fmt: skip

HANDRAIL_M = 1.1  # top rail above the deck
MIDRAIL_M = 0.55
POST_SPACING_M = 1.5
STAIR_RISE_M = 0.2  # most a step rises
STAIR_GOING_M = 0.25  # each tread's depth
STAIR_WIDTH_M = 0.8
DECK_M = 0.05
CONCRETE = "#a9a59e"
DARK = "#2f3742"
PIPE = "#8a929b"

Vec3 = tuple[float, float, float]


@dataclass(frozen=True)
class Part:
    """One drawn part of a surrounding, in the piece's frame."""

    kind: str  # "box" or "cylinder"
    finish: str
    color: str
    at: Vec3
    size: Vec3
    turn: Vec3 = (0.0, 0.0, 0.0)
    role: str = ""  # what it is (column, handrail, stair ...): for tests and the lint, not drawn

    def to_json(self) -> dict[str, Any]:
        r = _round
        return {"kind": self.kind, "finish": self.finish, "color": self.color,
                "at": [r(v) for v in self.at], "size": [r(v) for v in self.size],
                "turn": [r(v) for v in self.turn]}  # fmt: skip


def _round(v: float) -> float:
    out = round(float(v), 4)
    return 0.0 if out == 0 else out


def rotation(turn: Vec3) -> list[list[float]]:
    """The 3x3 matrix of ``turn`` = (x, y, z) radians, applied y·z·x (Euler order "YZX")."""
    ax, ay, az = turn
    ca, sa = math.cos(ax), math.sin(ax)
    cb, sb = math.cos(ay), math.sin(ay)
    cc, sc = math.cos(az), math.sin(az)
    rx = [[1, 0, 0], [0, ca, -sa], [0, sa, ca]]
    ry = [[cb, 0, sb], [0, 1, 0], [-sb, 0, cb]]
    rz = [[cc, -sc, 0], [sc, cc, 0], [0, 0, 1]]
    return _mul(_mul(ry, rz), rx)


def _mul(a: list[list[float]], b: list[list[float]]) -> list[list[float]]:
    return [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def local_box(part: Part) -> tuple[float, float, float, float, float, float]:
    """The part's axis-aligned bounds in the piece's frame, (x0, x1, y0, y1, z0, z1)."""
    m = rotation(part.turn)
    half = [sum(abs(m[i][j]) * part.size[j] / 2 for j in range(3)) for i in range(3)]
    return (part.at[0] - half[0], part.at[0] + half[0], part.at[1] - half[1],
            part.at[1] + half[1], part.at[2] - half[2], part.at[2] + half[2])  # fmt: skip


def setting(cfg: Any, name: str) -> Any:
    """A shape parameter as configured, else the shape's default."""
    value = getattr(cfg, name, None)
    return DEFAULTS[cfg.shape][name] if value is None else value


def parts(cfg: Any) -> list[Part]:
    """The parts of a surrounding (see the module docstring); [] for a plain box."""
    shape = getattr(cfg, "shape", "box") or "box"
    if shape == "box":
        return []
    size = tuple(float(v) for v in cfg.size)
    color = cfg.color
    return _BUILDERS[shape](cfg, size, color)


def _box(at: Vec3, size: Vec3, color: str, finish: str = "paint", role: str = "",
         turn: Vec3 = (0.0, 0.0, 0.0)) -> Part:  # fmt: skip
    return Part("box", finish, color, at, size, turn, role)


def _cyl_x(at: Vec3, diameter: float, length: float, color: str, finish: str = "metal",
           role: str = "") -> Part:  # fmt: skip
    """A cylinder lying along x."""
    return Part("cylinder", finish, color, at, (diameter, length, diameter),
                (0.0, 0.0, math.pi / 2), role)  # fmt: skip


def _column(at_x: float, at_z: float, a: float, h: float, b: float, color: str) -> list[Part]:
    """An H-section column standing on a base plate the size of its footprint (``a`` by
    ``b``): flanges along x, the web along z."""
    plate = 0.02
    fa, fb = max(a * 0.75, a - 0.06), max(b * 0.75, b - 0.06)  # the section inside the plate
    tf, tw = max(0.012, fb * 0.07), max(0.01, fa * 0.05)
    y = plate + (h - plate) / 2
    body_h = h - plate
    return [
        _box((at_x, plate / 2, at_z), (a, plate, b), color, "paint", "column"),
        _box((at_x, y, at_z - fb / 2 + tf / 2), (fa, body_h, tf), color, "paint", "column"),
        _box((at_x, y, at_z + fb / 2 - tf / 2), (fa, body_h, tf), color, "paint", "column"),
        _box((at_x, y, at_z), (tw, body_h, fb - 2 * tf), color, "paint", "column"),
    ]


def column(cfg: Any, size: Vec3, color: str) -> list[Part]:
    a, h, b = size
    return _column(0.0, 0.0, a, h, b, color)


def _beam(at: Vec3, length: float, depth: float, flange: float, color: str, along_z: bool = False,
          role: str = "beam") -> list[Part]:  # fmt: skip
    """An I-section beam along x (or z), ``at`` the centre of its underside."""
    tf, tw = max(0.01, depth * 0.06), max(0.008, flange * 0.05)
    x, y, z = at

    def sized(lx: float, ly: float, lz: float) -> Vec3:
        return (lz, ly, lx) if along_z else (lx, ly, lz)

    return [
        _box((x, y + tf / 2, z), sized(length, tf, flange), color, "paint", role),
        _box((x, y + depth - tf / 2, z), sized(length, tf, flange), color, "paint", role),
        _box((x, y + depth / 2, z), sized(length, depth - 2 * tf, tw), color, "paint", role),
    ]


def beam(cfg: Any, size: Vec3, color: str) -> list[Part]:
    length, depth, flange = size
    return _beam((0.0, 0.0, 0.0), length, depth, flange, color)


def _spaced(length: float, most: float) -> list[float]:
    """Positions from -length/2 to +length/2, at most ``most`` apart, ends included."""
    n = max(1, math.ceil(length / most - 1e-9))
    return [-length / 2 + length * i / n for i in range(n + 1)]


def _rail(a: tuple[float, float], b: tuple[float, float], y0: float, color: str,
          gap: tuple[float, float] | None = None) -> list[Part]:  # fmt: skip
    """A handrail along a straight edge from ``a`` to ``b`` (x, z) on a deck at ``y0``: posts at
    most 1.5 m apart, a top rail at 1.1 m and a mid rail; ``gap`` (from, to along the edge, m)
    leaves an opening."""
    (ax, az), (bx, bz) = a, b
    length = math.hypot(bx - ax, bz - az)
    ux, uz = (bx - ax) / length, (bz - az) / length
    spans = [(0.0, length)]
    if gap is not None:
        spans = [(0.0, gap[0]), (gap[1], length)]
    out = []
    t, post = 0.04, 0.045
    for s0, s1 in spans:
        if s1 - s0 < 0.1:
            continue
        span = s1 - s0
        n = max(1, math.ceil(span / POST_SPACING_M - 1e-9))
        for i in range(n + 1):
            s = s0 + span * i / n
            out.append(_box((ax + ux * s, y0 + HANDRAIL_M / 2, az + uz * s),
                            (post, HANDRAIL_M, post), color, "metal", "handrail"))  # fmt: skip
        mid = (s0 + s1) / 2
        cx, cz = ax + ux * mid, az + uz * mid
        along_x = abs(ux) > abs(uz)
        size = (span, t, t) if along_x else (t, t, span)
        out.append(_box((cx, y0 + HANDRAIL_M - t / 2, cz), size, color, "metal", "handrail"))
        out.append(_box((cx, y0 + MIDRAIL_M, cz), size, color, "metal", "handrail"))
    return out


def _stair(edge: float, height: float, color: str) -> list[Part]:
    """A stair down from a deck edge at x = ``edge`` (height ``height``) along +x to the floor:
    treads at most 0.2 m apart, 0.25 m deep, two stringers and a sloped rail each side."""
    n = max(1, math.ceil(height / STAIR_RISE_M - 1e-9))
    rise = height / n
    run = n * STAIR_GOING_M
    out = []
    for i in range(1, n):  # tread i at height i·rise; the deck is the top step
        y = i * rise
        x = edge + (n - i) * STAIR_GOING_M - STAIR_GOING_M / 2
        out.append(_box((x, y - 0.015, 0.0), (STAIR_GOING_M, 0.03, STAIR_WIDTH_M), DARK, "dark",
                        "stair"))  # fmt: skip
    slope = math.atan2(height, run)
    length = math.hypot(run, height)
    depth = 0.18
    # a stringer's centre line runs from the floor at edge + run to the deck at the edge; it is
    # pitched about z, its box drawn about its centre, and held above the floor by half its depth
    # (shifted out by its own thickness, so no corner reaches back under the deck; _floored
    # then lifts its low corner onto the floor)
    sin = math.sin(slope)
    cx, cy = edge + run / 2, height / 2
    for z in (-STAIR_WIDTH_M / 2 - 0.02, STAIR_WIDTH_M / 2 + 0.02):
        out.append(_box((cx + sin * depth / 2, cy, z), (length, depth, 0.03), color, "paint",
                        "stair", (0.0, 0.0, -slope)))  # fmt: skip
        out.append(_box((cx + sin * 0.02, cy + HANDRAIL_M - 0.15, z), (length, 0.04, 0.04),
                        color, "metal", "stair", (0.0, 0.0, -slope)))  # fmt: skip
        out.append(_box((edge + run - 0.05, (HANDRAIL_M - 0.15) / 2 + 0.0, z),
                        (0.045, HANDRAIL_M - 0.15, 0.045), color, "metal", "stair"))  # fmt: skip
    return _floored(out)


def _floored(out: list[Part]) -> list[Part]:
    """Lift every part that would dip below the floor (a pitched box's lower corner) onto it."""
    fixed = []
    for p in out:
        y0 = local_box(p)[2]
        fixed.append(p if y0 >= 0 else Part(p.kind, p.finish, p.color,
                                            (p.at[0], p.at[1] - y0, p.at[2]), p.size, p.turn,
                                            p.role))  # fmt: skip
    return fixed


def _turned(p: Part, yaw: float) -> Part:
    """``p`` turned about the piece's y axis by ``yaw`` radians (three.js: +x toward -z)."""
    c, s = math.cos(yaw), math.sin(yaw)
    x, y, z = p.at
    return Part(p.kind, p.finish, p.color, (x * c + z * s, y, -x * s + z * c), p.size,
                (p.turn[0], p.turn[1] + yaw, p.turn[2]), p.role)  # fmt: skip


def platform(cfg: Any, size: Vec3, color: str) -> list[Part]:
    length, height, width = size
    stair = setting(cfg, "stair")
    hl, hw = length / 2, width / 2
    out = [_box((0.0, height - DECK_M / 2, 0.0), (length, DECK_M, width), color, "metal", "deck")]
    leg = 0.1
    for x in _spaced(length - leg, 4.0):
        for z in (-hw + leg / 2, hw - leg / 2):
            out.append(_box((x, (height - DECK_M) / 2, z), (leg, height - DECK_M, leg), color,
                            "paint", "leg"))  # fmt: skip
    edges = {"+x": ((hl, -hw), (hl, hw)), "-x": ((-hl, hw), (-hl, -hw)),
             "+z": ((hl, hw), (-hl, hw)), "-z": ((-hl, -hw), (hl, -hw))}  # fmt: skip
    inset = 0.03
    for side, (a, b) in edges.items():
        a = (a[0] - math.copysign(inset, a[0]), a[1] - math.copysign(inset, a[1]))
        b = (b[0] - math.copysign(inset, b[0]), b[1] - math.copysign(inset, b[1]))
        gap = None
        if side == stair:
            span = math.hypot(b[0] - a[0], b[1] - a[1])
            gap = (span / 2 - STAIR_WIDTH_M / 2 - 0.05, span / 2 + STAIR_WIDTH_M / 2 + 0.05)
        out += _rail(a, b, height, color, gap)
    if stair != "none":
        yaw = {"+x": 0.0, "-x": math.pi, "+z": -math.pi / 2, "-z": math.pi / 2}[stair]
        edge = hl if stair in ("+x", "-x") else hw
        out += [_turned(p, yaw) for p in _stair(edge, height, color)]
    return out


def wall(cfg: Any, size: Vec3, color: str) -> list[Part]:
    """A clad wall panel on a concrete kerb, with a vertical rib every metre on each face."""
    length, height, thick = size
    kerb = min(0.15, height / 4)
    out = [_box((0.0, kerb / 2, 0.0), (length, kerb, thick), CONCRETE, "concrete", "kerb"),
           _box((0.0, kerb + (height - kerb) / 2, 0.0), (length, height - kerb, thick * 0.6),
                color, "cladding", "wall")]  # fmt: skip
    rib = min(0.05, thick * 0.2)
    for x in _spaced(length - 0.1, 1.0)[1:-1]:
        for z in (-thick * 0.3 - rib / 2, thick * 0.3 + rib / 2):
            out.append(_box((x, kerb + (height - kerb) / 2, z), (0.06, height - kerb, rib), color,
                            "cladding", "wall"))  # fmt: skip
    return out


def pipe_rack(cfg: Any, size: Vec3, color: str) -> list[Part]:
    """One bay: a portal frame at each end, a pair of longitudinal beams at each tier, and pipes
    laid on them along the bay."""
    length, height, width = size
    tiers, pipes = int(setting(cfg, "tiers")), int(setting(cfg, "pipes"))
    post = 0.2
    hl, hw = length / 2 - post / 2, width / 2 - post / 2
    out = []
    for x in (-hl, hl):
        for z in (-hw, hw):
            out += _column(x, z, post, height, post, color)
    member = 0.15
    pipe_d = min(0.16, (width - 2 * post) / max(pipes, 1) * 0.6)
    for k in range(1, tiers + 1):
        y = (height - member - pipe_d) * k / tiers  # the tier's beams' underside
        for x in (-hl, hl):  # cross beams on the frames
            out += _beam((x, y, 0.0), width, member, member, color, along_z=True, role="rack")
        for z in (-hw, hw):
            out += _beam((0.0, y, z), length - 2 * post, member * 0.8, member * 0.8, color,
                         role="rack")  # fmt: skip
        for i in range(pipes):
            z = -hw + post / 2 + (2 * hw - post) * (i + 0.5) / pipes
            out.append(_cyl_x((0.0, y + member + pipe_d / 2, z), pipe_d, length, PIPE, "metal",
                              "pipe"))  # fmt: skip
    return out


def cabinet(cfg: Any, size: Vec3, color: str) -> list[Part]:
    """A floor-standing cabinet on a plinth, its doors on the +z face."""
    w, h, d = size
    plinth = min(0.1, h / 10)
    out = [_box((0.0, plinth / 2, 0.0), (w, plinth, d * 0.95), DARK, "dark", "plinth"),
           _box((0.0, plinth + (h - plinth) / 2, -0.015), (w, h - plinth, d - 0.03), color,
                "paint", "cabinet")]  # fmt: skip
    face = d / 2 - 0.03  # the doors' face; the handles stand proud of it inside the size
    doors = 2 if w > 0.7 else 1
    handle_y = plinth + (h - plinth) * 0.55
    if doors == 2:
        out.append(_box((0.0, plinth + (h - plinth) / 2, face + 0.002),
                        (0.01, h - plinth - 0.08, 0.004), DARK, "dark", "door"))  # fmt: skip
        xs = (-0.04, 0.04)
    else:
        xs = (w / 2 - 0.08,)
    for x in xs:
        out.append(_box((x, handle_y, face + 0.012), (0.02, 0.14, 0.02), DARK, "dark", "door"))
    return out


def motor(cfg: Any, size: Vec3, color: str) -> list[Part]:
    """A foot-mounted motor along x: a body, a fan cowl at -x, a shaft at +x, a terminal box on
    top and its feet."""
    length, height, width = size
    foot = min(0.04, height * 0.12)
    box_h = height * 0.22
    dia = min(width, height - foot - box_h)
    cy = foot + dia / 2
    body = length * 0.68
    cowl = length * 0.14
    shaft = length * 0.12
    x0 = -length / 2
    return [
        _box((x0 + cowl + body / 2, foot / 2, 0.0), (body * 0.8, foot, width), DARK, "dark",
             "foot"),
        Part("cylinder", "paint", color, (x0 + cowl + body / 2, cy, 0.0), (dia, body, dia),
             (0.0, 0.0, math.pi / 2), "motor"),
        Part("cylinder", "paint", color, (x0 + cowl / 2, cy, 0.0), (dia * 0.92, cowl, dia * 0.92),
             (0.0, 0.0, math.pi / 2), "motor"),
        _cyl_x((x0 + cowl + body + shaft / 2, cy, 0.0), dia * 0.18, shaft, PIPE, "metal", "shaft"),
        _box((x0 + cowl + body * 0.5, foot + dia + box_h / 2, 0.0),
             (body * 0.3, box_h, dia * 0.55), color, "paint", "terminal box"),
    ]  # fmt: skip


def building(cfg: Any, size: Vec3, color: str) -> list[Part]:
    """A building's frame on its outline: columns at most ``bay_m`` apart along every side, a
    beam along the top of each side, a roof beam across at every long-side column, and with
    ``wall_m`` a clad wall that high between the columns."""
    length, height, width = size
    bay, wall_h = float(setting(cfg, "bay_m")), float(setting(cfg, "wall_m"))
    col = 0.3
    hl, hw = length / 2 - col / 2, width / 2 - col / 2
    xs, zs = _spaced(2 * hl, bay), _spaced(2 * hw, bay)
    out = []
    spots = {(x, z) for x in xs for z in (-hw, hw)} | {(x, z) for x in (-hl, hl) for z in zs}
    for x, z in sorted(spots):
        out += _column(x, z, col, height, col, color)
    depth = 0.4
    top = height - depth
    for z in (-hw, hw):
        out += _beam((0.0, top, z), 2 * hl, depth, 0.2, color, role="eaves")
    for x in (-hl, hl):
        out += _beam((x, top, 0.0), 2 * hw, depth, 0.2, color, along_z=True, role="eaves")
    for x in xs[1:-1]:
        out += _beam((x, top, 0.0), 2 * hw - col, depth * 0.85, 0.18, color, along_z=True,
                     role="roof")  # fmt: skip
    if wall_h > 0:
        thick = 0.12
        for a, z, along_z in ((xs, -hw, False), (xs, hw, False), (zs, -hl, True),
                              (zs, hl, True)):  # fmt: skip
            for s0, s1 in zip(a, a[1:], strict=False):
                span = s1 - s0 - col
                mid = (s0 + s1) / 2
                at = (z, 0.0, mid) if along_z else (mid, 0.0, z)
                sized = (thick, wall_h, span) if along_z else (span, wall_h, thick)
                out.append(_box((at[0], wall_h / 2, at[2]), sized, CLADDING_WALL, "cladding",
                                "wall"))  # fmt: skip
    return out


CLADDING_WALL = "#b0a58f"

_BUILDERS = {"column": column, "beam": beam, "platform": platform, "wall": wall,
             "pipe_rack": pipe_rack, "cabinet": cabinet, "motor": motor,
             "building": building}  # fmt: skip
