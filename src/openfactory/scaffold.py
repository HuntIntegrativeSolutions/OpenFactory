"""``openfactory takeoff scaffold`` (PLAN 5.1b; design note §3.4): a scene skeleton from a takeoff.

Behavior spec
-------------
:func:`scaffold` turns a takeoff that passes ``takeoff check`` into scene text and a report. It
refuses a takeoff with any error and writes nothing. **Every row has exactly one outcome**, and
the outcomes add up to the takeoff's rows (the report prints the sum, and a test checks it):

- **placed**: a known type with what it needs, at its position; a connection made; an I/O row
  bound to its port, as ``{tag, plc_tag}`` with the row's ``range`` and ``units``;
- **assumed**: a row marked ``assumed`` (an equipment, connection or I/O row). A parameter the
  row leaves out that has a documented default is left out of the scene too, so the type's
  default applies; it is not marked, and does not make the row assumed;
- **stand-in**: ``type: unknown``: a local composite ``standin_<id>`` in the scene's
  ``composites:``, a ``scenery`` body sized from ``params.length/width/height`` (else 1 m) whose
  io are exactly the row's I/O rows (each DO and AO a command; the first DI follows the first
  DO, the first AI the first AO; any other DI reads false and any other AI the low end of its
  range); its description starts ``PLACEHOLDER``. Each of its I/O rows is a stand-in too;
- **unplaced**: no position (no ``layout``, ``mount`` or ``at``), or a parameter with no default
  missing: written in a holding row past the plant's far edge, 1.5 m apart, until 5.5 lays it
  out (with no default, the parameter is left for a person, and the scene will not load);
- **not connected**: a connection scaffold cannot make (a conveyor to a tank), written as a
  comment at the end of the scene.

A row's outcome is the first that applies: unplaced or not connected, then stand-in (the I/O
rows of a stand-in too), then assumed, then placed.

**Nothing in a takeoff becomes a line of the scene by itself** (ruled 2026-11-17): every comment
is written through :func:`comment`, which turns any control character or line break into a
space, and every value through :func:`flow`, which is one line or an error; the takeoff's text
is one line already (``takeoff.Text``). Before returning, the scene text is loaded as a scene
(duplicate keys refused, then the scene loader and :func:`~openfactory.core.loader.build`)
unless a row is unplaced for a parameter with no default, which a person must give first. A
scene that does not load is a bug in scaffold: ValueError, and nothing is written.

Connections (:func:`plan_connections`, which ``takeoff check`` also runs to find a pipe id that
is an equipment row's scene id): two conveyors become a ``connections:`` entry. A connection
into a valve or pump sets that link's ``from``; a connection out of a link to a node (tank
nozzle, supply, drain, junction), or between two nodes, becomes a ``pipe`` (``PIPE_101``,
``PIPE_102``, ... in row order) whose diameter is the line number's leading size in millimetres
(``25-W-101``: 25 mm), and the link's ``to`` names the pipe.

Bulk items (PLAN 5.7b) are written as any known type, their ``from``/``to`` tags as scene ids;
the takeoff's ``materials:`` become the scene's, after the ``plc`` block.

Positions come from :func:`openfactory.takeoff.position_of`: a layout sheet's dimensions
converted, ``place_on_rail`` for a mount (a stand-in on a rail is placed as a photo eye would
be), or ``at`` in scene metres. Each component's comment names its row and sheet; each open
question is a ``# QUESTION (<row>): <text>`` comment above the component it is about. The text
depends only on the takeoff, so two runs write the same bytes. The scene has no ``checks:`` and
no stand-in script: those come from the plant's sequence of operations, which a takeoff does not
hold. The report names each transmitter it wrote, since a loop is graded where it is measured,
by a ``value_within`` on that transmitter (PLAN 5.8b).

Exit codes of the command: 0 when every row is placed with no stand-in, no assumption and no
question; 3 when the scene was written with rows to resolve; 1 when the takeoff is invalid (or
the output exists without ``--force``, or lies in the project's ``scenes/`` without
``--in-scenes``), and nothing was written.

Not a safety-rated simulation. OpenFactory is a training and demo tool.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import Any

import yaml

from openfactory.core.schema import COMPONENT_MODELS
from openfactory.core.schema import _SceneYamlLoader as _SceneLoaderBase
from openfactory.takeoff import (
    CONTROL,
    PLACEMENT,
    RAIL_CONVEYORS,
    Equipment,
    IoRow,
    Loaded,
    Takeoff,
    UniqueKeys,
    check,
    position_of,
    resolve_tags,
    scene_id,
    scene_tag,
)

OUTCOMES = ("placed", "assumed", "laid out", "stand-in", "unplaced", "not connected")
NODE_TYPES = ("tank", "supply", "drain", "junction")
#: The air network (PLAN 5.8b): its nodes and links; a connection between air items is a duct.
AIR_NODES = ("air_inlet", "air_outlet", "air_junction")
AIR_LINKS = ("fan", "damper", "duct", "burner")
#: A dryer (PLAN 5.8c): a bulk link whose air side is a line end of its own, ``DR-1.air``.
DRYER = "dryer"
#: A heat exchanger (PLAN 5.8a): two links, its sides, each named ``HX.hot`` or ``HX.cold``.
EXCHANGER = "heat_exchanger"
LINK_TYPES = (
    "pipe", "valve_onoff", "valve_control", "pump", "check_valve", "relief_valve", "filter",
)  # fmt: skip
CONVEYOR_LIKE = (*RAIL_CONVEYORS, "turntable", "lift")
#: The comment on everything layout placed (PLAN 5.5, ruling 3).
LAID_OUT = "LAID OUT by openfactory layout (PLAN 5.5), not from a drawing"


@dataclass
class Outcome:
    row: str
    outcome: str
    note: str = ""
    #: Unplaced because a parameter with no default is missing: the scene cannot load yet.
    missing: bool = False


def comment(text: str) -> str:
    """``# text`` on one line: every control character or line break in it becomes a space, so
    a comment can never end early and start a line of YAML (ruled 2026-11-17)."""
    return "# " + CONTROL.sub(" ", text)


@dataclass
class Scaffold:
    """The scene text and the report."""

    text: str
    outcomes: list[Outcome]
    positions: dict[str, list[str]]  # source -> rows
    questions: list[str]  # rows with open questions
    source_name: str = ""
    scene_name: str = ""
    counts: tuple[int, int, int] = (0, 0, 0)
    #: Each pipe scaffold made and how layout routed it (PLAN 5.5).
    pipes: list[str] = field(default_factory=list)
    #: W217 findings with a side layout placed (ruled 2026-11-19, second set, ruling 4).
    overlaps: list[str] = field(default_factory=list)
    #: Why the overlap check did not run (the scene does not load until a row is filled in).
    unchecked: str = ""
    #: The transmitters written, as ``ID (ROW)``: what a ``value_within`` can grade (PLAN 5.8b).
    transmitters: list[str] = field(default_factory=list)
    #: Surroundings rows (PLAN 5.11), counted with the rest when there are any.
    surroundings: int = 0

    def tally(self) -> dict[str, list[Outcome]]:
        out: dict[str, list[Outcome]] = {k: [] for k in OUTCOMES}
        for o in self.outcomes:
            out[o.outcome].append(o)
        return out

    def exit_code(self) -> int:
        if self.overlaps:
            return 1  # ruling 4: layout's own result overlaps; the scene is still written
        clean = all(o.outcome == "placed" for o in self.outcomes) and not self.questions
        return 0 if clean else 3

    def report(self) -> str:
        e, c, i = self.counts
        total = e + c + i + self.surroundings
        tally = self.tally()
        more = f", {self.surroundings} surroundings" if self.surroundings else ""
        lines = [
            f"{self.source_name} -> {self.scene_name}: {total} rows ({e} equipment, {c} "
            f"connections, {i} I/O{more})"
        ]
        for name in OUTCOMES:
            rows = tally[name]
            detail = "; ".join(f"{o.row}{' ' + o.note if o.note else ''}" for o in rows)
            if name == "placed":
                detail = ""
            lines.append(f"  {name:<14}{len(rows):>3}   {detail}".rstrip())
        parts = " + ".join(str(len(tally[n])) for n in OUTCOMES)
        n = len(self.outcomes)
        if n == total:
            lines.append(f"  {parts} = {n}: every row accounted for")
        else:
            lines.append(f"  {parts} = {n}, but the takeoff has {total} rows")
        where = [f"{len(rows)} {src} ({', '.join(rows)})" for src, rows in self.positions.items()]
        lines.append("positions: " + "; ".join(where))
        if self.pipes:
            lines.append(
                f"pipes, routed by openfactory layout ({len(self.pipes)}): " + "; ".join(self.pipes)
            )
        lines.append(
            f"open questions, written as # QUESTION comments ({len(self.questions)}): "
            + (", ".join(self.questions) or "none")
        )
        if self.transmitters:
            lines.append(
                "checks: none written; they come from the sequence of operations. A loop is "
                "graded where it is measured, value_within on a transmitter: "
                + ", ".join(self.transmitters)
            )
        if self.overlaps:
            lines.append(f"overlaps, what layout placed against everything ({len(self.overlaps)}):")
            lines += [f"  {m}" for m in self.overlaps]
        elif self.unchecked:
            lines.append(f"overlaps: not checked; {self.unchecked}")
        return "\n".join(lines) + "\n"


def flow(value: Any) -> str:
    """A value as one line of flow YAML."""
    if isinstance(value, float) and value.is_integer() and abs(value) < 1e15:
        value = float(value)
    text = yaml.safe_dump(value, default_flow_style=True, width=10**9, sort_keys=False)
    text = text.strip()
    text = text[: -len("...")].strip() if text.endswith("...") else text
    if "\n" in text or "\r" in text:
        raise ValueError(f"{value!r} does not fit on one line of the scene")
    return text


def _num(v: float) -> float:
    r = round(float(v), 4)
    return 0.0 if r == 0 else r


def _sheet_note(row: Equipment) -> str:
    refs = [f"{r.sheet} {r.grid}" if r.grid else r.sheet for r in row.ref]
    return ", ".join(refs)


def _missing(row: Equipment, given: set[str]) -> list[str]:
    """The type's parameters with no documented default that neither the row nor scaffold
    gives (a parameter with a default is left to it, as in any scene)."""
    model = COMPONENT_MODELS[row.type]
    return [
        info.alias or name
        for name, info in model.model_fields.items()
        if name not in PLACEMENT and info.is_required() and not {name, info.alias or name} & given
    ]


def _line_diameter(line: str | None) -> float | None:
    m = re.match(r"^(\d+)-", line or "")
    return int(m.group(1)) / 1000 if m else None


def _duct_size(line: str | None) -> dict[str, float]:
    """A duct's size from its line number, in millimetres: ``400x300-SA-101`` a 0.4 m by 0.3 m
    rectangle, ``315-SA-101`` a 0.315 m round duct; none given, the duct's default."""
    m = re.match(r"^(\d+)[xX×](\d+)-", line or "")
    if m:
        return {"width": int(m.group(1)) / 1000, "height": int(m.group(2)) / 1000}
    d = _line_diameter(line)
    return {"diameter": d} if d else {}


