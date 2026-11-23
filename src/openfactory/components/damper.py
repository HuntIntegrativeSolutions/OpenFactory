"""Damper (PLAN 5.8b, ``damper``; ADR-0007 decision 7).

Behavior spec
-------------
A control or shut-off damper, a link of the air network from ``from`` to ``to``: a resistance of
``open_k`` on its face (a round ``diameter``, or ``width`` by ``height``) fully open, whose loss
rises as it closes. At blade position ``x`` (0 to 1) it passes a relative capacity
``f = leakage + (1 − leakage)·g(x)`` of its open flow at the same pressure drop, with ``g`` its
inherent ``characteristic``: ``linear`` (``g = x``) or ``equal_percentage`` (``g = R^(x−1)``, R its
``rangeability``, and 0 shut), so it is never quite tight: shut, it passes ``leakage``. Its loss
is ``open_k·ρv²/2 / f²``.

The PLC commands ``position`` (AO, 0 to 100 %); the blades travel at 100 % per ``travel_s``.
``position_fb`` (AI) reports where they are, ``opened`` (DI) is on at 99.5 % or more and
``closed`` (DI) at 0.5 % or less. While the command reads below 0 % (a ``float32`` AO only) it
goes to its ``fail`` position: ``closed``, ``open`` or ``last``. With ``position`` unbound it is a
hand damper held at ``opening`` (default 100 %). The blades start at their command. Its state
reports the blade position and command (%) and the flow (m³/h).

Faults: ``jammed`` (the blades stick where they are; its feedback stays honest), ``slow``,
``drift`` and ``noisy`` (the position feedback).

Geometry: the origin is the damper's frame; it is drawn joined to its ends.
"""

from __future__ import annotations

from typing import Any

from openfactory.components._process import link_points
from openfactory.core import flownet
from openfactory.core.component import Component, num, register


def capacity(characteristic: str, rangeability: float, leakage: float, x: float) -> float:
    """Relative flow capacity (``leakage`` to 1) at blade position ``x`` (0 to 1)."""
    x = min(max(x, 0.0), 1.0)
    g = x if characteristic == "linear" else (float(rangeability ** (x - 1)) if x > 0 else 0.0)
    return leakage + (1 - leakage) * g


@register("damper")
class Damper(Component):
    FAULTS = ("jammed", "slow", "drift", "noisy")

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        cfg = self.config
        self.command = self._command()
        self.blade = self.command
        self.link = flownet.AirResistance(
            self.id,
            cfg.from_,  # type: ignore[attr-defined]
            cfg.to,  # type: ignore[attr-defined]
            position=tuple(cfg.position),  # type: ignore[arg-type]
            r_geom=flownet.air_section_resistance(cfg.open_k, cfg.area()),  # type: ignore[attr-defined]
        )
        self._size()
        self.points: list[list[float]] = []

    def _command(self) -> float:
        cfg = self.config
        value = float(self.read("position", default=cfg.opening))  # type: ignore[attr-defined]
        if value < 0:
            fail = cfg.fail  # type: ignore[attr-defined]
            if fail == "closed":
                return 0.0
            if fail == "open":
                return 100.0
            return getattr(self, "blade", 0.0)
        return min(value, 100.0)

    def _size(self) -> None:
        cfg = self.config
        self.link.capacity = capacity(
            cfg.characteristic,  # type: ignore[attr-defined]
            cfg.rangeability,  # type: ignore[attr-defined]
            cfg.leakage,  # type: ignore[attr-defined]
            self.blade / 100,
        )

    def air_links(self) -> list[flownet.Link]:
        return [self.link]

    def flow_built(self, by_id: dict[str, Any]) -> None:
        self.points = link_points(by_id, self, [list(self.config.position)])

    def step(self, dt: float) -> None:
        self.command = self._command()
        gap = self.command - self.blade
        move = 100.0 / self.config.travel_s * self.speed_factor * dt  # type: ignore[attr-defined]
        self.blade += max(-move, min(move, gap))
        self._size()
        self.write("position_fb", self.blade)
        self.write("opened", self.blade >= 99.5)
        self.write("closed", self.blade <= 0.5)

    def state(self) -> dict[str, Any]:
        return {
            "position": self.blade,
            "command": self.command,
            "flow_m3h": flownet.flow_m3h(self.link),
        }

    @classmethod
    def describe(cls, state: dict[str, Any], geometry: dict[str, Any]) -> str:
        """One sentence for ``openfactory look`` (PLAN 5.14b; :meth:`Component.describe`)."""
        blade, command = float(state["position"]), float(state["command"])
        out = f"open {num(blade, 1)} %"
        if abs(blade - command) > 0.05:
            out += f", moving to {num(command, 1)} %"
        return f"{out}, {num(state['flow_m3h'])} m3/h"

    def geometry(self) -> dict[str, Any]:
        cfg = self.config
        return {
            **super().geometry(),
            "points": self.points,
            "diameter": cfg.diameter,  # type: ignore[attr-defined]
            "width": cfg.width,  # type: ignore[attr-defined]
            "height": cfg.height,  # type: ignore[attr-defined]
        }
