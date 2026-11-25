"""Check valve (PLAN 5.9, ``check_valve``; ADR-0005).

Behavior spec
-------------
A swing or lift check valve between its ``from`` and ``to`` ends: a link of the flow network
that passes flow only from ``from`` to ``to``. It stays shut until the drop across it passes
``cracking_bar``; above it ``Q[m³/h] = Kv·√(Δp[bar] − cracking)``, with its flow coefficient
``cv`` (US gpm at 1 psi) or ``kv`` (m³/h at 1 bar; Kv = 0.865 Cv). It opens and shuts inside the
network's solve, as a pump stops passing flow when its heads would drive it backward, so it does
not chatter from one tick to the next and a tenth of the tick gives the same flow. A drop the
other way holds it shut. No ports: a ``transmitter`` reads its flow (``measures: CV_01.flow``)
and the temperature of the stream (``CV_01.temperature``). Its state reports whether it is open
and its flow, m³/h.

Faults: ``passing`` (its disc is held off the seat: it passes backward through ``factor`` of its
Kv, default 0.2, and no longer cracks forward), the fault a program finds by a flow it should
not see or a tank that drains back.

Geometry: the origin is the valve body; it is drawn joined to its ends, an arrow showing the
way it passes.
"""

from __future__ import annotations

import math
from typing import Any

from openfactory.components._process import link_points
from openfactory.core import flownet
from openfactory.core.component import Component, num, register


@register("check_valve")
class CheckValve(Component):
    FAULTS = ("passing",)

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        cfg = self.config
        self.kv = cfg.kv_value()  # type: ignore[attr-defined]
        self.link = flownet.CrackingValve(
            self.id,
            cfg.from_,  # type: ignore[attr-defined]
            cfg.to,  # type: ignore[attr-defined]
            position=tuple(cfg.position),  # type: ignore[arg-type]
            h_open=cfg.cracking_bar * flownet.BAR_HEAD,  # type: ignore[attr-defined]
            r=flownet.valve_resistance(self.kv, 1.0),
        )
        self.points: list[list[float]] = []

    def flow_links(self) -> list[flownet.Link]:
        return [self.link]

    def flow_built(self, by_id: dict[str, Any]) -> None:
        self.points = link_points(by_id, self, [list(self.config.position)])

    def step(self, dt: float) -> None:
        fault = self.fault
        passing = fault is not None and fault.kind == "passing"
        factor = float(fault.params["factor"]) if passing else 0.0  # type: ignore[union-attr]
        self.link.r_back = flownet.valve_resistance(self.kv * factor, 1.0) if passing else math.inf

    def state(self) -> dict[str, Any]:
        return {"open": self.link.flow != 0.0, "flow_m3h": self.link.flow * 3600}

    @classmethod
    def describe(cls, state: dict[str, Any], geometry: dict[str, Any]) -> str:
        """One sentence for ``openfactory look`` (PLAN 5.14b; :meth:`Component.describe`)."""
        if not state["open"]:
            return "shut"
        way = "open" if float(state["flow_m3h"]) > 0 else "passing backward"
        return f"{way}, {num(state['flow_m3h'])} m3/h"

    def geometry(self) -> dict[str, Any]:
        return {**super().geometry(), "points": self.points, "kv": self.kv}
