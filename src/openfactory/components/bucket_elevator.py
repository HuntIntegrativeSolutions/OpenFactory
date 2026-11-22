"""Bucket elevator (PLAN 5.7b, ``bucket_elevator``; ADR-0006).

Behavior spec
-------------
A carrying link of the solids network (``core/solidsnet.py``) lifting material ``height`` m from
its boot (``from``: a bin or a supply it draws from, or a feeder or another carrier that drops
into its boot) to its head (``to``: a bin, a discharge or another carrier). While ``run`` (DO) is
on it runs at its rated speed; it has no speed command. What enters its boot reaches its head
``travel_s`` later: plug flow, a ring of one slot a tick, each slot holding at most
``capacity_kg_s`` × dt, so it holds at most ``capacity_kg_s`` × ``travel_s``. **Blocked** (its
head cannot discharge a whole slot: the bin above full, or the head plugged), it keeps what is on
it, stops conveying and, in that tick, takes nothing in (ADR-0006 decision 3).

Ports: ``running`` (DI) follows ``run`` (a contactor's auxiliary contact); ``motion`` (DI) is an
underspeed switch on the boot pulley, on while the belt runs at
:data:`~openfactory.components._bulk.SPEED_SWITCH_FRACTION` (80 %) of its rated speed or more;
``plugged`` (DI), a choke switch at the head, reads true while it is blocked.

Faults: ``trip`` (its motor trips: it stops, ``running`` and ``motion`` go false while ``run`` is
on, until cleared), ``plugged`` (its head takes nothing), ``slipping`` (its belt slips on the head
pulley: it carries at ``factor`` of its speed, default 0.5, so its rate falls and its travel
time grows; ``running`` stays true and ``motion`` drops below 80 %), ``stuck_on``/``stuck_off``
(the DIs). Not a model of the failure; a picture for training (ADR-0006 decision 10).

Geometry: the origin is the centre of the boot, its inlet; the casing rises ``height`` m, and the
head's spout is ``width`` m along local +x at the top.
"""

from __future__ import annotations

from typing import Any

from openfactory.components._bulk import SPEED_SWITCH_FRACTION, chute, ridge, slip
from openfactory.core import solidsnet
from openfactory.core.component import Component, num, register


@register("bucket_elevator")
class BucketElevator(Component):
    FAULTS = ("trip", "plugged", "slipping", "stuck_on", "stuck_off")

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        cfg = self.config
        self.link = solidsnet.Carrier(self.id, cfg.from_, cfg.to,  # type: ignore[attr-defined]
                                      capacity=cfg.capacity_kg_s, travel_s=cfg.travel_s)  # type: ignore[attr-defined]  # fmt: skip
        self.running = False
        self.dt = 0.0
        self.points: list[list[float]] = []

    def solids_links(self) -> list[solidsnet.Link]:
        return [self.link]

    def solids_built(self, by_id: dict[str, Any]) -> None:
        self.points = chute(by_id, self)

    def step(self, dt: float) -> None:
        self.dt = dt
        kind = self.fault.kind if self.fault is not None else None
        self.running = bool(self.read("run", default=False)) and kind != "trip"
        self.link.speed = slip(self) if self.running else 0.0
        self.link.plugged = kind == "plugged"
        self.write("running", self.running)
        self.write("motion", self.running and self.link.speed >= SPEED_SWITCH_FRACTION)
        self.write("plugged", self.link.plugged or self.link.blocked)

    def state(self) -> dict[str, Any]:
        return {"running": self.running, "speed": self.link.speed,
                "slipping": self.running and self.link.speed < 1.0,
                "rate_kg_s": self.link.rate(self.dt), "load_kg": self.link.load,
                "load": ridge(self.link),
                "plugged": self.link.plugged or self.link.blocked}  # fmt: skip

    @classmethod
    def describe(cls, state: dict[str, Any], geometry: dict[str, Any]) -> str:
        """One sentence for ``openfactory look`` (PLAN 5.14b; :meth:`Component.describe`)."""
        if not state["running"]:
            run = "stopped"
        elif state.get("slipping"):
            run = f"running, slipping at {num(float(state['speed']) * 100, 0)} % of its speed"
        else:
            run = "running"
        plug = ", its head blocked" if state["plugged"] else ""
        return (f"{run}, {num(state['load_kg'], 1)} kg on it, "
                f"{num(state['rate_kg_s'])} kg/s at its head{plug}")  # fmt: skip

    def geometry(self) -> dict[str, Any]:
        cfg = self.config
        return {**super().geometry(), "height": cfg.height, "width": cfg.width,  # type: ignore[attr-defined]
                "points": self.points, "from": cfg.from_, "to": cfg.to}  # type: ignore[attr-defined]  # fmt: skip
