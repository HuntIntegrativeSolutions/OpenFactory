"""Air junction (PLAN 5.8b, ``air_junction``; ADR-0007 decision 2).

Behavior spec
-------------
A tee or plenum where ducts meet: a node of the air network whose pressure (Pa, gauge) is solved.
Air mass balances at it every tick; the air leaving it is the dry-air-mass-weighted mix of what
enters, in humidity, and the capacity-weighted mix in temperature (``core/flownet.py``). With no
flow it keeps the temperature and humidity it last had, and it starts at the scene's ambient.
No ports: a ``transmitter`` reads its ``pressure``, ``temperature`` or ``humidity``. Its state
reports all three.

Geometry: the origin is the junction point.
"""

from __future__ import annotations

import math
from typing import Any

from openfactory.core import flownet
from openfactory.core.component import Component, num, register


@register("air_junction")
class AirJunction(Component):
    FAULTS = ()

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.node = flownet.Junction(self.id, 0.0)

    def air_nodes(self) -> list[flownet.Junction]:
        return [self.node]

    def step(self, dt: float) -> None:
        pass

    def pressure_pa(self) -> float:
        return self.node.head if math.isfinite(self.node.head) else 0.0

    def state(self) -> dict[str, Any]:
        node = self.node
        return {
            "pressure_pa": self.pressure_pa(),
            "temperature_c": node.temperature,
            "humidity_pct": flownet.relative_humidity(node.temperature, node.humidity),
        }

    @classmethod
    def describe(cls, state: dict[str, Any], geometry: dict[str, Any]) -> str:
        """One sentence for ``openfactory look`` (PLAN 5.14b; :meth:`Component.describe`)."""
        return (
            f"at {num(state['pressure_pa'], 0)} Pa, {num(state['temperature_c'], 1)} degC, "
            f"{num(state['humidity_pct'], 0)} %RH"
        )
