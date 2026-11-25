"""Scale (PLAN 5.10, ``scale``).

Behavior spec
-------------
A load-cell platform under a conveyor section: the body of a checkweigher (the library composite
``checkweigher`` puts one under a short belt). Each step it weighs the parts whose centre lies over
its platform (``length`` along local x by ``width`` along local z, about its origin) and whose
bottom rests on the platform's top, its origin's height, within 0.01 m: their ``mass_kg`` from
the emitter's part spec (1 kg when the spec gives none). ``weight`` (AI, kg, 0 to
``capacity_kg``) reads ``tare_kg`` plus that mass, through a first-order filter of ``lag_s``
(0: none), so a reading settles as a real load cell's does. It starts at its tare. A part
straddling the platform's edge counts while its centre is over it. Its state reports the weight
the cells feel (before the filter and faults) and how many parts are on it.

Faults: ``drift``, ``noisy`` (on ``weight``).

Geometry: the origin is the centre of the platform's top, at the belt top it weighs.
"""

from __future__ import annotations

from typing import Any

from openfactory.core.component import Component, num, register
from openfactory.core.geometry import to_local
from openfactory.core.sizing import ON_BELT_M


@register("scale")
class Scale(Component):
    FAULTS = ("drift", "noisy")

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.value = float(self.config.tare_kg)  # type: ignore[attr-defined]
        self.weight_kg = self.value
        self.count = 0

    def step(self, dt: float) -> None:
        cfg = self.config
        half_l, half_w = cfg.length / 2, cfg.width / 2  # type: ignore[attr-defined]
        top = cfg.position[1]
        mass, count = 0.0, 0
        for part in self.world.parts.values():
            x, _, z = to_local(cfg.position, cfg.rotation_deg, part.position)
            if abs(x) <= half_l and abs(z) <= half_w and abs(part.bottom - top) <= ON_BELT_M:
                mass += part.mass_kg
                count += 1
        self.weight_kg = cfg.tare_kg + mass  # type: ignore[attr-defined]
        self.count = count
        lag = cfg.lag_s  # type: ignore[attr-defined]
        if lag <= 0:
            self.value = self.weight_kg
        else:
            self.value += (self.weight_kg - self.value) * min(dt / lag, 1.0)
        self.write("weight", self.value)

    def state(self) -> dict[str, Any]:
        return {"weight_kg": self.weight_kg, "parts": self.count}

    @classmethod
    def describe(cls, state: dict[str, Any], geometry: dict[str, Any]) -> str:
        """One sentence for ``openfactory look`` (PLAN 5.14b; :meth:`Component.describe`)."""
        n = int(state["parts"])
        on = "nothing on it" if n == 0 else f"{n} part{'s' if n != 1 else ''} on it"
        return f"weighs {num(state['weight_kg'])} kg, {on}"

    def geometry(self) -> dict[str, Any]:
        cfg = self.config
        return {**super().geometry(), "length": cfg.length, "width": cfg.width}  # type: ignore[attr-defined]
