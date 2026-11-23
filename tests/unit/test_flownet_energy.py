"""PLAN 5.8a, ADR-0007 decision 1 and 8: temperature through the links of the flow network, and
the liquid-to-liquid heat exchanger, against hand-worked cases.

Each case sets the link flows by hand where the numbers should come out round, then solves the
temperatures alone (``Network.solve_temperatures``); the rest step the whole network. Water is
water on both sides, so ``C = ρ·cp·q`` and a conductance of ``ρ·cp·q`` W/K is an NTU of 1.
"""

from __future__ import annotations

import math

import pytest

from openfactory.core.flownet import (
    DENSITY,
    SPECIFIC_HEAT,
    FixedHead,
    Junction,
    Network,
    Pump,
    Resistance,
    Tank,
    pipe_resistance,
    pump_curve,
)

RHO_CP = DENSITY * SPECIFIC_HEAT  # J/(m³·K)
DT = 0.02


def pipe(lid: str, a: str, b: str, r: float = 1e5) -> Resistance:
    return Resistance(lid, a, b, r=r)


def hx(eid: str, ua: float, arrangement: str = "counterflow", r_hot=1e5, r_cold=1e5, **ends):
    """A heat exchanger ``eid`` with sides ``eid.hot`` and ``eid.cold`` between the given ends."""
    from openfactory.core.flownet import HeatExchanger

    return HeatExchanger.make(
        eid, ua, arrangement, hot=(ends["hot_from"], ends["hot_to"]),
        cold=(ends["cold_from"], ends["cold_to"]), r_hot=r_hot, r_cold=r_cold,
    )  # fmt: skip


def two_streams(ua: float, arrangement: str = "counterflow", q_hot=0.001, q_cold=0.001):
    """Hot water at 80 °C and cold at 20 °C, each from a supply through one side to a drain."""
    ex = hx("HX", ua, arrangement, hot_from="SH", hot_to="DH", cold_from="SC", cold_to="DC")
    nodes = [
        FixedHead("SH", 0.0, temperature=80.0),
        FixedHead("DH", 0.0, sink_only=True),
        FixedHead("SC", 0.0, temperature=20.0),
        FixedHead("DC", 0.0, sink_only=True),
    ]
    net = Network.build(nodes, ex.sides())
    ex.hot.flow, ex.cold.flow = q_hot, q_cold
    return net, ex


# --- the heat exchanger, by hand -----------------------------------------------------------------


def test_balanced_counterflow_at_ntu_1_meets_in_the_middle() -> None:
    """C_hot = C_cold, NTU 1: ε = NTU / (1 + NTU) = 0.5, so both leave at 50 °C."""
    net, ex = two_streams(RHO_CP * 0.001)
    net.solve_temperatures()
    assert ex.hot.temperature == pytest.approx(50.0, abs=1e-9)
    assert ex.cold.temperature == pytest.approx(50.0, abs=1e-9)
    assert ex.duty_w == pytest.approx(0.5 * RHO_CP * 0.001 * 60.0, rel=1e-12)


def test_balanced_parallel_flow_at_ntu_1() -> None:
    """Parallel, Cr 1: ε = (1 − e^(−2)) / 2."""
    net, ex = two_streams(RHO_CP * 0.001, "parallel")
    net.solve_temperatures()
    eps = (1 - math.exp(-2)) / 2
    assert ex.hot.temperature == pytest.approx(80 - 60 * eps, abs=1e-9)
    assert ex.cold.temperature == pytest.approx(20 + 60 * eps, abs=1e-9)


def test_unbalanced_counterflow() -> None:
    """Hot 1 L/s, cold 2 L/s, UA = C_hot: Cr 0.5, NTU 1, ε = (1 − e^−0.5)/(1 − 0.5·e^−0.5)."""
    net, ex = two_streams(RHO_CP * 0.001, q_hot=0.001, q_cold=0.002)
    net.solve_temperatures()
    e = math.exp(-0.5)
    eps = (1 - e) / (1 - 0.5 * e)
    assert eps == pytest.approx(0.56473, abs=1e-5)
    assert ex.hot.temperature == pytest.approx(80 - 60 * eps, abs=1e-9)
    assert ex.cold.temperature == pytest.approx(20 + 60 * eps / 2, abs=1e-9)


