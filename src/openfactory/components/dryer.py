"""Dryer (PLAN 5.8c, ``dryer``; ADR-0007 decision 10).

Behavior spec
-------------
A continuous dryer (a rotary drum or a belt dryer), in two networks at once:

- **Its product side** is a carrier of the solids network (``core/solidsnet.py``) from ``from``
  to ``to``: a ring of slots with ``capacity_kg_s`` and ``travel_s``, run, blocked and stopped as
  a screw is (ADR-0006 decision 3). Each slot holds dry solid, its water and its enthalpy.
- **Its air side** is a link of the air network from ``air_from`` to ``air_to``, a resistance
  from ``design_air_m3h`` and ``design_drop_pa``.

Between them is **one well-mixed zone** with heat capacity ``zone_heat_capacity_kj_per_k`` and a
loss ``ua_w_per_k`` to the scene's ambient. Each tick the zone and the product on the ring come to
one temperature by a backward Euler step (``core/flownet.py``, "Burners and dryers"), with the air
in, the loss, and the water driven off: each slot loses water toward its material's
``equilibrium_moisture`` at the first-order rate of Lewis (1921), ``k = drying_constant_per_s ×
(T − T_amb) / (design_air_c − T_amb)``, none at or below ambient and never below the equilibrium.
That water enters the air, which leaves at the zone's temperature. The step is a weighted mean of
the old temperature and what pulls on it, so the zone never overshoots at any air flow or tick.
Product leaves at the zone's temperature; product just in joins the zone at the next step.

Ports: ``run`` (DO), ``speed`` (AO, unbound: 100 %), ``running``, ``motion`` and ``plugged`` (DI)
as a carrier's; ``temp`` (AI, °C) the zone's temperature, the exhaust temperature a program
controls on; ``moisture`` (AI, % wet basis) the product's at its outlet, an on-line moisture meter
(it holds its last reading while no product is at the outlet).

Faults: ``trip``, ``plugged``, ``slipping`` (factor of its speed), ``stuck_on``/``stuck_off``,
``drift`` (the AIs), ``wet_feed`` (the product entering carries ``factor`` times its water, default
1.5; the extra water is counted so the balances still close).

Geometry: the origin is the centre of its product inlet end; the drum runs ``length`` along local
+x, ``diameter`` across.
"""

from __future__ import annotations

from typing import Any

from openfactory.components._bulk import _ahead, chute, ridge, slip, speed_fraction
from openfactory.core import flownet, solidsnet
from openfactory.core.component import Component, num, register

#: Default ``wet_feed`` factor.
WET_FEED_FACTOR = 1.5


