"""Air inlet (PLAN 5.8b, ``air_inlet``; ADR-0007 decision 2).

Behavior spec
-------------
Outside air into the air network: a node of known pressure, open to the atmosphere at 0 Pa gauge,
that gives air at ``temperature_c`` (default the scene's ``ambient_c``) and ``humidity_pct``
(%RH, turned into a humidity ratio by the saturation pressure of Alduchov and Eskridge, 1996). It
only gives air: a link that would push air into it is held shut, as an open drain never gives
liquid back. It counts the dry air, moist air, water and enthalpy it gives (``core/flownet.py``).
No ports. Its state reports the air it takes in, m³/h at its own conditions.

Geometry: the origin is the opening.
"""

from __future__ import annotations

from typing import Any

from openfactory.core import flownet
from openfactory.core.component import Component, num, register


@register("air_inlet")
class AirInlet(Component):
    FAULTS = ()

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        cfg = self.config
        t = cfg.temperature_c if cfg.temperature_c is not None else self.world.ambient_c  # type: ignore[attr-defined]
        self.node = flownet.FixedHead(
            self.id,
            0.0,
            temperature=t,
            humidity=flownet.humidity_ratio(t, cfg.humidity_pct),  # type: ignore[attr-defined]
            source_only=True,
        )
        self._given = 0.0
        self.flow_m3h = 0.0

    def air_nodes(self) -> list[flownet.FixedHead]:
        return [self.node]

    def step(self, dt: float) -> None:
        given = self.node.delivered
        v = flownet.specific_volume(self.node.temperature, self.node.humidity)
        self.flow_m3h = (given - self._given) / dt * v * 3600 if dt > 0 else 0.0
        self._given = given

    def state(self) -> dict[str, Any]:
        return {"flow_m3h": self.flow_m3h, "temperature_c": self.node.temperature}

    @classmethod
    def describe(cls, state: dict[str, Any], geometry: dict[str, Any]) -> str:
        """One sentence for ``openfactory look`` (PLAN 5.14b; :meth:`Component.describe`)."""
        return (
            f"taking in {num(state['flow_m3h'])} m3/h of air at "
            f"{num(state['temperature_c'], 1)} degC, {num(geometry['humidity_pct'], 0)} %RH"
        )

    def geometry(self) -> dict[str, Any]:
        return {**super().geometry(), "humidity_pct": self.config.humidity_pct}  # type: ignore[attr-defined]
