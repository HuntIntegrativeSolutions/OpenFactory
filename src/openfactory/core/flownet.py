"""Flow network solver (PLAN 3.1, ADR-0005; design and sources: docs/research/flownet-design.md).

Behavior spec
-------------
The process plant is an incompressible liquid network solved quasi-statically once per tick.
**Nodes** are tanks, supplies and open drains, whose head is known during a solve, and junctions,
whose head is solved. **Links** are pipes, valves and pumps between two node ends. A tank end
names a nozzle (``TK_01.bottom``): under the liquid surface it sees the tank's head, above it
its own elevation, and a nozzle at or above the surface passes no outflow. A link end may name
another link, which joins the two through an implicit junction at the downstream link's
position (ADR-0005 decision 3).

Each link relates the head drop across it to its flow ``q`` (m³/s, positive from its ``from``
end to its ``to`` end):

- resistance (pipe, valve): ``h_from - h_to = r·q·|q|``, and ``r·Q_LIN·q`` below ``Q_LIN``
  (3.6 L/h), so the slope stays above zero at zero flow, as EPANET 2.2's low-flow linear
  relation does; above ``Q_LIN`` the loss is exactly quadratic.
- pump: ``h_to - h_from = ω²·A - B·ω^(2-n)·qⁿ`` for ``q >= 0``, with relative speed ``ω``
  (EPANET 2.2 manual, equation 12.2); it never runs backwards.
- demand (a junction with a demand, ADR-0005 decision 4): a virtual link to a fixed head at the
  junction's elevation plus ``minimum_head``, with ``h - (z + P0) = R·d²``, ``R = (Pf - P0)/D²``,
  so the full demand ``D`` flows at or above ``Pf`` of pressure head and none at or below
  ``P0`` (Wagner's model, manual equations 12.13 to 12.17).

The solve is the Global Gradient Algorithm (Todini and Pilati; manual §12.1, equations 12.5 to
12.12): linearize every open link at its current flow, solve the junction heads from flow
continuity (dense Gaussian elimination with partial pivoting), update every flow, repeat until
the summed flow change is below ``ACCURACY`` of the summed flow and every link's head error is
below ``HEAD_TOL``, at most ``MAX_ITERATIONS`` times (a solve that reaches the cap is counted in
:attr:`Network.stats` and its last iterate used). Then the status checks, from every available
link open at the start of each solve: a pump whose lift reaches its speed-adjusted shutoff head
closes (EPANET's pump rule), a pump or a ``check_valve`` pipe with reverse flow closes, a link
drawing out of a tank through a dry nozzle closes, a link that would draw liquid out of an open
drain (``sink_only``) closes, and a closed one reopens when its heads would drive flow the
allowed way; the solve repeats while statuses change, at most ``MAX_STATUS_ROUNDS`` times.
Junctions that no open link connects to a node of known head carry no flow (their links are
idle this solve).

**Integration** (manual §12.1, "Extended period analysis", adapted to a fixed tick): tank
volumes advance by forward Euler with the solved flows. Where a tank's level would fall to a
nozzle it is drawing out of before the tick ends, the tick is split there (at most
``MAX_SPLITS`` times per tick): every tank advances to that moment, the nozzle runs dry, and the
network is solved again for the rest of the tick. A tank above its height overflows: its level
holds and the excess is counted in :attr:`Tank.overflow`. So the change in all tank volumes
equals the supplies' delivery minus the drains' receipt minus overflow, every tick, to rounding.

Each tank is well mixed: its temperature and ingredient fractions take the inflows' by an exact
heat and volume balance, plus any heat a heater adds (:attr:`Tank.heat_w`).

**Temperature through the links** (PLAN 5.8a, ADR-0007 decision 1). With the flows of a solve
fixed, :meth:`Network.solve_temperatures` finds every junction's temperature and every link's
outlet temperature from the nodes that hold state (tanks, supplies, drains). A plain link passes
its inlet's temperature on; a :class:`HeatExchanger`'s side leaves at a temperature linear in its
own inlet's and the other side's (effectiveness-NTU, Shah and Sekulić, *Fundamentals of Heat
Exchanger Design*, Wiley, 2003, doi:10.1002/9780470172605); a junction is the flow-weighted mean of
what enters it. The relations are taken as a graph of what depends on what, split into strongly
connected parts (Tarjan) and solved in flow order: a part of one unknown by substitution, summed
in scene order exactly as the mixing before 5.8a summed it, so a network with no heat exchanger
gives the same bits; a loop (a recirculation with no tank in it, or two streams coupled through
an exchanger) by dense Gaussian elimination. The no-flow rule (ADR-0007 decision 1, ruled
2026-11-22): a junction no flow enters and a link with no flow keep the temperature they last
had, and so does a loop that only itself feeds (any one temperature satisfies it), so the
elimination never meets a singular matrix. Junctions and exchanger sides start at the scene's
ambient (``Network.build(..., ambient=)``). Links and junctions hold no liquid, so none of this
stores energy: the enthalpy each tank, supply and drain gains or gives is counted
(``heat_added``, ``heat_delivered``, ``heat_received``, ``overflow_heat``, J above 0 °C), and the
tanks' enthalpy changes by exactly what those counters say, every tick, to rounding.

**Burners and dryers** (PLAN 5.8c, ADR-0007 decisions 9 and 10). A :class:`Burner` is an air
link that adds ``heat_w`` to the air through it while that air is at least ``min_air`` kg/s: its
outlet is ``T_in + Q / (ṁ·(cp_a + w·cp_v))``, a constant term in the solve; below its minimum air,
or with no flow, it adds nothing (the no-flow rule). It models no fuel and no combustion. A
:class:`DryerAir` is a dryer's air side with its zone: one unknown, always solved, for the zone
and the product on the dryer's ring (:mod:`openfactory.core.solidsnet`'s :class:`DryerRing`)
together, by a backward Euler step. With ``C`` the zone's heat capacity, ``A = C + Σ(D·c_s +
W·c_w)`` over the ring's slots, ``H0 = C·T_old + Σ H`` their enthalpy,
``G = t·ṁ·(cp_a + w_in·cp_v)``
the air's, ``U = t·UA`` the loss's and ``e`` the water evaporated in the step, energy balances
exactly when ``T·(A + G + U) + e·(h_fg + (cp_v − c_w)·T) = H0 + G·T_in + U·T_amb``. The drying is
Lewis's first-order rate toward the equilibrium, ``k = k_d·(T − T_amb)/(T_d − T_amb)``, so ``e =
β·(T − T_amb)`` with ``β = t·k_d/(T_d − T_amb)·Σ max(W − X_e·D, 0)``: the balance is a quadratic in
``T``, solved in closed form (the root that tends to the linear one as the vapour term vanishes).
Below ambient it is solved again with no drying, and where the rate would take a slot below its
equilibrium in the step, with all the excess driven off. Every weight is non-negative, so the zone
never overshoots at any flow or tick. The air leaves at the zone's temperature carrying ``w_in +
e/(ṁ·t)``; a solve with a dryer runs its humidity and temperatures twice (three in a loop through
one, up to :data:`DRYER_PASSES`), so what flows downstream carries the water the zone gave. The
water and enthalpy go to the ring's slots when the air network takes its accounts, once a step.

Properties are water's at 20 °C:
NIST Chemistry WebBook (SRD 69), density 998.21 kg/m³ and Cp 4.1841 kJ/(kg·K) at 0.101 MPa
(IAPWS-95), read 2026-11-07.

Deterministic: no clock, no randomness; links, nodes and junctions are visited in the order
given; tolerances and caps are fixed.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from typing import Any

from openfactory.core.kinematics import GRAVITY

#: Water at 20 °C, 0.101 MPa (NIST SRD 69, IAPWS-95).
DENSITY = 998.21  # kg/m³
SPECIFIC_HEAT = 4184.1  # J/(kg·K)
#: Heat capacity of a cubic metre of water, J/(m³·K).
RHO_CP = DENSITY * SPECIFIC_HEAT
#: Metres of water per bar (1e5 Pa / (ρ·g)), about 10.21.
BAR_HEAD = 1e5 / (DENSITY * GRAVITY)
#: Flow below which a resistance's loss turns linear (m³/s, 3.6 L/h).
Q_LIN = 1e-6
#: Convergence: summed |Δq| over summed |q|, and the largest head error (m).
ACCURACY = 1e-6
HEAD_TOL = 1e-3
MAX_ITERATIONS = 40
MAX_STATUS_ROUNDS = 5
MAX_SPLITS = 5
#: A tank level within this of a nozzle's height counts as at the nozzle (m).
LEVEL_EPS = 1e-9
#: Slope outside a demand's limits (m per m³/s), EPANET's "high resistance".
R_HIGH = 1e8
#: Smallest flow a pump's slope is taken at (m³/s), so a pump near shutoff keeps a slope.
Q_PUMP_MIN = 1e-5


# --- air (PLAN 5.8b, ADR-0007 decisions 2 and 4) -------------------------------------------------
#: Standard atmosphere, Pa: the pressure air density is taken at (ADR-0007 decision 2).
P_ATM = 101325.0
#: Molar masses (kg/mol) of dry air (Lemmon, Jacobsen, Penoncello and Friend, J. Phys. Chem. Ref.
#: Data 29 (3), 2000, doi:10.1063/1.1285884) and of water (NIST Chemistry WebBook, SRD 69), and
#: the molar gas constant (CODATA 2018).
M_AIR = 0.0289586
M_WATER = 0.01801528
R_MOLAR = 8.314462618
R_AIR = R_MOLAR / M_AIR  # J/(kg·K), about 287.117
#: Water over dry air, by molar mass, about 0.62210.
EPSILON = M_WATER / M_AIR
#: Specific heats, J/(kg·K), constant (ADR-0007 decision 4): dry air at 20 °C (Lemmon et al.
#: 2000) and water vapour as an ideal gas near 20 °C (NIST SRD 69); water's latent heat at 0 °C,
#: J/kg (NIST SRD 69).
CP_AIR = 1006.1
CP_VAPOUR = 1864.0
H_FG = 2500.9e3
#: Standard air, kg/m³, the density a fan's and an air side's design point is stated at (ANSI/AMCA
#: 210 standard air).
RHO_STD = 1.2
#: 0 °C in kelvin.
KELVIN = 273.15


def specific_volume(t_c: float, w: float) -> float:
    """Volume of moist air per kilogram of dry air, m³/kg, at the standard atmosphere: an ideal
    gas of dry air and vapour, ``R_air·T·(1 + w/ε)/p``."""
    return R_AIR * (t_c + KELVIN) * (1 + w / EPSILON) / P_ATM


def moist_density(t_c: float, w: float) -> float:
    """Density of moist air, kg/m³: ``(1 + w) / v``."""
    return (1 + w) / specific_volume(t_c, w)


def air_cp(w: float) -> float:
    """Heat capacity of moist air per kilogram of dry air, J/(kg·K): ``cp_a + w·cp_v``."""
    return CP_AIR + w * CP_VAPOUR


def air_enthalpy(t_c: float, w: float) -> float:
    """Enthalpy of moist air above 0 °C per kilogram of dry air, J/kg:
    ``cp_a·T + w·(h_fg + cp_v·T)``."""
    return CP_AIR * t_c + w * (H_FG + CP_VAPOUR * t_c)


def saturation_pressure(t_c: float) -> float:
    """Saturation vapour pressure over water, Pa: Alduchov and Eskridge, "Improved Magnus Form
    Approximation of Saturation Vapor Pressure", J. Appl. Meteor. 35 (4), 1996,
    doi:10.1175/1520-0450(1996)035<0601:IMFAOS>2.0.CO;2, ``6.1094·exp(17.625·T/(T + 243.04))``
    hPa."""
    return 610.94 * math.exp(17.625 * t_c / (t_c + 243.04))


def relative_humidity(t_c: float, w: float) -> float:
    """Relative humidity, %RH, of air at ``t_c`` holding ``w`` kg water per kg dry air."""
    e = P_ATM * w / (EPSILON + w)
    return 100.0 * e / saturation_pressure(t_c)


def humidity_ratio(t_c: float, rh_pct: float) -> float:
    """Humidity ratio, kg water per kg dry air, of air at ``t_c`` and ``rh_pct`` %RH."""
    e = rh_pct / 100.0 * saturation_pressure(t_c)
    if e >= P_ATM:
        raise FlowNetError(
            f"{rh_pct:g} %RH at {t_c:g} °C is more water than air holds at the standard "
            f"atmosphere (its vapour pressure would be {e / 1000:.0f} kPa)"
        )
    return EPSILON * e / (P_ATM - e)


class FlowNetError(ValueError):
    """A network that cannot be built: an unknown end, a nozzle a tank does not have."""


# --- nodes ---------------------------------------------------------------------------------------


@dataclass(eq=False)
class Tank:
    """An open tank of constant cross-section ``area`` (m²) and ``height`` (m); its bottom is at
    ``elevation``. ``nozzles`` maps names to heights above the bottom."""

    id: str
    elevation: float
    area: float
    height: float
    volume: float
    nozzles: dict[str, float]
    temperature: float = 20.0
    fractions: dict[str, float] = field(default_factory=dict)
    #: Heat added to the liquid (W), set before the tick; 0 by default.
    heat_w: float = 0.0
    #: Net heat from each heater on this tank (W, its power less the tank's loss), by heater id.
    heat_sources: dict[str, float] = field(default_factory=dict)
    #: Liquid that overflowed the top, in total (m³).
    overflow: float = 0.0
    #: Energy accounts (J; enthalpy above 0 °C): heat added (heaters, ``heat_w``) and the
    #: enthalpy that overflowed, in total. Not in any state, so recordings do not carry them.
    heat_added: float = 0.0
    overflow_heat: float = 0.0
    known_head = True

    @property
    def level(self) -> float:
        return self.volume / self.area

    @property
    def capacity(self) -> float:
        return self.area * self.height

    @property
    def head(self) -> float:
        """Elevation of the liquid surface."""
        return self.elevation + self.level

    def nozzle_head(self, nozzle: str) -> float:
        """Head a link sees at ``nozzle``: the surface, or the nozzle itself when above it."""
        return max(self.head, self.elevation + self.nozzles[nozzle])

    def dry(self, nozzle: str) -> bool:
        """True when the level is at or below ``nozzle``: no outflow through it."""
        return self.level <= self.nozzles[nozzle] + LEVEL_EPS


@dataclass(eq=False)
class FixedHead:
    """A supply (head = elevation + pressure) or an open drain (head = elevation): a node whose
    head never changes and that delivers or takes whatever the network asks."""

    id: str
    elevation: float
    pressure_bar: float = 0.0
    temperature: float = 20.0
    fractions: dict[str, float] = field(default_factory=dict)
    #: Liquid this node has delivered into the network (m³) and taken out of it (m³).
    delivered: float = 0.0
    received: float = 0.0
    #: The enthalpy of what it delivered and of what it took (J, above 0 °C).
    heat_delivered: float = 0.0
    heat_received: float = 0.0
    #: An open drain: it takes liquid but never gives any back (a link would draw air).
    sink_only: bool = False
    #: An air inlet: it gives air but never takes any (PLAN 5.8b).
    source_only: bool = False
    #: Air only (PLAN 5.8b): its humidity ratio (kg/kg), and what it gave and took: moist air
    #: and water, kg (its ``delivered``/``received`` count dry air, kg).
    humidity: float = 0.0
    mass_delivered: float = 0.0
    mass_received: float = 0.0
    water_delivered: float = 0.0
    water_received: float = 0.0
    known_head = True

    @property
    def head(self) -> float:
        return self.elevation + self.pressure_bar * BAR_HEAD


@dataclass(eq=False)
class Junction:
    """A node whose head is solved. With a ``demand`` (m³/s) it draws that flow out of the
    network, pressure-dependently (module docstring), and counts it in ``received``."""

    id: str
    elevation: float
    demand: float = 0.0
    required_head: float = 2.0
    minimum_head: float = 0.0
    head: float = math.nan
    temperature: float = 20.0
    fractions: dict[str, float] = field(default_factory=dict)
    received: float = 0.0
    #: The enthalpy of what its demand drew (J, above 0 °C).
    heat_received: float = 0.0
    #: An air junction's humidity ratio, kg/kg (PLAN 5.8b).
    humidity: float = 0.0
    known_head = False

    @property
    def pressure_bar(self) -> float:
        return (self.head - self.elevation) / BAR_HEAD if math.isfinite(self.head) else 0.0


Node = Tank | FixedHead | Junction


# --- links ---------------------------------------------------------------------------------------


@dataclass(eq=False)
class Link:
    """A pipe, valve or pump between ``from_ref`` and ``to_ref`` (a node id, ``TANK.nozzle``, or
    another link's id). ``position`` places an implicit junction made with this link downstream.
    Subclasses give :meth:`loss` (head drop from ``from`` to ``to`` at flow ``q``) and
    :meth:`slope` (its derivative, kept above zero)."""

    id: str
    from_ref: str
    to_ref: str
    position: tuple[float, float, float] = (0.0, 0.0, 0.0)
    #: Flow (m³/s), positive from ``from`` to ``to``; kept between ticks as the next start.
    flow: float = 0.0
    #: Closed by a status check in this solve (reverse flow, a dry nozzle); every solve starts
    #: with it clear.
    held_closed: bool = False
    #: Ends after :meth:`Network.build`: (node, nozzle or None).
    start: tuple[Node, str | None] | None = None
    end: tuple[Node, str | None] | None = None
    #: This link only passes flow from ``from`` to ``to`` (a pump, a check valve).
    forward_only = False

    def available(self) -> bool:
        """Open as commanded (a valve not shut, a pump running)."""
        return True

    def loss(self, q: float) -> float:
        raise NotImplementedError

    def slope(self, q: float) -> float:
        raise NotImplementedError

    def zero_flow_drive(self) -> float:
        """Head drop from ``from`` to ``to`` that would just start forward flow (0 for a
        resistance, minus the shutoff head for a pump)."""
        return 0.0


@dataclass(eq=False)
class Resistance(Link):
    """A pipe or valve: ``loss = r·q·|q|`` (linear below ``Q_LIN``); ``r`` in s²/m⁵, ``math.inf``
    when shut."""

    r: float = 0.0
    check_valve: bool = False

    @property
    def forward_only(self) -> bool:  # type: ignore[override]
        return self.check_valve

    def available(self) -> bool:
        return math.isfinite(self.r)

    def loss(self, q: float) -> float:
        return self.r * q * max(abs(q), Q_LIN)

    def slope(self, q: float) -> float:
        return self.r * (2 * abs(q) if abs(q) >= Q_LIN else Q_LIN)


@dataclass(eq=False)
class Pump(Link):
    """A pump with head gain ``ω²·shutoff - coefficient·ω^(2-n)·qⁿ`` at relative speed ``speed``
    (0 to 1) while ``running``. See :func:`pump_curve` for the coefficients."""

    shutoff: float = 10.0
    coefficient: float = 1.0
    exponent: float = 2.0
    speed: float = 1.0
    running: bool = False
    forward_only = True

    def available(self) -> bool:
        return self.running and self.speed > 0

    def gain(self, q: float) -> float:
        w = self.speed
        return (
            w * w * self.shutoff
            - self.coefficient * w ** (2 - self.exponent) * max(q, 0.0) ** self.exponent
        )

    def loss(self, q: float) -> float:
        return -self.gain(q) + (R_HIGH * q if q < 0 else 0.0)

    def slope(self, q: float) -> float:
        if q < 0:
            return R_HIGH
        w, n = self.speed, self.exponent
        return n * self.coefficient * w ** (2 - n) * max(q, Q_PUMP_MIN) ** (n - 1)

    def zero_flow_drive(self) -> float:
        return -self.speed * self.speed * self.shutoff


@dataclass(eq=False)
class CrackingValve(Link):
    """A check or relief valve (PLAN 5.9): shut until the head drop across it passes ``h_open``
    (m), then ``h_open + r·q²`` on top; forward only, like a pump, so the solve opens and shuts
    it within the tick (``zero_flow_drive`` is ``h_open``, as a pump's is minus its shutoff).

    ``r_back`` finite: it passes backward through ``r_back`` and cracks at 0 (a passing check
    valve, its disc held off the seat), one resistance either way.

    ``r_weep`` finite: it leaks forward below its set (a weeping relief valve). It then has two
    modes, chosen by the solve's status rounds (:meth:`restatus`) as a link's open or closed
    state is: *seated*, a plain resistance ``r_weep``; *lifted*, ``h_open + r·(q − q_w)²`` with
    ``q_w`` the weep's flow at ``h_open`` (the weep held at its value at the set while it lifts,
    a small simplification of two paths in parallel). Each mode alone is convex, so Newton's
    steps do not cycle across the kink between them."""

    h_open: float = 0.0
    r: float = 0.0
    r_back: float = math.inf
    r_weep: float = math.inf
    #: Weeping only: which mode this solve is in (kept between ticks as the next start).
    lifted: bool = False

    @property
    def forward_only(self) -> bool:  # type: ignore[override]
        return not math.isfinite(self.r_back)

    def available(self) -> bool:
        return math.isfinite(self.r)

    def _weeping(self) -> bool:
        return math.isfinite(self.r_weep) and not math.isfinite(self.r_back)

    def _q_weep(self) -> float:
        return math.sqrt(self.h_open / self.r_weep) if self._weeping() else 0.0

    def _seated(self) -> bool:
        return self._weeping() and not self.lifted

    def loss(self, q: float) -> float:
        if math.isfinite(self.r_back):  # passing: one resistance either way
            r = self.r if q >= 0 else self.r_back
            return r * q * max(abs(q), Q_LIN)
        if self._seated():
            return self.r_weep * q * max(abs(q), Q_LIN)
        x = q - self._q_weep()
        if x < 0:
            return self.h_open + R_HIGH * x
        return self.h_open + self.r * x * max(x, Q_LIN)

    def slope(self, q: float) -> float:
        if math.isfinite(self.r_back):
            r = self.r if q >= 0 else self.r_back
            return r * (2 * abs(q) if abs(q) >= Q_LIN else Q_LIN)
        if self._seated():
            return self.r_weep * (2 * abs(q) if abs(q) >= Q_LIN else Q_LIN)
        x = q - self._q_weep()
        if x < 0:
            return R_HIGH
        return self.r * (2 * x if x >= Q_LIN else Q_LIN)

    def zero_flow_drive(self) -> float:
        return 0.0 if math.isfinite(self.r_back) or self._seated() else self.h_open

    def restatus(self, drop: float) -> bool:
        """Weeping only: lift when the drop passes its set, seat when the lifted solve's flow
        falls under the weep's. True when the mode changed."""
        if not self._weeping():
            self.lifted = False
            return False
        if not self.lifted and drop > self.h_open:
            self.lifted = True
            return True
        if self.lifted and self.flow < self._q_weep():
            self.lifted = False
            return True
        return False


@dataclass(eq=False)
class _DemandLink(Link):
    """A demand junction's virtual link to its fixed outlet head (module docstring)."""

    junction: Junction | None = None

    def _r(self) -> float:
        j = self.junction
        assert j is not None
        return (j.required_head - j.minimum_head) / (j.demand * j.demand)

    def loss(self, q: float) -> float:
        d = self.junction.demand  # type: ignore[union-attr]
        if q < 0:
            return R_HIGH * q
        if q > d:
            return self._r() * d * max(d, Q_LIN) + R_HIGH * (q - d)
        return self._r() * q * max(q, Q_LIN)

    def slope(self, q: float) -> float:
        d = self.junction.demand  # type: ignore[union-attr]
        if q < 0 or q > d:
            return R_HIGH
        return self._r() * (2 * q if q >= Q_LIN else Q_LIN)


# --- the heat exchanger (PLAN 5.8a, ADR-0007 decision 8) ---------------------------------------


#: Within this of a capacity ratio of 1, counterflow's effectiveness is taken at its limit.
CR_BALANCED = 1e-7


def effectiveness(ntu: float, cr: float, arrangement: str) -> float:
    """Effectiveness of a two-stream exchanger at ``ntu`` = UA / C_min and capacity ratio ``cr``
    = C_min / C_max (Shah and Sekulić 2003, the counterflow and parallel-flow relations):
    counterflow ``(1 − e)/(1 − Cr·e)``, ``e = exp(−NTU·(1 − Cr))``, and ``NTU/(1 + NTU)`` at
    ``Cr = 1``; parallel ``(1 − exp(−NTU·(1 + Cr)))/(1 + Cr)``."""
    if ntu <= 0:
        return 0.0
    if arrangement == "parallel":
        return (1 - math.exp(-ntu * (1 + cr))) / (1 + cr)
    if abs(1 - cr) < CR_BALANCED:
        return ntu / (1 + ntu)
    e = math.exp(-ntu * (1 - cr))
    return (1 - e) / (1 - cr * e)


@dataclass(eq=False)
class HeatExchangerSide(Resistance):
    """One side of a :class:`HeatExchanger`: a resistance of the network whose outlet leaves at
    ``temperature`` (°C), which the energy solve sets while it flows and keeps while it does
    not. Its id is ``EXCHANGER.hot`` or ``EXCHANGER.cold``."""

    exchanger: HeatExchanger | None = None
    role: str = "hot"
    temperature: float = 20.0
    #: ``liquid`` or ``air`` (PLAN 5.8b): an air side's ``r_geom`` is ``Δp / (ρ·Q²)`` at its
    #: design point, and ``r`` is set from it each tick (:meth:`set_air`).
    fluid: str = "liquid"
    r_geom: float = 0.0
    humidity: float = 0.0
    volume: float = 1 / RHO_STD

    def set_air(self, v: float, w: float) -> None:
        self.volume = v
        self.r = self.r_geom * (1 + w) * v


@dataclass(eq=False)
class HeatExchanger:
    """Two sides that pass heat and no liquid (ADR-0007 decision 8): ``Q = ε·C_min·(T_hot,in −
    T_cold,in)`` with ``ε`` from :func:`effectiveness` at ``NTU = factor·ua / C_min``,
    ``C = ρ·cp·|q|``.
    ``factor`` is 1 clean and less fouled. A side with no flow passes no heat. A side flowing
    from its ``to`` end to its ``from`` end meets the other side the other way round, so one
    reversed side turns ``counterflow`` into ``parallel`` and the reverse."""

    id: str
    ua: float
    arrangement: str
    hot: HeatExchangerSide
    cold: HeatExchangerSide
    factor: float = 1.0
    #: Heat passed from the hot side to the cold in the last solve (W; negative if the cold side
    #: was the hotter).
    duty_w: float = 0.0

    @classmethod
    def make(
        cls,
        eid: str,
        ua: float,
        arrangement: str,
        hot: tuple[str, str],
        cold: tuple[str, str],
        r_hot: float,
        r_cold: float,
        position: tuple[float, float, float] = (0.0, 0.0, 0.0),
    ) -> HeatExchanger:
        sides = [
            HeatExchangerSide(f"{eid}.{role}", a, b, position=position, r=r, role=role)
            for role, (a, b), r in (("hot", hot, r_hot), ("cold", cold, r_cold))
        ]
        ex = cls(eid, ua, arrangement, sides[0], sides[1])
        for side in sides:
            side.exchanger = ex
        return ex

    def sides(self) -> list[HeatExchangerSide]:
        return [self.hot, self.cold]

    def shares(self) -> tuple[float, float]:
        """``(x_hot, x_cold)``: each side's outlet is ``(1 − x)·T_own,in + x·T_other,in``, with
        ``x = ε·C_min / C_own``; (0, 0) when either side has no flow. A side's ``C`` is
        ``ρ·cp·q`` of liquid or ``ṁ·(cp_a + w·cp_v)`` of air (its ``humidity``)."""
        q_h, q_c = abs(self.hot.flow), abs(self.cold.flow)
        if q_h == 0.0 or q_c == 0.0:
            return 0.0, 0.0
        c_h, c_c = capacity_rate(self.hot), capacity_rate(self.cold)
        c_min, c_max = min(c_h, c_c), max(c_h, c_c)
        arrangement = self.arrangement
        if (self.hot.flow < 0) != (self.cold.flow < 0):
            arrangement = "parallel" if arrangement == "counterflow" else "counterflow"
        eps = effectiveness(self.factor * self.ua / c_min, c_min / c_max, arrangement)
        return min(eps * c_min / c_h, 1.0), min(eps * c_min / c_c, 1.0)


@dataclass(eq=False)
class _Constant:
    """A constant term of the energy solve (a burner's rise, a dryer's own terms)."""

    temperature: float


#: Water's specific heat in a product, J/(kg·K): the liquid network's (constant, ADR-0005).
C_WATER = SPECIFIC_HEAT
#: Passes of the humidity and temperature solve when a dryer is in it (a loop through one needs
#: them to settle; with none it settles in two).
DRYER_PASSES = 40


@dataclass(eq=False)
class Burner(Resistance):
    """A burner in the air network (PLAN 5.8c): a resistance ``r_geom`` from its design point that
    adds ``heat_w`` to the air through it while that is at least ``min_air`` kg/s of dry air."""

    r_geom: float = 0.0
    fluid = "air"
    temperature: float = 20.0
    humidity: float = 0.0
    volume: float = 1 / RHO_STD
    heat_w: float = 0.0
    min_air: float = 0.1
    #: Heat it gave the air in total (J), and whether it gave any in the last solve.
    heat_added: float = 0.0
    firing: bool = False

    def set_air(self, v: float, w: float) -> None:
        self.volume = v
        self.r = self.r_geom * (1 + w) * v

    def heats(self) -> bool:
        return self.heat_w > 0.0 and self.flow >= self.min_air


@dataclass(eq=False)
class DryerAir(Resistance):
    """A dryer's air side and zone (PLAN 5.8c, ADR-0007 decision 10; module docstring, "Burners
    and dryers"). ``temperature`` is the zone's (and its air's out); ``ring`` the dryer's product
    ring in the solids network, set by the component."""

    r_geom: float = 0.0
    fluid = "air"
    temperature: float = 20.0
    humidity: float = 0.0
    volume: float = 1 / RHO_STD
    #: Zone heat capacity (J/K), loss (W/K), design temperature (°C), drying constant (1/s),
    #: equilibrium water per kg dry solid, dry solid's specific heat (J/(kg·K)).
    capacity: float = 50e3
    zone_ua: float = 0.0
    #: The zone's temperature at the start of the solve's step.
    zone_old: float = 20.0
    design_c: float = 120.0
    drying: float = 0.0
    equilibrium: float = 0.0
    solid_cp: float = 1500.0
    ambient: float = 20.0
    ring: Any = None
    #: Humidity it gives the air, kg water per kg dry air (its inlet's plus what it drove off).
    w_out: float = 0.0
    #: The last solve's evaporation (kg) and the step it was for (s), until it is applied.
    pending: float = 0.0
    span: float = 0.0
    _a: float = 0.0
    _h0: float = 0.0
    _x: float = 0.0
    evaporated: float = 0.0
    evaporated_last: float = 0.0
    heat_lost: float = 0.0

    def set_air(self, v: float, w: float) -> None:
        self.volume = v
        self.r = self.r_geom * (1 + w) * v

    def _excess(self) -> float:
        ring = self.ring
        if ring is None or not ring.water:
            return 0.0
        xe = self.equilibrium
        return sum(max(w - xe * d, 0.0) for w, d in zip(ring.water, ring.slots, strict=True))

    def prepare_zone(self) -> None:
        """Take the ring's sums once for a solve (the ring does not change during it):
        ``(A, H0)``, the zone and the ring's heat capacity (J/K) and enthalpy (J), and the water
        above equilibrium (kg)."""
        ring = self.ring
        if ring is None or not ring.water:
            self._a, self._h0, self._x = self.capacity, self.capacity * self.zone_old, 0.0
            return
        dry, water, heat = sum(ring.slots), sum(ring.water), sum(ring.heat)
        self._a = self.capacity + dry * self.solid_cp + water * C_WATER
        self._h0 = self.capacity * self.zone_old + heat
        self._x = self._excess()

    def solve_zone(self, t_in: float, t: float) -> float:
        """The zone's temperature at the end of a step of ``t`` s with air in at ``t_in``; sets
        :attr:`pending` (the water it drives off) and :attr:`w_out` (module docstring)."""
        m = abs(self.flow)
        amb = self.ambient
        a, h0 = self._a, self._h0
        g = t * m * air_cp(self.humidity) if m > 0.0 else 0.0
        u = t * self.zone_ua
        rhs = h0 + g * t_in + u * amb
        base = a + g + u
        excess = self._x if m > 0.0 and self.drying > 0.0 and self.design_c > amb else 0.0
        e = 0.0
        temp = rhs / base
        if excess > 0.0 and temp > amb:
            beta = t * self.drying / (self.design_c - amb) * excess
            d = CP_VAPOUR - C_WATER
            a2, a1 = beta * d, base + beta * (H_FG - d * amb)
            a0 = -(rhs + beta * H_FG * amb)
            disc = a1 * a1 - 4 * a2 * a0
            if disc < 0.0:  # only far outside a dryer (a hot air on a tiny zone; review of 5.8c)
                raise FlowNetError(
                    f"dryer {self.id}: its zone's heat balance has no solution with air in at "
                    f"{t_in:.1f} °C; the zone is too small for its air and product"
                )
            temp = -2 * a0 / (a1 + math.sqrt(disc))
            e = beta * (temp - amb)
            if temp <= amb:
                e, temp = 0.0, rhs / base
            elif e > excess:  # the rate would pass the equilibrium in this step: all of it
                e = excess
                temp = (rhs - e * H_FG) / (base + e * d)
        self.pending, self.span = e, t
        self.w_out = self.humidity + (e / (m * t) if m > 0.0 else 0.0)
        return temp

    def apply(self) -> None:
        """Move the solve's evaporation off the ring and bring the ring to the zone's
        temperature; count the zone's loss (call once a step, after the solve)."""
        t, e, temp = self.span, self.pending, self.temperature
        ring = self.ring
        if ring is not None and ring.water:
            excess = self._x
            xe = self.equilibrium
            share = e / excess if excess > 0.0 else 0.0
            for i, (d, w) in enumerate(zip(ring.slots, ring.water, strict=True)):
                left = w - share * max(w - xe * d, 0.0) if share < 1.0 else min(w, xe * d)
                ring.water[i] = left
                ring.heat[i] = (d * self.solid_cp + left * C_WATER) * temp
        self.heat_lost += t * self.zone_ua * (temp - self.ambient)
        self.evaporated += e
        self.evaporated_last = e
        self.pending = 0.0


def flow_m3h(lk: Link) -> float:
    """A link's flow on a port, m³/h: liquid's volume flow, or air's at actual conditions (its
    dry-air mass flow times the specific volume at its inlet), positive from ``from`` to ``to``."""
    if getattr(lk, "fluid", "liquid") == "air":
        return lk.flow * lk.volume * 3600  # type: ignore[attr-defined]
    return lk.flow * 3600


def capacity_rate(lk: Link) -> float:
    """Heat capacity rate of what a flowing link carries, W/K: ``ρ·cp·|q|`` of liquid, or
    ``|ṁ|·(cp_a + w·cp_v)`` of air."""
    if getattr(lk, "fluid", "liquid") == "air":
        return abs(lk.flow) * air_cp(lk.humidity)  # type: ignore[attr-defined]
    return RHO_CP * abs(lk.flow)


# --- the air network's links (PLAN 5.8b, ADR-0007 decisions 2, 5 to 7) ------------------------


@dataclass(eq=False)
class AirResistance(Resistance):
    """A duct, damper or (by its side) an exchanger's air side: ``Δp = r_geom·ρ·Q²`` at its
    actual density, with ``flow`` the dry-air mass flow (kg/s), so ``r = r_geom·(1 + w)·v /
    capacity²`` (``v`` the specific volume per kg dry air). ``capacity`` is a damper's relative
    capacity (1 for a duct). ``ua`` (W/K) loses heat to ambient: its outlet is ``T_amb + (T_in −
    T_amb)·exp(−UA/C)``. ``temperature`` and ``humidity`` are what it delivers."""

    r_geom: float = 0.0
    capacity: float = 1.0
    ua: float = 0.0
    fluid = "air"
    temperature: float = 20.0
    humidity: float = 0.0
    #: Heat lost to ambient, in total (J).
    heat_lost: float = 0.0
    #: Specific volume at its inlet this tick, m³ per kg dry air.
    volume: float = 1 / RHO_STD

    def set_air(self, v: float, w: float) -> None:
        self.volume = v
        self.r = self.r_geom * (1 + w) * v / (self.capacity * self.capacity)


@dataclass(eq=False)
class Fan(Pump):
    """A fan (ADR-0007 decision 5): ``Δp = (ρ/ρ_std)·(ω²·a − b·ω^(2−n)·Qⁿ)``, its curve ``a``,
    ``b``, ``n`` in Pa and m³/s at standard air, scaled by its inlet density (the fan law: at one
    speed and volume flow, the pressure it develops is proportional to the density). With
    ``flow`` the dry-air mass flow, ``Q = ṁ·v``: :meth:`set_air` sets the pump's coefficients."""

    a: float = 500.0
    b: float = 1.0
    fluid = "air"
    temperature: float = 20.0
    humidity: float = 0.0
    #: Specific volume at its inlet this tick, m³ per kg dry air.
    volume: float = 1 / RHO_STD

    def set_air(self, v: float, w: float) -> None:
        ratio = (1 + w) / v / RHO_STD
        self.volume = v
        self.shutoff = ratio * self.a
        self.coefficient = ratio * self.b * v**self.exponent


# --- coefficients from data-sheet values ------------------------------------------------------


def pipe_resistance(length: float, diameter: float, friction: float, minor_loss: float) -> float:
    """``r`` of a pipe (s²/m⁵): Darcy-Weisbach with a fixed friction factor plus minor losses,
    ``(f·L/D + ΣK) / (2·g·A²)``."""
    area = math.pi * diameter * diameter / 4
    return (friction * length / diameter + minor_loss) / (2 * GRAVITY * area * area)


def valve_resistance(kv: float, relative_capacity: float) -> float:
    """``r`` of a valve (s²/m⁵) with flow coefficient ``kv`` (m³/h at a 1 bar drop) passing
    ``relative_capacity`` (0 to 1) of it: ``Q[m³/h] = Kv·f·√(Δh / BAR_HEAD)``. Shut: inf."""
    if relative_capacity <= 0:
        return math.inf
    k = kv * relative_capacity / 3600  # m³/s at a 1 bar drop
    return BAR_HEAD / (k * k)


def design_resistance(flow_m3h: float, drop_kpa: float) -> float:
    """``r`` (s²/m⁵) of a resistance that drops ``drop_kpa`` at ``flow_m3h``: a heat exchanger's
    side from its design point (ADR-0007 decision 8)."""
    q = flow_m3h / 3600
    return drop_kpa * 1000 / (DENSITY * GRAVITY) / (q * q)


def air_section_resistance(k: float, area: float) -> float:
    """``r_geom`` (``Δp = r_geom·ρ·Q²``, Pa·s²/(kg·m³)·…) of a loss coefficient ``k`` on a section
    of ``area`` m²: ``k / (2·A²)`` (``Δp = k·ρv²/2``)."""
    return k / (2 * area * area)


def air_design_resistance(flow_m3h: float, drop_pa: float) -> float:
    """``r_geom`` of an air resistance that drops ``drop_pa`` at ``flow_m3h`` of standard air."""
    q = flow_m3h / 3600
    return drop_pa / (RHO_STD * q * q)


def kv_from_cv(cv: float) -> float:
    """Kv (m³/h, bar) from Cv (US gpm, psi): Kv = 0.865·Cv (ISA-75.01.01 liquid sizing)."""
    return 0.865 * cv


def pump_curve(points: Sequence[tuple[float, float]]) -> tuple[float, float, float]:
    """``(shutoff, coefficient, exponent)`` for ``h = shutoff - coefficient·qⁿ`` through three
    ``(q m³/s, h m)`` points, the first at zero flow; or, from one design point, EPANET's
    single-point curve: shutoff 133 % of the design head and zero head at twice the design flow
    (EPANET 2.2 manual §3.1, "Pump curve")."""
    if len(points) == 1:
        q, h = points[0]
        points = [(0.0, 1.33 * h), (q, h), (2 * q, 0.0)]
    (q0, h0), (q1, h1), (q2, h2) = points
    if q0 != 0 or not (0 < q1 < q2) or not (h0 > h1 > h2 >= 0):
        raise FlowNetError(
            "a pump curve needs three points of rising flow and falling head, the first at "
            "zero flow"
        )
    n = math.log((h0 - h2) / (h0 - h1)) / math.log(q2 / q1)
    return h0, (h0 - h1) / q1**n, n


# --- the network ---------------------------------------------------------------------------------


@dataclass
class FlowStats:
    """What the solver did, for the statistics block and the tests."""

    solves: int = 0
    iterations: int = 0
    max_iterations: int = 0
    cap_hits: int = 0
    status_rounds: int = 0
    splits: int = 0
    split_cap_hits: int = 0


class Network:
    """A built network: nodes and links with their ends resolved. :meth:`step` advances it."""

    def __init__(self, nodes: Sequence[Node], links: Sequence[Link]) -> None:
        self.nodes = list(nodes)
        self.links = list(links)
        self.tanks = [n for n in self.nodes if isinstance(n, Tank)]
        self.fixed = [n for n in self.nodes if isinstance(n, FixedHead)]
        self.junctions = [n for n in self.nodes if isinstance(n, Junction)]
        self.exchangers: list[HeatExchanger] = []
        for lk in self.links:
            ex = lk.exchanger if isinstance(lk, HeatExchangerSide) else None
            if ex is not None and ex not in self.exchangers:
                self.exchangers.append(ex)
        self.stats = FlowStats()
        self._demand_links: dict[str, _DemandLink] = {}
        self._outlets: dict[str, FixedHead] = {}
        #: The scene's ambient, °C (ADR-0007 decision 18), set by :meth:`build`.
        self.ambient = 20.0
        #: Networks whose energy is solved with this one's (PLAN 5.8b: the air network, coupled
        #: through any heat exchanger), each tick, in :meth:`_advance`.
        self.partners: list[Network] = []

    # -- building ---------------------------------------------------------------------------

    #: Implicit junctions take no elevation (the air network: heads are pressures, Pa).
    FLAT = False

    @classmethod
    def build(cls, nodes: Iterable[Node], links: Iterable[Link], ambient: float = 20.0) -> Network:
        """Resolve every link end: a node id, ``TANK.nozzle``, or another link's id (an implicit
        junction ``A>B`` at B's position, where A.to names B and B.from names A); a heat
        exchanger's side is a link named ``HX.hot`` or ``HX.cold``. Every junction and exchanger
        side starts at ``ambient`` (°C, the scene's ``ambient_c``; ADR-0007 decision 18)."""
        nodes, links = list(nodes), list(links)
        by_node = {n.id: n for n in nodes}
        by_link = {lk.id: lk for lk in links}
        clash = set(by_node) & set(by_link)
        if clash or len(by_node) != len(nodes) or len(by_link) != len(links):
            raise FlowNetError(f"duplicate ids in the flow network: {sorted(clash) or 'repeated'}")
        implicit: dict[tuple[str, str], Junction] = {}

        def joint(up: Link, down: Link) -> Junction:
            key = (up.id, down.id)
            if key not in implicit:
                elevation = 0.0 if cls.FLAT else down.position[1]
                implicit[key] = Junction(f"{up.id}>{down.id}", elevation)
            return implicit[key]

        def resolve(link: Link, ref: str, is_to: bool) -> tuple[Node, str | None]:
            name, _, nozzle = ref.partition(".")
            if ref in by_link:  # a whole id first: an exchanger's side has a dot in it
                name, nozzle = ref, ""
            if name in by_link:
                other = by_link[name]
                back = other.from_ref if is_to else other.to_ref
                if back != link.id:
                    side, other_side = ("to", "from") if is_to else ("from", "to")
                    raise FlowNetError(
                        f"{link.id}.{side} names {name}, so {name}.{other_side} must name "
                        f"{link.id} (it names {back})"
                    )
                return (joint(link, other) if is_to else joint(other, link)), None
            if name not in by_node:
                raise FlowNetError(
                    f"{link.id}: {ref!r} names no tank, supply, drain, junction or link"
                )
            node = by_node[name]
            if isinstance(node, Tank):
                if not nozzle:
                    raise FlowNetError(
                        f"{link.id}: {ref!r} is a tank; name a nozzle "
                        f"({', '.join(f'{name}.{n}' for n in node.nozzles)})"
                    )
                if nozzle not in node.nozzles:
                    raise FlowNetError(
                        f"{link.id}: {name} has no nozzle {nozzle!r} "
                        f"(it has {', '.join(node.nozzles)})"
                    )
                return node, nozzle
            if nozzle:
                raise FlowNetError(f"{link.id}: {name} is not a tank and has no nozzles")
            return node, None

        for link in links:
            link.start = resolve(link, link.from_ref, is_to=False)
            link.end = resolve(link, link.to_ref, is_to=True)
            if link.start[0] is link.end[0] and link.start[1] == link.end[1]:
                raise FlowNetError(f"{link.id}: both ends are {link.from_ref}")
        net = cls([*nodes, *implicit.values()], links)
        net.ambient = ambient
        for j in net.junctions:
            j.temperature = ambient
        for lk in links:
            if isinstance(lk, HeatExchangerSide | AirResistance | Fan | Burner | DryerAir):
                lk.temperature = ambient
            if isinstance(lk, DryerAir):
                lk.ambient = lk.zone_old = ambient
        attached = {id(e[0]) for lk in links for e in (lk.start, lk.end)}  # type: ignore[index]
        for node in net.junctions:
            if id(node) not in attached:
                raise FlowNetError(f"{node.id}: no link connects to this junction")
        return net

    # -- heads ------------------------------------------------------------------------------

    @staticmethod
    def _end_head(end: tuple[Node, str | None]) -> float:
        node, nozzle = end
        if isinstance(node, Tank):
            return node.nozzle_head(nozzle)  # type: ignore[arg-type]
        return node.head

    @staticmethod
    def _allowed(link: Link) -> tuple[bool, bool]:
        """(forward allowed, reverse allowed) for this solve."""
        fwd, rev = True, not link.forward_only
        node, nozzle = link.start  # type: ignore[misc]
        if isinstance(node, Tank) and node.dry(nozzle):  # type: ignore[arg-type]
            fwd = False  # forward flow would leave this tank through a dry nozzle
        if isinstance(node, FixedHead) and node.sink_only:
            fwd = False  # forward flow would come out of an open drain
        if isinstance(node, FixedHead) and node.source_only:
            rev = False  # reverse flow would go into an air inlet
        node, nozzle = link.end  # type: ignore[misc]
        if isinstance(node, Tank) and node.dry(nozzle):  # type: ignore[arg-type]
            rev = False
        if isinstance(node, FixedHead) and node.sink_only:
            rev = False
        if isinstance(node, FixedHead) and node.source_only:
            fwd = False
        return fwd, rev

    def _sync_demands(self) -> list[Link]:
        """The virtual links of junctions that have a demand this tick."""
        out: list[Link] = []
        for j in self.junctions:
            if j.demand <= 0:
                continue
            link = self._demand_links.get(j.id)
            if link is None:
                outlet = FixedHead(f"{j.id}:demand", j.elevation)
                link = _DemandLink(f"{j.id}:demand", j.id, outlet.id, junction=j)
                link.start, link.end = (j, None), (outlet, None)
                self._demand_links[j.id], self._outlets[j.id] = link, outlet
            outlet = self._outlets[j.id]
            outlet.elevation = j.elevation + j.minimum_head
            out.append(link)
        return out

    # -- solving ----------------------------------------------------------------------------

    def solve(self) -> int:
        """Solve flows and junction heads for the current tank levels and link settings.
        Returns the Global Gradient iterations used (all status rounds)."""
        links = [*self.links, *self._sync_demands()]
        for lk in links:
            # statuses are found afresh each solve, from every available link open: a closure
            # carried over could cut a junction off from every known head, and then nothing
            # could show the closed link should reopen (a pump that ramped up behind a pipe)
            lk.held_closed = False
        total = 0
        for round_ in range(MAX_STATUS_ROUNDS + 1):
            active = [lk for lk in links if lk.available() and not lk.held_closed]
            for lk in links:
                if lk not in active:
                    lk.flow = 0.0
            total += self._gga(active)
            if round_ == MAX_STATUS_ROUNDS or not self._status(links):
                break
            self.stats.status_rounds += 1
        self.stats.solves += 1
        self.stats.iterations += total
        return total

    def _status(self, links: list[Link]) -> bool:
        """Close links flowing the wrong way, reopen held links whose heads now drive the
        allowed way. True when any status changed."""
        changed = False
        for lk in links:
            if not lk.available():
                if lk.held_closed:
                    lk.held_closed = False  # shut by command: nothing to hold
                continue
            fwd, rev = self._allowed(lk)
            if not lk.held_closed:
                if isinstance(lk, CrackingValve) and lk.restatus(-self._lift(lk)):
                    changed = True  # PLAN 5.9: a weeping relief valve lifted or seated
                    continue
                stalled = isinstance(lk, Pump) and self._lift(lk) >= -lk.zero_flow_drive()
                wrong = (lk.flow > 0 and not fwd) or (lk.flow < 0 and not rev)
                if wrong or stalled or (not fwd and not rev):
                    lk.held_closed, lk.flow, changed = True, 0.0, True
                continue
            h_from, h_to = self._end_head(lk.start), self._end_head(lk.end)  # type: ignore[arg-type]
            if not (math.isfinite(h_from) and math.isfinite(h_to)):
                continue
            drop = h_from - h_to
            if (fwd and drop > lk.zero_flow_drive()) or (rev and drop < -lk.zero_flow_drive()):
                lk.held_closed, changed = False, True
        return changed

    def _lift(self, lk: Link) -> float:
        """Head rise from a link's ``from`` end to its ``to`` end (nan with an end cut off)."""
        return self._end_head(lk.end) - self._end_head(lk.start)  # type: ignore[arg-type]

    def _gga(self, active: list[Link]) -> int:
        """Global Gradient iterations over the ``active`` links; returns how many."""
        # junctions reachable from a node of known head through active links; the rest idle
        adjacent: dict[int, list[Link]] = {}
        for lk in active:
            for node in (lk.start[0], lk.end[0]):  # type: ignore[index]
                adjacent.setdefault(id(node), []).append(lk)
        reached: set[int] = set()
        stack = [n for lk in active for n in (lk.start[0], lk.end[0]) if n.known_head]  # type: ignore[index]
        while stack:
            node = stack.pop()
            if id(node) in reached:
                continue
            reached.add(id(node))
            for lk in adjacent.get(id(node), ()):
                for other in (lk.start[0], lk.end[0]):  # type: ignore[index]
                    if id(other) not in reached:
                        stack.append(other)
        live = [lk for lk in active if id(lk.start[0]) in reached]  # type: ignore[index]
        for lk in active:
            if lk not in live:
                lk.flow = 0.0
        unknown = [j for j in self.junctions if id(j) in reached]
        index = {id(j): i for i, j in enumerate(unknown)}
        for j in self.junctions:
            if id(j) not in reached:
                j.head = math.nan
        if not live:
            return 0
        for lk in live:
            if lk.flow == 0.0:
                lk.flow = self._start_flow(lk)
        n = len(unknown)
        for iteration in range(1, MAX_ITERATIONS + 1):  # noqa: B007 - read after the loop
            a = [[0.0] * n for _ in range(n)]
            f = [0.0] * n
            coeff: list[tuple[float, float]] = []
            for lk in live:
                p = lk.slope(lk.flow)
                y = lk.flow - lk.loss(lk.flow) / p
                coeff.append((p, y))
                i = index.get(id(lk.start[0]))  # type: ignore[index]
                k = index.get(id(lk.end[0]))  # type: ignore[index]
                if i is not None:
                    a[i][i] += 1 / p
                    f[i] -= y
                    if k is not None:
                        a[i][k] -= 1 / p
                    else:
                        f[i] += self._end_head(lk.end) / p  # type: ignore[arg-type]
                if k is not None:
                    a[k][k] += 1 / p
                    f[k] += y
                    if i is not None:
                        a[k][i] -= 1 / p
                    else:
                        f[k] += self._end_head(lk.start) / p  # type: ignore[arg-type]
            heads = _solve_dense(a, f) if n else []
            for j, h in zip(unknown, heads, strict=True):
                j.head = h
            change = total = worst = 0.0
            for lk, (p, y) in zip(live, coeff, strict=True):
                drop = self._end_head(lk.start) - self._end_head(lk.end)  # type: ignore[arg-type]
                new = y + drop / p
                change += abs(new - lk.flow)
                total += abs(new)
                lk.flow = new
                worst = max(worst, abs(lk.loss(new) - drop))
            if change <= ACCURACY * max(total, 1e-9) and worst <= HEAD_TOL:
                break
        else:
            self.stats.cap_hits += 1
        self.stats.max_iterations = max(self.stats.max_iterations, iteration)
        return iteration

    def _start_flow(self, lk: Link) -> float:
        """First guess for a link that had no flow: a small flow the way its heads drive."""
        if isinstance(lk, Pump):
            return max(lk.speed, 0.1) * 1e-3
        if isinstance(lk, _DemandLink):
            return lk.junction.demand  # type: ignore[union-attr]
        drop = self._end_head(lk.start) - self._end_head(lk.end)  # type: ignore[arg-type]
        if not math.isfinite(drop) or drop == 0:
            return 1e-4
        if isinstance(lk, Resistance) and lk.r > 0:
            q = math.sqrt(abs(drop) / lk.r)
            return math.copysign(q, drop)
        return math.copysign(1e-4, drop)

    # -- integrating ------------------------------------------------------------------------

    def _rates(self) -> dict[int, float]:
        """Net inflow (m³/s) of every tank and fixed node, from the current flows."""
        rate: dict[int, float] = {id(n): 0.0 for n in [*self.tanks, *self.fixed]}
        for lk in [*self.links, *self._demand_links.values()]:
            if lk.flow == 0.0:
                continue
            a, b = lk.start[0], lk.end[0]  # type: ignore[index]
            if id(a) in rate:
                rate[id(a)] -= lk.flow
            if id(b) in rate:
                rate[id(b)] += lk.flow
        return rate

    def _next_event(
        self, rate: dict[int, float], horizon: float
    ) -> tuple[float, Tank, float] | None:
        """The first moment within ``horizon`` a tank's level falls to a nozzle it is drawing
        out of: (time, tank, nozzle height)."""
        best: tuple[float, Tank, float] | None = None
        for lk in self.links:
            for end, outward in ((lk.start, lk.flow > 0), (lk.end, lk.flow < 0)):
                node, nozzle = end  # type: ignore[misc]
                if not (outward and isinstance(node, Tank)):
                    continue
                q = rate[id(node)]
                height = node.nozzles[nozzle]  # type: ignore[index]
                if q >= 0 or node.level <= height + LEVEL_EPS:
                    continue
                t = (node.volume - node.area * height) / -q
                if t < horizon and (best is None or t < best[0]):
                    best = (t, node, height)
        return best

    # -- temperatures (PLAN 5.8a, ADR-0007 decision 1) ------------------------------------------

    def solve_temperatures(self) -> dict[int, float]:
        """Every junction's and exchanger side's temperature for the current flows, in this
        network and its :attr:`partners` together (:func:`solve_energy`). Returns the
        temperature each flowing link delivers at its outlet, by ``id(link)``."""
        return solve_energy([self, *self.partners])

    def _mix(self) -> dict[int, dict[str, float]]:
        """Ingredient fractions of what each junction passes on (PLAN 5.8b: in the solve, as
        temperatures are): the flow-weighted mean of what enters it, a passive scalar that every
        link passes on unchanged. See :func:`mix_scalars`."""
        weights = {id(lk): abs(lk.flow) for lk in self.links if lk.flow != 0.0}
        out = mix_scalars(self.junctions, self.links, weights, lambda n: n.fractions)
        for j in self.junctions:
            j.fractions = out[id(j)]
        return out

    def _advance(self, t: float, rate: dict[int, float]) -> None:
        """Move every tank and fixed node ``t`` seconds along the current flows."""
        if t <= 0:
            return
        for partner in self.partners:  # the air network's dryers step with the sub-step
            partner.span = t  # type: ignore[attr-defined]
        delivered = self.solve_temperatures()
        mixed = self._mix()

        def fractions(end: tuple[Node, str | None]) -> dict[str, float]:
            node = end[0]
            if isinstance(node, Junction):
                return mixed[id(node)]
            return node.fractions

        inflow: dict[int, list[tuple[float, float, dict[str, float]]]] = {
            id(k): [] for k in self.tanks
        }
        fixed = {id(n) for n in self.fixed}
        for lk in self.links:
            if lk.flow == 0.0:
                continue
            src, dst = (lk.start, lk.end) if lk.flow > 0 else (lk.end, lk.start)  # type: ignore[assignment]
            q = abs(lk.flow)
            if id(dst[0]) in inflow:  # type: ignore[index]
                inflow[id(dst[0])].append((q, delivered[id(lk)], fractions(src)))  # type: ignore[arg-type,index]
            if id(src[0]) in fixed:  # type: ignore[index]
                src[0].heat_delivered += RHO_CP * q * t * src[0].temperature  # type: ignore[index,union-attr]
            if id(dst[0]) in fixed:  # type: ignore[index]
                dst[0].heat_received += RHO_CP * q * t * delivered[id(lk)]  # type: ignore[index,union-attr]
        for tank in self.tanks:
            q_net = rate[id(tank)]
            q_in = sum(q for q, _, _ in inflow[id(tank)])
            q_out = q_in - q_net
            old = tank.volume
            new = old + q_net * t
            heat = old * tank.temperature - q_out * t * tank.temperature
            heat += sum(q * t * temp for q, temp, _ in inflow[id(tank)])
            power = tank.heat_w + sum(tank.heat_sources.values())
            heat += power * t / (DENSITY * SPECIFIC_HEAT)
            tank.heat_added += power * t
            frac = {k: old * v - q_out * t * v for k, v in tank.fractions.items()}
            for q, _, fr in inflow[id(tank)]:
                for k, v in fr.items():
                    frac[k] = frac.get(k, 0.0) + q * t * v
            if new < 0.0:  # only past the split cap: the balance no longer closes exactly
                new = 0.0
            if new > 1e-12:
                tank.temperature = heat / new
                tank.fractions = {k: max(v / new, 0.0) for k, v in frac.items()}
            if new > tank.capacity:
                tank.overflow += new - tank.capacity
                tank.overflow_heat += RHO_CP * (new - tank.capacity) * tank.temperature
                new = tank.capacity
            tank.volume = new
        for node in self.fixed:
            q = rate[id(node)] * t
            if q > 0:
                node.received += q
            else:
                node.delivered -= q
        for link in self._demand_links.values():
            if link.flow > 0:
                j = link.junction
                j.received += link.flow * t  # type: ignore[union-attr]
                j.heat_received += RHO_CP * link.flow * t * j.temperature  # type: ignore[union-attr]
        for partner in self.partners:
            partner.account(t, delivered)

    def account(self, t: float, delivered: dict[int, float]) -> None:
        """What a partner network's ends gave and took over ``t`` s (the air network's)."""

    def step(self, dt: float) -> None:
        """Advance the network ``dt`` seconds (module docstring, "Integration")."""
        remaining, splits = dt, 0
        while True:
            self.solve()
            rate = self._rates()
            event = self._next_event(rate, remaining) if splits < MAX_SPLITS else None
            t = event[0] if event else remaining
            self._advance(t, rate)
            remaining -= t
            if event is None or remaining <= 0:
                if (
                    event is None
                    and splits == MAX_SPLITS
                    and self._next_event(rate, 0.0) is not None
                ):
                    self.stats.split_cap_hits += 1
                break
            _, tank, height = event
            tank.volume = tank.area * height  # land exactly on the nozzle (rounding only)
            splits += 1
            self.stats.splits += 1

    # -- reading --------------------------------------------------------------------------------

    def total_volume(self) -> float:
        return sum(t.volume for t in self.tanks)


class _Ambient:
    """The temperature a loss to ambient pulls toward, as a term of the energy solve."""

    def __init__(self, temperature: float) -> None:
        self.temperature = temperature


def _lossy(lk: Link) -> bool:
    return isinstance(lk, AirResistance) and lk.ua > 0.0


def solve_energy(nets: Sequence[Network]) -> dict[int, float]:
    """The energy solve of ADR-0007 decision 1 over every network given, coupled through any
    heat exchanger with a side in each (module docstring, "Temperature through the links"). An
    air network's humidity is solved first (:meth:`AirNetwork.mix_humidity`), since its
    capacity rates ``ṁ·(cp_a + w·cp_v)`` weigh its mixing; liquid weighs by volume flow.
    Returns the temperature each flowing link delivers at its outlet, by ``id(link)``."""
    airs = [net for net in nets if isinstance(net, AirNetwork)]
    dryers = [lk for net in airs for lk in net.links if isinstance(lk, DryerAir)]
    if not dryers:
        for net in airs:
            net.mix_humidity()
        return _solve_pass(nets, airs, [])
    for net in airs:  # PLAN 5.8c: each dryer's step and the zone it starts from
        for lk in net.links:
            if isinstance(lk, DryerAir):
                lk.span = net.span
                lk.zone_old = lk.temperature
                lk.prepare_zone()
    before = [lk.w_out for lk in dryers]
    for _ in range(DRYER_PASSES):
        offsets = {id(lk): lk.w_out - lk.humidity for lk in dryers}
        for net in airs:
            net.mix_humidity(offsets)
        delivered = _solve_pass(nets, airs, dryers)
        after = [lk.w_out for lk in dryers]
        if after == before:
            return delivered
        before = after
    raise FlowNetError("air network: a dryer's humidity did not settle")


def _solve_pass(nets: Sequence[Network], airs: list[Any], dryers: list[Any]) -> dict[int, float]:
    """One solve of the temperatures for the humidities as mixed (see :func:`solve_energy`)."""
    if len(nets) == 1:  # the usual case: one network, its own lists
        junctions, links, exchangers = nets[0].junctions, nets[0].links, nets[0].exchangers
    else:
        junctions = [j for net in nets for j in net.junctions]
        links = [lk for net in nets for lk in net.links]
        exchangers = []
        for net in nets:
            for ex in net.exchangers:
                if ex not in exchangers:
                    exchangers.append(ex)
    lossy = [lk for net in airs for lk in net.links if _lossy(lk)]  # only air links lose heat
    ambient = {id(lk): _Ambient(net.ambient) for net in airs for lk in net.links if _lossy(lk)}
    rises: dict[int, float] = {}  # PLAN 5.8c: a firing burner delivers its own outlet
    for net in airs:
        for lk in net.links:
            if isinstance(lk, Burner):
                lk.firing = lk.heats()
                if lk.firing:
                    rises[id(lk)] = lk.heat_w / (lk.flow * air_cp(lk.humidity))
                    ambient[id(lk)] = None  # type: ignore[assignment]
    for lk in dryers:  # and a dryer its zone's
        ambient[id(lk)] = None  # type: ignore[assignment]
    feeds: dict[int, list[Link]] = {id(j): [] for j in junctions}
    for lk in links:
        if lk.flow == 0.0:
            continue
        out = lk.end[0] if lk.flow > 0 else lk.start[0]  # type: ignore[index]
        if id(out) in feeds:
            feeds[id(out)].append(lk)

    def inlet(lk: Link) -> Node:
        return lk.start[0] if lk.flow > 0 else lk.end[0]  # type: ignore[index]

    def source(lk: Link) -> Any:
        """What a flowing link delivers: its own outlet (a side, a lossy duct) or its inlet's."""
        if isinstance(lk, HeatExchangerSide) or id(lk) in ambient:
            return lk
        return lk.start[0] if lk.flow > 0 else lk.end[0]  # type: ignore[index]

    def weight(lk: Link) -> float:
        if airs and getattr(lk, "fluid", "liquid") == "air":
            w = lk.w_out if isinstance(lk, DryerAir) else lk.humidity  # type: ignore[attr-defined]
            return abs(lk.flow) * air_cp(w)
        return abs(lk.flow)

    # each unknown is the weighted sum of its terms over its divisor
    unknowns: dict[int, Any] = {}
    terms: dict[int, list[tuple[float, Any]]] = {}
    for j in junctions:
        if feeds[id(j)]:
            unknowns[id(j)] = j
            terms[id(j)] = [(weight(lk), source(lk)) for lk in feeds[id(j)]]
    for ex in exchangers:
        x_hot, x_cold = ex.shares()
        for side, other, x in ((ex.hot, ex.cold, x_hot), (ex.cold, ex.hot, x_cold)):
            if side.flow == 0.0:
                continue
            unknowns[id(side)] = side
            terms[id(side)] = [(1.0 - x, inlet(side))]
            if x > 0.0:
                terms[id(side)].append((x, inlet(other)))
    for lk in lossy:
        if lk.flow != 0.0:
            x = 1.0 - math.exp(-lk.ua / capacity_rate(lk))  # type: ignore[attr-defined]
            unknowns[id(lk)] = lk
            terms[id(lk)] = [(1.0 - x, inlet(lk)), (x, ambient[id(lk)])]
    for key, rise in rises.items():
        burner = next(lk for net in airs for lk in net.links if id(lk) == key)
        unknowns[key] = burner
        terms[key] = [(1.0, inlet(burner)), (1.0, _Constant(rise))]
    for lk in dryers:  # always an unknown: the zone holds heat with no air through it
        unknowns[id(lk)] = lk
        terms[id(lk)] = [(1.0, inlet(lk))] if lk.flow != 0.0 else []
    solved: dict[int, float] = {}

    def value(obj: Any) -> float:
        return solved.get(id(obj), obj.temperature)

    for part in _strong_parts(
        list(unknowns),
        {k: [id(o) for w, o in terms[k] if w != 0.0 and id(o) in unknowns] for k in unknowns},
    ):
        if len(part) == 1 and all(id(o) != part[0] for _, o in terms[part[0]]):
            key = part[0]
            obj = unknowns[key]
            if isinstance(obj, DryerAir):  # its closed form (module docstring)
                t_in = value(inlet(obj)) if obj.flow != 0.0 else 0.0
                solved[key] = obj.solve_zone(t_in, obj.span)
                continue
            if isinstance(obj, Junction):  # the flow-weighted mean, as the mixing summed it
                q_sum, heat = 0.0, 0.0
                for q, o in terms[key]:
                    q_sum += q
                    heat += q * value(o)
                solved[key] = heat / q_sum
            else:
                total = 0.0
                for w, o in terms[key]:
                    total += w * value(o)
                solved[key] = total
            continue
        if any(isinstance(unknowns[k], DryerAir) for k in part):
            raise FlowNetError(
                "air network: a recirculation loop through a dryer is not modelled (PLAN 5.8c)"
            )
        inside = {k: i for i, k in enumerate(part)}
        fed = any(w != 0.0 and id(o) not in inside for k in part for w, o in terms[k])
        if not fed:  # a loop only itself feeds: it keeps what it had (ADR-0007 decision 1)
            for k in part:
                solved[k] = unknowns[k].temperature
            continue
        n = len(part)
        a = [[0.0] * n for _ in range(n)]
        b = [0.0] * n
        for k, i in inside.items():
            for w, o in terms[k]:
                a[i][i] += w if isinstance(unknowns[k], Junction) else 0.0
                if id(o) in inside:
                    a[i][inside[id(o)]] -= w
                else:
                    b[i] += w * value(o)
            if not isinstance(unknowns[k], Junction):
                a[i][i] += 1.0
        for k, t in zip(part, _solve_dense(a, b), strict=True):
            solved[k] = t
    for key, obj in unknowns.items():
        obj.temperature = solved[key]
    for ex in exchangers:
        if ex.hot.flow == 0.0 or ex.cold.flow == 0.0:
            ex.duty_w = 0.0
        else:
            t_in = inlet(ex.hot).temperature
            ex.duty_w = capacity_rate(ex.hot) * (t_in - ex.hot.temperature)
    delivered = {id(lk): source(lk).temperature for lk in links if lk.flow != 0.0}
    for net in airs:  # an air link carries what it delivers (transmitters read it)
        for lk in net.links:
            if lk.flow != 0.0 and not isinstance(lk, HeatExchangerSide):
                lk.temperature = delivered[id(lk)]  # type: ignore[attr-defined]
    return delivered


@dataclass
class AirStats:
    """What the air network saw (PLAN 5.8b): ticks with a stream above saturation, and the first
    time one was (ADR-0007 decision 4: there is no condensation)."""

    saturated_ticks: int = 0
    first_saturated: str | None = None


class AirNetwork(Network):
    """The air network (PLAN 5.8b, ADR-0007 decision 2): a second instance of the solver with
    heads in Pa (gauge) and flows in kg of dry air per second. Its links' coefficients are set
    each tick from their upstream air's density at the start of the tick (:meth:`prepare`);
    nothing holds air, so a tick is one solve, with no splits. Its inlets and outlets count the
    dry air, moist air, water and enthalpy they gave and took (:meth:`account`)."""

    FLAT = True

    def __init__(self, nodes: Sequence[Node], links: Sequence[Link]) -> None:
        super().__init__(nodes, links)
        self.air = AirStats()
        #: Whether any stream was above saturation in this tick's solve.
        self.saturated = False

    def prepare(self) -> None:
        """Each link's density from its upstream air (last tick's temperature and humidity)."""
        for lk in self.links:
            node = (lk.start if lk.flow >= 0 else lk.end)[0]  # type: ignore[index]
            lk.set_air(specific_volume(node.temperature, node.humidity), node.humidity)  # type: ignore[attr-defined, union-attr]

    def mix_humidity(self, offsets: dict[int, float] | None = None) -> None:
        """Each junction's humidity ratio, by dry-air mass flow (:func:`mix_scalars`); each
        flowing link carries its inlet's, and a dryer (``offsets``, PLAN 5.8c) adds the water
        it drives off (its :attr:`DryerAir.w_out`)."""
        weights = {id(lk): abs(lk.flow) for lk in self.links if lk.flow != 0.0}
        out = mix_scalars(self.junctions, self.links, weights, lambda n: {"w": n.humidity}, offsets)
        for j in self.junctions:
            j.humidity = out[id(j)].get("w", j.humidity)
        for lk in self.links:
            if lk.flow != 0.0:
                node = (lk.start if lk.flow > 0 else lk.end)[0]  # type: ignore[index]
                lk.humidity = node.humidity  # type: ignore[attr-defined, union-attr]
        if offsets:
            for lk in self.links:
                if isinstance(lk, DryerAir):
                    lk.w_out = lk.humidity + offsets[id(lk)]

    #: The step the next energy solve is for, s (a dryer's zone needs it; PLAN 5.8c).
    span: float = 0.02

    def finish(self, dt: float) -> None:
        """The energy solve and the accounts for a tick, when no liquid network leads it."""
        self.span = dt
        self.account(dt, solve_energy([self]))

    def account(self, t: float, delivered: dict[int, float]) -> None:
        saturated = False
        for lk in self.links:
            if lk.flow == 0.0:
                continue
            src, dst = (lk.start, lk.end) if lk.flow > 0 else (lk.end, lk.start)
            m = abs(lk.flow) * t
            w = lk.humidity  # type: ignore[attr-defined]
            a, b = src[0], dst[0]  # type: ignore[index]
            if isinstance(lk, Burner) and lk.firing:
                lk.heat_added += lk.heat_w * t
            if isinstance(lk, DryerAir):  # what leaves carries the water it drove off
                w_b = lk.w_out
                if isinstance(b, FixedHead):
                    b.received += m
                    b.mass_received += m * (1 + w_b)
                    b.water_received += m * w_b
                    b.heat_received += m * air_enthalpy(delivered[id(lk)], w_b)
                b = None
            if isinstance(a, FixedHead):
                a.delivered += m
                a.mass_delivered += m * (1 + w)
                a.water_delivered += m * w
                a.heat_delivered += m * air_enthalpy(a.temperature, w)
            if isinstance(b, FixedHead):
                b.received += m
                b.mass_received += m * (1 + w)
                b.water_received += m * w
                b.heat_received += m * air_enthalpy(delivered[id(lk)], w)
            if _lossy(lk):
                lk.heat_lost += m * air_cp(w) * (a.temperature - lk.temperature)  # type: ignore[attr-defined, union-attr]
            w_seen = lk.w_out if isinstance(lk, DryerAir) else w
            if relative_humidity(delivered[id(lk)], w_seen) > 100.0:
                saturated = True
                if self.air.first_saturated is None:
                    self.air.first_saturated = lk.id
        self.saturated = saturated
        if saturated:
            self.air.saturated_ticks += 1
        for lk in self.links:  # PLAN 5.8c: each dryer's step, once, after its solve
            if isinstance(lk, DryerAir):
                lk.apply()


def mix_scalars(
    junctions: Sequence[Junction],
    links: Sequence[Link],
    weights: dict[int, float],
    read: Any,
    offsets: dict[int, float] | None = None,
) -> dict[int, dict[str, float]]:
    """Passive scalars (ingredient fractions, a humidity ratio) at every junction for the current
    flows (PLAN 5.8b, ADR-0007 decisions 1 and 4): each junction that flow enters is the
    ``weights``-weighted mean of what its feeds carry, a feed carrying its inlet node's values
    (``read(node)``, a dict) unchanged. Taken as the temperatures are: strongly connected parts
    in flow order; a part of one junction summed in scene order (link by link, then name by
    name, exactly as the mixing passes before 5.8b summed it, so the bits are the same); a loop
    fed from outside by dense elimination, name by name; a loop only itself feeds, and a
    junction no flow enters, keeps what it had. Returns each junction's values by ``id``."""
    feeds: dict[int, list[Link]] = {id(j): [] for j in junctions}
    for lk in links:
        if lk.flow == 0.0:
            continue
        out = lk.end[0] if lk.flow > 0 else lk.start[0]  # type: ignore[index]
        if id(out) in feeds:
            feeds[id(out)].append(lk)

    def inlet(lk: Link) -> Node:
        return lk.start[0] if lk.flow > 0 else lk.end[0]  # type: ignore[index]

    by_key = {id(j): j for j in junctions if feeds[id(j)]}
    if not by_key:  # nothing flows into any junction: each keeps what it had
        return {id(j): read(j) for j in junctions}
    solved: dict[int, dict[str, float]] = {}

    def value(node: Any) -> dict[str, float]:
        return solved.get(id(node), read(node))  # type: ignore[no-any-return]

    edges = {k: [id(inlet(lk)) for lk in feeds[k] if id(inlet(lk)) in by_key] for k in by_key}
    # no junction fed by another (the common case): each is its own part, in any order
    parts = [[k] for k in by_key] if not any(edges.values()) else _strong_parts(list(by_key), edges)
    for part in parts:
        if len(part) == 1 and part[0] not in edges[part[0]]:
            key = part[0]
            q_sum, mixed = 0.0, {}  # type: ignore[var-annotated]
            for lk in feeds[key]:
                q = weights[id(lk)]
                q_sum += q
                add = offsets.get(id(lk), 0.0) if offsets else 0.0  # a dryer's water (5.8c)
                for name, x in value(inlet(lk)).items():
                    mixed[name] = mixed.get(name, 0.0) + q * (x + add if add else x)
            if q_sum > 0:
                solved[key] = {k: v / q_sum for k, v in mixed.items()}
            else:
                solved[key] = read(by_key[key])
            continue
        inside = {k: i for i, k in enumerate(part)}
        outside = [lk for k in part for lk in feeds[k] if id(inlet(lk)) not in inside]
        if not outside:  # a loop only itself feeds: it keeps what it had
            for k in part:
                solved[k] = read(by_key[k])
            continue
        names: dict[str, None] = {}
        for lk in outside:
            names.update(dict.fromkeys(value(inlet(lk))))
        result: dict[int, dict[str, float]] = {k: {} for k in part}
        for name in names:
            n = len(part)
            a = [[0.0] * n for _ in range(n)]
            b = [0.0] * n
            for k, i in inside.items():
                for lk in feeds[k]:
                    w = weights[id(lk)]
                    a[i][i] += w
                    src = inlet(lk)
                    add = offsets.get(id(lk), 0.0) if offsets else 0.0
                    if id(src) in inside:
                        a[i][inside[id(src)]] -= w
                        b[i] += w * add
                    else:
                        b[i] += w * (value(src).get(name, 0.0) + add)
            for k, x in zip(part, _solve_dense(a, b), strict=True):
                result[k][name] = x
        solved.update(result)
    return {id(j): solved.get(id(j), read(j)) for j in junctions}


def _strong_parts(keys: list[int], edges: dict[int, list[int]]) -> list[list[int]]:
    """Tarjan's strongly connected parts of the graph ``keys`` → ``edges`` (what each depends
    on), each listed after every part it depends on; iterative, in a fixed order."""
    index: dict[int, int] = {}
    low: dict[int, int] = {}
    on_stack: set[int] = set()
    stack: list[int] = []
    parts: list[list[int]] = []
    for root in keys:
        if root in index:
            continue
        work = [(root, 0)]
        while work:
            v, i = work.pop()
            if i == 0:
                index[v] = low[v] = len(index)
                stack.append(v)
                on_stack.add(v)
            children = edges[v]
            if i < len(children):
                work.append((v, i + 1))
                w = children[i]
                if w not in index:
                    work.append((w, 0))
                elif w in on_stack:
                    low[v] = min(low[v], index[w])
                continue
            if low[v] == index[v]:
                part = []
                while True:
                    w = stack.pop()
                    on_stack.discard(w)
                    part.append(w)
                    if w == v:
                        break
                parts.append(part[::-1])
            if work:
                parent = work[-1][0]
                low[parent] = min(low[parent], low[v])
    return parts


def _solve_dense(a: list[list[float]], b: list[float]) -> list[float]:
    """Solve ``a·x = b`` by Gaussian elimination with partial pivoting (``a`` and ``b`` are
    consumed)."""
    n = len(b)
    for col in range(n):
        pivot = max(range(col, n), key=lambda r: abs(a[r][col]))
        if a[pivot][col] == 0.0:
            raise FlowNetError("flow network: singular head equations")
        if pivot != col:
            a[col], a[pivot] = a[pivot], a[col]
            b[col], b[pivot] = b[pivot], b[col]
        inv = 1.0 / a[col][col]
        for r in range(col + 1, n):
            factor = a[r][col] * inv
            if factor:
                row, prow = a[r], a[col]
                for c in range(col, n):
                    row[c] -= factor * prow[c]
                b[r] -= factor * b[col]
    x = [0.0] * n
    for r in range(n - 1, -1, -1):
        s = b[r] - sum(a[r][c] * x[c] for c in range(r + 1, n))
        x[r] = s / a[r][r]
    return x
