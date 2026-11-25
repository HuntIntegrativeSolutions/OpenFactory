"""PLAN 5.12a, the flight: ``tools/flight.py`` builds its camera path from the scene alone (any
scene, the same path every run), and records what ran it without naming the machine. The
viewer side is ``web/src/flight.test.ts``; CI flies a short smoke flight (``tools/ci_local.sh``)."""

from __future__ import annotations

import importlib.util
import platform
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]


def _tool():
    spec = importlib.util.spec_from_file_location("flight", REPO / "tools" / "flight.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)  # type: ignore[union-attr]
    return module


flight = _tool()


def doc(name: str) -> dict:
    """The scene document the viewer is served (``GET /api/scene``), without a server."""
    from openfactory.core.loader import load
    from openfactory.server.runtime import Runtime

    path = REPO / name
    return Runtime(load(path), realtime=False).scene_document(meshes=False, snaps=False)


@pytest.mark.parametrize("name", ["tests/scenes/load-200.yaml", "scenes/transfer-filter-mix.yaml",
                                  "scenes/carton-check-line.yaml"])  # fmt: skip
def test_the_path_covers_the_flight_from_the_scene_and_is_the_same_every_time(name):
    d = doc(name)
    keys = flight.flight_path(d, 60.0, seed=7)
    assert keys == flight.flight_path(d, 60.0, seed=7)
    ts = [k["t"] for k in keys]
    assert ts[0] == 0 and ts[-1] == 60.0 and ts == sorted(ts)
    lo, hi = flight._bounds(d)
    overview = [k for k in keys if k["t"] <= flight.OVERVIEW * 60]
    assert all(k["position"][1] > hi[1] for k in overview)  # above the plant
    stops = keys[-6:]  # three close stops: approach and hold at each
    targets = {tuple(k["target"]) for k in stops}
    positions = {tuple(c["position"]) for c in d["components"]}
    assert len(targets) == 3 and targets <= {
        tuple(round(float(v), 6) for v in p) for p in positions
    }
    for k in stops:
        gap = sum((a - b) ** 2 for a, b in zip(k["position"], k["target"], strict=True)) ** 0.5
        assert gap == pytest.approx((1.5**2 + 0.8**2) ** 0.5, rel=1e-6)


def test_another_seed_stops_at_other_components():
    d = doc("tests/scenes/load-200.yaml")
    a = {tuple(k["target"]) for k in flight.flight_path(d, 60.0, seed=1)[-6:]}
    b = {tuple(k["target"]) for k in flight.flight_path(d, 60.0, seed=2)[-6:]}
    assert a != b


def test_the_machine_is_described_without_its_name():
    m = flight.machine()
    assert set(m) == {"os", "arch", "cpu", "cpus"}
    assert platform.node() not in str(m.values())
