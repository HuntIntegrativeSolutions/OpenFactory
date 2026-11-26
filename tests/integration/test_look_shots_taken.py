"""PLAN 4.15-0: tools/look_shots.py takes a view end to end (server, headless Chromium, a
non-blank PNG) and writes views.json beside it."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("look_shots", REPO / "tools" / "look_shots.py")
look_shots = importlib.util.module_from_spec(spec)
sys.modules["look_shots"] = look_shots  # its dataclass looks its module up by name
spec.loader.exec_module(look_shots)  # type: ignore[union-attr]


@pytest.fixture(autouse=True)
def _viewer_built(prerequisite):
    prerequisite(
        (REPO / "web" / "dist" / "index.html").is_file(), "viewer not built (npm run build)"
    )


def test_a_view_is_taken_and_listed(tmp_path, monkeypatch):
    short = look_shots.View("eye-short", "sorting-by-height", 2, "a test", look="PE_01")
    monkeypatch.setattr(look_shots, "VIEWS", (short,))
    assert look_shots.main(["--only", "eye-short", "--out", str(tmp_path)]) == 0
    png = tmp_path / "eye-short.light-status.png"  # named for the view it shows (PLAN 4.15a)
    assert png.is_file() and png.stat().st_size > 10_000
    listed = json.loads((tmp_path / "views.json").read_text(encoding="utf-8"))
    assert listed == [{"file": "eye-short.light-status.png", "name": "eye-short",
                       "scene": "sorting-by-height", "seconds": 2, "purpose": "a test",
                       "view": None, "look": "PE_01", "labels": "off", "setting": "light",
                       "belts": "status"}]  # fmt: skip
