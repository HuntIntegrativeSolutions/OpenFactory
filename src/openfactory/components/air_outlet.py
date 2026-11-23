"""Air outlet (PLAN 5.8b, ``air_outlet``; ADR-0007 decision 2).

Behavior spec
-------------
Air leaving the air network to the atmosphere (a stack, an exhaust, a supply into a room): a node
of known pressure, 0 Pa gauge. It only takes air: a link that would draw air back out of it is
held shut. It counts the dry air, moist air, water and enthalpy it takes (``core/flownet.py``).
No ports. Its state reports the air it lets out, m³/h at the conditions it arrives at, and its
temperature.

Geometry: the origin is the opening.
"""

from __future__ import annotations

from typing import Any

from openfactory.core import flownet
from openfactory.core.component import Component, num, register


@register("air_outlet")
class AirOutlet(Component):
    FAULTS = ()

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.node = flownet.FixedHead(
            self.id, 0.0, temperature=self.world.ambient_c, sink_only=True
        )
        self._seen = (0.0, 0.0, 0.0)  # dry air, water, enthalpy taken so far
        self.flow_m3h = 0.0
        self.temperature_c = self.world.ambient_c

    def air_nodes(self) -> list[flownet.FixedHead]:
        return [self.node]

    def step(self, dt: float) -> None:
        n = self.node
        now = (n.received, n.water_received, n.heat_received)
        m, water, heat = (a - b for a, b in zip(now, self._seen, strict=True))
        self._seen = now
        if m <= 0 or dt <= 0:
            self.flow_m3h = 0.0
            return
        w = water / m  # what arrived this tick: its humidity, then its temperature
        self.temperature_c = (heat / m - w * flownet.H_FG) / flownet.air_cp(w)
        self.flow_m3h = m / dt * flownet.specific_volume(self.temperature_c, w) * 3600

    def state(self) -> dict[str, Any]:
        return {"flow_m3h": self.flow_m3h, "temperature_c": self.temperature_c}

    @classmethod
    def describe(cls, state: dict[str, Any], geometry: dict[str, Any]) -> str:
        """One sentence for ``openfactory look`` (PLAN 5.14b; :meth:`Component.describe`)."""
        return (
            f"letting out {num(state['flow_m3h'])} m3/h of air at "
            f"{num(state['temperature_c'], 1)} degC"
        )