@dataclass
class Plan:
    """What the connection rows become (:func:`plan_connections`)."""

    links: dict[str, dict[str, str]]  # link tag -> {"from": ref, "to": ref}
    pipes: list[dict[str, Any]]  # id, row, line, from, to, a, b (tags), sheet, diameter
    conveyor_links: list[tuple[str, str, str]]  # from id, to id, row
    unconnected: list[tuple[Any, str]]  # connection row, why
    outcomes: dict[str, Outcome]


def plan_connections(model: Takeoff) -> Plan:
    """The scene's links, pipes and conveyor connections from a takeoff's connection rows, and
    each row's outcome (assumed for an ``assumed`` row that is made)."""
    ids = {e.tag: scene_id(e) for e in model.equipment}
    by_tag = model.by_tag()
    plan = Plan({}, [], [], [], {})
    links = plan.links

    def end(text: str) -> tuple[Equipment, str]:
        tag, _, port = text.partition(".")
        return by_tag[tag], port

    def made(c: Any) -> Outcome:
        if c.confidence == "assumed":
            return Outcome(c.row, "assumed", f"{c.from_} -> {c.to}")
        return Outcome(c.row, "placed")

    def is_link(e: Equipment) -> bool:
        return e.type in LINK_TYPES or e.type in AIR_LINKS or e.type in (EXCHANGER, DRYER)

    def is_air(e: Equipment) -> bool:
        return e.type in AIR_NODES or e.type in AIR_LINKS or e.type == DRYER

    def key(e: Equipment, port: str) -> str:
        """A link's entry in ``links``: its tag, an exchanger's side (``HX-1.hot``), or a dryer's
        air side (``DR-1.air``, written as its ``air_from`` and ``air_to``)."""
        return f"{e.tag}.{port}" if e.type in (EXCHANGER, DRYER) else e.tag

    for c in model.connections:
        a, ap = end(c.from_)
        b, bp = end(c.to)
        a_ref = ids[a.tag] + (f".{ap}" if ap and a.type in ("tank", EXCHANGER) else "")
        b_ref = ids[b.tag] + (f".{bp}" if bp and b.type in ("tank", EXCHANGER) else "")
        ka, kb = key(a, ap), key(b, bp)
        if a.type in CONVEYOR_LIKE and b.type in CONVEYOR_LIKE:
            plan.conveyor_links.append((ids[a.tag], ids[b.tag], c.row))
            plan.outcomes[c.row] = made(c)
            continue
        process = (*NODE_TYPES, *LINK_TYPES, EXCHANGER, DRYER, *AIR_NODES, *AIR_LINKS)
        mixed = EXCHANGER not in (a.type, b.type) and is_air(a) != is_air(b)
        if a.type not in process or b.type not in process or mixed:
            why = (
                f"a {a.type} to a {b.type} joins the air network to the liquid one"
                if mixed
                else f"a {a.type} to a {b.type} is not a link of the flow network or a conveyor"
            )
            plan.unconnected.append((c, why))
            plan.outcomes[c.row] = Outcome(c.row, "not connected", f"({why})")
            continue
        if is_link(b) and "from" not in links.get(kb, {}):
            links.setdefault(kb, {})["from"] = a_ref
            if is_link(a):
                links.setdefault(ka, {}).setdefault("to", b_ref)
            plan.outcomes[c.row] = made(c)
            continue
        if is_link(a) and "to" in links.get(ka, {}):
            why = f"{ka} already has its downstream end"
            plan.unconnected.append((c, why))
            plan.outcomes[c.row] = Outcome(c.row, "not connected", f"({why})")
            continue
        if a.type in (EXCHANGER, DRYER):  # a side is a resistance: it joins the node directly
            links.setdefault(ka, {})["to"] = b_ref
            plan.outcomes[c.row] = made(c)
            continue
        air = is_air(a) or is_air(b)
        n = 101 + sum(1 for p in plan.pipes if p["air"] == air)
        pid = f"DUCT_{n}" if air else f"PIPE_{n}"
        plan.pipes.append({
            "id": pid, "row": c.row, "line": c.line, "from": a_ref, "to": b_ref,
            "a": a.tag, "b": b.tag, "diameter": None if air else _line_diameter(c.line),
            "sheet": _sheet_note(c), "air": air, "size": _duct_size(c.line) if air else {},
        })  # fmt: skip
        if a.type in LINK_TYPES or a.type in AIR_LINKS:
            links.setdefault(a.tag, {})["to"] = pid
        plan.outcomes[c.row] = made(c)
    return plan


