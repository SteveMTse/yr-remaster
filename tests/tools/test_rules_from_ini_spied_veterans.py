"""Tests for the row of tools/import/rules_from_ini.py that keeps a spied barracks or war factory from making
a veteran of a unit the original never promotes (D-412), through the committed table on small rules
of ours."""

from __future__ import annotations

import json
import pathlib
import sys
from typing import Any

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import ini
import rules_from_ini as r
from test_rules_from_ini import _node, _plain

ROOT = pathlib.Path(__file__).resolve().parents[2]
COMMITTED = (ROOT / "tools" / "import" / "ini_mapping.toml").read_text(encoding="utf-8")

RULES = """\
[InfantryTypes]
1=TSOLDIER
2=TWORKER

[VehicleTypes]
1=TTANK
2=TTRUCK

[TSOLDIER]
Strength=100

[TWORKER]
Trainable=no

[TTANK]
Trainable=yes

[TTRUCK]
Trainable=no
"""


def _import() -> dict[str, Any]:
    spied = _node(ProducibleWithLevel=_node(Prerequisites=_node("barracks.infiltrated")))
    actors = dict.fromkeys(("tsoldier", "tworker", "ttank", "ttruck"), spied)
    index = json.dumps({"actors": actors, "weapons": {}})
    tree, _, _ = r.import_rules(
        ini.parse_ini(RULES, "rulesmd.ini"),
        r.load_mapping(COMMITTED),
        *r.index_from_json(index),
        frozenset(),
        own=r.own_keys_from_json(index),
    )
    return _plain(tree)


def test_an_untrainable_unit_comes_out_of_a_spied_factory_a_rookie() -> None:
    imported = _import()

    assert imported["tworker"]["-ProducibleWithLevel"] is None
    assert imported["ttruck"]["-ProducibleWithLevel"] is None


def test_a_trainable_unit_keeps_the_spied_factorys_veterancy() -> None:
    imported = _import()

    for name in ("tsoldier", "ttank"):
        assert "-ProducibleWithLevel" not in imported.get(name, {}), name
