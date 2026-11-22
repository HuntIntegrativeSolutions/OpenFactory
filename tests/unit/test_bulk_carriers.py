"""PLAN 5.7b, ADR-0006 (ruled 2026-11-22, ruling 4): the bucket elevator and the bulk belt, the
two carriers after the screw, and the slipping-belt fault. Written before the types.

- ``bucket_elevator``: a carrier lifting ``height`` m in ``travel_s``; ``running`` follows ``run``;
  ``motion`` is an underspeed switch, on while the belt runs at 80 % of its rated speed or more
  (:data:`~openfactory.components.bucket_elevator.SPEED_SWITCH_FRACTION`); ``plugged`` while it is
  blocked. Faults ``trip``, ``plugged``, ``slipping`` (it carries at ``factor`` of its rate,
  default 0.5, while ``running`` stays true and the speed switch drops).
- ``bulk_belt``: a carrier ``length`` m long at ``speed_mps``, so its travel time is
  ``length / speed_mps``; ``rate`` AI is its belt scale, kg/s: the load per metre over the
  scale's position times the belt's speed. Faults ``trip``, ``slipping``.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from openfactory.core import footprints as fp
from openfactory.core.iotable import Writer
from openfactory.core.loader import build
from openfactory.core.schema import parse_scene
from openfactory.lint import lint_scene

DT = 0.02
HEAD = """openfactory: "0.1"
scene: {{name: carriers, description: Bulk carrier test scene.}}
materials:
  - {{name: grain, bulk_density: 750}}
components:
  - id: LINE
    type: bulk_supply
    description: Test Intake
    position: [-6, 0.6, 0]
    material: grain
  - id: SG
    type: slide_gate
    description: Test Intake Gate
    position: [-6, 0.4, 0]
    from: LINE
    to: {first}
    capacity_kg_s: 6
    travel_s: 0.2
    io: {{open: SG_OPEN_DO, plugged: SG_PLUG_DI}}
  - id: SILO
    type: bin
    description: Test Silo
    position: [0, 2, 0]
    diameter: 2.0
    height: 3.0
    cone_height: 1.0
    material: grain
    io: {{weight: SILO_WT_AI}}
"""
BELT = """  - id: BB
    type: bulk_belt
    description: Test Bulk Belt
    position: [-6, 0.2, 0]
    from: SG
    to: {to}
    length: 4.0
    width: 0.5
    speed_mps: 1.0
    capacity_kg_s: 10
    io: {{run: BB_RUN_DO, speed: BB_SPD_AO, running: BB_RUN_DI, motion: BB_ZSS_DI, rate: BB_WT_AI}}
"""
ELEV = """  - id: BE
    type: bucket_elevator
    description: Test Bucket Elevator
    position: [-1.5, 0.2, 0]
    from: {src}
    to: SILO
    height: 7.0
    capacity_kg_s: 12
    travel_s: 3.0
    io: {{run: BE_RUN_DO, running: BE_RUN_DI, motion: BE_ZSS_DI, plugged: BE_PLUG_DI}}
