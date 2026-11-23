"""Duct (PLAN 5.8b, ``duct``; ADR-0007 decision 6).

Behavior spec
-------------
A duct run between its ``from`` and ``to`` ends, a link of the air network. Its loss is
``Δp = (f·L/D + Σk)·ρv²/2``: ``f`` the Darcy ``friction_factor`` (constant, no Reynolds
dependence, as a pipe's), ``L`` its ``length`` (default the drawn length through ``path``),
``D`` the hydraulic diameter (a round ``diameter``, or ``2·w·h/(w + h)`` of a ``width`` by
``height`` rectangle), ``Σk`` its ``fittings_k``, and the velocity ``v`` on its flow area
(``π·D²/4`` or ``w·h``), with ``ρ`` its upstream air's density at the start of the tick. With
``ua_w_per_k`` it loses heat to the scene's ambient: its outlet is
``T_amb + (T_in − T_amb)·exp(−UA/C)``, ``C = ṁ·(cp_a + w·cp_v)``, and the heat lost is counted.
No ports: a ``transmitter`` reads its ``temperature``, ``flow`` (m³/h at actual conditions),
``pressure`` (Pa, at its ``to`` end) or ``humidity`` (%RH). Its state reports flow and
temperature.

Geometry: the drawn points, scene coordinates; round or rectangular (``width`` across, local to
each run, ``height`` up). The origin places an implicit junction made with another link
downstream of it.
"""

from __future__ import annotations

import math
from typing import Any

from openfactory.components._process import link_points
from openfactory.core import flownet
from openfactory.core.component import Component, num, register


@register("duct")
class Duct(Component):
    FAULTS = ()

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        cfg = self.config
        self.link = flownet.AirResistance(
            self.id,
            cfg.from_,  # type: ignore[attr-defined]
            cfg.to,  # type: ignore[attr-defined]
            position=tuple(cfg.position),  # type: ignore[arg-type]
            ua=cfg.ua_w_per_k,  # type: ignore[attr-defined]
        )
        self.points: list[list[float]] = []
        self.length = cfg.length or 1.0  # type: ignore[attr-defined]
        self._size()

    def _size(self) -> None:
        cfg = self.config
        k = cfg.friction_factor * self.length / cfg.hydraulic_diameter() + cfg.fittings_k  # type: ignore[attr-defined]
        self.link.r_geom = flownet.air_section_resistance(k, cfg.area())  # type: ignore[attr-defined]

    def air_links(self) -> list[flownet.Link]:
        return [self.link]

    def flow_built(self, by_id: dict[str, Any]) -> None:
        """Place the ends and, without a ``length``, size the duct from its drawn length."""
        cfg = self.config
        self.points = link_points(by_id, self, [list(p) for p in cfg.path])  # type: ignore[attr-defined]
        if cfg.length is None:  # type: ignore[attr-defined]
            drawn = sum(math.dist(a, b) for a, b in zip(self.points, self.points[1:], strict=False))
            self.length = max(drawn, 0.1)
            self._size()

    def step(self, dt: float) -> None:
        pass

    def state(self) -> dict[str, Any]:
        return {"flow_m3h": flownet.flow_m3h(self.link), "temperature_c": self.link.temperature}

    @classmethod
    def describe(cls, state: dict[str, Any], geometry: dict[str, Any]) -> str:
        """One sentence for ``openfactory look`` (PLAN 5.14b; :meth:`Component.describe`)."""
        return (
            f"carrying {num(state['flow_m3h'])} m3/h of air at "
            f"{num(state['temperature_c'], 1)} degC"
        )

    def geometry(self) -> dict[str, Any]:
        cfg = self.config
        return {
            **super().geometry(),
            "points": self.points,
            "diameter": cfg.diameter,  # type: ignore[attr-defined]
            "width": cfg.width,  # type: ignore[attr-defined]
            "height": cfg.height,  # type: ignore[attr-defined]
            "length": self.length,
        }