class _SceneKeys(UniqueKeys, _SceneLoaderBase):  # type: ignore[misc, valid-type]
    """The scene loader's YAML reading, refusing a key written twice."""


def self_load(text: str) -> None:
    """Load scaffold's own output as a scene; any exception is a bug in scaffold."""
    from openfactory.core.loader import build
    from openfactory.core.schema import parse_scene

    yaml.load(text, Loader=_SceneKeys)  # noqa: S506 - a SafeLoader subclass; duplicate keys
    build(parse_scene(text))


def scaffold(loaded: Loaded) -> Scaffold:
    """The scene and report for a takeoff that passes check; ValueError otherwise, and when the
    scene written would not load (a bug in scaffold)."""
    errors = [f for f in check(loaded) if f.level == "error"]
    if errors or loaded.model is None:
        raise ValueError(
            "the takeoff does not pass check: " + "; ".join(str(f) for f in errors[:5])
        )
    model: Takeoff = loaded.model
    ids = {e.tag: scene_id(e) for e in model.equipment}
    io_of: dict[str, list[IoRow]] = {}
    for io in model.io:
        io_of.setdefault(io.equipment, []).append(io)
    positions: dict[str, list[str]] = {}
    questions = [r.row for r in model.rows() if r.questions]
    q_of: dict[str, list[tuple[str, str]]] = {}
    for r in model.rows():
        target = r.tag if isinstance(r, Equipment) else getattr(r, "equipment", None)
        for q in r.questions:
            q_of.setdefault(target or "", []).append((r.row, q))

    # positions: what the drawing gives, then layout for the rest (PLAN 5.5)
    placed_pos: dict[str, tuple[tuple[float, float, float], float]] = {}
    deferred: list[Equipment] = []  # mounted on a belt that layout places
    free: list[Equipment] = []
    by_tag = model.by_tag()
    for e in model.equipment:
        if e.layout is None and e.mount is None and e.at is None:
            free.append(e)
            continue
        if (
            e.mount is not None
            and by_tag[e.mount.conveyor].layout is None
            and (by_tag[e.mount.conveyor].at is None)
        ):
            deferred.append(e)
            continue
        placed_pos[e.tag] = _drawn_position(e, model)
        if e.layout is not None:
            src = f"from {e.layout.sheet} dimensions"
        elif e.mount is not None:
            sheet = f" ({e.mount.sheet})" if e.mount.sheet else ""
            src = f"on {e.mount.conveyor}'s {e.mount.rail} rail{sheet}"
        else:
            src = "in scene metres with no layout sheet"
        positions.setdefault(src, []).append(f"{e.row} {e.tag}" if e.at is not None else e.row)

    plan = plan_connections(model)
    links, pipes = plan.links, plan.pipes
    laid = _lay_out(model, ids, plan, placed_pos, free)
    laid_tags: dict[str, str] = {}
    for e in free:
        spot = laid.placed[ids[e.tag]]
        placed_pos[e.tag] = (spot.position, spot.heading)
        laid_tags[e.tag] = spot.note
    for e in deferred:  # a device on a laid-out belt follows it, and is laid out too
        assert e.mount is not None
        belt = by_tag[e.mount.conveyor]
        placed_pos[e.tag] = _drawn_position(e, model, placed_pos[belt.tag])
        laid_tags[e.tag] = f"on {e.mount.conveyor}'s {e.mount.rail} rail, which layout placed"
    if laid_tags:
        rows = [e.row for e in model.equipment if e.tag in laid_tags]
        positions["laid out by openfactory layout, not from a drawing"] = rows

    # connections
    outcomes: dict[str, Outcome] = dict(plan.outcomes)
    for pipe in pipes:
        spot = laid.placed[pipe["id"]]
        pipe["position"] = list(spot.position)
        pipe["path"] = [list(p) for p in spot.path or []]
        pipe["note"] = spot.note

    # components
    out: list[str] = []
    composites: list[str] = []
    for e in model.equipment:
        sid = ids[e.tag]
        pos, heading = placed_pos[e.tag]
        rows_io = io_of.get(e.tag, [])
        for row, q in q_of.get(e.tag, []):
            out.append("  " + comment(f"QUESTION ({row}): {q}"))
        laid_note = f", {LAID_OUT}: {laid_tags[e.tag]}" if e.tag in laid_tags else ""
        if e.type == "unknown":
            ctype = f"standin_{sid.lower()}"
            composites += _standin(ctype, e, rows_io)
            out.append(f"  - id: {sid}  " + comment(
                f"PLACEHOLDER: takeoff {e.row} {e.tag} ({_sheet_note(e) or 'no sheet'}), "
                f"type unknown{laid_note}"))  # fmt: skip
            out.append(f"    type: {ctype}")
            out.append(f"    description: {flow('PLACEHOLDER ' + e.description)}")
            out.append(f"    position: {flow([_num(v) for v in pos])}")
            if heading:
                out.append(f"    rotation_deg: {flow(_num(heading))}")
            if e.tag in laid_tags:
                out.append("    laid_out: true")
            for name in ("length", "width", "height"):
                if name in e.params:
                    out.append(f"    {name}: {flow(e.params[name])}")
            out += _io_lines(e, rows_io, model, standin=True)
            outcomes[e.row] = Outcome(e.row, "stand-in", f"{e.tag} (type unknown: {ctype})")
            for io in rows_io:
                outcomes[io.row] = Outcome(io.row, "stand-in", f"-> {io.port}")
            continue
        sides = {r: {**links.get(f"{e.tag}.{r}", {}), **(e.params.get(r) or {})}
                 for r in ("hot", "cold")} if e.type == EXCHANGER else {}  # fmt: skip
        air_side = links.get(f"{e.tag}.air", {}) if e.type == DRYER else {}
        air_side = {f"air_{k}": v for k, v in air_side.items()}  # air_from, air_to (PLAN 5.8c)
        missing = _missing(
            e, set(e.params) | set(links.get(e.tag, {})) | set(sides) | set(air_side)
        )
        note = _sheet_note(e) or "no sheet"
        if e.mount is not None:
            note = (f"on {e.mount.conveyor}, {_num(_along(e, model))} m from the infeed, "
                    f"{e.mount.rail} rail")  # fmt: skip
        assumed = e.confidence == "assumed"
        mark = ", assumed" if assumed else ""
        if e.tag in laid_tags and e.mount is None:
            note = _sheet_note(e) or "no sheet"
        out.append(f"  - id: {sid}  "
                   + comment(f"takeoff {e.row} {e.tag} ({note}{mark}{laid_note})"))  # fmt: skip
        out.append(f"    type: {e.type}")
        out.append(f"    description: {flow(e.description)}")
        out.append(f"    position: {flow([_num(v) for v in pos])}")
        if heading:
            out.append(f"    rotation_deg: {flow(_num(heading))}")
        if e.tag in laid_tags:
            out.append("    laid_out: true")
        for key, val in {**links.get(e.tag, {}), **air_side}.items():
            out.append(f"    {key}: {flow(val)}")
        for key, val in e.params.items():
            if key not in sides:
                out.append(f"    {key}: {flow(resolve_tags(val, ids))}")
        for role, side in sides.items():
            out.append(f"    {role}: {flow(side)}")
        for name in missing:
            out.append("    " + comment(f"{name}: no default; give it from the drawing "
                                        f"(takeoff {e.row})"))  # fmt: skip
        out += _io_lines(e, rows_io, model, standin=False)
        if missing:
            why = "missing " + ", ".join(missing) + ", which has no default"
            outcomes[e.row] = Outcome(e.row, "unplaced", f"{e.tag} ({why})", True)
        elif e.tag in laid_tags:
            outcomes[e.row] = Outcome(e.row, "laid out", e.tag)
        elif assumed:
            outcomes[e.row] = Outcome(e.row, "assumed", e.tag)
        else:
            outcomes[e.row] = Outcome(e.row, "placed")
        for io in rows_io:
            if io.confidence == "assumed":
                outcomes[io.row] = Outcome(io.row, "assumed", f"{io.equipment}.{io.port}")
            else:
                outcomes[io.row] = Outcome(io.row, "placed")
        # a pipe the connections made goes right after its upstream component
        for pipe in [p for p in pipes if p["from"].split(".")[0] == sid]:
            out += _pipe_lines(pipe)

    # surroundings (PLAN 5.11): after the plant, which a building is laid out round
    walls, laid_surroundings = _surroundings(model, ids, placed_pos, outcomes, positions)
    out += walls

    text = _header(loaded, model)
    if composites:
        text += "composites:\n" + "\n".join(composites) + "\n"
    text += "components:\n" + "\n".join(out) + "\n"
    if plan.conveyor_links:
        text += "connections:\n" + "".join(
            f"  - {{from: {a}, to: {b}}}  {comment(f'takeoff {row}')}\n"
            for a, b, row in plan.conveyor_links
        )
    for c, why in plan.unconnected:
        text += comment(f"NOT CONNECTED (takeoff {c.row}): {c.from_} -> {c.to}, line {c.line}: "
                        f"{why}") + "\n"  # fmt: skip
    ordered = [outcomes[r.row] for r in model.rows()]
    found: list[str] = []
    unchecked = "the scene does not load until the unplaced rows are given"
    if not any(o.missing for o in ordered):
        try:
            self_load(text)
        except Exception as exc:  # noqa: BLE001 - whatever the loader raises is reported
            raise ValueError(
                f"the scene scaffold wrote does not load, which is a bug in scaffold; nothing "
                f"was written. The scene loader says: {exc}"
            ) from exc
        from openfactory.layout import placed_overlaps

        mine = [ids[t] for t in laid_tags] + [p["id"] for p in pipes] + laid_surroundings
        found, unchecked = placed_overlaps(text, None, mine), ""
    routed = [
        f"{p['id']} ({p['row']}) {p['note']}, {len(p['path'])} bend"
        + ("" if len(p["path"]) == 1 else "s")
        for p in pipes
    ]
    transmitters = [f"{ids[e.tag]} ({e.row})" for e in model.equipment if e.type == "transmitter"]
    return Scaffold(
        text, ordered, positions, questions, loaded.path.name, f"{model.plant.name}.yaml",
        (len(model.equipment), len(model.connections), len(model.io)), routed, found, unchecked,
        transmitters, len(model.surroundings),
    )  # fmt: skip


