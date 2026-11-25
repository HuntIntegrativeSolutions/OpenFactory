"""Headless kinematic part model (PLAN 1.5): part motion without a browser or Rapier.

Behavior spec
-------------
Each part is either *carried* by a conveyor (:attr:`Part.carrier`) or *falling*.

- **Carried:** the part moves along its conveyor's local +x, resting on the belt top. Its speed
  (:attr:`Part.v_flow`) follows the conveyor's current ``surface_speed``, but friction limits how
  fast: the speed changes by at most ``friction × 9.81 m/s² × dt`` per step (scene
  ``scene.friction``, default 0.8; a ``roller_conveyor`` may set its own ``friction`` for parts on
  it), speeding up and slowing down alike. A part at rest on a running
  belt therefore slips for ``v / (μ·g)`` seconds (64 ms at 0.5 m/s and μ = 0.8) before it moves with
  the belt, as in the viewer's Rapier physics (a dropped part gets a head start from its landing
  impact, below). The speed is updated before the position (semi-implicit Euler, like Rapier). When
  its center passes the discharge end (local x > length) it either hands off to the conveyor that
  end feeds (scene ``connections``), landing on the downstream infeed with the overshoot carried
  over, its speed kept, its lateral offset kept (clamped to the belt width), and its height snapped
  to the new belt top, or, with no connection, it leaves the belt and starts to fall. A collinear
  chain therefore hands off with no jump in position, and a connection bridges any gap, step, or
  turn like a transfer plate. A part whose center ends up off either end or beyond either belt edge
  (local |z| > width / 2) also starts to fall.
  While a part straddles a connection seam it rests on both belts in proportion to its overlap,
  and each belt pulls it toward that belt's speed with up to its share of μ·g (Coulomb friction;
  a belt already at the part's speed holds it statically up to its share). So a part crossing onto
  a faster belt speeds up only as more of it rests there, as in Rapier, instead of jumping to the
  full μ·g ramp when its center crosses. On a single belt this is exactly the ramp above.
- **Queued (PLAN 2.0):** a carried part never moves into the part ahead of it. Each step, leaders
  move before followers (downstream belts first, then the part furthest along each belt), and a
  part's advance is limited so its front face stops at the back face of the nearest carried part
  ahead that overlaps it across the flow (local z) and in height, on its own belt or, past its
  discharge end, on the belt it feeds. A blocked part's speed becomes the advance it actually
  made, so it re-accelerates from there when the way clears. Parts therefore accumulate nose to
  tail behind a stopped belt and release in order; side-by-side parts do not block each other.
- **Reversed (PLAN 2.5b):** a ``bidirectional`` belt or roller conveyor running in reverse has
  a negative surface speed, and its parts move toward the infeed end under the same friction
  ramp. The queueing check runs backward: a part stops with its back face on the front face of
  the nearest part behind it (on its own belt or, before its infeed end, on the conveyor feeding
  it), and a raised stopper blade stops a part wholly past the blade line with its back face on
  the line. A part whose centre passes the infeed end hands back to the conveyor that feeds this
  one through an active connection, landing that far before the feeder's discharge end (the
  feeder whose discharge end is nearest, at a merge); with no feeder it leaves the belt and
  falls; with feeders but none active (a turned or out-of-level deck) it waits at the infeed
  end. Each step, belts running forward move their parts first (downstream belts first, the
  part furthest along first), then reversing belts (upstream belts first, the part nearest the
  infeed end first).
- **Stopped (PLAN 2.5):** a ``stopper`` blade on a belt (its origin on that belt's surface) is a
  hard stop in the same check while it is above fully lowered: a part whose front face has not
  passed the blade line stops with its front face on the blade (lateral overlap required), and the
  parts behind queue on it. A part already over or past the line when the blade rises passes.
- **Turntables (PLAN 2.5):** a ``turntable`` deck is a conveyor whose frame turns with it
  (:meth:`Turntable.frame`). Each step, before anything moves, every part the deck carries is
  turned about the deck centre by the angle the deck turned since the last step, and its yaw by
  the same angle (PLAN 2.5b); collision and sensing use its box rounded to the nearest 90
  degrees (``Part.footprint``), which is exact once the deck stops. Connections from or to a
  deck are *active* only while the two conveyors' headings agree within ``ALIGN_DEG``; other
  connections are always active. A part
  reaching the discharge end of a conveyor that has connections but no active one waits there
  (its front face stops at the end), as a box held against a turned deck's side would.
- **Lifts (PLAN 2.5b):** a ``lift`` deck is a conveyor whose frame moves up and down with it
  (:meth:`Lift.frame`). Each step, before anything moves, every part the deck carries is moved
  up or down by the height the deck moved since the last step. Connections from or to a deck are
  active only while the two belt tops are level within ``LEVEL_M``, so a deck fed at the bottom
  hands parts on at the top; a part waits at the end of a conveyor whose connections are all out
  of level, as at a turned deck. A part sticking out over the deck's end when it starts to move
  moves with the deck (the PLC is expected to wait for ``at_top``/``at_bottom``).
- **Inclines (PLAN 5.10):** a ``belt_conveyor`` with ``incline_deg`` slopes along its flow: its
  ``length`` is along the belt, so its discharge end is ``length·sin θ`` above its infeed. A part
  on it moves along the slope at the belt's speed and rises with it, held upright, its centre half
  its height above the belt there; it lands on the slope where it falls onto it, and hands off at
  either end as on a level belt. Friction is not reduced by the slope and a part never slides
  back: lint W224 warns of a slope steeper than the friction holds (``tan θ > μ``). Queueing uses
  each part's level extent along the flow. The viewer places parts on an incline at the core's
  position (:meth:`follows_core`), and parts on belts joined through a bend (a ``curve``'s
  segments, whose headings differ at a joint) too.
- **Diverted (PLAN 2.5):** a ``diverter_arm`` is a frictionless fence for the parts carried by
  the belt its pivot stands on (within 0.1 m of its edge) and by belts level with it, such as a
  side conveyor under the arm's tip. After the parts move, a part that
  overlaps the arm's segment in height, lies on the side the arm swings toward (ahead of the arm),
  and pokes through it is moved back out along the arm's normal. A part carried into an extended
  arm therefore slides along it, and a swinging arm sweeps what it reaches; a part whose centre
  ends up past the belt edge falls (onto the side conveyor). A retracting arm does not pull parts.
  Parts the arm touches after the step (within :data:`ARM_CONTACT_M`) are :attr:`guided`, and
  :meth:`follows_core` is true for them, so the viewer places them at the core's position.
- **Held (PLAN 2.5):** a part a ``pick_and_place`` gripper holds (:attr:`Part.held_by`) is not
  carried, fenced, or falling here; the gripper moves it. Released, it falls as below.
- **Falling:** gravity (9.81 m/s², semi-implicit Euler). A falling part lands on the highest
  conveyor whose belt top it crosses during the step and whose footprint (0 ≤ local x ≤ length,
  |local z| ≤ width / 2) holds the part's center. Landing is an impact: the normal impulse that
  stops the fall (m·|vy|) lets friction set the along-belt speed to the belt's, limited to ±μ·|vy|,
  at once (as Rapier's contact solver does), so a box dropped 0.1 m onto a 0.5 m/s belt at μ 0.8
  lands moving with it; any remainder follows the μ·g ramp. Falling parts have no horizontal motion.
  A part spawned exactly at rest on a belt lands in its first step. A part that falls more than 2 m
  below the lowest belt top is removed from the world and counted in :attr:`World.lost`.

- **Pushed:** a pusher's plate (``plate_width`` × ``plate_height``, its face at local
  z = :attr:`Pusher.position`) moves parts along its local +z. Each step, if the plate advanced
  from z0 to z1 since the last step, every part whose footprint overlaps the plate (local x and y
  ranges) and that lies at least partly ahead of the old face (part back face < z1 and front face
  > z0) is displaced along +z so its back face sits on the new face. A plate reaching a part
  mid-step therefore pushes it only by the remaining travel. Retracting plates do not pull parts.
  A part pushed until its center is past a belt edge falls as above, and lands on whatever belt is
  below (in the shipped sorter, the divert lane alongside).

Tick order (:meth:`openfactory.core.loader.LoadedScene.step`): the kinematic model pushes and moves
parts first, then components step in scene order. Photo eyes and removers therefore see this tick's
part positions, while parts move at the belt speed the conveyors reached, and are pushed by the
plate travel the pushers made, on the previous tick.

Limits (deliberate, for a deterministic CI model): slip is modeled only as the μ·g acceleration cap
plus the μ·|vy| grab on landing (no tipping, no bounce, no soft-contact spreading of the impact as
in Rapier), part-to-part contact only along the flow axis (no stacking, no sideways shoving, no line
pressure: a queue on a running belt never pushes the part it waits behind, and a part reaching a
stopped downstream belt crosses until its center is on it, whereas in Rapier the queue's pressure
can shove the leader and the stopped belt's friction brakes a part as soon as its nose overhangs;
PLAN 2.0 note), part boxes are square to the world axes in quarter turns (a turned long part's
box swaps length and width once its yaw passes 45 degrees), falling parts drop
straight down, and a pusher only pushes along its own axis: a part conveyed sideways into an
extended plate passes through it.
"""