def test_effectiveness_is_continuous_through_balanced_flow() -> None:
    from openfactory.core.flownet import effectiveness

    at = effectiveness(1.0, 1.0, "counterflow")
    assert at == 0.5
    for cr in (1 - 1e-7, 1 + 1e-7, 1 - 1e-5, 0.999):
        assert effectiveness(1.0, cr, "counterflow") == pytest.approx(at, abs=1e-3), cr
    assert effectiveness(0.0, 0.5, "counterflow") == 0.0


def test_a_side_with_no_flow_passes_no_heat_and_keeps_its_temperature() -> None:
    net, ex = two_streams(RHO_CP * 0.001, q_cold=0.0)
    ex.cold.temperature = 33.0  # what it last had
    net.solve_temperatures()
    assert ex.hot.temperature == 80.0  # passes through unchanged
    assert ex.cold.temperature == 33.0
    assert ex.duty_w == 0.0


def test_fouled_halves_the_conductance() -> None:
    """Fouled at 0.5 of UA = C: NTU 0.5 balanced counterflow, ε = 1/3."""
    net, ex = two_streams(RHO_CP * 0.001)
    ex.factor = 0.5
    net.solve_temperatures()
    assert ex.hot.temperature == pytest.approx(80 - 60 / 3, abs=1e-9)


def test_reverse_flow_on_one_side_turns_counterflow_into_parallel() -> None:
    """The cold side flowing from its ``to`` end to its ``from`` end meets the hot side the other
    way: a counterflow exchanger acts as a parallel one, and the reverse."""
    ex = hx("HX", RHO_CP * 0.001, hot_from="SH", hot_to="DH", cold_from="DC", cold_to="SC")
    nodes = [
        FixedHead("SH", 0.0, temperature=80.0),
        FixedHead("DH", 0.0, sink_only=True),
        FixedHead("SC", 0.0, temperature=20.0),
        FixedHead("DC", 0.0),
    ]
    net = Network.build(nodes, ex.sides())
    ex.hot.flow, ex.cold.flow = 0.001, -0.001  # cold enters at SC, its to end
    net.solve_temperatures()
    eps = (1 - math.exp(-2)) / 2
    assert ex.hot.temperature == pytest.approx(80 - 60 * eps, abs=1e-9)


# --- loops with no tank in them -------------------------------------------------------------


def test_a_recirculating_loop_through_the_exchanger_with_no_tank() -> None:
    """Hot makeup 0.5 L/s at 80 °C into J1; 2 L/s round J1 → hot side → J2 → back to J1, 0.5 L/s
    out of J2; cold 2 L/s at 20 °C; UA = C (NTU 1, ε 0.5). By hand:
    T1 = (0.5·80 + 1.5·T2) / 2 and T2 = (T1 + 20) / 2, so T2 = 32 °C, T1 = 44 °C, and the cold
    side leaves at (44 + 20) / 2 = 32 °C."""
    ex = hx("HX", RHO_CP * 0.002, hot_from="J1", hot_to="J2", cold_from="SC", cold_to="DC")
    nodes = [
        FixedHead("SH", 0.0, temperature=80.0),
        FixedHead("DH", 0.0, sink_only=True),
        FixedHead("SC", 0.0, temperature=20.0),
        FixedHead("DC", 0.0, sink_only=True),
        Junction("J1", 0.0),
        Junction("J2", 0.0),
    ]
    links = [pipe("MAKEUP", "SH", "J1"), pipe("BACK", "J2", "J1"), pipe("OUT", "J2", "DH")]
    net = Network.build(nodes, [*links, *ex.sides()])
    for lk, q in zip(links, (0.0005, 0.0015, 0.0005), strict=True):
        lk.flow = q
    ex.hot.flow = ex.cold.flow = 0.002
    net.solve_temperatures()
    j1, j2 = net.junctions
    assert j1.temperature == pytest.approx(44.0, abs=1e-9)
    assert j2.temperature == pytest.approx(32.0, abs=1e-9)
    assert ex.cold.temperature == pytest.approx(32.0, abs=1e-9)


