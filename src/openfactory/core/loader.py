"""Scene loader: scene file → I/O table + world + components (PLAN §3, task 1.3).

Behavior spec
-------------
:func:`build` takes a validated :class:`~openfactory.core.schema.Scene` and:

1. creates one :class:`~openfactory.core.iotable.Tag` per bound port, in scene order, with the kind
   from the tag suffix, the analog range and units from the port declaration, the owning component
   id, a description of the form ``"<component description> — <port description>"``, and the
   binding's ``initial`` value when it has one (DO/AO only; the PLC's first write replaces it),
   then the simulator's own ``SIM_HEARTBEAT_DI`` (:mod:`openfactory.core.heartbeat`);
2. creates the :class:`~openfactory.core.world.World` with the scene seed;
3. resolves each component's ``type`` string through the registry and instantiates it.

Components are kept in scene-file order, which is also their step order (PLAN §3.2).

Scene lint: when one conveyor's discharge end (center of the end at belt-top height) is within
5 mm of another conveyor's infeed origin and no ``connections`` entry joins them, :func:`build`
logs a warning and records it in :attr:`LoadedScene.warnings`. The headless model does not hand
parts across touching belts on its own (PLAN §4), so such a scene usually forgot a connection.
The connection is never inferred: the scene author decides.

Custom meshes (PLAN 2.15): a component's ``mesh.file`` is resolved against the scene file's folder
(``base_dir``; :func:`load` passes it). A file that is missing, outside that folder once symlinks
are followed, or not binary glTF 2.0 (the 12-byte GLB header: magic ``glTF``, version 2, and a
length equal to the file size) gives one warning and is left out of :attr:`LoadedScene.meshes`,
so the viewer draws the primitive. Meshes are visual only and never change the simulation.
:meth:`LoadedScene.step` is one simulation tick: the kinematic model moves parts first, then each
component steps in scene order, then binding transforms (PLAN 2.17) write their conditioned DI tags
from the components' raw values, then exam switches (PLAN 2.11), then the heartbeat.
"""

from __future__ import annotations

import importlib
import logging
import struct
from dataclasses import dataclass, field
from pathlib import Path

import openfactory.components  # noqa: F401 - registers the built-in types and their defaults
from openfactory.core.component import REGISTRY, Component, ComponentRegistry
from openfactory.core.flownet import AirNetwork, Network
from openfactory.core.heartbeat import HEARTBEAT_TAG, heartbeat_tag, heartbeat_value
from openfactory.core.iotable import IOTable, Tag, Writer
from openfactory.core.kinematics import KinematicModel
from openfactory.core.logic import LogicStage
from openfactory.core.process_watch import ProcessWatch
from openfactory.core.schema import CARRIER_TYPES, Scene, load_scene
from openfactory.core.sizing import resolve_defaults
from openfactory.core.solidsnet import Network as SolidsNetwork
from openfactory.core.transforms import TransformStage
from openfactory.core.world import World

log = logging.getLogger(__name__)


@dataclass
class LoadedScene:
    scene: Scene
    io: IOTable
    world: World
    components: list[Component]
    kinematics: KinematicModel
    #: Number of completed ticks.
    tick: int = 0
    #: Simulated seconds elapsed (sum of step dt).
    time: float = 0.0
    #: Scene lint warnings found while building (also logged).
    warnings: list[str] = field(default_factory=list)
    #: Binding-level signal transforms (PLAN 2.17), applied after the components each tick.
    transforms: TransformStage | None = None
    #: Composite logic: blocks (PLAN 2.5b), evaluated before the components each tick.
    logic: LogicStage | None = None
    #: The process flow network (PLAN 3.1, ADR-0005), solved right after the kinematics each
    #: tick; None when no component has flow elements.
    flownet: Network | None = None
    #: The air network (PLAN 5.8b, ADR-0007 decision 2), solved before the liquid network's
    #: step, whose energy solve takes it in; None when no component is an air type.
    airnet: AirNetwork | None = None
    #: The solids network (PLAN 5.7a, ADR-0006), stepped right after the flow network each
    #: tick; None when no component is a bulk type.
    solidsnet: SolidsNetwork | None = None
    #: What the scene's process checks need from every tick (PLAN 3.3); None without them.
    watch: ProcessWatch | None = None
    #: Custom meshes (PLAN 2.15) that resolved to a usable file: component id -> file.
    meshes: dict[str, Path] = field(default_factory=dict)
    #: Exam mode (PLAN 2.11): ``exam: switch`` tag -> the operator switch's position, written
    #: over what the simulation computed at the end of every tick. None when not in exam mode.
    exam: dict[str, bool] | None = None

    def enable_exam(self) -> dict[str, bool]:
        """Start exam mode: every ``exam: switch`` DI follows its operator switch (all off)."""
        self.exam = {b.name: False for b in self.scene.tag_bindings() if b.exam}
        self._write_exam()
        return self.exam

    def set_exam_switch(self, tag: str, on: bool) -> None:
        """Turn one operator switch; KeyError if exam mode is off or the tag has no switch."""
        if self.exam is None or tag not in self.exam:
            raise KeyError(f"{tag!r} has no exam switch (exam mode off, or not `exam: switch`)")
        self.exam[tag] = bool(on)
        self._write_exam()

    def _write_exam(self) -> None:
        for tag, on in (self.exam or {}).items():
            self.io.set(tag, on, Writer.SIM)

    def step(self, dt: float) -> None:
        """One tick: move parts, solve the flow network (PLAN 3.1), step components in scene
        order, then write transformed tags. Never reads the clock."""
        self.world.tick = self.tick + 1  # parts spawned in this tick carry its number
        self.kinematics.step(dt)
        if self.airnet is not None:
            self.airnet.prepare()  # densities from the end of the last tick
            self.airnet.solve()  # with the actuator states from the end of the last tick
        if self.flownet is not None:
            self.flownet.step(dt)  # with the actuator states from the end of the last tick
        elif self.airnet is not None:
            self.airnet.finish(dt)  # no liquid network to lead the energy solve
        if self.solidsnet is not None:
            self.solidsnet.step(dt)  # the same: feeders' commands from the end of the last tick
        if self.logic is not None:
            self.logic.step()  # composite logic: values from the end of the last tick
        for comp in self.components:
            comp.tick(dt)  # advances an injected fault's clock, then steps
        if self.transforms is not None:
            self.transforms.step(dt)
        self._write_exam()  # the switch, not the sensor, is what the PLC sees
        self.tick += 1
        self.time += dt
        if self.watch is not None:
            self.watch.record(self.time)
        self.io.set(HEARTBEAT_TAG, heartbeat_value(self.tick, dt), Writer.SIM)

    def component(self, component_id: str) -> Component:
        for comp in self.components:
            if comp.id == component_id:
                return comp
        raise KeyError(component_id)


