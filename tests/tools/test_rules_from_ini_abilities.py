"""Tests for the rows of tools/import/ini_mapping.toml that give a building's money, a gap generator's reach
and a unit's turn (D-156), on small rules and indexes of ours."""

from __future__ import annotations

import json
import pathlib
import sys
from typing import Any

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from test_rules_from_ini import _import_with, _node

ROOT = pathlib.Path(__file__).resolve().parents[2]
COMMITTED = (ROOT / "tools" / "import" / "ini_mapping.toml").read_text(encoding="utf-8")

RULES = """[VehicleTypes]
0=TTANK

[TTANK]
ROT=200

[BuildingTypes]
0=TDERRICK
1=TGAP
2=TSHACK

[TDERRICK]
ProduceCashAmount=3
ProduceCashDelay=10
ProduceCashStartup=40

[TGAP]
GapRadiusInCells=6

[TSHACK]
ProduceCashAmount=3
ProduceCashDelay=10
ProduceCashStartup=40
GapRadiusInCells=6
"""


def _imported(**actors: Any) -> dict[str, Any]:
    """What the committed rows write for the actors of ours given."""
    tree, _, _ = _import_with(COMMITTED, RULES, json.dumps({"actors": actors, "weapons": {}}))
    return tree


def _derrick() -> dict[str, Any]:
    return _node(
        CashTrickler=_node(Interval=_node("50"), InitialDelay=_node("0"), Amount=_node("15")),
        GivesCashOnCapture=_node(Amount=_node("0")),
    )


def test_a_derrick_pays_each_delay_and_its_taker_a_sum() -> None:
    """The original pays every frame short of the delay, and the engine a tick after its interval runs out."""
    tree = _imported(tderrick=_derrick())
    assert tree["tderrick"] == {
        "CashTrickler": {"Amount": "3", "Interval": "8", "InitialDelay": "8"},
        "GivesCashOnCapture": {"Amount": "40"},
    }


def test_a_gap_generator_hides_as_many_whole_cells_as_its_radius() -> None:
    tree = _imported(tgap=_node(CreatesShroud=_node(Range=_node("10c0"))))
    assert tree["tgap"] == {"CreatesShroud": {"Range": "6c0"}}


def test_a_building_without_the_traits_takes_none_of_the_keys() -> None:
    """The keys of a building of ours that neither makes money nor hides the map write nothing."""
    tree = _imported(tshack=_node(Health=_node()))
    assert "tshack" not in tree


def test_a_turn_rate_past_the_originals_most_is_held_to_it() -> None:
    tree = _imported(ttank=_node(Mobile=_node(TurnSpeed=_node("24")), Turreted=_node(TurnSpeed=_node("24"))))
    assert tree["ttank"] == {"Mobile": {"TurnSpeed": "508"}, "Turreted": {"TurnSpeed": "508"}}
