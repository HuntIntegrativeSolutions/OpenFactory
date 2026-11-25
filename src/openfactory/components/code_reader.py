"""Code reader (PLAN 5.10, ``code_reader``).

Behavior spec
-------------
A fixed code reader looking at the parts going by, as a barcode or 2D code reader on a line. Each
step it looks along its beam, from its window for ``beam_length`` meters, for the nearest part or
belt (the ray test of ``color_sensor``; ``axis: -y`` looks down, ``+z`` across from one side).
With a part there whose spec gives a ``code`` (0 to 32767), ``read`` (DI) is true and ``code``
(AI) reads that code; ``code`` holds the last code read until the next, so a PLC can take it
after the part has gone. With a part there that carries no code, ``read`` is false and
``no_read`` (DI) is true: a no-read, as for a damaged or missing label. With no part, both are
false. It reads a code whole the tick the part enters: no reading time, no partial reads, no
read rate. Its state reports the last code, and whether it reads or has a no-read now.

Faults: ``no_read`` (it reads nothing: every part in its field is a no-read and ``code`` keeps
its value), ``stuck_on``/``stuck_off`` (``read`` and ``no_read``).

Geometry: the origin is the reader's window.
"""

from __future__ import annotations

from typing import Any

from openfactory.components.distance_sensor import DistanceSensor, ray_box
from openfactory.core.component import register


@register("code_reader")
class CodeReader(DistanceSensor):
    FAULTS = ("no_read", "stuck_on", "stuck_off")

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.code = 0
        self.reading = False
        self.no_read = False

    def step(self, dt: float) -> None:
        nearest, seen = float(self.config.beam_length), None
        for part in self.world.parts.values():
            lo, hi = part.aabb()
            t = ray_box(self.config.position, self.direction, lo, hi)
            if t is not None and t < nearest:
                nearest, seen = t, part
        for belt in self.world.conveyors:
            t = self._belt_hit(belt)
            if t is not None and t < nearest:
                nearest, seen = t, None  # the belt is nearer: the beam stops there
        self.distance = nearest
        blind = self.fault is not None and self.fault.kind == "no_read"
        self.reading = seen is not None and seen.code is not None and not blind
        self.no_read = seen is not None and not self.reading
        if self.reading:
            self.code = int(seen.code)  # type: ignore[union-attr, arg-type]
        self.write("read", self.reading)
        self.write("no_read", self.no_read)
        self.write("code", float(self.code))

    def state(self) -> dict[str, Any]:
        return {"code": self.code, "reading": self.reading, "no_read": self.no_read,
                "distance_m": self.distance}  # fmt: skip

    @classmethod
    def describe(cls, state: dict[str, Any], geometry: dict[str, Any]) -> str:
        """One sentence for ``openfactory look`` (PLAN 5.14b; :meth:`Component.describe`)."""
        if state["reading"]:
            return f"reads {state['code']}"
        if state["no_read"]:
            return f"no read (last code {state['code']})"
        return f"nothing in its field (last code {state['code']})"
