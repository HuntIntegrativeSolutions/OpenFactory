"""Bulk belt (PLAN 5.7b, ``bulk_belt``; ADR-0006 decision 13).

Behavior spec
-------------
A belt conveyor carrying bulk, a carrying link of the solids network (``core/solidsnet.py``)
from ``from`` (a bin or a supply it draws from, or a feeder or another carrier that drops onto
its tail) to ``to`` (a bin, a discharge or another carrier) at its head. It is not a
``belt_conveyor``: no parts ride it, and the parts world does not see it (ADR-0006 decision 7).
While ``run`` (DO) is on, the belt moves at ``speed_mps`` × ``speed`` (AO, 0 to 100 %; unbound:
100 %). Material dropped on its tail reaches its head ``length / speed_mps`` later at full speed:
plug flow, a ring of one slot a tick, each slot holding at most ``capacity_kg_s`` × dt, so the
belt holds at most ``capacity_kg_s`` × its travel time. **Blocked** (its head cannot discharge a
whole slot), it keeps its load, stops conveying and, in that tick, takes nothing in (ADR-0006
decision 3).

Ports: ``running`` (DI) follows ``run``; ``motion`` (DI) is an underspeed switch on the tail
pulley, on while the belt moves at :data:`~openfactory.components._bulk.SPEED_SWITCH_FRACTION`
(80 %) of its rated speed or more (beyond the ADR's row: added so a slipping belt can be told
from a running one); ``rate`` (AI, kg/s, 0 to ``capacity_kg_s``) is its belt scale at
``scale_at`` m from the tail (unset: mid-belt): the load per metre over a 1 m weigh span there
(at least one slot) times the belt's speed, as a weigh idler and a speed sensor give it. Kg/s on
the port; a plant's t/h is a scaling in the PLC (ADR-0006 decision 18). No totaliser: the ADR's
row has none, and the PLC integrates the rate.

Faults: ``trip`` (its motor trips: the belt stops, ``running`` and ``motion`` go false while
``run`` is on), ``slipping`` (the belt slips on its drive pulley: it moves at ``factor`` of its
speed, default 0.5, while ``running`` stays true and ``motion`` drops below 80 %; the scale reads
what it truly carries), ``stuck_on``/``stuck_off`` (the DIs), ``drift`` (the scale).

Geometry: the origin is the centre of the tail at the belt's top surface; the belt runs
``length`` along local +x, ``width`` across.
"""

from __future__ import annotations

from typing import Any

from openfactory.components._bulk import SPEED_SWITCH_FRACTION, chute, ridge, slip, speed_fraction
from openfactory.core import solidsnet
from openfactory.core.component import Component, num, register

#: The weigh span of the belt scale, m: the scale averages the load over this much belt.
SCALE_SPAN_M = 1.0


@register("bulk_belt")
class BulkBelt(Component):
    FAULTS = ("trip", "slipping", "stuck_on", "stuck_off", "drift")

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        cfg = self.config
        self.link = solidsnet.Carrier(self.id, cfg.from_, cfg.to,  # type: ignore[attr-defined]
                                      capacity=cfg.capacity_kg_s, travel_s=cfg.travel_s)  # type: ignore[attr-defined]  # fmt: skip
        self.running = False
        self.dt = 0.0
        self.scale = 0.0
        self.points: list[list[float]] = []

    def solids_links(self) -> list[solidsnet.Link]:
        return [self.link]

    def solids_built(self, by_id: dict[str, Any]) -> None:
        self.points = chute(by_id, self)

    def _scale_slots(self) -> tuple[int, int]:
        """The ring's slots under the weigh span (inlet first)."""
        cfg = self.config
        n = len(self.link.slots)
        at = cfg.length / 2 if cfg.scale_at is None else float(cfg.scale_at)  # type: ignore[attr-defined]
        per = cfg.length / n  # type: ignore[attr-defined]
        a = int(max(0.0, at - SCALE_SPAN_M / 2) / per)
        b = int(min(float(cfg.length), at + SCALE_SPAN_M / 2) / per)  # type: ignore[attr-defined]
        a = min(a, n - 1)
        return a, max(b, a + 1)

    def step(self, dt: float) -> None:
        self.dt = dt
        kind = self.fault.kind if self.fault is not None else None
        self.running = bool(self.read("run", default=False)) and kind != "trip"
        moving = speed_fraction(self) * slip(self) if self.running else 0.0
        self.link.speed = moving
        self.link.size(dt)
        a, b = self._scale_slots()
        per = self.config.length / len(self.link.slots)  # type: ignore[attr-defined]
        per_m = sum(self.link.slots[a:b]) / ((b - a) * per)  # kg per metre over the span
        self.scale = per_m * self.config.speed_mps * moving  # type: ignore[attr-defined]
        self.write("running", self.running)
        self.write("motion", self.running and moving >= SPEED_SWITCH_FRACTION)
        self.write("rate", self.scale)

    def state(self) -> dict[str, Any]:
        return {"running": self.running, "speed": self.link.speed,
                "slipping": self.fault is not None and self.fault.kind == "slipping"
                and self.running,
                "rate_kg_s": self.link.rate(self.dt), "scale_kg_s": self.scale,
                "load_kg": self.link.load, "load": ridge(self.link),
                "plugged": self.link.blocked}  # fmt: skip

    @classmethod
    def describe(cls, state: dict[str, Any], geometry: dict[str, Any]) -> str:
        """One sentence for ``openfactory look`` (PLAN 5.14b; :meth:`Component.describe`)."""
        if not state["running"]:
            run = "stopped"
        elif state.get("slipping"):
            run = f"running, slipping at {num(float(state['speed']) * 100, 0)} % of its speed"
        else:
            run = f"running at {num(float(state['speed']) * 100, 0)} %"
        plug = ", blocked at its head" if state["plugged"] else ""
        return (f"{run}, {num(state['load_kg'], 1)} kg on it, its scale reading "
                f"{num(state['scale_kg_s'])} kg/s{plug}")  # fmt: skip

    def geometry(self) -> dict[str, Any]:
        cfg = self.config
        at = cfg.length / 2 if cfg.scale_at is None else cfg.scale_at  # type: ignore[attr-defined]
        return {**super().geometry(), "length": cfg.length, "width": cfg.width,  # type: ignore[attr-defined]
                "scale_at": at, "points": self.points, "from": cfg.from_, "to": cfg.to}  # type: ignore[attr-defined]  # fmt: skip
