"""PLAN 5.8c (ADR-0007 decision 9, ruled 2026-11-23): every shipped scene with a burner carries the
sentence "This scene models no burner management and no combustion safety." exactly, in its
header comment, its description (lint E111), its guide and its CONTEXT. A scene that lacks it in
any of the four fails here."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from openfactory.core.schema import BURNER_SENTENCE

REPO = Path(__file__).resolve().parents[2]


def burner_scenes() -> list[Path]:
    out = []
    for path in sorted((REPO / "scenes").rglob("*.yaml")):
        if ".modbus." in path.name:
            continue
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        if any(c.get("type") == "burner" for c in data.get("components") or []):
            out.append(path)
    return out


def test_the_sentence_is_the_one_ruled():
    assert BURNER_SENTENCE == "This scene models no burner management and no combustion safety."


def test_there_is_a_shipped_burner_scene():
    assert burner_scenes(), "no shipped scene has a burner: the test below checks nothing"


@pytest.mark.parametrize("path", burner_scenes(), ids=lambda p: p.stem)
def test_a_burner_scene_says_it_models_no_burner_management(path: Path):
    text = path.read_text(encoding="utf-8")
    header = "\n".join(line for line in text.splitlines() if line.startswith("#"))
    assert f"# {BURNER_SENTENCE}" in header, "header comment"
    assert BURNER_SENTENCE in yaml.safe_load(text)["scene"]["description"], "description"
    guide = REPO / "docs" / "guides" / f"{path.stem}.md"
    assert guide.is_file() and BURNER_SENTENCE in guide.read_text(encoding="utf-8"), "guide"
    context = path.with_name(f"{path.stem}.CONTEXT.md")
    assert context.is_file() and BURNER_SENTENCE in context.read_text(encoding="utf-8"), "CONTEXT"
