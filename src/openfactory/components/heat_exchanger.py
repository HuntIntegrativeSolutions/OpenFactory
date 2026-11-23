"""Heat exchanger (PLAN 5.8a, ``heat_exchanger``; ADR-0007 decision 8).

Behavior spec
-------------
A heat exchanger between two streams: liquid to liquid (a plate exchanger), liquid to air (a coil
in a duct) or air to air (a recuperator; PLAN 5.8b). It has two sides, ``hot`` and ``cold``, each a
link of the flow network with its own ``from`` and ``to`` (a tank's nozzle, a supply, drain or
junction, or another link that names the side back as ``HX_01.hot``). No liquid passes between
the sides; heat does, by the effectiveness-NTU method with a fixed overall conductance
``ua_w_per_k``: ``Q = ε·C_min·(T_hot,in − T_cold,in)``, with ``C = ρ·cp·q`` of a liquid side's
flow and ``C = ṁ·(cp_a + w·cp_v)`` of an air side's, and
``ε`` from ``NTU = UA / C_min``, the capacity ratio and the ``arrangement``, ``counterflow`` or
``parallel`` (Shah and Sekulić, *Fundamentals of Heat Exchanger Design*, Wiley, 2003,
doi:10.1002/9780470172605). The names are labels: heat goes from whichever side is hotter. A
side flowing backwards meets the other the other way round (counterflow acts as parallel). With
the flows of a tick fixed, each outlet temperature is linear in the two inlet temperatures, so
the energy solve finds both with everything else, across both networks (``core/flownet.py``); a
side with no flow passes no heat and keeps the temperature it last had. A side is in the air
network when an end names an air item. Each side is a resistance that drops ``design_drop_kpa``
(a liquid side, default 30) or ``design_drop_pa`` (an air side, default 150, at standard air) at
``design_flow_m3h``, quadratic in flow. It holds no liquid and no
heat of its own: what one side gives the other takes, every tick.

No ports: a ``transmitter`` reads a side's outlet temperature or flow
(``measures: HX_01.cold.temperature``, ``HX_01.hot.flow``). Its state reports each side's flow
(m³/h) and outlet temperature (°C), the heat it passes (kW, hot to cold), and whether it is fouled.

Faults: ``fouled`` (the plates foul: it passes heat at ``factor`` of its clean UA, default 0.5).

Geometry: the origin is the centre of the frame's foot; the frame is ``width`` across the plates
(local x), ``height`` tall and ``depth`` long (local z), turned by ``rotation_deg``. The four
connections are on the fixed cover (local −z): hot in high and hot out low on the left, cold in
low and cold out high on the right, so the streams pass in counterflow as drawn.
"""

from __future__ import annotations

import math
from typing import Any

from openfactory.core import flownet
from openfactory.core.component import Component, num, register

#: How far each connection stands off the fixed cover, m.
STUB_M = 0.12