def build_iotable(scene: Scene) -> IOTable:
    """One tag per bound port, in scene order, then ``SIM_HEARTBEAT_DI``."""
    descriptions = {c.id: c.description for c in scene.components}
    table = IOTable()
    for binding in scene.tag_bindings():
        table.add(
            Tag.new(
                binding.name,
                binding.kind,  # type: ignore[arg-type]
                description=binding.tag_description
                or f"{descriptions[binding.component_id]} — {binding.description}",
                owner=binding.component_id,
                range=binding.port.range,
                units=binding.port.units,
                value=binding.initial if binding.initial is not None else 0,
            )
        )
    table.add(heartbeat_tag())
    return table


def lint(scene: Scene) -> list[str]:
    """Warnings for a valid scene that is probably not what its author meant: conveyor ends that
    meet with no connection, and connections whose ends do not meet, from the conveyors' snap
    ports (PLAN 4.1d, :mod:`openfactory.core.snaps`; ``openfactory lint`` reports them as W212
    and W213)."""
    from openfactory.core.snaps import misjoined, unjoined

    return unjoined(scene) + misjoined(scene)


def glb_problem(path: Path) -> str | None:
    """Why ``path`` is not a binary glTF 2.0 file, or None when its header is sound."""
    with path.open("rb") as f:
        header = f.read(12)
    if len(header) < 12 or header[:4] != b"glTF":
        return "is not a binary glTF (.glb) file"
    version, length = struct.unpack("<II", header[4:])
    if version != 2:
        return f"is glTF version {version}, not 2"
    if length != path.stat().st_size:
        return (
            f"is truncated or padded (header says {length} bytes, file has {path.stat().st_size})"
        )
    return None


def resolve_meshes(scene: Scene, base_dir: Path | None) -> tuple[dict[str, Path], list[str]]:
    """Usable mesh files by component id, and one warning per mesh that is not usable."""
    meshes: dict[str, Path] = {}
    warnings: list[str] = []
    for comp in scene.components:
        if comp.mesh is None:
            continue
        name = comp.mesh.file
        fallback = "; drawing the primitive housing"
        if base_dir is None:
            warnings.append(f"{comp.id}: mesh {name} not resolved (scene not loaded from a file)"
                            f"{fallback}")  # fmt: skip
            continue
        root = base_dir.resolve()
        path = (root / name).resolve()
        if not path.is_relative_to(root):
            why = f"resolves outside the scene's folder ({path})"
        elif not path.is_file():
            why = "not found"
        else:
            why = glb_problem(path)
        if why:
            warnings.append(f"{comp.id}: mesh file {name} {why}{fallback}")
        else:
            meshes[comp.id] = path
    return meshes, warnings


