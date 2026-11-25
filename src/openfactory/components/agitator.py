"""Agitator (PLAN 5.9, ``agitator``; ADR-0005).

Behavior spec
-------------
A top-entry agitator in one ``tank``, a fitting like a heater, not a link. While ``run`` (DO) is on
it turns its impeller at ``speed_rpm``; ``running`` (DI) follows. With the level at or above
``min_level`` the impeller is covered and draws the turbulent-flow power
``P = Np·ρ·N³·D⁵`` (``power_number`` Np, ``N`` in rev/s, ``impeller_diameter`` D, the liquid's
density ρ; Rushton, Costich and Everett, "Power characteristics of mixing impellers", *Chemical
Engineering Progress* 46, 1950, pp. 395 to 404 and 467 to 476), which ``power`` (AI, kW, 0 to
``rated_kw``) reads as the motor's. Uncovered it draws nothing. The work it does goes into the
liquid as heat, the tank's energy account (as a heater's). ADR-0005's tanks are well mixed
already; the agitator does not change how a tank mixes, and models no blend time, vortex or
viscosity. Its state reports whether it runs, its power (kW) and whether the impeller is
uncovered.

Faults: ``trip`` (the motor trips: it stops and ``running`` goes false while ``run`` is on),
``uncoupled`` (its coupling has failed: ``running`` stays true and it draws nothing), the two a
program finds on its running feedback and its power; ``stuck_on``/``stuck_off`` (``running``),
``drift`` and ``noisy`` (``power``).

Geometry: the origin is the impeller's centre; the shaft rises to the tank's top and the motor
stands on it.
"""

from __future__ import annotations

from typing import Any

from openfactory.core import flownet
from openfactory.core.component import Component, num, register


@register("agitator")
class Agitator(Component):
    FAULTS = ("trip", "uncoupled", "stuck_on", "stuck_off", "drift", "noisy")

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.tank: Any = None  # the tank component, found when the network is built
        self.running = False
        self.power_kw = 0.0
        self.uncovered = False
        self.shaft_m = 1.0

    def flow_built(self, by_id: dict[str, Any]) -> None:
        self.tank = by_id[self.config.tank]  # type: ignore[attr-defined]
        tcfg = self.tank.config
        self.shaft_m = max(tcfg.position[1] + tcfg.height - self.config.position[1], 0.1)

    def step(self, dt: float) -> None:
        cfg = self.config
        node = self.tank.node
        kind = self.fault.kind if self.fault is not None else None
        self.running = bool(self.read("run", default=False)) and kind != "trip"
        self.uncovered = node.level < cfg.min_level  # type: ignore[attr-defined]
        turning = self.running and kind != "uncoupled" and not self.uncovered
        n = cfg.speed_rpm / 60  # type: ignore[attr-defined]
        watts = (
            cfg.power_number * flownet.DENSITY * n**3 * cfg.impeller_diameter**5  # type: ignore[attr-defined]
            if turning
            else 0.0
        )
        self.power_kw = watts / 1000
        node.heat_sources[self.id] = watts
        self.write("running", self.running)
        self.write("power", self.power_kw)

    def state(self) -> dict[str, Any]:
        return {"running": self.running, "power_kw": self.power_kw, "uncovered": self.uncovered}

    @classmethod
    def describe(cls, state: dict[str, Any], geometry: dict[str, Any]) -> str:
        """One sentence for ``openfactory look`` (PLAN 5.14b; :meth:`Component.describe`)."""
        out = f"running, {num(state['power_kw'], 3)} kW" if state["running"] else "stopped"
        return out + (", impeller uncovered" if state["uncovered"] else "")

    def geometry(self) -> dict[str, Any]:
        return {**super().geometry(), "tank": self.config.tank, "shaft_m": self.shaft_m}  # type: ignore[attr-defined]