@register("heat_exchanger")
class HeatExchanger(Component):
    FAULTS = ("fouled",)

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        cfg = self.config
        pos = tuple(float(v) for v in cfg.position)
        self.exchanger = flownet.HeatExchanger.make(
            self.id,
            cfg.ua_w_per_k,  # type: ignore[attr-defined]
            cfg.arrangement,  # type: ignore[attr-defined]
            hot=(cfg.hot.from_, cfg.hot.to),  # type: ignore[attr-defined]
            cold=(cfg.cold.from_, cfg.cold.to),  # type: ignore[attr-defined]
            r_hot=0.0,
            r_cold=0.0,
            position=pos,  # type: ignore[arg-type]
        )
        for side in self.exchanger.sides():
            spec = cfg.side(side.role)  # type: ignore[attr-defined]
            if spec.network == "air":  # PLAN 5.8b: a coil in a duct, a recuperator
                side.fluid = "air"
                side.r_geom = flownet.air_design_resistance(spec.design_flow_m3h, spec.drop_pa())
                side.set_air(1 / flownet.RHO_STD, 0.0)
            else:
                side.r = flownet.design_resistance(spec.design_flow_m3h, spec.drop_kpa())
        self.points: dict[str, list[list[float]]] = {}

    def side(self, role: str) -> flownet.HeatExchangerSide:
        return self.exchanger.hot if role == "hot" else self.exchanger.cold

    def flow_links(self) -> list[flownet.Link]:
        return [s for s in self.exchanger.sides() if s.fluid == "liquid"]

    def air_links(self) -> list[flownet.Link]:
        return [s for s in self.exchanger.sides() if s.fluid == "air"]

    def port_point(self, role: str, end: str) -> list[float]:
        """Scene point of a connection: ``role`` ``hot`` or ``cold``, ``end`` ``inlet`` or
        ``outlet``, standing off the fixed cover."""
        cfg = self.config
        w, h, d = cfg.width, cfg.height, cfg.depth  # type: ignore[attr-defined]
        high = (role == "hot") == (end == "inlet")
        lx, ly, lz = (-w / 4 if role == "hot" else w / 4), (0.8 if high else 0.2) * h, -d / 2
        lz -= STUB_M
        a = math.radians(float(cfg.rotation_deg or 0.0))
        x, y, z = (float(v) for v in cfg.position)
        # the turn of footprints.turned: about +y, counterclockwise seen from above
        return [
            x + lx * math.cos(a) + lz * math.sin(a),
            y + ly,
            z - lx * math.sin(a) + lz * math.cos(a),
        ]

    def flow_built(self, by_id: dict[str, Any]) -> None:
        """Each side's drawn run: its ``from`` end to its inlet, its outlet to its ``to`` end."""
        from openfactory.components._process import end_point

        for role in ("hot", "cold"):
            cfg = self.config.side(role)  # type: ignore[attr-defined]
            inlet, outlet = self.port_point(role, "inlet"), self.port_point(role, "outlet")
            view = _SideView(self, role, cfg)
            # an end on another link or side is joined right at this side's connection
            first = (
                inlet
                if _is_link(by_id, cfg.from_)
                else end_point(by_id, view, "from", tuple(inlet))
            )
            last = (
                outlet if _is_link(by_id, cfg.to) else end_point(by_id, view, "to", tuple(outlet))
            )
            self.points[role] = [first, inlet, outlet, last]

    def step(self, dt: float) -> None:
        fault = self.fault
        self.exchanger.factor = float(fault.params["factor"]) if fault is not None else 1.0

    def state(self) -> dict[str, Any]:
        ex = self.exchanger
        return {
            "hot_flow_m3h": flownet.flow_m3h(ex.hot),
            "cold_flow_m3h": flownet.flow_m3h(ex.cold),
            "hot_out_c": ex.hot.temperature,
            "cold_out_c": ex.cold.temperature,
            "duty_kw": ex.duty_w / 1000,
            "fouled": self.fault is not None,
        }

    @classmethod
    def describe(cls, state: dict[str, Any], geometry: dict[str, Any]) -> str:
        """One sentence for ``openfactory look`` (PLAN 5.14b; :meth:`Component.describe`)."""
        return (
            f"passing {num(state['duty_kw'], 1)} kW; hot out {num(state['hot_out_c'], 1)} degC "
            f"at {num(state['hot_flow_m3h'])} m3/h, cold out {num(state['cold_out_c'], 1)} degC "
            f"at {num(state['cold_flow_m3h'])} m3/h"
        )

    def geometry(self) -> dict[str, Any]:
        cfg = self.config
        return {
            **super().geometry(),
            "width": cfg.width,  # type: ignore[attr-defined]
            "height": cfg.height,  # type: ignore[attr-defined]
            "depth": cfg.depth,  # type: ignore[attr-defined]
            "hot_points": self.points.get("hot", []),
            "cold_points": self.points.get("cold", []),
            # an air side (PLAN 5.8b), only when there is one, so liquid scenes keep their bytes
            **{f"{s.role}_fluid": "air" for s in self.exchanger.sides() if s.fluid == "air"},
        }


def _is_link(by_id: dict[str, Any], ref: str) -> bool:
    from openfactory.core.schema import AIR_LINK_TYPES, LINK_TYPES

    return by_id[ref.partition(".")[0]].type in (*LINK_TYPES, *AIR_LINK_TYPES, "heat_exchanger")


class _SideView:
    """A side seen as a link component, for :func:`end_point`: its config's ``from``/``to`` and
    the exchanger's position."""

    def __init__(self, owner: HeatExchanger, role: str, cfg: Any) -> None:
        self.id = f"{owner.id}.{role}"
        self.type = "heat_exchanger"
        self.config = _SideConfig(cfg, owner.config.position)


class _SideConfig:
    def __init__(self, side: Any, position: Any) -> None:
        self.from_, self.to, self.position = side.from_, side.to, position
