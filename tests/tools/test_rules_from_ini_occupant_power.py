"""Tests of the importer's power for each soldier a carrier holds (D-084, docs/design/yuri-infantry.md)."""

from __future__ import annotations

import json
import pathlib
import sys
from typing import Any

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import rules_from_ini as r
from test_rules_from_ini import MAPPING, _art_file, _art_list_file, _csf_file, _import_with, _node, _used

LISTS = 'actor_lists = ["BuildingTypes", "VehicleTypes"]\ndamage_warheads = ["SpreadDamage"]\n'

ROW = """\
[[occupant_power]]
count = "Passengers"
amount = "ExtraPower"
trait = "Power@occupant"
lists = ["BuildingTypes"]
"""

RULES = """\
[BuildingTypes]
1=TREACTOR

[VehicleTypes]
1=TBUS

[TREACTOR]
Passengers=4
ExtraPower=35

[TBUS]
Passengers=4
ExtraPower=35
"""


def _carrier(condition: str | None = "!sabotaged", loaded: str | None = "aboard") -> dict[str, Any]:
    """A carrier's rules in the engine's index: its own power, enabled by `condition`, and a cargo that counts
    its passengers with `loaded`."""
    power = _node(Amount=_node("100"))
    if condition is not None:
        power = _node(Amount=_node("100"), RequiresCondition=_node(condition))
    cargo = _node(LoadedCondition=_node(loaded)) if loaded is not None else _node(Types=_node("Infantry"))
    return _node(Cargo=cargo, Power=power)


def _index(**actors: dict[str, Any]) -> str:
    return json.dumps({"actors": {"treactor": _carrier(), "tbus": _carrier(), **actors}, "weapons": {}})


def _places(condition: str, count: int = 4) -> dict[str, Any]:
    """What the import writes for a carrier with `count` places, each worth 35, whose own power's
    condition, with the count's, is `condition` with `{k}` for the place."""
    written: dict[str, Any] = {"Cargo": {"MaxWeight": str(count)}}
    for place in range(1, count + 1):
        written[f"Power@occupant{place}"] = {"Amount": "35", "RequiresCondition": condition.format(k=place)}
    return written


def test_a_carrier_gets_its_room_and_a_power_for_each_place() -> None:
    """Each place's trait needs that many soldiers aboard and the carrier's own power on."""
    actor_tree, _, summary = _import_with(LISTS + ROW, RULES, _index())
    assert actor_tree["treactor"] == _places("!sabotaged && aboard >= {k}")
    assert summary.occupant_powers == 1


def test_a_carrier_whose_own_power_has_no_condition_counts_only_its_soldiers() -> None:
    actor_tree, _, _ = _import_with(LISTS + ROW, RULES, _index(treactor=_carrier(condition=None)))
    assert actor_tree["treactor"] == _places("aboard >= {k}")


def test_a_condition_with_an_or_is_kept_whole() -> None:
    """`&&` binds before `||`, so an own condition with an `||` keeps its meaning only in parentheses."""
    index = _index(treactor=_carrier(condition="!sabotaged || overridden"))
    actor_tree, _, _ = _import_with(LISTS + ROW, RULES, index)
    assert actor_tree["treactor"] == _places("(!sabotaged || overridden) && aboard >= {k}")


def test_one_place_gives_one_trait() -> None:
    rules = RULES.replace("Passengers=4\n", "Passengers=1\n", 1)
    actor_tree, _, _ = _import_with(LISTS + ROW, rules, _index())
    assert actor_tree["treactor"] == _places("!sabotaged && aboard >= {k}", count=1)


def test_a_place_our_rules_already_name_still_gets_its_amount() -> None:
    """Our rules give the reactor's first place its condition and no amount, so that the cargo's condition
    has a reader where the import hasn't run (D-084); the import still writes that place whole."""
    carrier = _carrier()
    carrier["nodes"]["Power@occupant1"] = _node(RequiresCondition=_node("!sabotaged && aboard >= 1"))
    actor_tree, _, _ = _import_with(LISTS + ROW, RULES, _index(treactor=carrier))
    assert actor_tree["treactor"] == _places("!sabotaged && aboard >= {k}")


def test_the_row_reads_only_its_lists() -> None:
    """The bus has both keys and a cargo that counts, but only the buildings' list is the row's."""
    every_list = ROW.replace('lists = ["BuildingTypes"]', 'lists = ["BuildingTypes", "VehicleTypes"]')
    actor_tree, _, summary = _import_with(LISTS + every_list, RULES, _index())
    assert actor_tree["tbus"] == _places("!sabotaged && aboard >= {k}"), (
        "without the limit, the bus is written"
    )
    assert summary.occupant_powers == 2
    actor_tree, _, summary = _import_with(LISTS + ROW, RULES, _index())
    assert "tbus" not in actor_tree
    assert summary.occupant_powers == 1