def test_a_loop_fed_only_by_itself_keeps_its_temperatures() -> None:
    """Round J1 → hot side → J2 → J1 with nothing entering and the cold side idle: any one
    temperature satisfies the loop, so it keeps what it had and the solve is not singular."""
    ex = hx("HX", RHO_CP * 0.002, hot_from="J1", hot_to="J2", cold_from="SC", cold_to="DC")
    nodes = [
        Tank("TK", 0.0, 1.0, 2.0, 1.0, {"bottom": 0.0, "top": 2.0}, temperature=70.0),
        FixedHead("SC", 0.0, temperature=20.0),
        FixedHead("DC", 0.0, sink_only=True),
        Junction("J1", 0.0),
        Junction("J2", 0.0),
    ]
    links = [pipe("FILL", "TK.bottom", "J1"), pipe("BACK", "J2", "J1")]
    net = Network.build(nodes, [*links, *ex.sides()])
    links[1].flow = ex.hot.flow = 0.002  # FILL carries nothing; the cold side is idle
    j1, j2 = net.junctions
    j1.temperature, j2.temperature = 41.0, 39.0
    net.solve_temperatures()  # no FlowNetError
    assert (j1.temperature, j2.temperature) == (41.0, 39.0)


def test_a_loop_with_no_tank_and_no_exchanger_is_solved_exactly_in_one_tick() -> None:
    """Supply at 60 °C into J1, a pump round J1 → J2 → back to J1, out of J2 to a drain: both
    junctions are at 60 °C after one tick, not on the way to it."""
    shutoff, coeff, n = pump_curve([(0.002, 8.0)])
    nodes = [
        FixedHead("S", 0.0, pressure_bar=0.2, temperature=60.0),
        FixedHead("D", 0.0, sink_only=True),
        Junction("J1", 0.0),
        Junction("J2", 0.0),
    ]
    links = [
        Resistance("IN", "S", "J1", r=pipe_resistance(5, 0.05, 0.02, 1.5)),
        Pump("P", "J1", "J2", shutoff=shutoff, coefficient=coeff, exponent=n, running=True),
        Resistance("BACK", "J2", "J1", r=pipe_resistance(5, 0.025, 0.02, 1.5)),
        Resistance("OUT", "J2", "D", r=pipe_resistance(5, 0.025, 0.02, 1.5)),
    ]
    net = Network.build(nodes, links)
    net.step(DT)
    assert links[2].flow > 0 and links[0].flow > 0  # it does recirculate
    for j in net.junctions:
        assert j.temperature == pytest.approx(60.0, abs=1e-9), j.id


# --- the start, and ambient ------------------------------------------------------------------


def test_junctions_start_at_the_scenes_ambient_and_keep_it_with_no_flow() -> None:
    nodes = [Tank("TK", 0.0, 1.0, 2.0, 0.0, {"bottom": 0.0, "top": 2.0}), Junction("J", 0.0)]
    net = Network.build(nodes, [pipe("P", "TK.bottom", "J")], ambient=12.0)
    assert net.junctions[0].temperature == 12.0
    net.step(DT)  # an empty tank: nothing flows
    assert net.junctions[0].temperature == 12.0


# --- energy, every tick ------------------------------------------------------------------------


def energy(net: Network) -> float:
    """Enthalpy above 0 °C held in the tanks, less what came in, plus what went out (J): constant
    if energy balances."""
    held = sum(RHO_CP * t.volume * t.temperature for t in net.tanks)
    came = sum(t.heat_added for t in net.tanks) + sum(n.heat_delivered for n in net.fixed)
    went = sum(n.heat_received for n in net.fixed) + sum(t.overflow_heat for t in net.tanks)
    went += sum(j.heat_received for j in net.junctions)
    return held - came + went


