"""Burner (PLAN 5.8c, ``burner``; ADR-0007 decision 9).

This scene models no burner management and no combustion safety.

Behavior spec
-------------
A heat source in an air stream for a temperature loop, a link of the air network from ``from``
to ``to`` and nothing else: no fuel, no flame, no combustion, no flue gas, no ignition, no purge,
no interlock, no safety function of any kind. While it fires it adds ``firing × max_kw`` of heat
to the air passing through it, so its air leaves at ``T_in + Q / (ṁ·(cp_a + w·cp_v))``
(``core/flownet.py``, "Burners and dryers"). Its pressure drop is a resistance from
``design_air_m3h`` and ``design_drop_pa``.

``run`` (DO) is its fire command and ``firing_rate`` (AO, 0 to 100 %; unbound: 100 %) its firing
rate, held at ``min_fire_pct`` or above while it fires (its turndown). ``flame`` (DI) is a
training signal for the program's logic, not a model of a flame detector: it goes true
``light_off_s`` after ``run`` while at least ``min_air_kg_s`` of air flows through it, and false
at once when ``run`` drops, the air falls below that, or the ``flame_out`` fault is set. With
``flame`` false it adds no heat, and with less than ``min_air_kg_s`` of air through it in a tick it
adds none in that tick (the no-flow rule): nothing heats still air, and nothing runs away. Its
heat is not clamped: lint warns (W221) when its full fire on its minimum air would raise that air
by more than 500 K.

Faults: ``flame_out`` (no flame and no heat until cleared), ``drift`` (its firing rate drifts by
``rate`` % a second from what is commanded). No fault makes it fire when it is not commanded to,
or fire with no air.

Geometry: the origin is the burner's centre, in its duct; it is drawn joined to its ends.
"""

from __future__ import annotations

from typing import Any

from openfactory.components._process import link_points
from openfactory.core import flownet
from openfactory.core.component import Component, num, register


@register("burner")
class Burner(Component):
    FAULTS = ("flame_out", "drift")

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        cfg = self.config
        self.link = flownet.Burner(
            self.id,
            cfg.from_,  # type: ignore[attr-defined]
            cfg.to,  # type: ignore[attr-defined]
            position=tuple(cfg.position),  # type: ignore[arg-type]
            r_geom=flownet.air_design_resistance(cfg.design_air_m3h, cfg.design_drop_pa),  # type: ignore[attr-defined]
            min_air=cfg.min_air_kg_s,  # type: ignore[attr-defined]
        )
        self.link.set_air(1 / flownet.RHO_STD, 0.0)
        self.run = False
        self.flame = False
        self.lit_s = 0.0
        self.firing = 0.0
        self.points: list[list[float]] = []

    def air_links(self) -> list[flownet.Link]:
        return [self.link]

    def flow_built(self, by_id: dict[str, Any]) -> None:
        self.points = link_points(by_id, self, [list(self.config.position)])

    @property
    def heat_added(self) -> float:
        """Heat it has given the air, J."""
        return self.link.heat_added

    def step(self, dt: float) -> None:
        cfg = self.config
        self.run = bool(self.read("run", default=False))
        kind = self.fault.kind if self.fault is not None else None
        air = self.link.flow >= cfg.min_air_kg_s  # type: ignore[attr-defined]
        if self.run and air and kind != "flame_out":
            self.lit_s += dt
        else:
            self.lit_s = 0.0
        self.flame = self.lit_s >= cfg.light_off_s - 1e-9 and self.lit_s > 0  # type: ignore[attr-defined]
        command = min(max(float(self.read("firing_rate", default=100.0)), 0.0), 100.0)
        if kind == "drift":
            command += float(self.fault.params["rate"]) * self.fault.elapsed_s  # type: ignore[union-attr]
        self.firing = min(max(command, cfg.min_fire_pct), 100.0) if self.flame else 0.0  # type: ignore[attr-defined]
        self.link.heat_w = self.firing / 100 * cfg.max_kw * 1000  # type: ignore[attr-defined]
        self.write("flame", self.flame)

    def state(self) -> dict[str, Any]:
        return {
            "run": self.run,
            "flame": self.flame,
            "flame_out": self.fault is not None and self.fault.kind == "flame_out",
            "firing_pct": self.firing,
            "heat_kw": self.link.heat_w / 1000,
            "flow_m3h": max(flownet.flow_m3h(self.link), 0.0),
            "temperature_c": self.link.temperature,
        }

    @classmethod
    def describe(cls, state: dict[str, Any], geometry: dict[str, Any]) -> str:
        """One sentence for ``openfactory look`` (PLAN 5.14b; :meth:`Component.describe`)."""
        if not state["flame"]:
            what = "commanded to fire, no flame" if state["run"] else "off"
            return f"{what}; air out at {num(state['temperature_c'], 1)} degC"
        return (
            f"firing at {num(state['firing_pct'], 0)} % ({num(state['heat_kw'], 1)} kW to the "
            f"air), air out at {num(state['temperature_c'], 1)} degC"
        )

    def geometry(self) -> dict[str, Any]:
        return {**super().geometry(), "points": self.points}