@pytest.mark.parametrize("key", ["Passengers=4\n", "ExtraPower=35\n"])
def test_a_section_without_both_keys_writes_nothing(key: str) -> None:
    """Neither key alone says how much power the soldiers add, so nothing is written and nothing reported;
    and the one that is there counts as unused, which the faithfulness harness then finds."""
    actor_tree, _, summary = _import_with(LISTS + ROW, RULES.replace(key, "", 1), _index())
    assert "treactor" not in actor_tree
    assert summary.occupant_powers == 0
    assert not any("TREACTOR" in entry for entry in summary.kept)
    assert _used(summary, "TREACTOR") == set()


@pytest.mark.parametrize(
    ("old", "new", "kept"),
    [
        (
            "Passengers=4",
            "Passengers=0",
            "[TREACTOR] Passengers=0: a carrier's power needs at least one place",
        ),
        ("Passengers=4", "Passengers=x", "[TREACTOR] Passengers=x: not an integer: 'x'"),
        ("ExtraPower=35", "ExtraPower=0", "[TREACTOR] ExtraPower=0: an occupant's power must be positive"),
        ("ExtraPower=35", "ExtraPower=-5", "[TREACTOR] ExtraPower=-5: an occupant's power must be positive"),
        ("ExtraPower=35", "ExtraPower=y", "[TREACTOR] ExtraPower=y: not an integer: 'y'"),
    ],
)
def test_a_key_that_reads_badly_writes_nothing_and_says_why(old: str, new: str, kept: str) -> None:
    """Room without power, or power without room, would be half a reactor: either key read badly keeps
    both."""
    actor_tree, _, summary = _import_with(LISTS + ROW, RULES.replace(old, new, 1), _index())
    assert "treactor" not in actor_tree
    assert summary.occupant_powers == 0
    assert [entry for entry in summary.kept if "TREACTOR" in entry] == [kept], "said once, and only that"


@pytest.mark.parametrize(
    "actor",
    [
        _node(Power=_node(Amount=_node("100"))),
        _carrier(loaded=None),
        _node(Cargo=_node(LoadedCondition=_node("aboard"))),
        _node(Cargo=_node(LoadedCondition=_node("aboard")), **{"Power@other": _node(Amount=_node("100"))}),
    ],
    ids=["no cargo", "a cargo that doesn't count", "no power", "only a power of another name"],
)
def test_an_actor_without_a_counting_cargo_and_its_own_power_gets_nothing(actor: dict[str, Any]) -> None:
    """Only an actor that our rules make a counting carrier with a power of its own takes the row, so a merged
    override can't make one."""
    actor_tree, _, summary = _import_with(LISTS + ROW, RULES, _index(treactor=actor))
    assert "treactor" not in actor_tree
    assert summary.occupant_powers == 0
    assert not any("TREACTOR" in entry for entry in summary.kept)


def test_the_committed_mapping_gives_the_reactor_its_row() -> None:
    assert MAPPING.occupant_power_rows == (
        r.OccupantPowerRow(
            count="Passengers", amount="ExtraPower", trait="Power@occupant", lists=("BuildingTypes",)
        ),
    )


@pytest.mark.parametrize(
    ("row", "message"),
    [
        (ROW.replace('trait = "Power@occupant"\n', ""), "mapping: occupant_power row 1: missing trait"),
        (ROW + 'field = "Amount"\n', "mapping: occupant_power row 1: unknown field"),
        (
            ROW.replace('"Power@occupant"', '"Power"'),
            "mapping: occupant_power row 1: trait must name a trait instance",
        ),
        (
            ROW.replace('"BuildingTypes"]', '"Nope"]'),
            "mapping: occupant_power row 1: list 'Nope' is not in actor_lists",
        ),
        (
            ROW.replace('["BuildingTypes"]', "[]"),
            "mapping: occupant_power row 1: lists must be a non-empty list of names",
        ),
    ],
)
def test_the_occupant_power_rows_are_parsed_strictly(row: str, message: str) -> None:
    with pytest.raises(r.RulesImportError, match=message):
        r.load_mapping(LISTS + row)


def test_main_reports_the_carriers_it_powered(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """With the committed mapping, the reactor of the buildings' list is powered and the bus is not."""
    rules = tmp_path / "rulesmd.ini"
    rules.write_bytes(RULES.encode("cp1252"))
    index = tmp_path / "index.json"
    index.write_text(_index(), encoding="utf-8")
    code = r.main(
        [
            "--rules", str(rules), "--art", str(_art_file(tmp_path)), "--csf", str(_csf_file(tmp_path)),
            "--art-list", str(_art_list_file(tmp_path)),
            "--index", str(index),
            "--rules-output", str(tmp_path / "out" / "rules.yaml"),
            "--weapons-output", str(tmp_path / "out" / "weapons.yaml"),
        ]
    )  # fmt: skip
    assert code == 0
    assert "1 carriers' power for each occupant" in capsys.readouterr().out.splitlines()