def loop_and_stream():
    """A heated tank's pump round the hot side and back; mains water through the cold side into
    a second tank, which drains by gravity."""
    shutoff, coeff, n = pump_curve([(3 / 3600, 10.0)])
    ex = hx("HX", 3000.0, r_cold=1e7, hot_from="PH", hot_to="TK1.top", cold_from="S",
            cold_to="TK2.top")  # fmt: skip
    hot = Tank("TK1", 0.0, 0.5, 2.0, 0.6, {"bottom": 0.0, "top": 2.0}, temperature=80.0)
    product = Tank("TK2", 0.0, 0.2, 2.0, 0.1, {"bottom": 0.0, "top": 2.0}, temperature=15.0)
    hot.heat_w = 20_000.0
    nodes = [
        hot,
        product,
        FixedHead("S", 0.0, pressure_bar=1.5, temperature=15.0),
        FixedHead("D", -1.0, sink_only=True),
    ]
    links = [
        Pump("PH", "TK1.bottom", "HX.hot", shutoff=shutoff, coefficient=coeff, exponent=n,
             running=True),
        Resistance("OUT", "TK2.bottom", "D", r=pipe_resistance(4, 0.02, 0.02, 1.5)),
    ]  # fmt: skip
    return Network.build(nodes, [*links, *ex.sides()]), ex


def test_energy_balances_every_tick_to_rounding() -> None:
    net, ex = loop_and_stream()
    start = energy(net)
    scale = sum(RHO_CP * t.volume * t.temperature for t in net.tanks)
    worst = 0.0
    for _ in range(3000):
        net.step(DT)
        worst = max(worst, abs(energy(net) - start))
    assert ex.duty_w > 1000  # heat did pass
    assert net.tanks[1].temperature > 20
    assert worst < 1e-9 * scale, (worst, scale)


def test_each_side_drops_its_design_drop_at_its_design_flow() -> None:
    from openfactory.core.flownet import BAR_HEAD, design_resistance

    r = design_resistance(3.0, 30.0)  # 3 m³/h at 30 kPa
    side = Resistance("S", "A", "B", r=r)
    assert side.loss(3.0 / 3600) == pytest.approx(0.3 * BAR_HEAD, rel=1e-12)


def test_ingredient_fractions_close_a_loop_with_no_tank_exactly():
    """PLAN 5.8b: fractions are solved as temperatures are, so a recirculation with no tank in
    it, fed from outside, mixes exactly (the passes before 5.8b only approached it)."""
    from openfactory.core.flownet import FixedHead, Junction, Resistance, mix_scalars

    a = FixedHead("SUP_A", 0.0, fractions={"syrup": 1.0})
    j1, j2 = Junction("J_1", 0.0), Junction("J_2", 0.0)
    feed = Resistance("FEED", "SUP_A", "J_1", flow=1.0)
    loop = Resistance("LOOP", "J_1", "J_2", flow=3.0)
    back = Resistance("BACK", "J_2", "J_1", flow=2.0)
    out = Resistance("OUT", "J_2", "DR", flow=1.0)
    drain = FixedHead("DR", 0.0)
    for lk, s, e in ((feed, a, j1), (loop, j1, j2), (back, j2, j1), (out, j2, drain)):
        lk.start, lk.end = (s, None), (e, None)
    j1.fractions = {"syrup": 0.0}
    j2.fractions = {"syrup": 0.0}
    weights = {id(lk): abs(lk.flow) for lk in (feed, loop, back, out)}
    got = mix_scalars([j1, j2], [feed, loop, back, out], weights, lambda n: n.fractions)
    assert got[id(j1)] == {"syrup": 1.0}
    assert got[id(j2)] == {"syrup": 1.0}