from __future__ import annotations

import math
from bisect import bisect_left, insort
from collections.abc import Iterable
from typing import TYPE_CHECKING

from openfactory.core.geometry import rotate_y, to_local, to_world
from openfactory.core.schema import CARRIER_TYPES, LIFTING_TYPES, TURNING_TYPES, Connection
from openfactory.core.sizing import ON_BELT_M
from openfactory.core.world import Part, World

if TYPE_CHECKING:
    from openfactory.core.component import Component

GRAVITY = 9.81
#: Two conveyor headings closer than this are aligned, so a connection between them is active.
ALIGN_DEG = 1.0
#: Two belt tops closer than this are level, so a connection to or from a lift is active, meters.
LEVEL_M = 0.001
#: A diverter arm acts on the belt its pivot stands on, or one this far beside (its edge), meters.
BESIDE_BELT_M = 0.1
ARM_CLEARANCE_M = 0.005  # diverter_arm.CLEARANCE_M: the arm's bottom above the belt
#: A part this close to an arm's face (or through it) is in contact and guided by it, meters.
ARM_CONTACT_M = 1e-4
FALL_LIMIT_M = 2.0
DEFAULT_FRICTION = 0.8
_EPS = 1e-9
#: Slack on the queueing search's stopping test, far above float rounding and far below any
#: real gap, so stopping early never skips a box a full scan would have found nearer.
_PRUNE_MARGIN = 1e-6
#: A carried part's box in its belt's frame: (x, z, half_x, half_z, y, height).
Box = tuple[float, float, float, float, float, float]


