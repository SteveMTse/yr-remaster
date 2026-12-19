"""Tests for the rows of tools/import/ini_mapping.toml that keep the virus's poison cloud off the types
immune to poison (M4g), through the committed table on small rules of ours."""

from __future__ import annotations

import json
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from test_rules_from_ini import _import_with, _node

ROOT = pathlib.Path(__file__).resolve().parents[2]
COMMITTED = (ROOT / "tools" / "import" / "ini_mapping.toml").read_text(encoding="utf-8")

RULES = """\
[InfantryTypes]
1=TMASKED
2=TMORTAL
3=TSILENT

[VehicleTypes]
1=TSEALED
2=TOPEN

[TMASKED]
ImmuneToPoison=yes

[TMORTAL]
ImmuneToPoison=no

[TSILENT]
ImmuneToVeins=yes

[TSEALED]
ImmuneToPoison=true

[TOPEN]
ImmuneToPoison=perhaps
"""

INDEX = json.dumps(
    {
        "actors": {
            name: _node(Health=_node(HP=_node("900")))
            for name in ("tmasked", "tmortal", "tsilent", "tsealed", "topen")
        },
        "weapons": {},
    }
)

ACTORS = _import_with(COMMITTED, RULES, INDEX)[0]


@pytest.mark.parametrize("name", ["tmasked", "tsealed"])
def test_a_soldier_or_vehicle_immune_to_poison_takes_the_template(name: str) -> None:
    assert ACTORS[name] == {"Inherits@PoisonImmune": "^PoisonImmune"}


@pytest.mark.parametrize(
    "name",
    [
        pytest.param("tmortal", id="the flag says no"),
        pytest.param("tsilent", id="no flag"),
        pytest.param("topen", id="a flag that can't be read"),
    ],
)
def test_a_type_that_isnt_immune_takes_no_template(name: str) -> None:
    assert name not in ACTORS
