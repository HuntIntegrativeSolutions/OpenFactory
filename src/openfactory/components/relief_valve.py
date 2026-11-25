"""Relief valve (PLAN 5.9, ``relief_valve``; ADR-0005).

Behavior spec
-------------
A spring-loaded relief valve as a process element: a link of the flow network that opens at a set
pressure. It stays shut while the drop across it, from ``from`` to ``to``, is below ``set_bar``;
above it ``Q[m³/h] = Kv·√(Δp[bar] − set)``, with ``cv`` or ``kv`` its flow coefficient at full
lift, and it passes nothing backward. It lifts and reseats inside the network's solve (as a
pump's flow is solved, not set from the last tick's pressure), so it does not chatter from tick
to tick and its flow is the same at a tenth of the tick. ``lifted`` (DI, optional) reads true
while it passes flow above its set. A ``transmitter`` reads its flow (``measures: PSV_01.flow``).
Its state reports whether it is lifted and its flow, m³/h.

**It is not a sizing tool and models no safety function.** It is a process element, shut or
passing by one simple characteristic: no blowdown, no simmer, no back pressure, no chattering,
no relieving capacity rated to any code. A program taught on it learns how a process behaves when
such a valve passes; nothing here stands in for a real one's selection, sizing or certification.

Faults: ``weeping`` (its seat leaks: below its set it passes forward through ``factor`` of its
Kv, default 0.02, and ``lifted`` stays false), the fault a program finds by a flow or a level that
moves while it should be shut; ``stuck_on``/``stuck_off`` (``lifted``).

Geometry: the origin is the valve body; it is drawn joined to its ends with its spring bonnet
on top.
"""

from __future__ import annotations

import math
from typing import Any

from openfactory.components._process import link_points
from openfactory.core import flownet
from openfactory.core.component import Component, num, register

#: Flow beyond the weep (m³/s) above which it counts as lifted.
LIFT_Q = 1e-7


@register("relief_valve")
class ReliefValve(Component):
    FAULTS = ("weeping", "stuck_on", "stuck_off")

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        cfg = self.config
        self.kv = cfg.kv_value()  # type: ignore[attr-defined]
        self.link = flownet.CrackingValve(
            self.id,
            cfg.from_,  # type: ignore[attr-defined]
            cfg.to,  # type: ignore[attr-defined]
            position=tuple(cfg.position),  # type: ignore[arg-type]
            h_open=cfg.set_bar * flownet.BAR_HEAD,  # type: ignore[attr-defined]
            r=flownet.valve_resistance(self.kv, 1.0),
        )
        self.points: list[list[float]] = []
        self.lifted = False

    def flow_links(self) -> list[flownet.Link]:
        return [self.link]

    def flow_built(self, by_id: dict[str, Any]) -> None:
        self.points = link_points(by_id, self, [list(self.config.position)])

    def step(self, dt: float) -> None:
        link = self.link
        self.lifted = link.flow - link._q_weep() > LIFT_Q
        self.write("lifted", self.lifted)
        fault = self.fault
        weeping = fault is not None and fault.kind == "weeping"
        factor = float(fault.params["factor"]) if weeping else 0.0  # type: ignore[union-attr]
        link.r_weep = flownet.valve_resistance(self.kv * factor, 1.0) if weeping else math.inf

    def state(self) -> dict[str, Any]:
        return {"lifted": self.lifted, "flow_m3h": self.link.flow * 3600}

    @classmethod
    def describe(cls, state: dict[str, Any], geometry: dict[str, Any]) -> str:
        """One sentence for ``openfactory look`` (PLAN 5.14b; :meth:`Component.describe`)."""
        if state["lifted"]:
            return f"lifted, {num(state['flow_m3h'])} m3/h"
        if float(state["flow_m3h"]) > 0:
            return f"shut, weeping {num(state['flow_m3h'])} m3/h"
        return "shut"

    def geometry(self) -> dict[str, Any]:
        return {**super().geometry(), "points": self.points, "kv": self.kv}