class KinematicModel:
    """Moves the world's parts along conveyors and under gravity."""

    def __init__(
        self,
        world: World,
        components: Iterable[Component],
        connections: Iterable[Connection],
        friction: float = DEFAULT_FRICTION,
    ) -> None:
        self.world = world
        #: Largest change in a carried part's speed per second (μ·g), m/s².
        self.max_accel = friction * GRAVITY
        self.carriers: dict[str, Component] = {
            c.id: c for c in components if c.type in CARRIER_TYPES
        }
        #: μ·g for parts on each conveyor (a roller conveyor may override the scene friction).
        self.accel: dict[str, float] = {
            cid: (getattr(c.config, "friction", None) or friction) * GRAVITY
            for cid, c in self.carriers.items()
        }
        #: Every connection: conveyor -> the conveyors it may feed (several only for a turntable).
        self.links: dict[str, list[str]] = {}
        for conn in connections:
            self.links.setdefault(conn.from_, []).append(conn.to)
        #: Belts joined to another through a bend (PLAN 5.10, a curve's segments): headings more
        #: than ALIGN_DEG apart, neither a deck. The viewer places their parts at the core's.
        self.bends: set[str] = set()
        for up, tos in self.links.items():
            for to in tos:
                a, b = self.carriers.get(up), self.carriers.get(to)
                if a is None or b is None or {a.type, b.type} & (TURNING_TYPES | LIFTING_TYPES):
                    continue
                turn = (a.config.rotation_deg - b.config.rotation_deg + 180.0) % 360.0 - 180.0
                if abs(turn) > ALIGN_DEG:
                    self.bends.update((up, to))
        self.turntables: list[Component] = [
            c for c in self.carriers.values() if c.type in TURNING_TYPES
        ]
        #: Deck heading each turntable had when its parts were last turned with it.
        self._heading_seen: dict[str, float] = {c.id: c.heading for c in self.turntables}  # type: ignore[attr-defined]
        self.lifts: list[Component] = [c for c in self.carriers.values() if c.type in LIFTING_TYPES]
        #: Deck height each lift had when its parts were last moved with it.
        self._height_seen: dict[str, float] = {c.id: c.height for c in self.lifts}  # type: ignore[attr-defined]
        self._refresh()
        self._boxes: dict[str, dict[str, Box]] = {}
        #: Per belt, ``(x, part id)`` of every box in ``_boxes``, sorted by x (PLAN 2.9): the
        #: queueing check walks forward from a part and stops once nothing further can be nearer.
        self._order: dict[str, list[tuple[float, str]]] = {}
        #: Per belt, an upper bound on any box's half length along the flow this tick.
        self._max_half: dict[str, float] = {}
        tops = [c.config.position[1] for c in self.carriers.values()]  # a lift's bottom
        self.lost_below = (min(tops) if tops else 0.0) - FALL_LIMIT_M
        self.pushers: list[Component] = [c for c in components if c.type == "pusher"]
        #: Plate position (m out from retracted) each pusher had when parts were last pushed.
        self._plate_seen: dict[str, float] = {c.id: self._plate(c) for c in self.pushers}
        #: Parts in contact with a diverter arm after the last step (the core places them, §3.3).
        self.guided: set[str] = set()
        #: Diverter arms and the belt each one's pivot stands on.
        self.arms: list[tuple[Component, str]] = []
        for arm in (c for c in components if c.type == "diverter_arm"):
            pivot = arm.config.position
            for belt in self.carriers.values():
                x, _, z = self._local(belt, pivot)
                on = -_EPS <= x <= belt.config.length + _EPS
                if (
                    on
                    and abs(z) <= belt.config.width / 2 + BESIDE_BELT_M
                    and abs(self._top(belt) - pivot[1]) <= ON_BELT_M
                ):
                    self.arms.append((arm, belt.id))
                    break
        #: Stopper blades by the belt they stand on: (stopper, local x, local z, half width).
        self._stops: dict[str, list[tuple[Component, float, float, float]]] = {}
        for stopper in (c for c in components if c.type == "stopper"):
            origin = stopper.config.position
            for belt in self.carriers.values():
                if abs(self._top(belt) - origin[1]) <= ON_BELT_M and self._holds(belt, origin):
                    sx, _, sz = self._local(belt, origin)
                    self._stops.setdefault(belt.id, []).append(
                        (stopper, sx, sz, stopper.config.width / 2)
                    )
                    break

    def _refresh(self) -> None:
        """Per-step conveyor geometry: the active connection of each conveyor (aligned decks),
        each belt's rank from the end of its chain, and its axes for part extents."""
        #: Active connections this step: conveyor -> the conveyor its discharge feeds.
        self.downstream: dict[str, str] = {}
        for up, tos in self.links.items():
            for to in tos:
                if self._aligned(up, to):
                    self.downstream[up] = to
                    break
        #: Belts from the end of a chain: 0 feeds nothing, 1 feeds a 0, ... (loops capped).
        self._rank: dict[str, int] = {c: self._chain_rank(c) for c in self.carriers}
        #: |cos|, |sin| of each belt's current heading, for part extents along and across its flow.
        self._axes: dict[str, tuple[float, float]] = {}
        for cid, c in self.carriers.items():
            r = math.radians(self._frame(c)[1])
            self._axes[cid] = (abs(math.cos(r)), abs(math.sin(r)))

    def _aligned(self, up: str, down: str) -> bool:
        a, b = self.carriers[up], self.carriers[down]
        lifting = a.type in LIFTING_TYPES or b.type in LIFTING_TYPES
        if lifting and abs(self._top(a) - self._top(b)) > LEVEL_M:
            return False  # a lift's deck is above or below the other belt
        if a.type not in TURNING_TYPES and b.type not in TURNING_TYPES:
            return True
        diff = (self._frame(a)[1] - self._frame(b)[1] + 180.0) % 360.0 - 180.0
        return abs(diff) <= ALIGN_DEG

    def _chain_rank(self, carrier_id: str) -> int:
        rank, seen = 0, {carrier_id}
        while carrier_id in self.downstream:
            carrier_id = self.downstream[carrier_id]
            if carrier_id in seen:  # recirculation loop: no true end, keep scene order
                break
            seen.add(carrier_id)
            rank += 1
        return rank

    # -- geometry helpers ------------------------------------------------------------------------

    @classmethod
    def _top(cls, carrier: Component) -> float:
        """Belt top height now (a lift's deck moves); an incline's at its infeed end."""
        return cls._frame(carrier)[0][1]

    @staticmethod
    def _slope(carrier: Component) -> tuple[float, float] | None:
        """``(cos, sin)`` of a belt's ``incline_deg`` (PLAN 5.10), or None for a level belt."""
        incline = getattr(carrier.config, "incline_deg", 0.0)
        if not incline:
            return None
        r = math.radians(incline)
        return math.cos(r), math.sin(r)

    @classmethod
    def _top_at(cls, carrier: Component, point: tuple[float, float, float]) -> float:
        """Belt top height under ``point``: :meth:`_top`, or on an incline its height there."""
        slope = cls._slope(carrier)
        if slope is None:
            return cls._top(carrier)
        x = cls._local(carrier, point)[0]
        return cls._top(carrier) + x * slope[1]

    @staticmethod
    def _frame(carrier: Component) -> tuple[tuple[float, float, float], float]:
        """``(origin, rotation_deg)`` of a conveyor's belt frame: origin at the infeed end, flow
        along local +x. A turntable's deck frame turns with the deck."""
        frame = getattr(carrier, "frame", None)
        if frame is not None:
            return frame()  # type: ignore[no-any-return]
        return carrier.config.position, carrier.config.rotation_deg

    @classmethod
    def _local(
        cls, carrier: Component, point: tuple[float, float, float]
    ) -> tuple[float, float, float]:
        """A point in a belt's frame: x along the belt (along its slope, on an incline), y
        above its top there, z across it."""
        origin, rotation = cls._frame(carrier)
        local = to_local(origin, rotation, point)
        slope = cls._slope(carrier)
        if slope is None:
            return local
        x = local[0] / slope[0]
        return (x, local[1] - x * slope[1], local[2])

    @classmethod
    def _world(
        cls, carrier: Component, local: tuple[float, float, float]
    ) -> tuple[float, float, float]:
        origin, rotation = cls._frame(carrier)
        slope = cls._slope(carrier)
        if slope is not None:  # PLAN 5.10: x along the slope; parts stay upright, y is vertical
            x, y, z = local
            local = (x * slope[0], y + x * slope[1], z)
        return to_world(origin, rotation, local)

    @staticmethod
    def _plate(pusher: Component) -> float:
        """Plate travel in meters (0 = retracted); 0 for a stand-in without one (test stubs)."""
        return float(getattr(pusher, "position", 0.0))

    def _holds(self, carrier: Component, point: tuple[float, float, float]) -> bool:
        x, _, z = self._local(carrier, point)
        cfg = carrier.config
        return -_EPS <= x <= cfg.length + _EPS and abs(z) <= cfg.width / 2 + _EPS

    # -- stepping --------------------------------------------------------------------------------

    def step(self, dt: float) -> None:
        for deck in self.turntables:
            self._turn(deck)
        for deck in self.lifts:
            self._lift(deck)
        self._refresh()
        for pusher in self.pushers:
            self._push(pusher)
        parts = list(self.world.parts.values())
        # a part leaving a belt falls next tick; a gripper moves the parts it holds
        falling = [p for p in parts if p.carrier is None and p.held_by is None]
        # Each carried part's belt-local box, computed once per tick and updated as it moves, so
        # the queueing check (_room_ahead) is plain arithmetic: belt -> part id -> box.
        self._boxes = {c: {} for c in self.carriers}
        self._order = {c: [] for c in self.carriers}
        self._max_half = dict.fromkeys(self.carriers, 0.0)
        for part in parts:
            if part.carrier is not None:
                self._record(part)

        # Leaders move before the parts behind them (PLAN 2.0): downstream belts first, then
        # the part furthest along each belt, so a follower is limited by where its leader is now.
        # Reversing belts (PLAN 2.5b) lead from the other end: upstream belts first, then the
        # part nearest the infeed end. On scenes with no reversing belt the order is unchanged.
        def order(p: Part) -> tuple[int, int, float]:
            x = self._boxes[p.carrier][p.id][0]  # type: ignore[index]
            if self.carriers[p.carrier].surface_speed < 0:  # type: ignore[index,attr-defined]
                return (1, -self._rank[p.carrier], x)  # type: ignore[index]
            return (0, self._rank[p.carrier], -x)  # type: ignore[index]

        def forward(p: Part) -> tuple[int, float]:
            return (self._rank[p.carrier], -self._boxes[p.carrier][p.id][0])  # type: ignore[index]

        reversing = any(c.surface_speed < 0 for c in self.carriers.values())  # type: ignore[attr-defined]
        carried = sorted(
            (p for p in parts if p.carrier is not None), key=order if reversing else forward
        )
        for part in carried:
            before = part.carrier
            box = self._convey(part, dt)
            self._forget(before, part.id)  # type: ignore[arg-type]
            if part.carrier is not None:
                # its new box, on whichever belt now carries it; on the same belt its
                # half-extents are unchanged (only the deck turn, before this, changes yaw)
                self._record(part, box[2:4] if part.carrier == before else None)
        self.guided = set()
        for arm, belt_id in self.arms:
            self._fence(arm, belt_id)
        for part in falling:
            self._fall(part, dt)

    def _convey(self, part: Part, dt: float) -> Box:
        """Move one carried part; returns its box as it was before the move."""
        carrier = self.carriers[part.carrier]  # type: ignore[index]
        cfg = carrier.config
        # The part's belt-local box, cached by _record this tick: the part has not moved since,
        # so these are the numbers _local and _extent would give (PLAN 2.9, tick cost).
        box = self._boxes[carrier.id][part.id]
        x, z, half_x, half_z = box[0], box[1], box[2], box[3]
        part.v_flow = self._friction_speed(part.v_flow, self._supports(carrier, x, half_x), dt)
        if part.v_flow > 0:
            room = self._room_ahead(part, carrier, x, z, half_x, half_z)
            if x + part.v_flow * dt > room:  # queued: stop at the back face of the part ahead
                advance = max(0.0, room - x)
                part.v_flow = advance / dt
        elif part.v_flow < 0:  # reversing (PLAN 2.5b)
            floor = self._room_behind(part, carrier, x, z, half_x, half_z)
            if x + part.v_flow * dt < floor:  # stop at the front face of the part behind
                part.v_flow = min(0.0, floor - x) / dt
        x += part.v_flow * dt
        rest_y = part.size[1] / 2  # part center height above the belt top
        if x > cfg.length + _EPS and carrier.id in self.downstream:
            nxt = self.carriers[self.downstream[carrier.id]]
            half_w = nxt.config.width / 2
            lateral = min(max(z, -half_w), half_w)
            part.position = self._world(nxt, (x - cfg.length, rest_y, lateral))
            part.carrier = nxt.id
            return box
        if x < -_EPS and part.v_flow < 0:
            feeder = self._feeder_for(carrier, self._world(carrier, (x, rest_y, z)))
            if feeder is not None:  # hands back to the conveyor feeding this one
                half_w = feeder.config.width / 2
                lateral = min(max(z, -half_w), half_w)
                part.position = self._world(feeder, (feeder.config.length + x, rest_y, lateral))
                part.carrier = feeder.id
                return box
        part.position = self._world(carrier, (x, rest_y, z))
        if not self._holds(carrier, part.position):
            part.carrier = None  # off the end or the side: falls from here
            part.vy = 0.0
            part.v_flow = 0.0
        return box

    def _supports(
        self, carrier: Component, x: float, half: float
    ) -> list[tuple[float, float, float]]:
        """``(belt speed, share of the part's footprint, μ·g)`` for each belt under a part at
        local ``x`` with half length ``half`` along the flow. A part straddling a connection seam
        rests on both belts, in proportion to its overlap."""
        own = (carrier.surface_speed, self.accel[carrier.id])  # type: ignore[attr-defined]
        length = carrier.config.length
        if carrier.id in self.downstream and x + half > length:  # nose onto the next belt
            share = min(1.0, (x + half - length) / (2 * half))
            nxt = self.carriers[self.downstream[carrier.id]]
            return [
                (own[0], 1.0 - share, own[1]),
                (nxt.surface_speed, share, self.accel[nxt.id]),  # type: ignore[attr-defined]
            ]
        if x - half < 0:  # tail still on a belt feeding this one
            feeders = [self.carriers[u] for u, d in self.downstream.items() if d == carrier.id]
            if feeders:
                share = min(1.0, (half - x) / (2 * half))
                up = feeders[0]
                return [
                    (own[0], 1.0 - share, own[1]),
                    (up.surface_speed, share, self.accel[up.id]),  # type: ignore[attr-defined]
                ]
        return [(own[0], 1.0, own[1])]

    def _friction_speed(
        self, v: float, supports: list[tuple[float, float, float]], dt: float
    ) -> float:
        """New along-belt speed under Coulomb friction from each supporting belt.

        Each belt pulls toward its own speed with up to share × its μ·g. A belt already moving at
        the part's speed holds it with static friction, up to its share, against the others. The
        speed never passes a belt speed within one step (it stops there and static friction decides
        the next step). On one belt this is the plain μ·g ramp toward that belt's speed.
        """
        a, held = 0.0, 0.0
        for speed, share, accel in supports:
            if abs(speed - v) <= _EPS:
                held += share * accel
            else:
                a += math.copysign(share * accel, speed - v)
        if abs(a) <= held + _EPS:
            return v
        a -= math.copysign(held, a)
        new = v + a * dt
        crossed = [sp for sp, _, _ in supports if min(v, new) - _EPS <= sp <= max(v, new) + _EPS]
        return min(crossed, key=lambda sp: abs(sp - v)) if crossed else new

    def _extent(self, part: Part, carrier: Component) -> tuple[float, float]:
        """Half-extents of a part's world-axis box along a carrier's flow (x) and across it (z)."""
        c, s = self._axes[carrier.id]
        sx, _, sz = part.footprint
        return (c * sx + s * sz) / 2, (s * sx + c * sz) / 2

    def _record(self, part: Part, halves: tuple[float, float] | None = None) -> None:
        """Cache a carried part's box in its belt's frame: (x, z, half_x, half_z, y, height).
        ``halves`` are its half-extents on this belt when already known."""
        carrier = self.carriers[part.carrier]  # type: ignore[index]
        x, _, z = self._local(carrier, part.position)
        half_x, half_z = halves if halves is not None else self._extent(part, carrier)
        self._boxes[carrier.id][part.id] = (x, z, half_x, half_z, part.position[1], part.size[1])
        insort(self._order[carrier.id], (x, part.id))
        if half_x > self._max_half[carrier.id]:
            self._max_half[carrier.id] = half_x

    def _forget(self, belt_id: str, part_id: str) -> None:
        """Drop a part's box from its belt (it is about to move, or has left the belt)."""
        box = self._boxes[belt_id].pop(part_id, None)
        if box is not None:
            order = self._order[belt_id]
            del order[bisect_left(order, (box[0], part_id))]

    def _room_ahead(
        self, part: Part, carrier: Component, x: float, z: float, half_x: float, half_z: float
    ) -> float:
        """Largest local x the part's center may reach this step without overlapping a carried
        part ahead of it, on its own belt or on the belt it feeds (mapped past this belt's end).
        ``half_x``/``half_z`` are its half-extents along and across the flow."""
        y, height = part.position[1], part.size[1]
        room = math.inf
        frames = [(carrier.id, 0.0)]
        if carrier.id in self.downstream:
            frames.append((self.downstream[carrier.id], carrier.config.length))
        elif carrier.id in self.links:  # connected, but no connection lines up: wait at the end
            room = min(room, carrier.config.length - half_x)
        for belt_id, offset in frames:
            boxes, order = self._boxes[belt_id], self._order[belt_id]
            reach = self._max_half[belt_id] + half_x  # no box ahead can be nearer than ox - reach
            # Walk forward from the part (order is sorted by x): the same candidates, tests and
            # min as a scan of every box, stopping once no box further along could lower room.
            for i in range(bisect_left(order, (x - offset,)), len(order)):
                ox, pid = order[i]
                if ox + offset - reach >= room + _PRUNE_MARGIN:
                    break
                _, oz, o_half_x, o_half_z, oy, oh = boxes[pid]
                if pid == part.id or abs(oy - y) >= (oh + height) / 2:
                    continue  # itself, or above or below: no contact
                ox += offset
                if ox <= x or abs(oz - z) >= half_z + o_half_z - _EPS:
                    continue  # behind, or beside on the same or the next belt
                room = min(room, ox - o_half_x - half_x)
            for stopper, sx, sz, half_w in self._stops.get(belt_id, ()):
                sx += offset
                if not stopper.blocking or abs(sz - z) >= half_w + half_z - _EPS:  # type: ignore[attr-defined]
                    continue  # lowered, or beside the blade
                if x + half_x > sx + _EPS:
                    continue  # already over or past the blade line: it passes
                room = min(room, sx - half_x)
        return room

    def _feeders(self, carrier_id: str) -> list[str]:
        """Conveyors whose active connection feeds ``carrier_id`` (in scene order)."""
        return [up for up, down in self.downstream.items() if down == carrier_id]

    def _feeder_for(
        self, carrier: Component, point: tuple[float, float, float]
    ) -> Component | None:
        """The active feeder whose discharge end is nearest ``point`` (a part leaving
        ``carrier``'s infeed end in reverse), or None."""
        best, best_d = None, math.inf
        for up_id in self._feeders(carrier.id):
            up = self.carriers[up_id]
            ex, _, ez = self._world(up, (up.config.length, 0.0, 0.0))
            d = math.hypot(point[0] - ex, point[2] - ez)
            if d < best_d:
                best, best_d = up, d
        return best

    def _room_behind(
        self, part: Part, carrier: Component, x: float, z: float, half_x: float, half_z: float
    ) -> float:
        """Smallest local x the part's center may reach this step moving in reverse without
        overlapping a carried part behind it, on its own belt or on a conveyor feeding it
        (mapped before this belt's infeed end). The mirror of :meth:`_room_ahead`."""
        y, height = part.position[1], part.size[1]
        floor = -math.inf
        frames = [(carrier.id, 0.0)]
        feeders = self._feeders(carrier.id)
        frames += [(up, -self.carriers[up].config.length) for up in feeders]
        if not feeders and any(carrier.id in tos for tos in self.links.values()):
            floor = half_x  # fed only through connections out of line: wait at the infeed end
        for belt_id, offset in frames:
            boxes = self._boxes[belt_id]
            for pid, (ox, oz, o_half_x, o_half_z, oy, oh) in boxes.items():
                if pid == part.id or abs(oy - y) >= (oh + height) / 2:
                    continue
                ox += offset
                if ox >= x or abs(oz - z) >= half_z + o_half_z - _EPS:
                    continue  # ahead, or beside
                floor = max(floor, ox + o_half_x + half_x)
            for stopper, sx, sz, half_w in self._stops.get(belt_id, ()):
                sx += offset
                if not stopper.blocking or abs(sz - z) >= half_w + half_z - _EPS:  # type: ignore[attr-defined]
                    continue
                if x - half_x < sx - _EPS:
                    continue  # over or before the blade line: it passes
                floor = max(floor, sx + half_x)
        return floor

    def _fence(self, arm: Component, belt_id: str) -> None:
        """Move parts on the arm's belt that poke through the arm back out along its normal."""
        cfg = arm.config
        theta = math.radians(arm.angle)  # type: ignore[attr-defined]
        sign = 1.0 if cfg.swing_deg > 0 else -1.0
        # direction along the arm and its normal toward the side it swings to, in world xz
        d = rotate_y((math.cos(theta), 0.0, math.sin(theta)), cfg.rotation_deg)
        n = rotate_y((-sign * math.sin(theta), 0.0, sign * math.cos(theta)), cfg.rotation_deg)
        px, py, pz = cfg.position
        bottom, top = py + ARM_CLEARANCE_M, py + cfg.height
        level = self._top(self.carriers[belt_id])
        for part in self.world.parts.values():
            belt = self.carriers.get(part.carrier) if part.carrier else None
            if belt is None or abs(self._top(belt) - level) > ON_BELT_M:
                continue  # the arm reaches parts on its belt and on belts level with it
            x, y, z = part.position
            hx, hy, hz = (s / 2 for s in part.footprint)
            if y - hy >= top or y + hy <= bottom:
                continue  # above or below the arm
            # separating axes for a box against the arm's segment: world x and z, then the arm's
            # direction and normal
            tip_x, tip_z = px + d[0] * cfg.length, pz + d[2] * cfg.length
            if min(px, tip_x) >= x + hx or max(px, tip_x) <= x - hx:
                continue
            if min(pz, tip_z) >= z + hz or max(pz, tip_z) <= z - hz:
                continue
            rx, rz = x - px, z - pz
            along = d[0] * rx + d[2] * rz
            reach_d = abs(d[0]) * hx + abs(d[2]) * hz
            if along < -reach_d or along > cfg.length + reach_d:
                continue  # beyond either end of the arm
            ahead = n[0] * rx + n[2] * rz
            reach_n = abs(n[0]) * hx + abs(n[2]) * hz
            if ahead < 0 or ahead >= reach_n + ARM_CONTACT_M:
                continue  # behind the arm, or clear of it
            self.guided.add(part.id)
            if ahead >= reach_n:
                continue  # touching the arm's face, not through it
            push = reach_n - ahead
            part.position = (x + n[0] * push, y, z + n[2] * push)
            if not self._holds(belt, part.position):
                part.carrier = None  # slid off the belt edge: falls from here
                part.vy = 0.0
                part.v_flow = 0.0

    def _turn(self, deck: Component) -> None:
        """Turn the parts on a deck with it, about its centre, by its turn since the last step."""
        heading = deck.heading  # type: ignore[attr-defined]
        delta = heading - self._heading_seen[deck.id]
        self._heading_seen[deck.id] = heading
        if abs(delta) <= _EPS:
            return
        cx, _, cz = deck.config.position
        for part in self.world.parts.values():
            if part.carrier == deck.id:
                x, y, z = part.position
                dx, _, dz = rotate_y((x - cx, 0.0, z - cz), delta)
                part.position = (cx + dx, y, cz + dz)
                part.yaw += delta  # it turns with the deck, not only around it (PLAN 2.5b)

    def _lift(self, deck: Component) -> None:
        """Move the parts on a lift deck up or down by the height it moved since the last step."""
        height = deck.height  # type: ignore[attr-defined]
        delta = height - self._height_seen[deck.id]
        self._height_seen[deck.id] = height
        if abs(delta) <= _EPS:
            return
        for part in self.world.parts.values():
            if part.carrier == deck.id:
                x, y, z = part.position
                part.position = (x, y + delta, z)

    def deck_turn(self, deck_id: str) -> float:
        """How far a turntable deck had turned (degrees from 0) when its parts were last turned
        with it: the deck angle a carried part's yaw is measured against (PLAN 2.5b)."""
        deck = self.carriers[deck_id]
        return self._heading_seen[deck_id] - deck.config.rotation_deg

    def follows_core(self, part: Part) -> bool:
        """True while the viewer should place this part at the core's position instead of
        simulating it (PLAN §3.3): held by a gripper, in contact with a diverter arm, or on a
        turning or moving deck."""
        if part.held_by is not None or part.id in self.guided:
            return True
        deck = self.carriers.get(part.carrier) if part.carrier else None
        if deck is None:
            return False
        if deck.id in self.bends or self._slope(deck) is not None:  # PLAN 5.10: a curve's
            return True  # segments and an incline: the core places it
        return bool(getattr(deck, "turning", False) or getattr(deck, "moving", False))

    def velocity(self, part: Part) -> tuple[float, float, float]:
        """World velocity, m/s: along its belt's current heading while carried, else its fall."""
        carrier = self.carriers.get(part.carrier) if part.carrier else None
        if carrier is None:
            return (0.0, part.vy, 0.0)
        fx, _, fz = rotate_y((1.0, 0.0, 0.0), self._frame(carrier)[1])
        slope = self._slope(carrier)
        if slope is not None:  # PLAN 5.10: along the incline
            c, s = slope
            return (fx * c * part.v_flow, s * part.v_flow, fz * c * part.v_flow)
        return (fx * part.v_flow, 0.0, fz * part.v_flow)

    def _push(self, pusher: Component) -> None:
        """Displace parts ahead of the plate by the plate's advance since the last step."""
        z0 = self._plate_seen[pusher.id]
        z1 = self._plate(pusher)
        self._plate_seen[pusher.id] = z1
        if z1 <= z0 + _EPS:
            return
        cfg = pusher.config
        rot = cfg.rotation_deg
        # the plate's local axes in world coordinates, to project world-aligned part boxes onto
        axes = [rotate_y(axis, rot) for axis in ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))]
        for part in self.world.parts.values():
            lx, ly, lz = to_local(cfg.position, rot, part.position)
            size = part.footprint
            hx, hy, hz = (sum(abs(a[i]) * size[i] / 2 for i in range(3)) for a in axes)
            if abs(lx) >= cfg.plate_width / 2 + hx or abs(ly) >= cfg.plate_height / 2 + hy:
                continue  # beside, above, or below the plate
            back, front = lz - hz, lz + hz
            if back < z1 and front > z0:
                part.position = to_world(cfg.position, rot, (lx, ly, z1 + hz))

    def _fall(self, part: Part, dt: float) -> None:
        vy = part.vy - GRAVITY * dt
        bottom_before = part.bottom
        bottom_after = bottom_before + vy * dt
        landing: Component | None = None
        landing_top = 0.0
        for carrier in self.carriers.values():
            top = self._top_at(carrier, part.position)
            crosses = bottom_after - _EPS <= top <= bottom_before + _EPS
            higher = landing is None or top > landing_top
            if crosses and higher and self._holds(carrier, part.position):
                landing, landing_top = carrier, top
        x, y, z = part.position
        if landing is not None:
            part.position = (x, landing_top + part.size[1] / 2, z)
            # Impact friction: the normal impulse that stops the fall (m·|vy|) lets friction change
            # the along-belt speed by up to μ·|vy| at once, as Rapier's contact solver does.
            grab = self.accel[landing.id] / GRAVITY * abs(vy)
            target = landing.surface_speed  # type: ignore[attr-defined]
            part.v_flow = max(-grab, min(grab, target))
            part.vy = 0.0
            part.carrier = landing.id
            return
        part.position = (x, y + vy * dt, z)
        part.vy = vy
        if part.bottom < self.lost_below:
            self.world.lose(part.id)