#: How far a building laid out round the plant stands clear of it, m (PLAN 5.11).
BUILDING_MARGIN_M = 3.0


def _surroundings(
    model: Takeoff, ids: dict[str, str],
    placed_pos: dict[str, tuple[tuple[float, float, float], float]],
    outcomes: dict[str, Outcome], positions: dict[str, list[str]],
) -> tuple[list[str], list[str]]:  # fmt: skip
    """The scene lines of the takeoff's surroundings rows (PLAN 5.11), and the ids laid out.

    A row with ``grid`` is one piece at each offset, ids ``<TAG>_01`` ... in sheet order (up the
    sheet, then to the right); a wall with ``to`` is a line of panels of at most 6 m from its
    position to there, turned along it; a building with ``around: plant`` is laid out with its
    columns 3 m clear of every equipment row's body, standing on the plant's floor."""
    import math

    from openfactory import takeoff as tk
    from openfactory.core import footprints as fp
    from openfactory.core.surroundings import DEFAULTS

    out: list[str] = []
    laid: list[str] = []
    sheets = model.sheets()

    def at_layout(lay: Any, dx: float = 0.0, dy: float = 0.0) -> tuple[tuple[float, ...], float]:
        frame = sheets[lay.sheet].frame
        moved = lay.model_copy(update={"x": lay.x + dx, "y": lay.y + dy})
        return tk.layout_position(frame, moved)

    for r in model.surroundings:
        stem = tk.surrounding_id(r)
        size = list(r.params.get("size") or DEFAULTS[r.shape]["size"])
        params = {k: v for k, v in r.params.items() if k != "size"}
        pieces: list[tuple[str, tuple[float, ...], float, list[float]]] = []
        if r.around is not None:
            boxes = [b for e in model.equipment if e.tag in placed_pos
                     for b in _row_boxes(e, ids, placed_pos[e.tag])]  # fmt: skip
            whole = fp.bounds(boxes)
            if whole is None:
                whole = (-1.0, 1.0, 0.0, 0.0, -1.0, 1.0)
            m = BUILDING_MARGIN_M
            length = math.ceil((whole[1] - whole[0] + 2 * m) * 2) / 2
            width = math.ceil((whole[5] - whole[4] + 2 * m) * 2) / 2
            centre = ((whole[0] + whole[1]) / 2, _floor(model, placed_pos, boxes),
                      (whole[4] + whole[5]) / 2)  # fmt: skip
            pieces.append((stem, centre, 0.0, [length, size[1], width]))
            laid.append(stem)
            src = "laid out by openfactory layout round the plant"
        elif r.to is not None and r.layout is not None:
            (sx, sy, sz), _ = at_layout(r.layout)
            (ex, _, ez), _ = at_layout(r.to)
            run = math.hypot(ex - sx, ez - sz)
            n = max(1, math.ceil(run / tk.WALL_PANEL_MAX_M - 1e-9))
            heading = tk._heading(math.degrees(math.atan2(-(ez - sz), ex - sx)))
            for i in range(n):
                f = (i + 0.5) / n
                at = (sx + (ex - sx) * f, sy, sz + (ez - sz) * f)
                pieces.append((f"{stem}_{i + 1:02d}", at, heading, [run / n, *size[1:]]))
            src = f"along a wall line on {r.layout.sheet}"
        else:
            offsets = [(dx, dy) for dx in r.grid.x for dy in r.grid.y] if r.grid else [(0.0, 0.0)]
            numbered = r.grid is not None and len(offsets) > 1
            for i, (dx, dy) in enumerate(offsets):
                if r.layout is not None:
                    at, heading = at_layout(r.layout, dx, dy)
                else:
                    x, y, z = r.at  # type: ignore[misc]
                    at, heading = (x + dx, y, z - dy), 0.0
                sid = f"{stem}_{i + 1:02d}" if numbered else stem
                pieces.append((sid, at, heading, size))
            src = f"from {r.layout.sheet} dimensions" if r.layout else "in scene metres"
        for sid, at, heading, piece_size in pieces:
            note = f"takeoff {r.row} {r.tag} ({r.shape}"
            note += f", {LAID_OUT}: round the plant)" if r.around else ")"
            out.append(f"  - id: {sid}  " + comment(note))
            out.append("    type: scenery")
            out.append(f"    shape: {r.shape}")
            out.append(f"    description: {flow(r.description)}")
            out.append(f"    position: {flow([_num(v) for v in at])}")
            if heading:
                out.append(f"    rotation_deg: {flow(_num(heading))}")
            if r.around:
                out.append("    laid_out: true")
            out.append(f"    size: {flow([_num(v) for v in piece_size])}")
            for key, val in params.items():
                out.append(f"    {key}: {flow(val)}")
        positions.setdefault(src, []).append(r.row)
        if r.around:
            outcomes[r.row] = Outcome(r.row, "laid out", stem)
        elif r.confidence == "assumed":
            outcomes[r.row] = Outcome(r.row, "assumed", r.tag)
        else:
            outcomes[r.row] = Outcome(r.row, "placed")
    return out, laid


