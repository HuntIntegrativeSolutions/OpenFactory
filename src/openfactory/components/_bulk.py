"""Helpers shared by the bulk components (PLAN 5.7a, ADR-0006): where material leaves and enters
each one, for the viewer's chutes."""

from __future__ import annotations

import math
from typing import Any


def _ahead(comp: Any, along: float, rise: float) -> list[float]:
    """The point ``along`` metres along the component's local +x and ``rise`` up."""
    from openfactory.core.geometry import to_world

    at = to_world(tuple(comp.config.position), float(comp.config.rotation_deg), (along, rise, 0.0))
    return [float(v) for v in at]


def outlet_point(comp: Any) -> list[float]:
    """Where material leaves ``comp``: a bin's outlet, a screw's far end, a feeder's body."""
    cfg = comp.config
    if comp.type == "screw_conveyor":
        slope = math.radians(cfg.incline_deg)
        return _ahead(comp, cfg.length * math.cos(slope), cfg.length * math.sin(slope))
    if comp.type == "bucket_elevator":  # its head's spout, beside the casing's top
        return _ahead(comp, cfg.width, cfg.height)
    if comp.type == "bulk_belt":
        return _ahead(comp, cfg.length, 0.0)
    if comp.type == "dryer":  # its discharge end, under the drum
        return _ahead(comp, cfg.length, -cfg.diameter / 2)
    return [float(v) for v in comp.config.position]


def inlet_point(comp: Any) -> list[float]:
    """Where material enters ``comp``: the centre of a bin's top, a screw's inlet end, a
    feeder's body, a discharge."""
    if comp.type == "bin":
        return _ahead(comp, 0.0, comp.config.level_span)
    return [float(v) for v in comp.config.position]


def chute(by_id: dict[str, Any], me: Any) -> list[list[float]]:
    """The points a link's chutes are drawn through: from its ``from`` end's outlet, through its
    own body (a feeder's) or its inlet (a screw's), and from its outlet to its ``to`` end's
    inlet."""
    src, dst = by_id[me.config.from_], by_id[me.config.to]
    return [outlet_point(src), inlet_point(me), outlet_point(me), inlet_point(dst)]


def speed_fraction(comp: Any) -> float:
    """A feeder's speed command (``speed``, %, unbound: 100 %) as a fraction 0 to 1."""
    return min(max(float(comp.read("speed", default=100.0)), 0.0), 100.0) / 100.0


#: Segments the viewer draws a carrier's load in (its ring averaged).
SEGMENTS = 16
#: An underspeed switch (an elevator's or a bulk belt's ``motion``) is on at this fraction of
#: rated speed or more (PLAN 5.7b).
SPEED_SWITCH_FRACTION = 0.8


def ridge(link: Any, segments: int = SEGMENTS) -> list[float]:
    """A carrier's fill along it, 0 to 1, inlet first, averaged into ``segments``."""
    fill = link.fill()
    if not fill:
        return [0.0] * segments
    n = len(fill)
    out = []
    for k in range(segments):
        a, b = k * n // segments, max((k + 1) * n // segments, k * n // segments + 1)
        part = fill[a : min(b, n)] or [0.0]
        out.append(round(sum(part) / len(part), 4))
    return out


def slip(comp: Any) -> float:
    """The fraction of its speed a carrier keeps: ``factor`` while ``slipping``, else 1."""
    fault = comp.fault
    return float(fault.params["factor"]) if fault is not None and fault.kind == "slipping" else 1.0