@register("dryer")
class Dryer(Component):
    FAULTS = ("trip", "plugged", "slipping", "stuck_on", "stuck_off", "drift", "wet_feed")

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        cfg = self.config
        material = cfg._material
        cs = material.specific_heat * 1000 if material is not None else 1500.0
        self.link = solidsnet.DryerRing(self.id, cfg.from_, cfg.to,  # type: ignore[attr-defined]
                                        capacity=cfg.capacity_kg_s, travel_s=cfg.travel_s,  # type: ignore[attr-defined]
                                        solid_cp=cs)  # fmt: skip
        self.air = flownet.DryerAir(
            self.id,
            cfg.air_from,  # type: ignore[attr-defined]
            cfg.air_to,  # type: ignore[attr-defined]
            position=tuple(cfg.position),  # type: ignore[arg-type]
            r_geom=flownet.air_design_resistance(cfg.design_air_m3h, cfg.design_drop_pa),  # type: ignore[attr-defined]
            capacity=cfg.zone_heat_capacity_kj_per_k * 1000,  # type: ignore[attr-defined]
            zone_ua=cfg.ua_w_per_k,  # type: ignore[attr-defined]
            design_c=cfg.design_air_c,  # type: ignore[attr-defined]
            drying=material.drying_constant_per_s if material is not None else 0.0,
            equilibrium=material.dry_basis(material.equilibrium_moisture) if material else 0.0,
            solid_cp=cs,
            ring=self.link,
        )
        self.air.set_air(1 / flownet.RHO_STD, 0.0)
        self.running = False
        self.turning = False
        self.moisture = 0.0
        self.dt = 0.0
        self.points: list[list[float]] = []

    def solids_links(self) -> list[solidsnet.Link]:
        return [self.link]

    def air_links(self) -> list[flownet.Link]:
        return [self.air]

    def solids_built(self, by_id: dict[str, Any]) -> None:
        self.points = chute(by_id, self)

    def air_point(self, end: str) -> list[float]:
        """Where its air side joins a duct: over its feed end (``inlet``) or over its discharge
        end (``outlet``), on top of the drum."""
        cfg = self.config
        along = 0.0 if end == "inlet" else cfg.length  # type: ignore[attr-defined]
        return _ahead(self, along, cfg.diameter / 2 + 0.3)  # type: ignore[attr-defined]

    # -- what the balances read ---------------------------------------------------------------

    def zone_heat(self) -> float:
        """The zone's own enthalpy, J above 0 °C (the product on the ring is the solids')."""
        return self.air.capacity * self.air.temperature

    @property
    def heat_lost(self) -> float:
        return self.air.heat_lost

    @property
    def water_injected(self) -> float:
        return self.link.injected_water

    @property
    def heat_injected(self) -> float:
        return self.link.injected_heat

    @property
    def evaporated_last(self) -> float:
        return self.air.evaporated_last

    def step(self, dt: float) -> None:
        self.dt = dt
        kind = self.fault.kind if self.fault is not None else None
        self.running = bool(self.read("run", default=False)) and kind != "trip"
        self.turning = self.running
        self.link.speed = speed_fraction(self) * slip(self) if self.running else 0.0
        self.link.plugged = kind == "plugged"
        self.link.wet_factor = (
            float(self.fault.params.get("factor", WET_FEED_FACTOR))  # type: ignore[union-attr]
            if kind == "wet_feed"
            else 1.0
        )
        at_outlet = self.link.moisture() if self.link.water else None
        if at_outlet is not None:
            self.moisture = at_outlet
        self.write("running", self.running)
        self.write("motion", self.turning and self.link.speed > 0)
        self.write("plugged", self.link.plugged or self.link.blocked)
        self.write("temp", self.air.temperature)
        self.write("moisture", self.moisture)

    def state(self) -> dict[str, Any]:
        t = self.air.span or self.dt or 1.0
        return {
            "running": self.running,
            "turning": self.turning,
            "temperature_c": self.air.temperature,
            "moisture_pct": self.moisture,
            "evaporating_kg_h": self.air.evaporated_last / t * 3600,
            "air_m3h": max(flownet.flow_m3h(self.air), 0.0),
            "rate_kg_s": self.link.rate(self.dt),
            "load_kg": self.link.load,
            "load": ridge(self.link),
            "plugged": self.link.plugged or self.link.blocked,
        }

    @classmethod
    def describe(cls, state: dict[str, Any], geometry: dict[str, Any]) -> str:
        """One sentence for ``openfactory look`` (PLAN 5.14b; :meth:`Component.describe`)."""
        run = "turning" if state["turning"] else "stopped"
        plug = ", blocked at its outlet" if state["plugged"] else ""
        return (
            f"{run}, zone at {num(state['temperature_c'], 1)} degC, "
            f"{num(state['load_kg'], 1)} kg of product on it leaving at "
            f"{num(state['moisture_pct'], 1)} % moisture, driving off "
            f"{num(state['evaporating_kg_h'], 1)} kg/h of water{plug}"
        )

    def geometry(self) -> dict[str, Any]:
        cfg = self.config
        return {**super().geometry(), "length": cfg.length, "diameter": cfg.diameter,  # type: ignore[attr-defined]
                "points": self.points, "from": cfg.from_, "to": cfg.to,  # type: ignore[attr-defined]
                "air_from": cfg.air_from, "air_to": cfg.air_to}  # type: ignore[attr-defined]  # fmt: skip