def _row_boxes(
    e: Equipment, ids: dict[str, str], pos: tuple[tuple[float, float, float], float]
) -> list[Any]:
    """An equipment row's body boxes where it was placed (a building stands clear of them)."""
    from openfactory.core import footprints as fp

    cfg = row_config(e, ids)
    cfg.position, cfg.rotation_deg = list(pos[0]), pos[1]
    try:
        return fp.boxes(cfg, e.type)
    except Exception:  # noqa: BLE001 - a stand-in or an odd row: its position alone
        x, y, z = pos[0]
        return [(x, x, y, y, z, z)]


def _floor(model: Takeoff, placed_pos: dict[str, Any], boxes: list[Any]) -> float:
    """The plant's floor, as the viewer sets it (web/src/components/index.ts, floorFor): 0.75 m
    under the lowest conveyor top, else under the lowest body."""
    from openfactory.takeoff import RAIL_CONVEYORS

    tops = [placed_pos[e.tag][0][1] for e in model.equipment
            if e.type in RAIL_CONVEYORS and e.tag in placed_pos]  # fmt: skip
    lowest = min((b[2] for b in boxes), default=0.0)
    return _num(min(min(tops) - 0.75, lowest) if tops else lowest)


def _drawn_position(
    e: Equipment, model: Takeoff, belt_at: tuple[tuple[float, float, float], float] | None = None
) -> tuple[tuple[float, float, float], float]:
    """A row's position from its drawing (a stand-in on a rail as a photo eye would be); a
    mount on a belt layout placed, from that belt's place (``belt_at``)."""
    row = e.model_copy(update={"type": "photo_eye"}) if e.type == "unknown" and e.mount else e
    if belt_at is None:
        return position_of(row, model)
    from openfactory.core.mounts import place_on_rail
    from openfactory.takeoff import conveyor_config, mount_along_m, tallest_part

    assert row.mount is not None
    belt = model.by_tag()[row.mount.conveyor]
    cfg = conveyor_config(belt.model_copy(update={"at": belt_at[0]}), model)
    cfg.rotation_deg = belt_at[1]
    done = place_on_rail(row.type, dict(row.params), cfg, f"rail_{row.mount.rail}",
                         mount_along_m(row.mount, model), tallest_part(model))  # fmt: skip
    return tuple(done.position), done.rotation_deg  # type: ignore[return-value]


