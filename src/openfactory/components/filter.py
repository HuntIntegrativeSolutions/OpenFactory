"""Filter (PLAN 5.9, ``filter``; ADR-0005).

Behavior spec
-------------
A strainer or cartridge filter in a line: a link of the flow network whose head loss is
``r·q·|q|``, with ``r`` from its ``clean_drop_kpa`` at its ``design_flow_m3h`` (a clean element
drops that at that flow, and the square of the flow's ratio at any other). It passes flow either
way. ``dp_hi`` (DI, optional) is a differential pressure switch, true while the size of the drop
across it is at or above ``dp_switch_kpa``: it reads the size of the drop, whichever way the flow
goes. The state's ``dp_kpa`` and a transmitter's ``differential_pressure`` are signed, positive
from ``from`` to ``to``. A ``transmitter`` reads the drop
(``measures: F_01.differential_pressure``, bar), its flow (``F_01.flow``) and the stream's
temperature. Its state reports the flow (m³/h), the drop (kPa) and the volume it has caught
from since it began to blind (m³).

Faults: ``blinding`` (its element blinds with what it catches: its resistance grows by ``per_m3``,
default 0.5, of its clean resistance for every m³ through it since the fault, so the drop rises
with throughput, not with time, and a tenth of the tick blinds it the same; clearing the fault
fits a clean element), the fault a program finds on its drop and changes the element for.
``stuck_on``/``stuck_off`` (``dp_hi``).

Geometry: the origin is the filter body; it is drawn joined to its ends.
"""

from __future__ import annotations

from typing import Any

from openfactory.components._process import link_points
from openfactory.core import flownet
from openfactory.core.component import Component, num, register


@register("filter")
class Filter(Component):
    FAULTS = ("blinding", "stuck_on", "stuck_off")

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        cfg = self.config
        self.r_clean = flownet.design_resistance(cfg.design_flow_m3h, cfg.clean_drop_kpa)  # type: ignore[attr-defined]
        self.link = flownet.Resistance(
            self.id,
            cfg.from_,  # type: ignore[attr-defined]
            cfg.to,  # type: ignore[attr-defined]
            position=tuple(cfg.position),  # type: ignore[arg-type]
            r=self.r_clean,
        )
        self.points: list[list[float]] = []
        self.blinded_m3 = 0.0
        self.dp_kpa = 0.0

    def flow_links(self) -> list[flownet.Link]:
        return [self.link]

    def flow_built(self, by_id: dict[str, Any]) -> None:
        self.points = link_points(by_id, self, [list(self.config.position)])

    def step(self, dt: float) -> None:
        link = self.link
        self.dp_kpa = link.loss(link.flow) / flownet.BAR_HEAD * 100
        self.write("dp_hi", abs(self.dp_kpa) >= self.config.dp_switch_kpa)  # type: ignore[attr-defined]
        fault = self.fault
        if fault is not None and fault.kind == "blinding":
            self.blinded_m3 += abs(link.flow) * dt
            link.r = self.r_clean * (1 + float(fault.params["per_m3"]) * self.blinded_m3)
        else:
            self.blinded_m3, link.r = 0.0, self.r_clean

    def state(self) -> dict[str, Any]:
        return {
            "flow_m3h": self.link.flow * 3600,
            "dp_kpa": self.dp_kpa,
            "blinded_m3": self.blinded_m3,
        }

    @classmethod
    def describe(cls, state: dict[str, Any], geometry: dict[str, Any]) -> str:
        """One sentence for ``openfactory look`` (PLAN 5.14b; :meth:`Component.describe`)."""
        out = f"{num(state['flow_m3h'])} m3/h, {num(state['dp_kpa'])} kPa across"
        if float(state["blinded_m3"]) > 0:
            out += f", blinding ({num(state['blinded_m3'])} m3 through)"
        return out

    def geometry(self) -> dict[str, Any]:
        return {**super().geometry(), "points": self.points,
                "dp_switch_kpa": self.config.dp_switch_kpa}  # type: ignore[attr-defined]  # fmt: skip