"""


def text(belt: bool = True, elev: bool = True) -> str:
    first = "BB" if belt else "BE"
    body = HEAD.format(first=first)
    if belt:
        body += BELT.format(to="BE" if elev else "SILO")
    if elev:
        body += ELEV.format(src="BB" if belt else "SG")
    return body


def loaded(src: str):  # noqa: ANN201
    return build(parse_scene(src, Path(".")))


def run(sc, seconds: float, set_: dict, watch=None) -> list:  # noqa: ANN001
    out = []
    for _ in range(round(seconds / DT)):
        for tag, value in set_.items():
            sc.io.set(tag, value, Writer.PLC)
        sc.step(DT)
        if watch is not None:
            out.append(watch(sc))
    return out


ALL_ON = {"SG_OPEN_DO": True, "BB_RUN_DO": True, "BB_SPD_AO": 100.0, "BE_RUN_DO": True}
BELT_ON = {"BB_RUN_DO": True, "BB_SPD_AO": 100.0}


def first_arrival(sc, set_: dict, seconds: float = 30.0) -> float | None:  # noqa: ANN001
    silo = sc.component("SILO").node
    for n in range(round(seconds / DT)):
        for tag, value in set_.items():
            sc.io.set(tag, value, Writer.PLC)
        sc.step(DT)
        if silo.mass > 0:
            return (n + 1) * DT
    return None


# -- bucket elevator ---------------------------------------------------------------------------


def test_an_elevator_lifts_in_its_travel_time_and_reports_running_and_speed():
    sc = loaded(text(belt=False))
    t = first_arrival(sc, {"SG_OPEN_DO": True, "BE_RUN_DO": True})
    assert t is not None and 3.0 <= t <= 3.0 + 0.3  # the gate's stroke and a tick of command
    assert sc.io.get("BE_RUN_DI") and sc.io.get("BE_ZSS_DI") and not sc.io.get("BE_PLUG_DI")


def test_a_slipping_elevator_runs_but_carries_at_its_factor_and_its_speed_switch_drops():
    sc = loaded(text(belt=False))
    sc.component("BE").fault_inject("slipping")
    t = first_arrival(sc, {"SG_OPEN_DO": True, "BE_RUN_DO": True})
    assert t is not None and 6.0 <= t <= 6.0 + 0.3  # half speed: twice the travel time
    assert sc.io.get("BE_RUN_DI") is True and sc.io.get("BE_ZSS_DI") is False
    sc2 = loaded(text(belt=False))
    sc2.component("BE").fault_inject("slipping", factor=0.9)
    run(sc2, 5.0, {"SG_OPEN_DO": True, "BE_RUN_DO": True})
    assert sc2.io.get("BE_ZSS_DI") is True  # 90 %: above the switch's 80 %


def test_a_tripped_elevator_stops_and_drops_running_and_motion():
    sc = loaded(text(belt=False))
    sc.component("BE").fault_inject("trip")
    assert first_arrival(sc, {"SG_OPEN_DO": True, "BE_RUN_DO": True}, 6.0) is None
    assert sc.io.get("BE_RUN_DI") is False and sc.io.get("BE_ZSS_DI") is False


def test_a_plugged_elevator_head_blocks_it_and_says_so():
    sc = loaded(text(belt=False))
    run(sc, 2.0, {"SG_OPEN_DO": True, "BE_RUN_DO": True})
    sc.component("BE").fault_inject("plugged")
    run(sc, 3.0, {"SG_OPEN_DO": True, "BE_RUN_DO": True})
    assert sc.io.get("BE_PLUG_DI") is True and sc.io.get("SG_PLUG_DI") is True
    assert sc.component("SILO").node.mass == 0.0
    assert sc.component("BE").link.load <= 12.0 * 3.0 + 1e-9


# -- bulk belt ---------------------------------------------------------------------------------


def test_a_belt_carries_in_length_over_speed():
    sc = loaded(text(elev=False))
    t = first_arrival(sc, {"SG_OPEN_DO": True, "BB_RUN_DO": True, "BB_SPD_AO": 100.0})
    assert t is not None and 4.0 <= t <= 4.0 + 0.3  # 4 m at 1 m/s
    sc = loaded(text(elev=False))
    t = first_arrival(sc, {"SG_OPEN_DO": True, "BB_RUN_DO": True, "BB_SPD_AO": 50.0})
    assert t is not None and 8.0 <= t <= 8.0 + 0.3


@pytest.mark.parametrize(("pct", "carried"), [(100.0, 6.0), (50.0, 5.0)])
def test_the_belt_scale_reads_the_rate_it_carries(pct, carried):
    """6 kg/s through the gate; the scale reads the load over it times the belt's speed. At half
    speed a 10 kg/s belt carries at most 5 kg/s: it runs full, and the scale reads 5."""
    sc = loaded(text(elev=False))
    reads = run(sc, 20.0, {"SG_OPEN_DO": True, "BB_RUN_DO": True, "BB_SPD_AO": pct},
                watch=lambda s: s.io.get("BB_WT_AI"))  # fmt: skip
    tail = reads[-100:]
    assert min(tail) == pytest.approx(carried, rel=0.02)
    assert max(tail) == pytest.approx(carried, rel=0.02)
    assert reads[0] == 0.0  # nothing over the scale yet


def test_a_slipping_belt_runs_slow_and_its_scale_reads_what_it_carries():
    sc = loaded(text(elev=False))
    sc.component("BB").fault_inject("slipping")
    t = first_arrival(sc, {"SG_OPEN_DO": True, "BB_RUN_DO": True, "BB_SPD_AO": 100.0})
    assert t is not None and 8.0 <= t <= 8.0 + 0.3
    assert sc.io.get("BB_RUN_DI") is True and sc.io.get("BB_ZSS_DI") is False
    reads = run(sc, 10.0, {"SG_OPEN_DO": True, "BB_RUN_DO": True, "BB_SPD_AO": 100.0},
                watch=lambda s: s.io.get("BB_WT_AI"))  # fmt: skip
    assert reads[-1] == pytest.approx(5.0, rel=0.02)  # half speed: full at 5 of its 10 kg/s


def test_a_tripped_belt_stops():
    sc = loaded(text(elev=False))
    sc.component("BB").fault_inject("trip")
    assert first_arrival(sc, {"SG_OPEN_DO": True, "BB_RUN_DO": True}, 8.0) is None
    assert sc.io.get("BB_RUN_DI") is False and sc.io.get("BB_WT_AI") == 0.0


def test_the_whole_line_balances_its_mass_and_never_blocks_when_started_downstream_first():
    sc = loaded(text())
    net = sc.solidsnet
    start = net.held()
    blocked = set()
    plan = [(2.0, {"BE_RUN_DO": True}), (2.0, {"BE_RUN_DO": True, **BELT_ON}),
            (40.0, ALL_ON), (6.0, {"SG_OPEN_DO": False, "BE_RUN_DO": True, **BELT_ON}),
            (5.0, {"BB_RUN_DO": False, "BE_RUN_DO": True}),
            (1.0, {"BE_RUN_DO": False})]  # fmt: skip
    for seconds, set_ in plan:
        for _ in range(round(seconds / DT)):
            for tag, value in set_.items():
                sc.io.set(tag, value, Writer.PLC)
            sc.step(DT)
            blocked |= {k for k, lk in net.links.items() if lk.blocked}
            assert abs(net.held() - (start + net.supplied() - net.discharged())) < 1e-9
    assert blocked == set()
    assert sc.component("SILO").node.mass == pytest.approx(net.supplied(), abs=1e-9)
    assert sc.component("BB").link.load == pytest.approx(0.0, abs=1e-9)


# -- lint, bodies, look ------------------------------------------------------------------------


def lint(tmp_path: Path, src: str) -> list:
    path = tmp_path / "carriers.yaml"
    path.write_text(src, encoding="utf-8")
    return lint_scene(path)


def test_the_bulk_lint_covers_the_new_carriers(tmp_path):
    src = text().replace("    to: BE\n", "    to: NOPE\n")
    assert [f.code for f in lint(tmp_path, src) if f.level == "error"] == ["E105"]
    over = text().replace("    capacity_kg_s: 10\n", "    capacity_kg_s: 13\n")  # belt into BE 12
    found = [f.message for f in lint(tmp_path, over) if f.code == "W218"]
    assert len(found) == 1 and found[0].startswith("BB: rated 13 kg/s into BE")
    fast_gate = text().replace("    capacity_kg_s: 6\n", "    capacity_kg_s: 11\n")  # into BB's 10
    assert [f.message[:3] for f in lint(tmp_path, fast_gate) if f.code == "W218"] == ["SG:"]
    assert [f.code for f in lint(tmp_path, text()) if f.level in ("error",) or f.code in
            ("W217", "W218")] == []  # fmt: skip


def test_the_new_carriers_have_bodies():
    sc = loaded(text())
    belt, elev = sc.component("BB").config, sc.component("BE").config
    (bx0, bx1, _, _, _, _), *_ = fp.boxes(belt, "bulk_belt")
    assert bx0 == pytest.approx(-6.0, abs=0.01) and bx1 == pytest.approx(-2.0, abs=0.2)
    top = max(b[3] for b in fp.boxes(elev, "bucket_elevator"))
    assert top >= 0.2 + 7.0  # the casing reaches the head
    marker = (-0.075, 0.075, -0.075, 0.075, -0.075, 0.075)
    for cfg, kind in ((belt, "bulk_belt"), (elev, "bucket_elevator")):
        assert fp._local(cfg, kind) != [marker], kind


def test_describe_says_what_each_does():
    from openfactory.core.component import REGISTRY

    sc = loaded(text())
    run(sc, 2.0, ALL_ON)
    sc.component("BE").fault_inject("slipping")
    run(sc, 1.0, ALL_ON)
    for cid in ("BB", "BE"):
        comp = sc.component(cid)
        line = REGISTRY.resolve(comp.type).describe(comp.state(), comp.geometry())
        assert "kg" in line, line
    be = sc.component("BE")
    assert "slipping" in REGISTRY.resolve("bucket_elevator").describe(be.state(), be.geometry())


def test_the_line_balances_its_mass_over_300_s_through_starts_stops_slips_and_plugs():
    """Mass balance over 300 s on the unit line (gate, belt, elevator, silo) with every link
    starting and stopping, the belt at part speed, the elevator slipping and its head plugged a
    while: the silo and the carriers' loads change by what the supply gave, to float rounding."""
    sc = loaded(text())
    net = sc.solidsnet
    start, worst = net.held(), 0.0
    for n in range(round(300 / DT)):
        t = n * DT
        sc.io.set("SG_OPEN_DO", (t % 40) < 25, Writer.PLC)
        sc.io.set("BB_RUN_DO", (t % 55) < 45, Writer.PLC)
        sc.io.set("BB_SPD_AO", 100.0 if t < 150 else 60.0, Writer.PLC)
        sc.io.set("BE_RUN_DO", (t % 70) < 62, Writer.PLC)
        be = sc.component("BE")
        if n == round(100 / DT):
            be.fault_inject("slipping")
        if n == round(130 / DT):
            be.fault_inject("plugged")
        if n == round(140 / DT):
            be.clear_fault()
        sc.step(DT)
        worst = max(worst, abs(net.held() - (start + net.supplied() - net.discharged())))
    through = start + net.supplied() + net.discharged()
    print(f"carrier line, 300 s: worst balance {worst:.3e} kg of {through:.0f} kg")
    assert net.supplied() > 500 and worst / through < 1e-12