def row_config(e: Equipment, ids: dict[str, str]) -> Any:
    """What layout reads of a row: its type's defaults and its parameters."""

    from pydantic_core import PydanticUndefined

    values: dict[str, Any] = {}
    model = COMPONENT_MODELS.get(e.type)
    if model is not None:
        for name, info in model.model_fields.items():
            if info.default_factory is not None:
                values[name] = info.default_factory()  # type: ignore[call-arg]
            elif info.default is not PydanticUndefined:
                values[name] = info.default
        aliases = {info.alias: name for name, info in model.model_fields.items() if info.alias}
    else:
        aliases = {}
    for key, value in e.params.items():
        values[aliases.get(key, key)] = resolve_tags(value, ids)
    if e.type == "box_emitter":
        values["parts"] = [SimpleNamespace(size=p.get("size", [0.3, 0.3, 0.3]))
                           for p in values.get("parts") or [] if isinstance(p, dict)]  # fmt: skip
    return SimpleNamespace(**values)


def _lay_out(
    model: Takeoff, ids: dict[str, str], plan: Plan,
    placed_pos: dict[str, tuple[tuple[float, float, float], float]], free: list[Equipment],
) -> Any:  # fmt: skip
    """Layout (PLAN 5.5) for the rows with no position and for every pipe scaffold makes."""
    from openfactory.layout import Item, Pipe, lay_out
    from openfactory.takeoff import tallest_part

    items = []
    for e in model.equipment:
        cfg = row_config(e, ids)
        link = plan.links.get(e.tag, {})
        if e.type == EXCHANGER:  # each side's ends, for layout's flow order
            for role in ("hot", "cold"):
                ends = plan.links.get(f"{e.tag}.{role}", {})
                setattr(cfg, role, SimpleNamespace(from_=ends.get("from"), to=ends.get("to")))
        local = None
        if e.type == "unknown":
            size = [float(e.params.get(k, 1.0)) for k in ("length", "height", "width")]
            local = [(-size[0] / 2, size[0] / 2, 0.0, size[1], -size[2] / 2, size[2] / 2)]
        at = placed_pos.get(e.tag)
        items.append(Item(
            ids[e.tag], e.type, cfg, e.tag, at[0] if at else None, at[1] if at else 0.0,
            link.get("from"), link.get("to"), local,
        ))  # fmt: skip
    mounted = {ids[e.tag] for e in model.equipment if e.mount is not None}
    items = [i for i in items if i.id not in mounted or i.fixed]  # deferred mounts come after
    pipes = [Pipe(p["id"], p["from"], p["to"], _bore(p)) for p in plan.pipes]
    links = [(a, b) for a, b, _ in plan.conveyor_links]
    return lay_out(items, pipes, links, tallest_part(model))


