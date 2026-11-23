"""Fan (PLAN 5.8b, ``fan``; ADR-0007 decision 5).

Behavior spec
-------------
A fan or blower, a link of the air network from its inlet (``from``) to its outlet (``to``). Its
curve is a pump's in pressure, ``Δp = ω²·a − b·ω^(2−n)·Qⁿ`` in Pa and m³/s, fitted to its design
point by the pump's single-point rule (shutoff 133 % of ``design_pressure_pa``, or
``shutoff_pressure_pa``; no pressure at twice ``design_flow_m3h``), so its affinity laws hold by
speed: flow as ``ω``, pressure as ``ω²``, power as ``ω³``. The curve is stated at standard air,
1.2 kg/m³, and the pressure it develops is scaled by its inlet air's density (the fan law), so it
moves the same volume of hot air as of cold, and less mass. It never runs backwards; a fan that
cannot develop the pressure across it delivers nothing.

While ``run`` (DO) is on it turns at ``speed`` (AO, 0 to 100 %; unbound: 100 %), reached in the
tick it is commanded (no fan inertia). ``running`` (DI) follows ``run``, the contactor's auxiliary
contact. ``flow_sw`` (DI), an airflow switch, is on while the pressure it develops is above
``flow_sw_pa``. Its state reports the flow (m³/h at its inlet's conditions), the pressure it
develops (Pa) and its shaft power (kW, air power ``Q·Δp`` over ``efficiency``).

Faults: ``trip`` (it stops; ``running`` false while ``run`` is on), ``slipping`` (a belt drive:
it turns at ``factor`` of its speed while ``running`` stays true, and ``flow_sw`` may drop).

Geometry: the origin is the fan's centre; it is drawn joined to its ends.
"""

from __future__ import annotations

from typing import Any

from openfactory.components._process import link_points
from openfactory.core import flownet
from openfactory.core.component import Component, num, register


@register("fan")
class Fan(Component):
    FAULTS = ("trip", "slipping")

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        cfg = self.config
        q = cfg.design_flow_m3h / 3600  # type: ignore[attr-defined]
        p = cfg.design_pressure_pa  # type: ignore[attr-defined]
        shut = cfg.shutoff_pressure_pa or 1.33 * p  # type: ignore[attr-defined]
        a, b, n = flownet.pump_curve([(0.0, shut), (q, p), (2 * q, 0.0)])
        self.link = flownet.Fan(
            self.id,
            cfg.from_,  # type: ignore[attr-defined]
            cfg.to,  # type: ignore[attr-defined]
            position=tuple(cfg.position),  # type: ignore[arg-type]
            exponent=n,
            a=a,
            b=b,
            speed=0.0,
            running=False,
        )
        self.link.set_air(1 / flownet.RHO_STD, 0.0)
        self.run = False
        self.speed = 0.0
        self.points: list[list[float]] = []

    def air_links(self) -> list[flownet.Link]:
        return [self.link]

    def flow_built(self, by_id: dict[str, Any]) -> None:
        self.points = link_points(by_id, self, [list(self.config.position)])

    def pressure_pa(self) -> float:
        """Pressure it develops at its current flow, Pa."""
        return self.link.gain(self.link.flow) if self.link.running else 0.0

    def step(self, dt: float) -> None:
        self.run = bool(self.read("run", default=False))
        target = min(max(float(self.read("speed", default=100.0)) / 100, 0.0), 1.0)
        fault = self.fault.kind if self.fault is not None else None
        self.speed = target if self.run and fault != "trip" else 0.0
        slip = float(self.fault.params["factor"]) if fault == "slipping" else 1.0  # type: ignore[union-attr]
        self.link.speed = self.speed * slip
        self.link.running = self.link.speed > 0
        self.write("running", self.run and fault != "trip")
        self.write("flow_sw", self.pressure_pa() > self.config.flow_sw_pa)  # type: ignore[attr-defined]

    def state(self) -> dict[str, Any]:
        q = max(flownet.flow_m3h(self.link), 0.0)
        p = self.pressure_pa()
        return {
            "running": self.link.running,
            "speed": self.link.speed * 100,
            "flow_m3h": q,
            "pressure_pa": p,
            "power_kw": q / 3600 * p / self.config.efficiency / 1000,  # type: ignore[attr-defined]
        }

    @classmethod
    def describe(cls, state: dict[str, Any], geometry: dict[str, Any]) -> str:
        """One sentence for ``openfactory look`` (PLAN 5.14b; :meth:`Component.describe`)."""
        if not state["running"]:
            return "stopped"
        return (
            f"running at {num(state['speed'], 0)} %, {num(state['flow_m3h'])} m3/h against "
            f"{num(state['pressure_pa'], 0)} Pa, {num(state['power_kw'], 2)} kW"
        )

    def geometry(self) -> dict[str, Any]:
        return {**super().geometry(), "points": self.points}
