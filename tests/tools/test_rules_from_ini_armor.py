"""Tests for the armours that an imported weapon refuses, on small rules and indexes of ours with made-up
values."""

from __future__ import annotations

import json
import pathlib
import sys
from typing import Any

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from test_rules_from_ini import _import_with, _node

MAPPING = """actor_lists = []
damage_warheads = ["SpreadDamage"]

[[damage_warhead]]
ini = "Damage"
field = "Damage"
conversion = "integer"
"""

# One share for each of the original's eleven armours: none, flak, plate, light, medium, heavy, wood, steel,
# concrete, special_1 and special_2.
HARMS_ALL = "10%,20%,30%,40%,50%,60%,70%,80%,90%,15%,1%"
SPARES_TWO = "10%,0%,30%,40%,50%,0%,70%,80%,90%,15%,25%"


def _refused(verses: str | None, warhead: str = "TBLAST", **fields: dict[str, Any]) -> Any:
    """What the import writes as the InvalidTargets of our weapon, which has `fields`, for a warhead with
    `verses`."""
    rules = f"[TGUN]\nDamage=7\nWarhead={warhead}\n\n[TBLAST]\nWall=yes\n"
    if verses is not None:
        rules += f"Verses={verses}\n"
    weapon = _node(**fields, **{"Warhead@1Dam": _node("SpreadDamage", Damage=_node("1"))})
    _, weapons, _ = _import_with(MAPPING, rules, json.dumps({"actors": {}, "weapons": {"TGUN": weapon}}))
    return weapons["TGUN"].get("InvalidTargets")


def test_the_armours_a_warhead_spares_are_refused() -> None:
    """Each armour at 0 % is refused by the target type its actors bear."""
    assert _refused(SPARES_TWO) == "Armor.Flak, Armor.Heavy"


def test_refusals_written_by_hand_stay() -> None:
    """The armours come after what our own rules refuse, however they space it."""
    assert _refused(SPARES_TWO, InvalidTargets=_node("Wall,Drainable")) == (
        "Wall, Drainable, Armor.Flak, Armor.Heavy"
    )
    assert _refused(HARMS_ALL, InvalidTargets=_node("Wall")) == "Wall"


def test_a_weapon_that_harms_all_says_so() -> None:
    """It refuses a type that nothing bears, since it may inherit a weapon that refuses some; 1 % is harm."""
    assert _refused(HARMS_ALL) == "Armor.Unnamed"


@pytest.mark.parametrize(
    ("verses", "warhead"), [(None, "TBLAST"), (SPARES_TWO, "TMISSING"), ("0%", "TBLAST")]
)
def test_without_a_versus_the_hand_written_refusals_stay(verses: str | None, warhead: str) -> None:
    """Verses that are missing, that don't read or whose warhead is missing leave the weapon's targets."""
    assert _refused(verses, warhead, InvalidTargets=_node("Wall")) is None