def _along(e: Equipment, model: Takeoff) -> float:
    from openfactory.takeoff import mount_along_m

    assert e.mount is not None
    return mount_along_m(e.mount, model)


def _header(loaded: Loaded, model: Takeoff) -> str:
    from openfactory.core.schema import BURNER_SENTENCE

    p = model.plant
    burner = any(e.type == "burner" for e in model.equipment)
    description = p.description
    if burner and BURNER_SENTENCE not in description:  # PLAN 5.8c, ADR-0007 decision 9 (E111)
        description = f"{description.rstrip()} {BURNER_SENTENCE}"
    lines = [
        comment(f"Written by `openfactory takeoff scaffold {loaded.path.name}` (PLAN 5.1b). Every"),
        comment("component names its takeoff row; positions come from the layout sheets or from"),
        comment(
            "core/mounts.place_on_rail. Training and demo use only. Not a safety-rated simulation."
        ),  # fmt: skip
        *([comment(BURNER_SENTENCE)] if burner else []),
        'openfactory: "0.1"',
        "scene:",
        f"  name: {p.name}",
        f"  description: {flow(description)}",
    ]
    if p.author:
        lines.append(f"  author: {flow(p.author)}")
    lines += ["  seed: 1", "plc:", "  protocol: modbus_tcp"]
    if model.materials:  # PLAN 5.7b: as the takeoff lists them
        lines.append("materials:")
        for m in model.materials:
            spec: dict[str, Any] = {"name": m.name, "bulk_density": float(m.bulk_density)}
            for key in ("moisture", "specific_heat", "equilibrium_moisture",
                        "drying_constant_per_s"):  # PLAN 5.8c, when given  # fmt: skip
                if getattr(m, key) is not None:
                    spec[key] = getattr(m, key)
            if m.description:
                spec["description"] = m.description
            sheets = ", ".join(r.sheet for r in m.ref) or "no sheet"
            lines.append(f"  - {flow(spec)}  " + comment(f"takeoff materials ({sheets})"))
    return "\n".join(lines) + "\n"


