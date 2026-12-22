"""Tests for the [[land_speed]] rows of tools/import/rules_from_ini.py: how fast each kind of movement crosses
each kind of land, through the committed table on small rules of ours."""

from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import ini
import rules_from_ini as r
from miniyaml import Node, Tree

ROOT = pathlib.Path(__file__).resolve().parents[2]
COMMITTED = (ROOT / "tools" / "import" / "ini_mapping.toml").read_text(encoding="utf-8")

RULES = """\
[Clear]
Foot=61%
Hover=62%

[Road]
Foot=63%

[Railroad]
Foot=64%

[Tiberium]
Foot=65%

[Weeds]
Foot=66%

[Beach]
Foot=0%

[Water]
Foot=67%

[Rough]
Foot=fast
"""


def _world(**locomotors: dict[str, str]) -> dict[str, Node]:
    """A world with these locomotors, each with its speeds by terrain type."""
    return {
        "World": Node(
            None,
            {
                f"Locomotor@{name}": Node(
                    None,
                    {"TerrainSpeeds": Node(None, {land: Node(text, {}) for land, text in speeds.items()})},
                )
                for name, speeds in locomotors.items()
            },
        )
    }


def _import(actors: dict[str, Node]) -> tuple[Tree, r.ImportSummary]:
    """What the committed table makes of RULES for these actors."""
    tree: Tree = {}
    summary = r.ImportSummary()
    r._import_land_speeds(ini.parse_ini(RULES), r.load_mapping(COMMITTED), actors, tree, summary)
    return tree, summary


def _speeds(tree: Tree, name: str) -> dict[str, str | None]:
    """The speeds that the import wrote for a locomotor."""
    speeds = tree["World"].nodes[f"Locomotor@{name}"].nodes["TerrainSpeeds"]
    return {land: node.value for land, node in speeds.nodes.items()}


def test_each_terrain_type_takes_its_land_types_speed() -> None:
    lands = dict.fromkeys(("Clear", "Road", "Bridge", "DirtRoad", "Rail", "Ore", "Gems"), "100")
    tree, _ = _import(_world(FOOT=lands))
    assert _speeds(tree, "FOOT") == {
        "Clear": "61",
        "Road": "63",
        "Bridge": "63",
        "DirtRoad": "63",
        "Rail": "64",
        "Ore": "65",
        "Gems": "66",
    }


def test_each_locomotor_reads_its_own_kind_of_movement() -> None:
    tree, _ = _import(_world(FOOT={"Clear": "100"}, HOVER={"Clear": "100"}))
    assert (_speeds(tree, "FOOT"), _speeds(tree, "HOVER")) == ({"Clear": "61"}, {"Clear": "62"})


def test_a_terrain_type_that_a_locomotor_cant_cross_stays_closed() -> None:
    tree, _ = _import(_world(FOOT={"Clear": "100"}))
    assert "Water" not in _speeds(tree, "FOOT")


@pytest.mark.parametrize(
    ("land", "said"),
    [
        pytest.param("Beach", "the original closes Beach to it", id="closed"),
        pytest.param("Rough", "Foot=fast", id="unreadable"),
    ],
)
def test_a_speed_the_import_cant_use_leaves_ours_and_is_said(land: str, said: str) -> None:
    tree, summary = _import(_world(FOOT={land: "100"}))
    assert tree == {}
    assert any(said in line for line in summary.kept)


def test_a_land_type_without_the_key_leaves_our_speed() -> None:
    tree, summary = _import(_world(HOVER={"Road": "100"}))
    assert tree == {}
    assert "Locomotor@HOVER: no [Road] Hover, so it keeps our speed on Road" in summary.kept


def test_a_locomotor_that_our_world_lacks_is_said() -> None:
    _, summary = _import(_world(FOOT={"Clear": "100"}))
    assert "World: no Locomotor@NAVAL with TerrainSpeeds, so Float sets nothing" in summary.kept
