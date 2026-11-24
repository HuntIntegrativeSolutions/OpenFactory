"""PLAN 5.13: docs/authoring-from-drawings.md, the authoring guide for assistants. Its worked
example (an invented plant, not the sample) passes `takeoff check`; its type table gives every
type's parameters with no default, I/O ports with their kinds and line ends exactly as the code
has them; it shows the sample's sheets, says it is not safety-rated, and is in the site."""

from __future__ import annotations

import re
from pathlib import Path

import yaml

from openfactory import takeoff as tk
from openfactory.core.schema import BULK_TYPES, COMPONENT_MODELS
from openfactory.core.snaps import PIPE_PORT_NAMES

REPO = Path(__file__).resolve().parents[2]
GUIDE = REPO / "docs" / "authoring-from-drawings.md"
TEXT = GUIDE.read_text(encoding="utf-8")
PLACEMENT = {"id", "type", "description", "position", "io", "from", "to"}


def table() -> dict[str, tuple[set[str], dict[str, str], str]]:
    rows = {}
    for line in TEXT.splitlines():
        m = re.match(r"^\| `([a-z_]+)` \|([^|]*)\|([^|]*)\|([^|]*)\|([^|]*)\|$", line)
        if not m:
            continue
        kind, _, needs, ports, ends = m.groups()
        need = set(re.findall(r"`([a-z_]+)`", needs))
        port = dict(re.findall(r"`([a-z_0-9]+)` (DI|DO|AI|AO)", ports))
        rows[kind] = (need, port, ends.strip())
    return rows


def test_the_worked_example_passes_takeoff_check(tmp_path):
    block = re.search(r"```yaml\n(takeoff: .*?)```", TEXT, re.S)
    assert block, "the guide's takeoff example"
    path = tmp_path / "rinse-station.takeoff.yaml"
    path.write_text(block.group(1), encoding="utf-8")
    loaded = tk.load(path)
    errors = [str(f) for f in tk.check(loaded) if f.level == "error"]
    assert not errors, errors
    data = yaml.safe_load(block.group(1))
    sample = yaml.safe_load((REPO / "docs/samples/wash-skid/wash-skid.takeoff.yaml").read_text())
    tags = {e["tag"] for e in data["equipment"]}
    assert not tags & {e["tag"] for e in sample["equipment"]}  # not the sample's answers


def test_the_type_table_is_the_codes():
    rows = table()
    # every type, the bulk ones too since PLAN 5.7b (ruled 2026-11-22, second set, ruling 4)
    # a duct, as a pipe, comes from a connection row (PLAN 5.8b)
    assert set(rows) == (set(COMPONENT_MODELS) - {"pipe", "duct"}) | {"unknown"}
    for kind, (need, ports, ends) in rows.items():
        if kind == "unknown":
            continue
        model = COMPONENT_MODELS[kind]
        required = {
            info.alias or name
            for name, info in model.model_fields.items()
            if info.is_required() and (info.alias or name) not in PLACEMENT
        }
        assert need == required, kind
        assert ports == tk.type_ports(kind), kind
        if kind == "tank":
            assert "`bottom`, `top`" in ends
        elif kind == "heat_exchanger":  # PLAN 5.8a: a connection names a side
            assert re.findall(r"`([a-z]+)`", ends) == ["hot", "cold"], ends
        elif kind == "dryer":  # PLAN 5.8c: a connection names its air side
            assert re.findall(r"`([a-z]+)`", ends) == ["air"], ends
        else:
            assert re.findall(r"`([a-z]+)`", ends) == list(PIPE_PORT_NAMES.get(kind, ())), kind


def test_it_shows_the_sample_sheets_says_it_is_not_safety_rated_and_is_in_the_site():
    assert "](samples/wash-skid/P-001.png)" in TEXT and "](samples/wash-skid/L-001.png)" in TEXT
    assert "not a safety-rated simulation" in " ".join(TEXT.split())
    nav = (REPO / "mkdocs.yml").read_text(encoding="utf-8")
    assert "- authoring-from-drawings.md" in nav
    for words in ("what to ask", "takeoff check", "takeoff scaffold", "laid out",
                  "outside this repository", "does not do"):  # fmt: skip
        assert words in " ".join(TEXT.lower().replace("*", "").split()), words


def test_it_says_how_to_read_each_bulk_item():
    """PLAN 5.7b: for each bulk type, what on a P&ID or a general arrangement gives its
    capacity, its travel time and its material."""
    section = TEXT.split("### Bulk items", 1)[1].split("\n## ", 1)[0]
    for kind in BULK_TYPES:
        assert f"`{kind}`" in section, kind
    for word in ("capacity_kg_s", "travel_s", "material", "materials:", "t/h"):
        assert word in section, word


def test_the_guide_says_how_to_read_a_heat_exchanger() -> None:
    """PLAN 5.8a: how to read UA, each side's design point and which side is which off a data
    sheet, and how a connection names a side."""
    section = re.search(r"^### Heat exchangers\n(.*?)(?=^#)", TEXT, re.S | re.M)
    assert section, "a '### Heat exchangers' section"
    body = section.group(1)
    for word in (
        "ua_w_per_k",
        "design_flow_m3h",
        "design_drop_kpa",
        "LMTD",
        "HX-1.hot",
        "counterflow",
        "kW",
    ):
        assert word in body, word


def test_the_guide_says_how_to_read_a_burner_and_a_dryer() -> None:
    """PLAN 5.8c: a burner's heat and air, a dryer's two sides and ratings, a material's moisture;
    and the burner's sentence, with the safety functions left out of the takeoff."""
    section = TEXT.split("### Burners and dryers", 1)[1].split("\n## ", 1)[0]
    assert "This scene models no burner management and no combustion safety." in section
    for word in ("max_kw", "min_air_kg_s", "DR-1.air", "capacity_kg_s", "travel_s",
                 "moisture", "drying_constant_per_s", "equilibrium_moisture"):  # fmt: skip
        assert word in section, word