def _binding(io: IoRow, by_tag: dict[str, Equipment], with_range: bool) -> str:
    spec: dict[str, Any] = {"tag": scene_tag(io, by_tag)}
    if io.plc_tag:
        spec["plc_tag"] = io.plc_tag
    if with_range and io.range is not None:
        spec["range"] = [float(io.range[0]), float(io.range[1])]
    if with_range and io.units:
        spec["units"] = io.units
    return flow(spec) if len(spec) > 1 else spec["tag"]


def _io_lines(e: Equipment, rows: list[IoRow], model: Takeoff, *, standin: bool) -> list[str]:
    if not rows:
        return []
    by_tag = model.by_tag()
    out = ["    io:"]
    for io in rows:
        out.append(f"      {io.port}: {_binding(io, by_tag, not standin)}  "
                   + comment(f"takeoff {io.row}"))  # fmt: skip
    return out


def _standin(ctype: str, e: Equipment, rows: list[IoRow]) -> list[str]:
    """The stand-in type: a scenery body and exactly the row's I/O (note §3.4)."""
    out = [
        f"  - type: {ctype}",
        f"    description: {flow(f'PLACEHOLDER for takeoff {e.row} {e.tag} (type unknown), with its I/O rows')}",  # noqa: E501
        "    params: {length: 1.0, width: 1.0, height: 1.0}",
        "    parts:",
        "      - {id: body, type: scenery, description: Body,",
        '         position: [0, "{height} / 2", 0], size: ["{length}", "{height}", "{width}"]}',
    ]
    if not rows:
        out.append("    io: {}")
        return out
    out.append("    io:")
    first_do = next((r.port for r in rows if r.signal == "DO"), None)
    first_ao = next((r for r in rows if r.signal == "AO"), None)
    seen_di = seen_ai = False
    for r in rows:
        rng = [float(r.range[0]), float(r.range[1])] if r.range else [0.0, 100.0]
        units = f", units: {flow(r.units)}" if r.units else ""
        if r.signal == "DO":
            line, why = "{command: DO}", "a command"
        elif r.signal == "AO":
            line, why = f"{{command: AO, range: {flow(rng)}{units}}}", "a command"
        elif r.signal == "DI":
            if not seen_di and first_do:
                follows, why = first_do, "follows the first DO"
            else:
                follows, why = "false", "reads false"
            seen_di = True
            line = f"{{from: {flow(follows)}}}"
        else:
            if not seen_ai and first_ao:
                follows, why = first_ao.port, "follows the first AO"
            else:
                follows, why = repr(rng[0]), "reads the low end of its range"
            seen_ai = True
            line = f"{{from: {flow(str(follows))}, kind: AI, range: {flow(rng)}{units}}}"
        out.append(f"      {r.port}: {line}  " + comment(f"{r.row}: {why}"))
    return out


def _bore(pipe: dict[str, Any]) -> float:
    """What layout routes a pipe or duct as: its diameter, or a duct's larger side."""
    size = pipe.get("size") or {}
    if pipe.get("air"):
        return float(size.get("diameter") or max(size.get("width", 0.3), size.get("height", 0.3)))
    return float(pipe["diameter"] or 0.05)


def _pipe_lines(pipe: dict[str, Any]) -> list[str]:
    name = pipe["line"] or pipe["id"]
    lines = [
        f"  - id: {pipe['id']}  "
        + comment(
            f"takeoff {pipe['row']} (line {pipe['line'] or 'not numbered'}"
            f"{', ' + pipe['sheet'] if pipe['sheet'] else ''})"
        ),  # fmt: skip
        f"    type: {'duct' if pipe.get('air') else 'pipe'}",
        f"    description: {flow(('Duct ' if pipe.get('air') else 'Line ') + name)}",
        f"    position: {flow(pipe['position'])}",
        "    laid_out: true  " + comment(f"{LAID_OUT}: {pipe.get('note') or 'routed'}"),
        f"    from: {flow(pipe['from'])}",
        f"    to: {flow(pipe['to'])}",
    ]
    if pipe["diameter"]:
        lines.append(f"    diameter: {flow(pipe['diameter'])}")
    for key, value in (pipe.get("size") or {}).items():
        lines.append(f"    {key}: {flow(value)}")
    if pipe.get("path"):
        lines.append(f"    path: {flow(pipe['path'])}")
    return lines
