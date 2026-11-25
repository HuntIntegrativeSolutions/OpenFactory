"""Transmitter (PLAN 3.2, ``transmitter``; ADR-0005 decision 7).

Behavior spec
-------------
A generic 4-20 mA-style transmitter of one process value, ``measures``: a tank's ``level`` (m),
``temperature`` (°C) or ``fraction.<ingredient>`` (%), a link's ``flow`` (m³/h: a pipe, valve or
pump, positive from its ``from`` to its ``to``), a junction's (or consumer drain's) ``pressure``
(bar, gauge), or a heat exchanger side's outlet ``temperature`` or ``flow``
(``HX_01.cold.temperature``, PLAN 5.8a). PLAN 5.9: a liquid link's ``temperature`` (the
stream's, its inlet's the way it flows), a tank's ``pressure`` (gauge at its bottom, bar, from
its level) and a filter's ``differential_pressure`` (the drop across it, bar).
``pv`` (AI) reads it over ``range`` in ``units`` (default
by quantity), so under ``int16_scaled`` raw 0 to 32767 spans the range as 4 to 20 mA would.
``lag_s`` is a first-order filter; ``noise`` adds Gaussian noise of that fraction of the span, drawn
from the transmitter's own seeded generator so a run replays and no other random draw shifts. It
reads the value the network left this tick.

Faults: ``drift`` and ``noisy`` (as for any AI), ``stuck_on``/``stuck_off`` (pv reads the top or
the bottom of its range), ``signal_fail`` (the loop fails and pv reads the NAMUR NE 43 failure
level: 3.6 mA, a 40th of the span below its range, or with ``high=1`` 21 mA, 1/16 above it).
Under ``float32`` the PLC sees those values; under ``int16_scaled`` the raw count clamps at 0 or
32767 (ADR-0003), so a PLC sees the bottom or the top of the range.

Geometry: the origin is where it is drawn.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from openfactory.core import flownet
from openfactory.core.component import Component, num, register
from openfactory.core.schema import AIR_TYPES, LINK_TYPES


@register("transmitter")
class Transmitter(Component):
    FAULTS = ("drift", "noisy", "stuck_on", "stuck_off", "signal_fail")

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._read: Callable[[], float] = lambda: 0.0
        self.value: float | None = None
        self._noise = self.world.rng(f"{self.id}:noise")

    def flow_built(self, by_id: dict[str, Any]) -> None:
        name, quantity, *rest = self.config.measures.split(".")  # type: ignore[attr-defined]
        target = by_id[name]
        if quantity == "moisture":  # PLAN 5.8c: a bin's contents, a carrier's product out
            self._read = _moisture_reader(target)
            return
        if target.type == "dryer":  # its air side; its temperature is its zone's
            self._read = _link_reader(target.air, quantity)
            return
        if target.type == "heat_exchanger":  # HX_01.cold.temperature: that side's outlet
            side = target.side(quantity)
            if rest[0] == "temperature":
                self._read = lambda: side.temperature
            elif rest[0] == "humidity":
                self._read = lambda: flownet.relative_humidity(side.temperature, side.humidity)
            else:
                self._read = lambda: flownet.flow_m3h(side)
            return
        if target.type in AIR_TYPES:  # PLAN 5.8b: an air point
            self._read = _air_reader(target, quantity)
            return
        if quantity == "differential_pressure":  # PLAN 5.9: the drop across a filter, bar
            link = target.link
            self._read = lambda: link.loss(link.flow) / flownet.BAR_HEAD
            return
        if quantity == "temperature" and target.type in LINK_TYPES:  # PLAN 5.9: its stream
            self._read = _stream_reader(target.link)
            return
        if quantity == "pressure" and target.type == "tank":  # PLAN 5.9: at its bottom, gauge
            self._read = lambda: target.node.level / flownet.BAR_HEAD
            return
        if quantity == "level":
            self._read = lambda: target.node.level
        elif quantity == "temperature":
            self._read = lambda: target.node.temperature
        elif quantity == "fraction":
            self._read = lambda: target.node.fractions.get(rest[0], 0.0) * 100
        elif quantity == "flow":
            self._read = lambda: target.link.flow * 3600
        else:
            self._read = lambda: target.node.pressure_bar

    def step(self, dt: float) -> None:
        cfg = self.config
        lo, hi = cfg.range  # type: ignore[attr-defined]
        span = hi - lo
        measured = self._read()
        lag = cfg.lag_s  # type: ignore[attr-defined]
        if self.value is None or lag <= 0:
            self.value = measured
        else:
            self.value += (measured - self.value) * min(dt / lag, 1.0)
        pv = self.value
        if cfg.noise > 0:  # type: ignore[attr-defined]
            pv += self._noise.gauss(0.0, cfg.noise * span)  # type: ignore[attr-defined]
        kind = self.fault.kind if self.fault is not None else None
        if kind == "stuck_on":
            pv = hi
        elif kind == "stuck_off":
            pv = lo
        elif kind == "signal_fail":
            high = bool(self.fault.params["high"])  # type: ignore[union-attr]
            pv = lo + span * (17 / 16 if high else -0.4 / 16)  # 21 mA or 3.6 mA on 4-20 mA
        self.write("pv", pv)

    def state(self) -> dict[str, Any]:
        return {"pv": self.raw.get("pv", 0.0)}

    @classmethod
    def describe(cls, state: dict[str, Any], geometry: dict[str, Any]) -> str:
        """One sentence for ``openfactory look`` (PLAN 5.14b; :meth:`Component.describe`)."""
        source, quantity, *rest = str(geometry["measures"]).split(".")
        if quantity in ("hot", "cold"):  # a heat exchanger's side
            source, quantity, rest = f"{source} {quantity} side", rest[0], []
        units = {"level": "m", "temperature": "degC", "fraction": "%", "flow": "m3/h",
                 "humidity": "%RH", "pressure": geometry.get("pressure_units", "bar"),
                 "differential_pressure": "bar"}  # fmt: skip
        unit = units.get(quantity, "bar")
        what = f"{source} {quantity}" + (f" {rest[0]}" if rest else "")
        return f"reads {num(state['pv'])} {unit} ({what})"

    def geometry(self) -> dict[str, Any]:
        out = {**super().geometry(), "measures": self.config.measures}  # type: ignore[attr-defined]
        if self.config._air:  # type: ignore[attr-defined]
            out["pressure_units"] = "Pa"
        return out


def _air_reader(target: Any, quantity: str) -> Callable[[], float]:
    """What a transmitter reads on an air link (at its ``to`` end, for pressure) or junction."""
    import math

    link = getattr(target, "link", None)
    if link is not None:
        return _link_reader(link, quantity)
    node = target.node

    def head(n: Any) -> float:
        return n.head if math.isfinite(n.head) else 0.0

    if quantity == "temperature":
        return lambda: node.temperature  # type: ignore[no-any-return]
    if quantity == "pressure":
        return lambda: head(node)
    return lambda: flownet.relative_humidity(node.temperature, node.humidity)


def _link_reader(link: Any, quantity: str) -> Callable[[], float]:
    """What a transmitter reads on an air link: its outlet's temperature, flow (m³/h actual),
    pressure at its ``to`` end, or humidity (%RH; a dryer's is what it gives the air)."""
    import math

    if quantity == "temperature":
        return lambda: link.temperature  # type: ignore[no-any-return]
    if quantity == "flow":
        return lambda: flownet.flow_m3h(link)
    if quantity == "pressure":
        return lambda: (lambda n: n.head if math.isfinite(n.head) else 0.0)(link.end[0])  # type: ignore[no-any-return]
    w = (lambda: link.w_out) if isinstance(link, flownet.DryerAir) else (lambda: link.humidity)
    return lambda: flownet.relative_humidity(link.temperature, w())


def _stream_reader(link: Any) -> Callable[[], float]:
    """The temperature of the liquid in a link (PLAN 5.9): its inlet's, the way it flows; with
    no flow, its ``from`` end's."""

    def read() -> float:
        node = link.end[0] if link.flow < 0 else link.start[0]
        return node.temperature  # type: ignore[no-any-return]

    return read


def _moisture_reader(target: Any) -> Callable[[], float]:
    """Moisture, % wet basis (PLAN 5.8c): a bin's contents; a carrier's (or a dryer's) product at
    its outlet, holding its last reading while none is there."""
    if target.type == "bin":
        return target.moisture  # type: ignore[no-any-return]
    if target.type == "dryer":
        return lambda: target.moisture  # type: ignore[no-any-return]
    ring = target.link
    last = [0.0]

    def read() -> float:
        now = ring.moisture() if ring.water else None
        if now is not None:
            last[0] = now
        return last[0]

    return read
