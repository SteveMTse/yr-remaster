"""Tests for the import of what keeps a player in the game (D-403): a type the original calls insignificant
doesn't, on small rules of ours with made-up types."""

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

RULES = """[InfantryTypes]
0=TSOLDIER
1=TCIVILIAN

[VehicleTypes]
0=TTANK

[BuildingTypes]
0=TTURRET
1=TLAMP
2=TPLANT

[TSOLDIER]

[TCIVILIAN]
Insignificant=yes

[TTANK]
Insignificant=no

[TTURRET]
IsBaseDefense=yes

[TLAMP]
Insignificant=yes

[TPLANT]
Insignificant=true
"""


def _imported() -> dict[str, Any]:
    counts = _node(MustBeDestroyed=_node())
    names = ("tsoldier", "tcivilian", "ttank", "tturret", "tlamp", "tplant")
    actors, _, _ = _import_with(
        COMMITTED, RULES, json.dumps({"actors": dict.fromkeys(names, counts), "weapons": {}})
    )
    return actors


def test_an_insignificant_type_of_each_list_keeps_no_one_in_the_game() -> None:
    actors = _imported()
    for name in ("tcivilian", "tlamp", "tplant"):
        assert actors[name] == {"-MustBeDestroyed": None}, name


def test_a_type_not_called_insignificant_still_keeps_its_owner_in() -> None:
    """A defence among them: the original counts a turret as a building."""
    actors = _imported()
    for name in ("tsoldier", "ttank", "tturret"):
        assert "-MustBeDestroyed" not in actors.get(name, {}), name