def build(
    scene: Scene, registry: ComponentRegistry | None = None, *, base_dir: Path | None = None
) -> LoadedScene:
    """Instantiate a validated scene. Uses the default registry unless one is given.
    ``base_dir`` is the scene file's folder, against which mesh files resolve."""
    if registry is None:
        importlib.import_module("openfactory.components")  # registers the built-in types
        registry = REGISTRY
    io = build_iotable(scene)
    world = World(seed=scene.scene.seed, ambient_c=scene.scene.ambient_c)
    configs = [resolve_defaults(c, scene) for c in scene.components]
    components = [registry.resolve(c.type)(c, io, world) for c in configs]
    world.conveyors = [c for c in components if c.type in CARRIER_TYPES]
    kinematics = KinematicModel(world, components, scene.connections, scene.scene.friction)
    meshes, mesh_warnings = resolve_meshes(scene, base_dir)
    warnings = lint(scene) + mesh_warnings
    for warning in warnings:
        log.warning("%s: %s", scene.scene.name, warning)
    transforms = TransformStage.build(io, components, scene.tag_bindings())
    transforms.prime()
    logic = LogicStage.build(io, components, scene.logic_drives()) if scene.logic_drives() else None
    if logic is not None:
        logic.prime()
    flownet = build_flownet(components, scene.scene.ambient_c, built=False)
    airnet = build_airnet(components, scene.scene.ambient_c)
    if flownet is not None and airnet is not None:
        flownet.partners.append(airnet)  # one energy solve across both (ADR-0007 decision 1)
    if (
        flownet is not None
        or airnet is not None
        or any(c.type == "transmitter" for c in components)
    ):
        by_id_ = {c.id: c for c in components}
        for comp in components:
            built = getattr(comp, "flow_built", None)
            if built is not None:
                built(by_id_)  # a pipe or duct sizes itself from where its ends are
    solidsnet = build_solidsnet(components, scene.scene.ambient_c)
    by_id = {c.id: c for c in components}
    for comp in components:
        bind = getattr(comp, "bind", None)
        if bind is not None:
            bind(by_id)  # a vfd_motor finds what it drives (a conveyor has no flow network)
    return LoadedScene(
        scene,
        io,
        world,
        components,
        kinematics,
        warnings=warnings,
        transforms=transforms,
        meshes=meshes,
        logic=logic,
        flownet=flownet,
        airnet=airnet,
        solidsnet=solidsnet,
        watch=ProcessWatch.build(scene.checks, components),
    )


def build_flownet(
    components: list[Component], ambient: float = 20.0, built: bool = True
) -> Network | None:
    """The flow network of the components that have flow elements (``flow_nodes()`` and
    ``flow_links()``, PLAN 3.2), in scene order; None when none has. Junctions start at
    ``ambient`` (the scene's ``ambient_c``, ADR-0007 decision 18)."""
    nodes = [n for c in components for n in getattr(c, "flow_nodes", list)()]
    links = [lk for c in components for lk in getattr(c, "flow_links", list)()]
    if not nodes and not links:
        return None
    net = Network.build(nodes, links, ambient=ambient)
    if built:
        by_id = {c.id: c for c in components}
        for comp in components:
            hook = getattr(comp, "flow_built", None)
            if hook is not None:
                hook(by_id)  # a pipe sizes itself from where its ends are
    return net


def build_airnet(components: list[Component], ambient: float = 20.0) -> AirNetwork | None:
    """The air network of the components that have air elements (``air_nodes()`` and
    ``air_links()``, PLAN 5.8b), in scene order; None when none has, so a scene with no air
    type steps exactly as before."""
    nodes = [n for c in components for n in getattr(c, "air_nodes", list)()]
    links = [lk for c in components for lk in getattr(c, "air_links", list)()]
    if not nodes and not links:
        return None
    return AirNetwork.build(nodes, links, ambient=ambient)  # type: ignore[return-value]


def build_solidsnet(components: list[Component], ambient: float = 20.0) -> SolidsNetwork | None:
    """The solids network of the bulk components (``solids_nodes()`` and ``solids_links()``,
    PLAN 5.7a), in scene order; None when there are none, so a scene with no bulk type steps
    exactly as before. It is wet (PLAN 5.8c: it carries water and heat) when a material it
    holds has moisture or it has a dryer; a bin's or supply's heat starts at ``ambient`` (the
    scene's ``ambient_c``) or its own temperature."""
    nodes = [n for c in components for n in getattr(c, "solids_nodes", list)()]
    links = [lk for c in components for lk in getattr(c, "solids_links", list)()]
    if not nodes and not links:
        return None
    wet = any(
        c.type == "dryer"
        or (getattr(c.config, "_material", None) is not None and c.config._material.moisture > 0)
        for c in components
    )
    net = SolidsNetwork.build(nodes, links, wet=wet)
    by_id = {c.id: c for c in components}
    for comp in components:
        built = getattr(comp, "solids_built", None)
        if built is not None:
            built(by_id)  # a link's chutes from where its ends are
        warm = getattr(comp, "solids_heat", None)
        if warm is not None:
            warm(ambient)  # water and heat at the start (PLAN 5.8c)
    return net


def load(path: str | Path, registry: ComponentRegistry | None = None) -> LoadedScene:
    """Load, validate, and instantiate a scene file."""
    return build(load_scene(path), registry, base_dir=Path(path).parent)
