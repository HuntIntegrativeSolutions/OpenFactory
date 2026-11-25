"""Shared simulation world: the parts currently in the scene, and deterministic randomness.

Behavior spec
-------------
Parts are boxes with an id, a type name (from the emitter's ``parts`` list), a size, and a position.
The world caps the scene at :data:`MAX_PARTS` (PLAN §5, box_emitter); :meth:`World.spawn` returns
``None`` at the cap so an emitter simply skips that spawn. Part ids are sequential (``P000001``…) so
runs are reproducible. Removed parts are counted by name for scene statistics.

Part motion is not simulated here. The headless kinematic model (``core/kinematics.py``) or the
browser physics (PLAN 1.12, mirrored back to the core) updates :attr:`Part.position`,
:attr:`Part.carrier`, :attr:`Part.vy`, and :attr:`Part.v_flow`. Parts that fall out of the scene are
counted in :attr:`World.lost` by name.

Randomness: :meth:`World.rng` gives each component its own ``random.Random`` seeded from the scene
seed and the component id as a string, so results do not depend on ``PYTHONHASHSEED`` or on the
order components draw numbers.
"""

from __future__ import annotations

import math
import random
from collections import Counter
from dataclasses import dataclass, field
from typing import Any

MAX_PARTS = 200

Vec3 = tuple[float, float, float]


@dataclass
class Part:
    """A box in the scene. ``position`` is the box center in meters."""

    id: str
    name: str
    size: Vec3
    position: Vec3
    source: str = ""
    #: Id of the conveyor the part rests on, or None while it falls.
    carrier: str | None = None
    #: Vertical velocity in m/s (negative is down) while falling.
    vy: float = 0.0
    #: Speed in m/s along the carrier's flow axis (local +x) while carried.
    v_flow: float = 0.0
    #: The tick that spawned the part (``LoadedScene.tick`` after it), and where it was then: a
    #: part does not move in its spawn tick, so the viewer can add it at this pose before stepping
    #: tick ``spawn_tick + 1``, as the core does (PLAN 2.0a).
    spawn_tick: int = 0
    spawn_position: Vec3 | None = None
    #: Id of the gripper holding the part (``pick_and_place``), or None.
    held_by: str | None = None
    #: Color from the emitter's part spec (seen by a ``color_sensor``), or None: plain cardboard.
    color: str | None = None
    #: Mass in kg from the emitter's part spec (PLAN 5.10, what a ``scale`` weighs); default 1.
    mass_kg: float = 1.0
    #: The code printed on it (PLAN 5.10, what a ``code_reader`` reads), or None: no code.
    code: int | None = None
    #: Turn about +y in degrees, gained on a turning deck (PLAN 2.5b); 0 for a part that never
    #: rode one. Collision and sensing use :attr:`footprint`, this rounded to 90 degrees.
    yaw: float = 0.0

    def __post_init__(self) -> None:
        if self.spawn_position is None:
            self.spawn_position = self.position

    @property
    def bottom(self) -> float:
        return self.position[1] - self.size[1] / 2

    @property
    def footprint(self) -> Vec3:
        """The box's world-axis size: ``size`` with x and z swapped when the part's yaw, rounded
        to the nearest 90 degrees, is an odd number of quarter turns (PLAN 2.5b). Exact once a
        deck has stopped turning; while it turns, the nearer quarter."""
        if self.yaw == 0.0:  # every part that never rode a turning deck (PLAN 2.9, tick cost)
            return self.size
        sx, sy, sz = self.size
        return (sz, sy, sx) if round(self.yaw / 90.0) % 2 else (sx, sy, sz)

    def aabb(self) -> tuple[Vec3, Vec3]:
        """Axis-aligned bounds (min corner, max corner), of :attr:`footprint`."""
        half = tuple(s / 2 for s in self.footprint)
        lo = (self.position[0] - half[0], self.position[1] - half[1], self.position[2] - half[2])
        hi = (self.position[0] + half[0], self.position[1] + half[1], self.position[2] + half[2])
        return lo, hi


def reduced_yaw(yaw: float, size: Vec3) -> float:
    """``yaw`` folded by the box's own symmetry, in (-period / 2, period / 2]: a box looks the
    same turned 180 degrees, and a square-footprint box turned 90. Rounded to 1e-9 degrees, so
    a whole number of periods is exactly 0."""
    period = 90.0 if abs(size[0] - size[2]) <= 1e-12 else 180.0
    r = round(math.fmod(yaw, period), 9)
    if r > period / 2:
        r -= period
    elif r <= -period / 2:
        r += period
    return 0.0 if abs(r) < 1e-9 else r


@dataclass(frozen=True)
class Removal:
    """One part a remover took (PLAN 2.11 checks and statistics)."""

    tick: int
    part_id: str
    name: str
    spawn_tick: int
    by: str


@dataclass
class World:
    seed: int = 0
    #: The scene's ambient temperature, °C (ADR-0007 decision 18; the loader sets it).
    ambient_c: float = 20.0
    parts: dict[str, Part] = field(default_factory=dict)
    spawned: int = 0
    removed: Counter[str] = field(default_factory=Counter)
    lost: Counter[str] = field(default_factory=Counter)
    #: The tick being computed (``LoadedScene.step`` sets it), stamped on spawned parts.
    tick: int = 0
    #: The scene's conveyor components (set by the loader), for sensors that see belt surfaces.
    conveyors: list[Any] = field(default_factory=list)
    #: Every part a remover took, in order (PLAN 2.11).
    removals: list[Removal] = field(default_factory=list)
    #: Every part that fell out of the scene, in order (``by`` empty; PLAN 5.14g's subject).
    losses: list[Removal] = field(default_factory=list)

    def rng(self, component_id: str) -> random.Random:
        """A deterministic random generator owned by one component."""
        return random.Random(f"{self.seed}:{component_id}")

    def spawn(
        self,
        name: str,
        size: Vec3,
        position: Vec3,
        source: str = "",
        color: str | None = None,
        mass_kg: float = 1.0,
        code: int | None = None,
    ) -> Part | None:
        """Add a part, or return None if the scene already holds :data:`MAX_PARTS`."""
        if len(self.parts) >= MAX_PARTS:
            return None
        self.spawned += 1
        part = Part(
            f"P{self.spawned:06d}", name, size, position, source, spawn_tick=self.tick,
            color=color, mass_kg=mass_kg, code=code,
        )  # fmt: skip
        self.parts[part.id] = part
        return part

    def remove(self, part_id: str, by: str = "") -> Part:
        """Remove a part (part remover ``by`` took it), count it by name, and log it."""
        part = self.parts.pop(part_id)
        self.removed[part.name] += 1
        self.removals.append(Removal(self.tick, part.id, part.name, part.spawn_tick, by))
        return part

    def lose(self, part_id: str) -> Part:
        """Remove a part that fell out of the scene and count it by name."""
        part = self.parts.pop(part_id)
        self.lost[part.name] += 1
        self.losses.append(Removal(self.tick, part.id, part.name, part.spawn_tick, ""))
        return part
