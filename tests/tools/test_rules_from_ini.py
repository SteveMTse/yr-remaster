"""Tests for tools/import/rules_from_ini.py, on small rules and indexes of our own."""

from __future__ import annotations

import json
import pathlib
import re
import subprocess
import sys
from typing import Any

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import ini
import miniyaml
import rules_from_ini as r
import sequences_from_art
from test_csf import Entry, _table

ROOT = pathlib.Path(__file__).resolve().parents[2]

MAPPING = r.load_mapping((ROOT / "tools" / "import" / "ini_mapping.toml").read_text(encoding="utf-8"))

RULES = """\
[InfantryTypes]
1=TINFANTRY
2=TPET
3=tinfantry
4=TGONE

[VehicleTypes]
1=TCRAWLER
2=NOSECTION

[TINFANTRY]
Strength=123
Cost=210
Sight=6
Speed=3
Armor=flak
Primary=TGUN

[TPET]
Strength=111
Speed=x

[TCRAWLER]
Strength=432
Speed=7
ROT=6
Armor=heavy

[TGUN]
Damage=27
ROF=17
Range=3.25
Warhead=TWARHEAD

[TWARHEAD]
Verses=100%,85%,65%,45%,30%,20%,70%,55%,35%,100%,90%

[TMend]
Damage=-40
ROF=75
Range=-3
Warhead=Nowhere

[TPair]
Damage=10
ROF=6
Warhead=TWARHEAD

[Health]
Warhead=TWARHEAD
"""


def _node(value: str | None = None, /, **children: Any) -> dict[str, Any]:
    node: dict[str, Any] = {}
    if value is not None:
        node["value"] = value
    if children:
        node["nodes"] = children
    return node


def _index(**overrides: Any) -> str:
    index: dict[str, Any] = {
        "actors": {
            "tinfantry": _node(
                Health=_node(HP=_node("100")),
                Valued=_node(Cost=_node("210")),
                RevealsShroud=_node(Range=_node("6c0")),
                Mobile=_node(Speed=_node("28")),
                Armor=_node(Type=_node("Flak")),
            ),
            "tpet": _node(Health=_node(HP=_node("111")), Mobile=_node()),
            "tcrawler": _node(
                Health=_node(), Mobile=_node(TurnSpeed=_node("24")), Turreted=_node(), Armor=_node()
            ),
            "tpost": _node(Health=_node()),
        },
        "weapons": {
            "TGUN": _node(
                ReloadDelay=_node("17"),
                **{
                    "Warhead@1Dam": _node(
                        "SpreadDamage", Damage=_node("20"), Versus=_node(Heavy=_node("20"))
                    ),
                    "Warhead@2Eff": _node("CreateEffect"),
                },
            ),
            "TMend": _node(Warhead=_node("TargetDamage")),
            "TPair": _node(**{"Warhead@a": _node("SpreadDamage"), "Warhead@b": _node("TargetDamage")}),
        },
    }
    index.update(overrides)
    return json.dumps(index)


def _plain(tree: miniyaml.Tree) -> dict[str, Any]:
    """The output tree as plain data: a leaf is its value, a node with children is a dict of
    them, and a node with both is a (value, children) pair."""
    plain: dict[str, Any] = {}
    for key, node in tree.items():
        if not node.nodes:
            plain[key] = node.value
        elif node.value is None:
            plain[key] = _plain(node.nodes)
        else:
            plain[key] = (node.value, _plain(node.nodes))
    return plain


def _tree(plain: dict[str, Any]) -> miniyaml.Tree:
    """The inverse of _plain."""
    tree: miniyaml.Tree = {}
    for key, entry in plain.items():
        if isinstance(entry, str):
            tree[key] = miniyaml.Node(entry, {})
        elif isinstance(entry, tuple):
            tree[key] = miniyaml.Node(entry[0], _tree(entry[1]))
        else:
            tree[key] = miniyaml.Node(None, _tree(entry))
    return tree


def _import(
    rules: str = RULES, index: str | None = None, string_keys: frozenset[str] = frozenset()
) -> tuple[dict[str, Any], dict[str, Any], r.ImportSummary]:
    actors, weapons = r.index_from_json(index or _index())
    actor_tree, weapon_tree, summary = r.import_rules(
        ini.parse_ini(rules, "rulesmd.ini"), MAPPING, actors, weapons, string_keys
    )
    return _plain(actor_tree), _plain(weapon_tree), summary


# Mapping


def test_the_committed_mapping_loads() -> None:
    """The committed mapping parses, with the rows each step of the import relies on."""
    assert MAPPING.actor_lists == ("InfantryTypes", "VehicleTypes", "AircraftTypes", "BuildingTypes")
    assert MAPPING.damage_warheads == ("SpreadDamage", "TargetDamage", "Berserk", "CellDamage")
    assert r.Row("Strength", "HP", "integer", "Health") in MAPPING.actor_rows
    assert r.Row("Speed", "Speed", "speed", "Aircraft", ("AircraftTypes",)) in MAPPING.actor_rows
    assert (
        r.Row("Occupier", "CargoType", "occupier_cargo", "Passenger", ("InfantryTypes",), "no")
        in MAPPING.actor_rows
    )
    assert (
        r.Row(
            "OmniCrushResistant", "CrushClasses", "omni_crush_classes", "Crushable", ("VehicleTypes",), "no"
        )
        in MAPPING.actor_rows
    )
    assert (
        r.Row("Passengers", "MaxWeight", "integer", "Cargo", ("VehicleTypes", "AircraftTypes"))
        in MAPPING.actor_rows
    )
    assert (
        r.GarrisonRow(
            ini="CanBeOccupied",
            list="BuildingTypes",
            capacity="MaxNumberOccupants",
            cargo="Cargo",
            ports="MuzzleFlash",
            attack="AttackFromGarrison",
        )
        in MAPPING.garrison_rows
    )
    assert r.Row("Size", "Weight", "integer", "Passenger", default="1") in MAPPING.actor_rows
    assert (
        r.Row("Adjacent", "Adjacent", "integer", "RequiresBuildableArea", ("BuildingTypes",), "3")
        in MAPPING.actor_rows
    )
    assert MAPPING.weapon_rows[0] == r.Row("ROF", "ReloadDelay", "frames")
    assert r.Row("Burst", "Burst", "integer", default="1") in MAPPING.weapon_rows
    assert MAPPING.damage_warhead_rows == (r.Row("Damage", "Damage", "integer", default="0"),)
    assert r.ActorWeaponRow("Speed", "Primary", "AttackLeap", "Speed", "leptons") in MAPPING.actor_weapon_rows
    assert (
        r.RemovalRow("Parasiteable", ("Infestable", "Targetable@infestable"), ("VehicleTypes",))
        in MAPPING.removal_rows
    )
    assert r.WarheadFieldRow("Damage", "Temporal", "ErasePerTick", "integer") in MAPPING.warhead_field_rows
    powers = (
        "NukePower",
        "ParatroopersPower",
        "ChronoshiftPower",
        "GrantExternalConditionPower",
        "WeatherControlSupportPower",
        "AirstrikePower",
        "PsychicDominatorPower",
        "DetonateWeaponPower",
        "SpawnActorPower",
    )
    assert MAPPING.harmless_warhead_flags == ("MindControl",)
    assert MAPPING.power_rows == (
        r.PowerRow("RechargeTime", "ChargeInterval", "minutes", "BuildingTypes", powers),
        r.PowerRow("UIName", "Name", "csf_key", "BuildingTypes", powers),
    )
    plant = ("ProductionCostMultiplier@industrialplant", "Multiplier", "percent")
    assert MAPPING.bonus_rows == (
        r.BonusRow("UnitsCostBonus", "VehicleTypes", *plant),
        r.BonusRow("InfantryCostBonus", "InfantryTypes", *plant),
        r.BonusRow("AircraftCostBonus", "AircraftTypes", *plant),
        r.BonusRow("BuildingsCostBonus", "BuildingTypes", *plant, combat_tab=False),
        r.BonusRow("DefensesCostBonus", "BuildingTypes", *plant, combat_tab=True),
    )


def test_the_committed_mapping_reads_aircraft_disguises_and_carriers() -> None:
    """The rows that the faithfulness harness found missing."""
    assert r.Row("ROT", "TurnSpeed", "facing_rate", "Aircraft", ("AircraftTypes",)) in MAPPING.actor_rows
    assert r.Row("UIName", "Name", "csf_key", "DisguiseTooltip") in MAPPING.actor_rows
    assert r.Row("SpawnRegenRate", "RespawnTicks", "frames", "CarrierParent") in MAPPING.actor_rows
    assert r.SpawnerRow("CarrierParent", "Actors") in MAPPING.spawner_rows


def test_the_committed_removals_name_the_lists_that_have_each_ability() -> None:
    """No infantryman's section says that a drone can't get inside it, and no tank's that it is no base."""
    assert {row.ini: row.lists for row in MAPPING.removal_rows} == {
        "Parasiteable": ("VehicleTypes",),
        "Warpable": ("InfantryTypes", "VehicleTypes", "BuildingTypes"),
        "ImmuneToPsionics": ("InfantryTypes", "VehicleTypes"),
        "Insignificant": ("InfantryTypes", "VehicleTypes", "AircraftTypes", "BuildingTypes"),
        "ImmuneToRadiation": ("InfantryTypes", "VehicleTypes", "AircraftTypes"),
        "BaseNormal": ("BuildingTypes",),
        "Bunkerable": ("VehicleTypes",),
        "ClickRepairable": ("BuildingTypes",),
        "Capturable": (),
        "Crewed": (),
        "Trainable": ("InfantryTypes", "VehicleTypes"),
        "RevealToAll": (),
        "Overpowerable": (),
    }


_GOOD_ROW = 'ini = "A"\nfield = "B"\nconversion = "integer"\n'
_LISTS = 'actor_lists = ["InfantryTypes"]\ndamage_warheads = ["SpreadDamage"]\n'


@pytest.mark.parametrize(
    ("toml", "message"),
    [
        ("actor_lists = [", "mapping"),
        (_LISTS + "extra = 1\n", "extra"),
        ('damage_warheads = ["SpreadDamage"]\n', "actor_lists"),
        ('actor_lists = "InfantryTypes"\ndamage_warheads = ["SpreadDamage"]\n', "actor_lists"),
        ('actor_lists = [""]\ndamage_warheads = ["SpreadDamage"]\n', "actor_lists"),
        (_LISTS + "[[actor]]\n" + _GOOD_ROW, "actor row 1"),
        (_LISTS + "[[weapon]]\n" + _GOOD_ROW + 'trait = "T"\n', "weapon row 1"),
        (
            _LISTS
            + "[[weapon]]\n"
            + _GOOD_ROW
            + "[[weapon]]\n"
            + 'ini = "A"\nfield = "B"\nconversion = "nope"\n',
            "weapon row 2",
        ),
        (
            _LISTS + "[[damage_warhead]]\n" + 'ini = "A"\nfield = ""\nconversion = "integer"\n',
            "damage_warhead row 1",
        ),
        (
            _LISTS + "[[damage_warhead]]\n" + 'ini = "A"\nfield = 3\nconversion = "integer"\n',
            "damage_warhead row 1",
        ),
        (_LISTS + '[[actor]]\nini = "A"\nfield = "B"\ntrait = "T"\n', r"actor row 1: missing conversion$"),
        (_LISTS + "[[actor]]\n" + _GOOD_ROW + 'trait = "T"\nwhy = "x"\n', r"actor row 1: unknown why$"),
        (
            _LISTS + "[[weapon]]\n" + _GOOD_ROW + 'lists = ["InfantryTypes"]\n',
            r"weapon row 1: unknown lists$",
        ),
        (_LISTS + "[[actor]]\n" + _GOOD_ROW + 'trait = "T"\nlists = []\n', "lists must be a non-empty list"),
        (
            _LISTS + "[[actor]]\n" + _GOOD_ROW + 'trait = "T"\nactors = []\n',
            "actors must be a non-empty list",
        ),
        (_LISTS + "[[actor]]\n" + _GOOD_ROW + 'trait = "T"\nactors = "ttank"\n', "actors must be"),
        (_LISTS + "[[weapon]]\n" + _GOOD_ROW + 'actors = ["ttank"]\n', r"weapon row 1: unknown actors$"),
        (_LISTS + "[[actor]]\n" + _GOOD_ROW + 'trait = "T"\nlists = "InfantryTypes"\n', "lists must be"),
        (
            _LISTS + "[[actor]]\n" + _GOOD_ROW + 'trait = "T"\nlists = ["InfantryTypes", " "]\n',
            "lists must be",
        ),
        (
            _LISTS + "[[actor]]\n" + _GOOD_ROW + 'trait = "T"\nlists = ["VehicleTypes"]\n',
            r"^mapping: actor row 1: list 'VehicleTypes' is not in actor_lists$",
        ),
        (_LISTS + "[[actor_weapon]]\n" + _GOOD_ROW, r"^mapping: actor_weapon row 1: missing trait, weapon$"),
        (
            _LISTS
            + "[[actor_weapon]]\n"
            + _GOOD_ROW
            + 'weapon = "W"\ntrait = "T"\nlists = ["InfantryTypes"]\n',
            r"^mapping: actor_weapon row 1: unknown lists$",
        ),
        (_LISTS + '[[removal]]\nini = "A"\n', r"^mapping: removal row 1: missing traits$"),
        (
            _LISTS + '[[removal]]\nini = "A"\ntraits = []\nlists = ["InfantryTypes"]\n',
            r"^mapping: removal row 1: traits must be a non-empty",
        ),
        (
            _LISTS + '[[removal]]\nini = "A"\ntraits = ["T"]\nlists = []\n',
            r"^mapping: removal row 1: lists must be a non-empty",
        ),
        (
            _LISTS + '[[removal]]\nini = "A"\ntraits = ["T"]\nlists = ["VehicleTypes"]\n',
            r"^mapping: removal row 1: list 'VehicleTypes' is not in actor_lists$",
        ),
        (
            _LISTS + "[[actor]]\n" + _GOOD_ROW + 'trait = "T"\ndefault = 3\n',
            r"^mapping: actor row 1: default must be a non-empty string$",
        ),
        (
            _LISTS + "[[weapon]]\n" + _GOOD_ROW + 'default = "x"\n',
            r"^mapping: weapon row 1: default: not an integer: 'x'$",
        ),
        (
            _LISTS + "[[actor_weapon]]\n" + _GOOD_ROW + 'weapon = "W"\ntrait = "T"\ndefault = "1"\n',
            r"^mapping: actor_weapon row 1: unknown default$",
        ),
        (_LISTS + "[[warhead_field]]\n" + _GOOD_ROW, r"^mapping: warhead_field row 1: missing warhead$"),
        (
            _LISTS + '[[warhead_field]]\nini = "A"\nwarhead = "W"\nfield = "B"\nconversion = "nope"\n',
            r"^mapping: warhead_field row 1: unknown conversion 'nope'$",
        ),
    ],
)
def test_mapping_errors(toml: str, message: str) -> None:
    with pytest.raises(r.RulesImportError, match=message):
        r.load_mapping(toml)


def test_unknown_conversions_are_named() -> None:
    toml = _LISTS + '[[weapon]]\nini = "A"\nfield = "B"\nconversion = "nope"\n'
    with pytest.raises(r.RulesImportError, match=r"^mapping: weapon row 1: unknown conversion 'nope'$"):
        r.load_mapping(toml)


def test_a_mapping_without_rows_is_valid() -> None:
    mapping = r.load_mapping(_LISTS)
    assert mapping.actor_rows == mapping.weapon_rows == mapping.damage_warhead_rows == ()
    assert (mapping.actor_weapon_rows, mapping.removal_rows, mapping.warhead_field_rows) == ((), (), ())


# Index


def test_index_nodes() -> None:
    actors, weapons = r.index_from_json(_index())
    assert actors["tinfantry"].nodes["Health"].nodes["HP"] == miniyaml.Node("100", {})
    assert actors["tpet"].nodes["Mobile"] == miniyaml.Node(None, {})
    assert weapons["TGUN"].nodes["Warhead@1Dam"].value == "SpreadDamage"


@pytest.mark.parametrize(
    "text",
    [
        "{",
        "[]",
        '{"actors": {}}',
        '{"actors": {}, "weapons": {}, "more": {}}',
        '{"actors": [], "weapons": {}}',
        '{"actors": {"tinfantry": []}, "weapons": {}}',
        '{"actors": {"tinfantry": {"value": 3}}, "weapons": {}}',
        '{"actors": {"tinfantry": {"nodes": []}}, "weapons": {}}',
        '{"actors": {"tinfantry": {"other": "x"}}, "weapons": {}}',
        '{"actors": {}, "weapons": {"TGUN": {"nodes": {"Range": {"value": null}}}}}',
    ],
)
def test_index_errors(text: str) -> None:
    with pytest.raises(r.RulesImportError, match=r"^index: "):
        r.index_from_json(text)


def test_index_errors_name_the_path() -> None:
    text = '{"actors": {"tinfantry": {"nodes": {"Health": {"nodes": {"HP": {"value": 1}}}}}}, "weapons": {}}'
    with pytest.raises(r.RulesImportError, match=r"tinfantry/Health/HP"):
        r.index_from_json(text)


class FakeRun:
    def __init__(self, result: subprocess.CompletedProcess[str] | Exception) -> None:
        self.result = result
        self.calls: list[tuple[list[str], dict[str, Any]]] = []

    def __call__(self, command: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        self.calls.append((command, kwargs))
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


def test_load_index_runs_the_utility() -> None:
    run = FakeRun(subprocess.CompletedProcess([], 0, _index(), ""))
    actors, weapons = r.load_index(ROOT, mod="yr", dotnet="dn", run=run)
    assert set(actors) == {"tinfantry", "tpet", "tcrawler", "tpost"}
    assert set(weapons) == {"TGUN", "TMend", "TPair"}
    ((command, kwargs),) = run.calls
    assert command[0] == "dn"
    assert command[-2:] == ["yr", "--rules-json"], "the hand-written rules alone"
    assert kwargs["capture_output"] is True
    assert kwargs["text"] is True
    assert "MOD_SEARCH_PATHS" in kwargs["env"]


def test_load_index_asks_for_the_imported_values_too_when_told() -> None:
    run = FakeRun(subprocess.CompletedProcess([], 0, _index(), ""))
    r.load_index(ROOT, mod="yr", dotnet="dn", with_imported=True, run=run)
    ((command, _kwargs),) = run.calls
    assert command[-2:] == ["--rules-json", "--with-imported"]


def test_an_import_builds_on_all_but_the_last_values() -> None:
    """The buildings that an import makes whole get their values too, but none from the last import."""
    run = FakeRun(subprocess.CompletedProcess([], 0, _index(), ""))
    assert r.run_index_without_values(ROOT, mod="yr", dotnet="dn", run=run) == _index()
    ((command, _kwargs),) = run.calls
    option = command.index("--with-imported")
    left_out = command[option + 1 :]
    assert command[option - 1] == "--rules-json"
    manifest = (ROOT / "mods" / "yr" / "mod.yaml").read_text(encoding="utf-8")
    imported = re.findall(r"^\t(yr\|(?:rules|weapons)/imported/\S+)$", manifest, flags=re.MULTILINE)
    assert sorted([*left_out, "yr|rules/imported/civilians.yaml"]) == sorted(imported)


def test_load_index_reports_a_failed_run() -> None:
    run = FakeRun(subprocess.CompletedProcess([], 3, "", "first\nSome error\n\n"))
    with pytest.raises(r.RulesImportError, match=r"3.*Some error"):
        r.load_index(ROOT, mod="yr", dotnet="dn", run=run)
    run = FakeRun(subprocess.CompletedProcess([], 1, "out line\n", ""))
    with pytest.raises(r.RulesImportError, match="out line"):
        r.load_index(ROOT, mod="yr", dotnet="dn", run=run)


def test_load_index_reports_a_missing_dotnet() -> None:
    with pytest.raises(r.RulesImportError, match="index: dn not found"):
        r.load_index(ROOT, mod="yr", dotnet="dn", run=FakeRun(FileNotFoundError("dn")))


# Import


def test_actor_fields_are_written_only_into_traits_the_actor_has() -> None:
    actor_tree, _, _ = _import()
    assert actor_tree["tinfantry"] == {
        "Health": {"HP": "123"},
        "Valued": {"Cost": "210"},
        "RevealsShroud": {"Range": "6c0"},
        "Mobile": {"Speed": "28"},
        "Armor": {"Type": "Flak"},
    }
    assert actor_tree["tcrawler"] == {
        "Health": {"HP": "432"},
        "Mobile": {"Speed": "68", "TurnSpeed": "24"},
        "Turreted": {"TurnSpeed": "24"},
        "Armor": {"Type": "Heavy"},
    }
    assert "tpost" not in actor_tree, "not in a type list"


def test_actor_bookkeeping() -> None:
    actor_tree, _, summary = _import()
    assert summary.actors == 3, "TINFANTRY (listed twice, case-insensitively), TPET and TCRAWLER"
    assert summary.unmatched_types == 2, "TGONE and NOSECTION have no actor"
    assert actor_tree["tpet"] == {"Health": {"HP": "111"}}
    assert "[TPET] Speed=x: not an integer: 'x'" in summary.kept


def test_a_type_with_an_actor_but_no_section_is_skipped_quietly() -> None:
    rules = "[VehicleTypes]\n1=TCRAWLER\n"
    actor_tree, _, summary = _import(rules)
    assert actor_tree == {}
    assert summary.actors == 0
    assert summary.unmatched_types == 0


# What a warhead without a spread gives a blast of ours: its whole damage to what it hits alone.
NO_SPREAD = {
    "Range": "0, 0c96",
    "Falloff": "100, 100",
    "DamageCalculationType": "HitShape",
}


def test_weapons() -> None:
    _, weapon_tree, summary = _import()
    assert weapon_tree["TGUN"] == {
        "ReloadDelay": "17",
        "Range": "3c256",
        "InvalidTargets": "Armor.Unnamed",
        "Warhead@1Dam": (
            "SpreadDamage",
            {
            "Damage": "27",
            "Versus": {
                "None": "100", "Flak": "85", "Plate": "65", "Light": "45", "Medium": "30", "Heavy": "20",
                "Wood": "70", "Steel": "55", "Concrete": "35", "Drone": "100", "Rocket": "90",
            },
            **NO_SPREAD,
            },
        ),
    }  # fmt: skip
    assert weapon_tree["TMend"] == {"ReloadDelay": "75", "Warhead": ("TargetDamage", {"Damage": "-40"})}
    assert weapon_tree["TPair"] == {"ReloadDelay": "6"}
    assert "Health" not in weapon_tree, "an INI section that is no weapon of the mod"
    assert summary.weapons == 3
    assert summary.without_one_damage_warhead == 1
    assert any(entry.startswith("[TMend] Range=-3: ") for entry in summary.kept)


def test_values_and_changes_are_counted() -> None:
    _, _, summary = _import()
    # tinfantry: 5 values, only HP (100 -> 123) changes. tpet: HP, unchanged. tcrawler: HP, Mobile Speed and
    # TurnSpeed, Turreted TurnSpeed, Armor; only Mobile's TurnSpeed (24) is already there.
    # TGUN: ReloadDelay (unchanged), Range, Damage, 11 Versus (Heavy unchanged), InvalidTargets
    # and the blast's Range, Falloff and DamageCalculationType.
    # TMend: ReloadDelay and Damage. TPair: ReloadDelay.
    assert summary.values == 5 + 1 + 5 + 18 + 2 + 1
    assert summary.changed == 1 + 0 + 4 + 16 + 2 + 1


def test_a_bad_verses_line_keeps_the_versus() -> None:
    rules = RULES.replace("Verses=100%,85%", "Verses=85%")
    _, weapon_tree, summary = _import(rules)
    assert "Versus" not in weapon_tree["TGUN"]["Warhead@1Dam"][1]
    assert any(entry.startswith("[TWARHEAD] Verses=85%,") for entry in summary.kept)


def test_names_that_differ_only_in_case_are_an_error() -> None:
    index = _index(actors={"tinfantry": _node(), "TINFANTRY": _node()})
    with pytest.raises(r.RulesImportError, match="differ only in case"):
        _import(index=index)


def test_an_ambiguous_ini_value_is_an_error() -> None:
    with pytest.raises(ini.IniError):
        _import(RULES + "[TINFANTRY]\nCost=300\n")


# Command line


def _art_file(tmp_path: pathlib.Path, text: str = "") -> pathlib.Path:
    """The art rules for a command line, empty unless the test sizes buildings."""
    art = tmp_path / "artmd.ini"
    art.write_bytes(text.encode("cp1252"))
    return art


def _csf_file(tmp_path: pathlib.Path, entries: list[Entry] | None = None) -> pathlib.Path:
    """The string table for a command line, without labels unless the test names actors."""
    csf = tmp_path / "ra2md.csf"
    csf.write_bytes(_table(entries or []))
    return csf


# The art-drawn soldiers and buildings most tests list: two buildings, tplant and tyard, and one soldier.
_ART_LIST = """\
[ticks]
stand = 80

[[infantry]]
image = "tman"
art = "TMANART"

[[building]]
image = "tplant"
art = "TPLANTART"

[[building.sequence]]
name = "make"
key = "Buildup"
file = "tplantmk.shp"

[[building]]
image = "tyard"
art = "TYARDART"

[[building.sequence]]
name = "make"
key = "Buildup"
file = "tyardmk.shp"
"""


def _art_list_file(tmp_path: pathlib.Path, text: str = _ART_LIST) -> pathlib.Path:
    """The art list for a command line: the test's own, never the committed one that milestones edit."""
    art_list = tmp_path / "art_sequences.toml"
    art_list.write_text(text, encoding="utf-8")
    return art_list


def _run_main(tmp_path: pathlib.Path, *extra: str) -> tuple[int, pathlib.Path, pathlib.Path]:
    rules = tmp_path / "rulesmd.ini"
    rules.write_bytes(RULES.encode("cp1252"))
    index = tmp_path / "index.json"
    index.write_text(_index(), encoding="utf-8")
    rules_out = tmp_path / "out" / "rules.yaml"
    weapons_out = tmp_path / "out" / "weapons.yaml"
    code = r.main(
        [
            "--rules", str(rules), "--art", str(_art_file(tmp_path)), "--csf", str(_csf_file(tmp_path)),
            "--art-list", str(_art_list_file(tmp_path)),
            "--index", str(index),
            "--rules-output", str(rules_out), "--weapons-output", str(weapons_out), *extra,
        ]
    )  # fmt: skip
    return code, rules_out, weapons_out


def test_main_writes_both_files(tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, rules_out, weapons_out = _run_main(tmp_path)
    assert code == 0
    assert rules_out.read_text(encoding="utf-8").startswith(r.HEADER + "\ntcrawler:\n")
    weapons_text = weapons_out.read_text(encoding="utf-8")
    assert "\tReloadDelay: 17\n" in weapons_text
    assert "\tWarhead@1Dam: SpreadDamage\n\t\tDamage: 27\n" in weapons_text
    out = capsys.readouterr().out.splitlines()
    assert out[0] == "3 actors and 3 weapons: 32 values, 24 differ from the hand-written rules"
    assert out[2] == "0 spawners' loads, 0 missiles' flights and 0 gattlings' stages"
    assert out[3] == "0 controllers' holds, 0 controllers' overloads and 0 templates that flags give"
    assert out[4] == "0 carriers' power for each occupant"
    assert out[5] == "0 gases' particles, 0 drainable buildings and 0 that soldiers garrison"
    assert out[6] == f"wrote {rules_out} and {weapons_out}"
    assert "kept hand-written: [TPET] Speed=x: not an integer: 'x'" in out
    # The committed table's gas rows name weapons this small index lacks (D-128).
    assert "kept hand-written: [[gas]] VirusCloud: our rules have no weapon VirusCloud" in out
    assert out[-3:] == [
        "2 INI types have no actor in the mod yet",
        "1 INI weapons have no weapon in the mod yet",
        "1 weapons have no single damage warhead; their damage stays hand-written",
    ]


def test_main_dry_run_writes_nothing(tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, rules_out, weapons_out = _run_main(tmp_path, "--dry-run")
    assert code == 0
    assert not rules_out.exists()
    assert not weapons_out.exists()
    assert capsys.readouterr().out.splitlines()[6].startswith("would write ")


def test_main_refuses_an_output_in_the_repository_outside_imported_folders(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code = r.main(
        ["--rules", str(tmp_path / "none.ini"), "--rules-output", str(ROOT / "mods" / "yr" / "x.yaml")]
    )
    assert code == 1
    assert capsys.readouterr().err.startswith("rules_from_ini: ")


def test_main_reports_a_missing_rules_file(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code = r.main(
        [
            "--rules", str(tmp_path / "none.ini"), "--index", str(tmp_path / "none.json"),
            "--rules-output", str(tmp_path / "a.yaml"), "--weapons-output", str(tmp_path / "b.yaml"),
        ]
    )  # fmt: skip
    assert code == 1
    assert "none.ini" in capsys.readouterr().err


@pytest.mark.parametrize(
    ("toml", "message"),
    [
        (_LISTS + "actor = 3\n", "actor must be a list"),
        (_LISTS + "weapon = [1]\n", "weapon row 1: expected a table"),
    ],
)
def test_row_tables_must_be_lists_of_tables(toml: str, message: str) -> None:
    with pytest.raises(r.RulesImportError, match=message):
        r.load_mapping(toml)


def test_a_warhead_without_verses_keeps_the_versus() -> None:
    rules = RULES.replace("[TWARHEAD]\nVerses=", "[TWARHEAD]\nSpread=")
    _, weapon_tree, _ = _import(rules)
    assert "Versus" not in weapon_tree["TGUN"]["Warhead@1Dam"][1]


def test_a_type_in_two_lists_is_imported_once() -> None:
    rules = RULES.replace("[VehicleTypes]\n1=TCRAWLER\n", "[VehicleTypes]\n1=TCRAWLER\n3=TINFANTRY\n")
    _, _, summary = _import(rules)
    assert summary.actors == 3
    assert summary.values == 32


def test_main_runs_the_engine_for_the_index(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    calls: list[dict[str, str]] = []

    def run_index(repo_root: pathlib.Path, *, mod: str, dotnet: str) -> str:
        calls.append({"root": str(repo_root), "mod": mod, "dotnet": dotnet})
        return _index()

    monkeypatch.setattr(r, "run_index_without_values", run_index)
    rules = tmp_path / "rulesmd.ini"
    rules.write_bytes(RULES.encode("cp1252"))
    code = r.main(
        [
            "--rules", str(rules), "--art", str(_art_file(tmp_path)), "--csf", str(_csf_file(tmp_path)),
            "--art-list", str(_art_list_file(tmp_path)),
            "--mod", "m", "--dotnet", "dn", "--dry-run",
            "--rules-output", str(tmp_path / "a.yaml"), "--weapons-output", str(tmp_path / "b.yaml"),
        ]
    )  # fmt: skip
    assert code == 0
    assert calls == [{"root": str(r.REPO_ROOT), "mod": "m", "dotnet": "dn"}]
    assert capsys.readouterr().out.startswith("3 actors and 3 weapons: ")


@pytest.mark.parametrize("option", ["--mapping", "--index", "--art-list"])
def test_main_names_a_file_that_is_not_utf8(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str], option: str
) -> None:
    rules = tmp_path / "rulesmd.ini"
    rules.write_bytes(RULES.encode("cp1252"))
    index = tmp_path / "index.json"
    index.write_text(_index(), encoding="utf-8")
    unreadable = tmp_path / "unreadable"
    unreadable.write_bytes(b"\xff\xfe")
    code = r.main(
        [
            "--rules", str(rules), "--art", str(_art_file(tmp_path)), "--csf", str(_csf_file(tmp_path)),
            "--art-list", str(_art_list_file(tmp_path)), "--index", str(index), option, str(unreadable),
            "--rules-output", str(tmp_path / "a.yaml"), "--weapons-output", str(tmp_path / "b.yaml"),
        ]
    )  # fmt: skip
    assert code == 1
    assert f"rules_from_ini: {unreadable}: not UTF-8 text" in capsys.readouterr().err
    assert not (tmp_path / "a.yaml").exists()


def test_of_two_weapons_that_only_their_case_tells_apart_the_first_is_read() -> None:
    rules = "[TGun]\nROF=9\nWarhead=TAP\n[TGUN]\nROF=5\nWarhead=TAP\n[TAP]\nWall=yes\n"
    row = '\n[[weapon]]\nini = "ROF"\nfield = "ReloadDelay"\nconversion = "integer"\n'
    _, weapon_tree, summary = _import_with(_TABLE_LISTS + row, rules, _index(actors={}))
    assert weapon_tree["TGUN"]["ReloadDelay"] == "9"
    assert "[TGUN]: not read, as only its case tells it from [TGun]" in summary.kept
    assert (summary.weapons, summary.unmatched_weapons) == (1, 1)


def test_rows_limited_to_lists_skip_types_from_other_lists() -> None:
    rules = "[InfantryTypes]\n1=THOPPER\n[AircraftTypes]\n1=TPLANE\n[THOPPER]\nSpeed=4\n[TPLANE]\nSpeed=9\n"
    index = _index(
        actors={
            "thopper": _node(Aircraft=_node(Speed=_node("140"))),
            "tplane": _node(Aircraft=_node(Speed=_node("100"))),
        }
    )
    actor_tree, _, summary = _import(rules, index)
    assert actor_tree == {"tplane": {"Aircraft": {"Speed": "92"}}}
    assert summary.actors == 2


def test_a_row_names_the_actors_it_is_for_in_any_case() -> None:
    mapping = r.load_mapping(
        _LISTS + "[[actor]]\n" + _GOOD_ROW + 'trait = "T"\nactors = ["TTank", "tjeep"]\n'
    )
    assert mapping.actor_rows == (r.Row("A", "B", "integer", "T", actors=("ttank", "tjeep")),)


@pytest.mark.parametrize(
    "lists, actors, list_name, actor, expected",
    [
        pytest.param((), (), "VehicleTypes", "ttank", True, id="a-row-for-every-type"),
        pytest.param(("AircraftTypes",), (), "VehicleTypes", "ttank", False, id="a-type-of-another-list"),
        pytest.param(
            (), ("tplane",), "AircraftTypes", "TPlane", True, id="its-actor-whatever-the-letters-case"
        ),
        pytest.param((), ("tplane",), "AircraftTypes", "ttank", False, id="another-actor"),
        pytest.param(
            ("VehicleTypes",), ("tplane",), "AircraftTypes", "tplane", False, id="its-actor-of-another-list"
        ),
    ],
)
def test_a_row_is_for_the_types_of_its_lists_that_are_its_actors(
    lists: tuple[str, ...], actors: tuple[str, ...], list_name: str, actor: str, expected: bool
) -> None:
    assert r.Row("A", "B", "integer", "T", lists=lists, actors=actors).is_for(list_name, actor) is expected


def test_the_missions_cargo_plane_looks_like_the_type_its_section_names() -> None:
    assert r.Row("Image", "Image", "actor_name", "RenderVoxels", actors=("cargoplane",)) in MAPPING.actor_rows


def test_a_row_for_some_actors_skips_the_others() -> None:
    """Another aircraft keeps the look that our sequences give it, whatever its section names."""
    rules = "[AircraftTypes]\n1=CARGOPLANE\n2=TPLANE\n[CARGOPLANE]\nImage=TLOOK\n[TPLANE]\nImage=TLOOK\n"
    index = _index(actors={"cargoplane": _node(RenderVoxels=_node()), "tplane": _node(RenderVoxels=_node())})
    actor_tree, _, summary = _import(rules, index)
    assert actor_tree == {"cargoplane": {"RenderVoxels": {"Image": "tlook"}}}
    assert not [line for line in summary.kept if line.startswith("[[actor]]")]


def test_a_row_for_an_actor_that_our_rules_lack_is_reported() -> None:
    _, _, summary = _import(index=_index(actors={"tplane": _node(RenderVoxels=_node())}))
    assert "[[actor]] cargoplane Image: our rules have no such actor" in summary.kept


def test_weapons_without_a_mod_weapon_are_counted() -> None:
    _, _, summary = _import()
    assert summary.unmatched_weapons == 1, "[Health] has a Warhead but the mod has no such weapon"


# The engine side of tests/fixtures/imported-values.yaml is OpenRA.Mods.YR.Tests/ImportedValuesMergeTest.cs:
# it merges the file over hand-written rules with the engine's own MiniYaml and checks the result.

MERGE_FIXTURE = ROOT / "tests" / "fixtures" / "imported-values.yaml"

MERGE_TREE = {
    "TINFANTRY": {"Health": {"HP": "123"}, "Mobile": {"Speed": "45"}},
    "TGUN": {
        "ReloadDelay": "17",
        "Warhead@1Dam": ("SpreadDamage", {"Damage": "27", "Versus": {"Heavy": "20", "Flak": "85"}}),
    },
}


MERGE_FIXTURE_NOTE = "# Invented values, as rules_from_ini.render writes them after its header.\n"


def test_render_writes_the_fixture_the_engine_merges() -> None:
    rendered = r.render(_tree(MERGE_TREE))
    assert rendered.startswith(r.HEADER)
    assert MERGE_FIXTURE.read_text(encoding="utf-8") == MERGE_FIXTURE_NOTE + rendered.removeprefix(r.HEADER)


# Support powers and cost bonuses, on rules and an index of our own.

_TABLE_LISTS = 'actor_lists = ["BuildingTypes", "UnitTypes"]\ndamage_warheads = ["SpreadDamage"]\n'

TABLE_RULES = """\
[BuildingTypes]
1=TPLANT
2=TDock
3=TREFINERY
4=TSILO
5=TDEPOT
6=TDUP
7=tDUP
8=TBEACON
9=TSECOND
10=TMISSING
11=TBADTIME

[UnitTypes]
1=TGUARD
2=TKILLER
3=tguard

[TSILO]
SuperWeapon=TRechargePower

[TDEPOT]
SuperWeapon=TRechargePower

[TDUP]
SuperWeapon=TRechargePower

[TBEACON]
SuperWeapon=TRechargePower

[TSECOND]
SuperWeapon=TRechargePower
SuperWeapon2=TOtherPower

[TMISSING]
SuperWeapon=TNosuchSection

[TBADTIME]
SuperWeapon=TTickTime

[TPLANT]
FactoryPlant=yes
UnitsCostBonus=0.6

[TDock]
FactoryPlant=YES
UnitsCostBonus=0.6

[TREFINERY]
FactoryPlant=no
UnitsCostBonus=0.25

[TGUARD]
Speed=4

[TKILLER]
Speed=6

[TRechargePower]
RechargeTime=4
SideTimer=90
UIName=Name:TRecharge

[TTickTime]
RechargeTime=x
"""

TABLE_ACTORS: dict[str, Any] = {
    "tplant": _node(),
    "tdock": _node(),
    "trefinery": _node(),
    "tsilo": _node(ChargeUp=_node(Interval=_node("6000"))),
    "tdepot": _node(
        **{"ChargeUp@a": _node(Interval=_node("900")), "ChargeUp@b": _node(Interval=_node("75"))}
    ),
    "tdup": _node(ChargeUp=_node(Interval=_node("3000"))),
    "tbeacon": _node(Barracks=_node(Range=_node("3"))),
    "tsecond": _node(ChargeUp=_node(Interval=_node("1250"))),
    "tmissing": _node(ChargeUp=_node(Interval=_node("1250"))),
    "tbadtime": _node(ChargeUp=_node(Interval=_node("1250"))),
    "tguard": _node(Buildable=_node(), **{"TMultiplier@plant": _node(Multiplier=_node("100"))}),
    "tkiller": _node(Buildable=_node(), Barracks=_node(Range=_node("3"))),
}

TABLE_INDEX = json.dumps({"actors": TABLE_ACTORS, "weapons": {}})

_GOOD_POWER_ROW = """\
[[support_power]]
ini = "RechargeTime"
field = "Interval"
conversion = "minutes"
list = "BuildingTypes"
traits = ["ChargeUp"]
"""

_SECOND_POWER_ROW = """\
[[support_power]]
ini = "SideTimer"
field = "Delay"
conversion = "integer"
list = "BuildingTypes"
traits = ["ChargeUp"]
"""

_NAME_POWER_ROW = """\
[[support_power]]
ini = "UIName"
field = "Name"
conversion = "csf_key"
list = "BuildingTypes"
traits = ["ChargeUp"]
"""

_GOOD_BONUS_ROW = """\
[[cost_bonus]]
ini = "UnitsCostBonus"
list = "UnitTypes"
trait = "TMultiplier@plant"
field = "Multiplier"
conversion = "percent"
"""


def _import_with(
    mapping_toml: str,
    rules: str = TABLE_RULES,
    index: str | None = None,
    string_keys: frozenset[str] = frozenset(),
) -> tuple[dict[str, Any], dict[str, Any], r.ImportSummary]:
    """Import `rules` with a mapping read from TOML text and return the plain trees and summary."""
    actors, weapons = r.index_from_json(index or TABLE_INDEX)
    actor_tree, weapon_tree, summary = r.import_rules(
        ini.parse_ini(rules, "rulesmd.ini"),
        r.load_mapping(mapping_toml),
        actors,
        weapons,
        string_keys,
        own=r.own_keys_from_json(index or TABLE_INDEX),
    )
    return _plain(actor_tree), _plain(weapon_tree), summary


# Support powers


def test_a_support_power_time_is_written_to_the_trait_named_by_the_row() -> None:
    """The section a building names with SuperWeapon is read once and written to the row's trait."""
    actor_tree, _, _ = _import_with(_TABLE_LISTS + _GOOD_POWER_ROW)
    assert actor_tree["tsilo"] == {"ChargeUp": {"Interval": "6000"}}


def test_a_power_time_is_written_to_both_suffixed_traits_of_one_type() -> None:
    """Every trait key whose type is in `traits` takes the one time, so ChargeUp@a and @b agree."""
    actor_tree, _, _ = _import_with(_TABLE_LISTS + _GOOD_POWER_ROW)
    assert actor_tree["tdepot"] == {"ChargeUp@a": {"Interval": "6000"}, "ChargeUp@b": {"Interval": "6000"}}


def test_a_building_whose_traits_match_none_gets_no_power_time() -> None:
    """A building with a SuperWeapon but no trait of the row's types is left alone and not counted."""
    actor_tree, _, summary = _import_with(_TABLE_LISTS + _GOOD_POWER_ROW)
    assert "tbeacon" not in actor_tree
    assert summary.powers == 3


def test_a_second_power_on_one_building_is_kept() -> None:
    """A building with SuperWeapon2 as well is left alone and kept, since two powers can't be told apart."""
    actor_tree, _, summary = _import_with(_TABLE_LISTS + _GOOD_POWER_ROW)
    assert "tsecond" not in actor_tree
    assert (
        "[TSECOND] SuperWeapon2=TOtherPower: two powers on one building can't be told apart" in summary.kept
    )


def test_a_superweapon_naming_a_missing_section_is_kept() -> None:
    """A SuperWeapon that names no INI section is kept rather than guessed at."""
    actor_tree, _, summary = _import_with(_TABLE_LISTS + _GOOD_POWER_ROW)
    assert "tmissing" not in actor_tree
    assert "[TMISSING] SuperWeapon=TNosuchSection: no such section" in summary.kept


def test_a_power_time_that_does_not_convert_is_kept() -> None:
    """A power section whose key is no number keeps the hand-written time and writes nothing."""
    actor_tree, _, summary = _import_with(_TABLE_LISTS + _GOOD_POWER_ROW)
    assert "tbadtime" not in actor_tree
    assert any(entry.startswith("[TTickTime] RechargeTime=x: ") for entry in summary.kept)


def test_a_type_listed_twice_gets_one_power_time() -> None:
    """A type named twice in the list, or once in each of two cases, is imported once."""
    rules = """\
[BuildingTypes]
1=TSILO
2=TDUP
3=tDUP

[TSILO]
SuperWeapon=TRechargePower

[TDUP]
SuperWeapon=TRechargePower

[TRechargePower]
RechargeTime=4
"""
    actor_tree, _, summary = _import_with(_TABLE_LISTS + _GOOD_POWER_ROW, rules)
    assert actor_tree == {
        "tsilo": {"ChargeUp": {"Interval": "6000"}},
        "tdup": {"ChargeUp": {"Interval": "6000"}},
    }
    assert summary.powers == 2
    assert summary.values == 2


def test_two_power_rows_write_both_their_fields() -> None:
    """Two rows with different INI keys and fields write both values into the same buildings."""
    actor_tree, _, _ = _import_with(_TABLE_LISTS + _GOOD_POWER_ROW + _SECOND_POWER_ROW)
    assert actor_tree["tsilo"] == {"ChargeUp": {"Interval": "6000", "Delay": "90"}}
    assert actor_tree["tdepot"]["ChargeUp@b"] == {"Interval": "6000", "Delay": "90"}


def test_a_power_name_the_string_table_has_goes_to_the_traits_of_every_building_with_the_power() -> None:
    actor_tree, _, summary = _import_with(
        _TABLE_LISTS + _NAME_POWER_ROW, string_keys=frozenset({"csf-name-trecharge"})
    )
    assert actor_tree["tsilo"] == {"ChargeUp": {"Name": "csf-name-trecharge"}}
    assert actor_tree["tdepot"]["ChargeUp@b"] == {"Name": "csf-name-trecharge"}
    assert (summary.powers, summary.changed) == (3, 4)


def test_a_power_name_the_string_table_lacks_is_kept_once_and_written_nowhere() -> None:
    actor_tree, _, summary = _import_with(_TABLE_LISTS + _NAME_POWER_ROW)
    assert actor_tree == {}
    missing = "[TRechargePower] UIName: the string table has no message csf-name-trecharge"
    assert (summary.kept.count(missing), summary.powers) == (1, 0)


def test_a_building_two_rows_write_counts_once() -> None:
    """A second row writing into the same buildings adds nothing to the count."""
    _, _, one_row = _import_with(_TABLE_LISTS + _GOOD_POWER_ROW)
    _, _, two_rows = _import_with(_TABLE_LISTS + _GOOD_POWER_ROW + _SECOND_POWER_ROW)
    assert (one_row.powers, two_rows.powers) == (3, 3)


def test_a_bad_time_of_a_power_several_buildings_share_is_kept_once() -> None:
    """A shared power's time is converted once per row, so a bad one is reported once."""
    rules = TABLE_RULES.replace("RechargeTime=4\n", "RechargeTime=soon\n")
    _, _, summary = _import_with(_TABLE_LISTS + _GOOD_POWER_ROW, rules)
    assert sum(entry.startswith("[TRechargePower] RechargeTime=soon: ") for entry in summary.kept) == 1


def test_a_building_left_alone_is_kept_once_however_many_rows_name_it() -> None:
    """Two powers on one building, or a power without a section, are reported once for two rows."""
    _, _, summary = _import_with(_TABLE_LISTS + _GOOD_POWER_ROW + _SECOND_POWER_ROW)
    assert sum("SuperWeapon2=" in entry for entry in summary.kept) == 1
    assert sum("SuperWeapon=TNosuchSection" in entry for entry in summary.kept) == 1


def test_power_times_are_counted() -> None:
    """Values, changes and powers are counted; a time already in the index is a value but no change."""
    _, _, summary = _import_with(_TABLE_LISTS + _GOOD_POWER_ROW)
    # tsilo's Interval is already 6000; tdepot writes two traits (900 and 75); tdup one (3000). TBEACON has
    # no matching trait, TSECOND and TMISSING are kept and TBADTIME does not convert.
    assert summary.values == 4
    assert summary.changed == 3
    assert summary.powers == 3


# Cost bonuses


def test_a_discount_is_written_to_every_actor_of_the_list_that_has_the_trait() -> None:
    """Every actor of the row's list with the trait key takes the discount; one without it stays."""
    actor_tree, _, summary = _import_with(_TABLE_LISTS + _GOOD_BONUS_ROW)
    assert actor_tree == {"tguard": {"TMultiplier@plant": {"Multiplier": "60"}}}
    assert summary.discounted == 1


def test_a_type_listed_twice_is_discounted_once() -> None:
    """A type named twice in the list is written and counted once."""
    _, _, summary = _import_with(_TABLE_LISTS + _GOOD_BONUS_ROW)
    assert summary.values == 1
    assert summary.discounted == 1


def test_a_listed_type_the_mod_lacks_gets_no_discount() -> None:
    """A type of the discounted list that has no actor in the mod is skipped, not an error."""
    rules = TABLE_RULES.replace("3=tguard\n", "3=tguard\n4=TGHOST\n")
    _, _, with_ghost = _import_with(_TABLE_LISTS + _GOOD_BONUS_ROW, rules)
    _, _, without = _import_with(_TABLE_LISTS + _GOOD_BONUS_ROW)
    assert with_ghost.discounted == without.discounted


def test_a_listed_actor_without_the_trait_is_reported() -> None:
    """An actor the discounted list names that lacks the discount's trait is reported, not skipped."""
    _, _, summary = _import_with(_TABLE_LISTS + _GOOD_BONUS_ROW)
    assert summary.undiscounted == ["tkiller"]


def test_an_actor_two_discounts_miss_is_reported_once() -> None:
    """An actor without the traits of two rows' discounts is reported once, after the first row's."""
    second_row = _GOOD_BONUS_ROW.replace('"TMultiplier@plant"', '"TOther@plant"')
    _, _, summary = _import_with(_TABLE_LISTS + _GOOD_BONUS_ROW + second_row)
    assert summary.undiscounted == ["tkiller", "tguard"]


def test_a_listed_type_the_mod_lacks_is_not_reported_as_undiscounted() -> None:
    """A listed type with no actor in the mod is an unmatched type, not an actor without the trait."""
    rules = TABLE_RULES.replace("3=tguard\n", "3=tguard\n4=TGHOST\n")
    _, _, summary = _import_with(_TABLE_LISTS + _GOOD_BONUS_ROW, rules)
    assert summary.undiscounted == ["tkiller"]


def test_nothing_is_reported_undiscounted_without_a_discount() -> None:
    """With no discount to give, no actor misses it."""
    rules = TABLE_RULES.replace("UnitsCostBonus=0.6", "UnitsCostBonus=1")
    _, _, summary = _import_with(_TABLE_LISTS + _GOOD_BONUS_ROW, rules)
    assert summary.undiscounted == []


def test_rules_without_a_factory_plant_write_no_discount() -> None:
    """With no factory plant in the rules, no multiplier is written."""
    rules = TABLE_RULES.replace("FactoryPlant=yes\n", "").replace("FactoryPlant=YES\n", "")
    actor_tree, _, summary = _import_with(_TABLE_LISTS + _GOOD_BONUS_ROW, rules)
    assert actor_tree == {}
    assert summary.discounted == 0


def test_a_bonus_of_one_writes_nothing() -> None:
    """A plant discounting by a whole factor writes nothing, because 100 is no discount."""
    rules = TABLE_RULES.replace("UnitsCostBonus=0.6", "UnitsCostBonus=1")
    actor_tree, _, summary = _import_with(_TABLE_LISTS + _GOOD_BONUS_ROW, rules)
    assert actor_tree == {}
    assert summary.discounted == 0


def test_two_plants_that_agree_write_once() -> None:
    """Two plants with the same bonus write their one value once."""
    _, _, summary = _import_with(_TABLE_LISTS + _GOOD_BONUS_ROW)
    assert summary.values == 1, "TPLANT and TDock both cut the price to 0.6"


def test_two_plants_that_disagree_are_an_error() -> None:
    """A plant without the bonus key is 100, so it disagrees with a plant at 0.6."""
    rules = TABLE_RULES.replace(
        "[TDock]\nFactoryPlant=YES\nUnitsCostBonus=0.6", "[TDock]\nFactoryPlant=YES\n"
    )
    with pytest.raises(
        r.RulesImportError, match=r"factory plants TPLANT, TDock discount UnitTypes differently"
    ):
        _import_with(_TABLE_LISTS + _GOOD_BONUS_ROW, rules)


def test_the_disagreeing_plants_are_named_in_ini_order() -> None:
    """The error names the plant types in INI order, not in list or index order."""
    rules = TABLE_RULES.replace("1=TPLANT\n2=TDock", "1=TDock\n2=TPLANT").replace(
        "[TDock]\nFactoryPlant=YES\nUnitsCostBonus=0.6", "[TDock]\nFactoryPlant=YES\n"
    )
    with pytest.raises(r.RulesImportError, match=r"factory plants TDock, TPLANT discount"):
        _import_with(_TABLE_LISTS + _GOOD_BONUS_ROW, rules)


def test_a_plant_with_factoryplant_no_is_not_a_plant() -> None:
    """TREFINERY's FactoryPlant=no keeps its own bonus out of the comparison; =1 makes it a plant."""
    _, _, summary = _import_with(_TABLE_LISTS + _GOOD_BONUS_ROW)
    assert summary.discounted == 1, "TPLANT and TDock agree on 0.6 although TREFINERY has 0.25"
    rules = TABLE_RULES.replace("FactoryPlant=no", "FactoryPlant=1")
    with pytest.raises(r.RulesImportError, match=r"factory plants TPLANT, TDock, TREFINERY discount"):
        _import_with(_TABLE_LISTS + _GOOD_BONUS_ROW, rules)


def test_a_plant_whose_bonus_fails_to_convert_counts_as_one_hundred() -> None:
    """A plant whose bonus does not convert counts as 100 and so disagrees with a plant at 60."""
    rules = TABLE_RULES.replace(
        "[TPLANT]\nFactoryPlant=yes\nUnitsCostBonus=0.6", "[TPLANT]\nFactoryPlant=yes\nUnitsCostBonus=x"
    )
    with pytest.raises(r.RulesImportError, match=r"factory plants TPLANT, TDock discount"):
        _import_with(_TABLE_LISTS + _GOOD_BONUS_ROW, rules)


def test_a_plant_whose_bonus_fails_to_convert_is_kept() -> None:
    """A plant whose bonus does not convert is kept; two of them agree on 100 and write nothing."""
    rules = TABLE_RULES.replace("UnitsCostBonus=0.6", "UnitsCostBonus=x")
    actor_tree, _, summary = _import_with(_TABLE_LISTS + _GOOD_BONUS_ROW, rules)
    assert actor_tree == {}
    assert any(entry.startswith("[TPLANT] UnitsCostBonus=x: ") for entry in summary.kept)
    assert any(entry.startswith("[TDock] UnitsCostBonus=x: ") for entry in summary.kept)
    assert summary.discounted == 0


# Buildings' sizes

_ART = "[TPLANTART]\nFoundation=3x2\n"


def _footprints(
    rules: str, art: str, actors: dict[str, Any], drawn: dict[str, str] | None = None
) -> tuple[dict[str, Any], r.ImportSummary]:
    """What importing the sizes of the buildings of `rules` from `art`, given `actors`, writes and reports;
    `drawn` holds the images the sequence import draws from their art, each with its art section."""
    index, _ = r.index_from_json(_index(actors=actors))
    tree: miniyaml.Tree = {}
    summary = r.ImportSummary()
    r.import_footprints(
        ini.parse_ini(rules, "rulesmd.ini"),
        ini.parse_ini(art, "artmd.ini"),
        index,
        tree,
        summary,
        drawn_from_art={} if drawn is None else drawn,
    )
    return _plain(tree), summary


def test_the_rubble_of_a_building_drawn_from_its_art_takes_its_size_and_lets_units_pass() -> None:
    """Rubble of another size would show the building's image beside where the building stood."""
    rules = "[BuildingTypes]\n1=TPLANT\n[TPLANT]\nImage=TPLANTART\n"
    actors = {
        "tplant": _node(Building=_node(Dimensions=_node("1,1"))),
        "tplant.rubble": _node(Building=_node(Dimensions=_node("1,1"), Footprint=_node("="))),
    }
    size = {"Building": {"Footprint": "=== ===", "Dimensions": "3,2"}}
    tree, _ = _footprints(rules, _ART, actors, drawn={"tplant": "TPLANTART"})
    assert tree["tplant.rubble"] == size
    tree, _ = _footprints(rules, _ART, actors)
    assert tree["tplant.rubble"] == size, "a building that only grows to its art's size"
    actors["tplant"] = _node(Building=_node(Dimensions=_node("3,2")))
    tree, _ = _footprints(rules, _ART, actors, drawn={"tplant": "TPLANTART"})
    assert tree == {"tplant.rubble": size}, "a building that had its art's size already"
    actors["tplant.rubble"] = _node(Health=_node())
    tree, _ = _footprints(rules, _ART, actors, drawn={"tplant": "TPLANTART"})
    assert tree == {}, "what a building leaves that is no building itself has no size"


def test_a_building_without_a_size_takes_it_from_its_images_art() -> None:
    """Without a size the engine would place the building on one cell."""
    rules = "[BuildingTypes]\n1=TPLANT\n[TPLANT]\nImage=TPLANTART\n"
    tree, summary = _footprints(rules, _ART, {"tplant": _node(Building=_node())})
    assert tree == {"tplant": {"Building": {"Footprint": "xxx xxx", "Dimensions": "3,2"}}}
    assert (summary.footprints, summary.values, summary.changed) == (1, 2, 2)


def test_a_building_at_upstreams_one_cell_takes_its_arts_size() -> None:
    """Upstream's `^Building` gives every building one cell, so the resolved rules hold it, spaced or not."""
    rules = "[BuildingTypes]\n1=TPLANT\n[TPLANT]\nImage=TPLANTART\n"
    building = _node(Footprint=_node(" x "), Dimensions=_node("1, 1"))
    tree, summary = _footprints(rules, _ART, {"tplant": _node(Building=building)})
    assert tree == {"tplant": {"Building": {"Footprint": "xxx xxx", "Dimensions": "3,2"}}}
    assert (summary.footprints, summary.values, summary.changed) == (1, 2, 2)


def test_a_one_cell_building_whose_art_is_one_cell_is_left_alone() -> None:
    """Most of upstream's buildings are one cell in the art too, and have nothing to change or report."""
    rules = "[BuildingTypes]\n1=TPOST\n"
    building = _node(Footprint=_node("x"), Dimensions=_node("1,1"))
    tree, summary = _footprints(rules, "[TPOST]\nFoundation=1x1\n", {"tpost": _node(Building=building)})
    assert tree == {}
    assert (summary.footprints, summary.values) == (0, 0)
    assert summary.kept == []


def test_a_building_without_an_image_takes_the_art_of_its_own_name() -> None:
    """The game looks a building's art up by its own name when its rules name no Image, or have no section."""
    rules = "[BuildingTypes]\n1=TDOCK\n2=TYARD\n[TYARD]\nStrength=5\n"
    art = "[TDOCK]\nFoundation=2x1\n[TYARD]\nFoundation=1x3\n"
    tree, _ = _footprints(rules, art, {"tdock": _node(Building=_node()), "tyard": _node(Building=_node())})
    assert tree == {
        "tdock": {"Building": {"Footprint": "xx", "Dimensions": "2,1"}},
        "tyard": {"Building": {"Footprint": "x x x", "Dimensions": "1,3"}},
    }


def test_a_building_whose_rules_give_a_size_keeps_it() -> None:
    """Upstream's buildings carry their own sizes, which the importer must not override or look up."""
    actors = {
        "tgrow": _node(Building=_node(Footprint=_node("xxx xxx"))),
        "tsilo": _node(Building=_node(Dimensions=_node("2,1"))),
        "tpad": _node(Building=_node(Footprint=_node("="), Dimensions=_node("1,1"))),
    }
    tree, summary = _footprints("[BuildingTypes]\n1=TGROW\n2=TSILO\n3=TPAD\n", "", actors)
    assert tree == {}
    assert summary.kept == []


def _rectangle(top_left: str, bottom_right: str) -> Any:
    """A hit shape's rectangle, turned as upstream's shape templates turn theirs."""
    return _node("Rectangle", LocalYaw=_node("896"), TopLeft=_node(top_left), BottomRight=_node(bottom_right))


def test_a_sized_buildings_one_cell_rectangle_grows_to_its_size() -> None:
    """Upstream's `^Building` gives every building a one-cell rectangle, too small for a bigger building."""
    shape = _node(UseTargetableCellsOffsets=_node("true"), Type=_rectangle("-512, -512", "512, 512"))
    tree, summary = _footprints(
        "[BuildingTypes]\n1=TSHAPE\n",
        "[TSHAPE]\nFoundation=3x2\n",
        {"tshape": _node(Building=_node(), HitShape=shape)},
    )
    rectangle = ("Rectangle", {"LocalYaw": "896", "TopLeft": "-1536, -1024", "BottomRight": "1536, 1024"})
    assert tree == {
        "tshape": {"Building": {"Footprint": "xxx xxx", "Dimensions": "3,2"}, "HitShape": {"Type": rectangle}}
    }
    assert (summary.values, summary.changed) == (6, 4)
    assert summary.kept == []


def test_a_sized_buildings_shape_without_a_type_becomes_its_rectangle() -> None:
    """The engine loads a shape without a type, or with an empty one, as a circle rather than the building."""
    actors = {
        "tbare": _node(Building=_node(), HitShape=_node(UseTargetableCellsOffsets=_node("true"))),
        "tempty": _node(Building=_node(), HitShape=_node(Type=_node(""))),
    }
    tree, summary = _footprints(
        "[BuildingTypes]\n1=TBARE\n2=TEMPTY\n", "[TBARE]\nFoundation=1x3\n[TEMPTY]\nFoundation=1x3\n", actors
    )
    rectangle = ("Rectangle", {"LocalYaw": "896", "TopLeft": "-512, -1536", "BottomRight": "512, 1536"})
    sized = {"Building": {"Footprint": "x x x", "Dimensions": "1,3"}, "HitShape": {"Type": rectangle}}
    assert tree == {"tbare": sized, "tempty": sized}
    assert (summary.values, summary.changed) == (12, 12)


def test_a_sized_buildings_named_shapes_keep_theirs() -> None:
    """Upstream gives no building a named shape, so one is its rules' own; only HitShape takes the size."""
    actors = {
        "tshape": _node(
            Building=_node(),
            HitShape=_node(Type=_rectangle("-512, -512", "512, 512")),
            **{
                "HitShape@turret": _node(Type=_rectangle("-512, -512", "512, 512")),
                "HitShape@wing": _node(UseTargetableCellsOffsets=_node("true")),
            },
        )
    }
    tree, _ = _footprints("[BuildingTypes]\n1=TSHAPE\n", "[TSHAPE]\nFoundation=2x2\n", actors)
    assert sorted(tree["tshape"]) == ["Building", "HitShape"]


def test_a_sized_buildings_shape_of_another_kind_is_reported_and_kept() -> None:
    """A rectangle is the only shape a size gives corners to, so a circle the rules chose keeps its own."""
    actors = {"tdome": _node(Building=_node(), HitShape=_node(Type=_node("Circle", Radius=_node("724"))))}
    tree, summary = _footprints("[BuildingTypes]\n1=TDOME\n", "[TDOME]\nFoundation=2x2\n", actors)
    assert tree == {"tdome": {"Building": {"Footprint": "xx xx", "Dimensions": "2,2"}}}
    assert (summary.footprints, summary.values) == (1, 2)
    assert summary.kept == ["tdome: its HitShape is a Circle, so it stays hand-written"]


def test_a_building_with_its_own_size_keeps_its_shape() -> None:
    """A building whose rules give its size keeps everything as it stands, its one-cell rectangle included."""
    shape = _node(Type=_rectangle("-512, -512", "512, 512"))
    actors = {"tshape": _node(Building=_node(Footprint=_node("xxx xxx")), HitShape=shape)}
    tree, summary = _footprints("[BuildingTypes]\n1=TSHAPE\n", "[TSHAPE]\nFoundation=3x2\n", actors)
    assert tree == {}
    assert (summary.values, summary.changed) == (0, 0)
    assert summary.kept == []


def test_a_building_type_whose_actor_isnt_a_building_is_left_alone() -> None:
    """A merged override adds the traits it names, so sizing an actor without Building would make it one."""
    rules = "[BuildingTypes]\n1=TLAMP\n"
    tree, summary = _footprints(rules, "[TLAMP]\nFoundation=2x2\n", {"tlamp": _node(Health=_node())})
    assert tree == {}
    assert (summary.footprints, summary.values) == (0, 0)
    assert summary.kept == []


def test_only_buildings_are_sized() -> None:
    """Only the building list is sized: a type another list names keeps what its rules give it."""
    rules = "[InfantryTypes]\n1=TMAN\n[VehicleTypes]\n1=TBOAT\n[AircraftTypes]\n1=TJET\n"
    art = "[TMAN]\nFoundation=1x1\n[TBOAT]\nFoundation=3x2\n[TJET]\nFoundation=2x2\n"
    actors = {name: _node(Building=_node(), HitShape=_node()) for name in ("tman", "tboat", "tjet")}
    tree, summary = _footprints(rules, art, actors)
    assert tree == {}
    assert summary.kept == []


def test_a_size_the_art_cant_give_is_reported_and_kept() -> None:
    """A missing art section, a missing Foundation and a custom one keep the rules' size, and say so."""
    rules = "[BuildingTypes]\n1=TNOART\n2=TPLAIN\n3=TODD\n[TNOART]\nImage=TGONE\n[TPLAIN]\nImage=TPLAINART\n"
    art = "[TPLAINART]\nPalette=x\n[TODD]\nFoundation=Custom\n"
    actors = {name: _node(Building=_node()) for name in ("tnoart", "tplain", "todd")}
    tree, summary = _footprints(rules, art, actors)
    assert tree == {}
    assert summary.kept == [
        "[TNOART] art section TGONE: missing, so its size stays hand-written",
        "[TPLAINART] Foundation: missing, so its size stays hand-written",
        "[TODD] Foundation=Custom: a custom foundation can't be imported",
    ]
    assert summary.footprints == 0


def test_each_building_is_sized_once_and_only_when_the_mod_has_it() -> None:
    """A type listed twice is one building, and a building the mod lacks has nothing to size or report."""
    rules = "[BuildingTypes]\n1=TDUP\n2=tdup\n3=TGHOST\n[TDUP]\nImage=TPLANTART\n"
    tree, summary = _footprints(rules, _ART, {"tdup": _node(Building=_node())})
    assert tree == {"tdup": {"Building": {"Footprint": "xxx xxx", "Dimensions": "3,2"}}}
    assert (summary.footprints, summary.values) == (1, 2)
    assert summary.kept == []


# A building inherits another's size, two cells square, while its art may give it another.
_TWO_BY_TWO = _node(Footprint=_node("xx xx"), Dimensions=_node("2,2"))

# The rules of the tests of art-drawn buildings: one building, TPLANT, whose image _ART founds on 3x2.
_PLANT = "[BuildingTypes]\n1=TPLANT\n[TPLANT]\nImage=TPLANTART\n"


def test_a_building_drawn_from_its_art_takes_its_arts_size_over_the_one_it_inherits() -> None:
    """The sequence import places its images over its art's foundation, so it must stand on those cells."""
    shape = _node(UseTargetableCellsOffsets=_node("true"), Type=_rectangle("-1024, -1024", "1024, 1024"))
    tree, summary = _footprints(
        _PLANT,
        _ART,
        {"tplant": _node(Building=_TWO_BY_TWO, HitShape=shape)},
        {"tplant": "TPLANTART"},
    )
    rectangle = ("Rectangle", {"LocalYaw": "896", "TopLeft": "-1536, -1024", "BottomRight": "1536, 1024"})
    assert tree == {
        "tplant": {"Building": {"Footprint": "xxx xxx", "Dimensions": "3,2"}, "HitShape": {"Type": rectangle}}
    }
    assert (summary.footprints, summary.kept) == (1, [])


def test_a_building_drawn_from_its_art_is_sized_by_the_section_the_list_names() -> None:
    """That section places its images, whatever section its Image key names."""
    tree, _ = _footprints(
        "[BuildingTypes]\n1=TPLANT\n[TPLANT]\nImage=OTHERART\n",
        "[OTHERART]\nFoundation=2x2\n[TPLANTART]\nFoundation=3x2\n",
        {"tplant": _node(Building=_TWO_BY_TWO)},
        {"tplant": "TPLANTART"},
    )
    assert tree == {"tplant": {"Building": {"Footprint": "xxx xxx", "Dimensions": "3,2"}}}


def test_a_building_drawn_from_one_cell_of_art_stands_on_one_cell() -> None:
    """Unlike a building sized only because its rules leave it one cell, it is written at one cell too."""
    tree, _ = _footprints(
        _PLANT,
        "[TPLANTART]\nFoundation=1x1\n",
        {"tplant": _node(Building=_TWO_BY_TWO)},
        {"tplant": "TPLANTART"},
    )
    assert tree == {"tplant": {"Building": {"Footprint": "x", "Dimensions": "1,1"}}}


@pytest.mark.parametrize(("footprint", "dimensions"), [("xx= xx=", "3,2"), ("xxx xxx", "3, 2")])
def test_a_building_drawn_from_its_art_that_has_its_size_already_keeps_its_footprint(
    footprint: str, dimensions: str
) -> None:
    """Its rules' footprint already fits its art, and may leave a door to pass, as a factory's does."""
    shape = _node(Type=_rectangle("-1024, -1024", "1024, 1024"))
    building = _node(Footprint=_node(footprint), Dimensions=_node(dimensions))
    tree, summary = _footprints(
        _PLANT,
        _ART,
        {"tplant": _node(Building=building, HitShape=shape)},
        {"tplant": "TPLANTART"},
    )
    assert tree == {}
    assert (summary.footprints, summary.values, summary.kept) == (0, 0, [])


def test_a_building_drawn_from_its_art_whose_size_changes_stands_on_every_cell_of_it() -> None:
    """A door's cells at one size can't say where it goes at another, so the new one is solid (D-088)."""
    tree, _ = _footprints(
        _PLANT,
        _ART,
        {"tplant": _node(Building=_node(Footprint=_node("x= x="), Dimensions=_node("2,2")))},
        {"tplant": "TPLANTART"},
    )
    assert tree == {"tplant": {"Building": {"Footprint": "xxx xxx", "Dimensions": "3,2"}}}


@pytest.mark.parametrize("cell", ["0,0", "2,1", "1, 0"])
def test_a_building_is_not_sized_over_one_of_its_exits(cell: str) -> None:
    """The units it made would stand inside it, so it keeps the size its exits were placed beside."""
    exits = {"Exit@door": _node(ExitCell=_node(cell))}
    tree, summary = _footprints(
        _PLANT, _ART, {"tplant": _node(Building=_TWO_BY_TWO, **exits)}, {"tplant": "TPLANTART"}
    )
    assert tree == {}
    assert summary.kept == [
        "tplant: its Exit@door would lie on its art's foundation, so its size stays hand-written"
    ]


def test_exits_beside_the_arts_foundation_or_without_a_cell_let_a_building_be_sized() -> None:
    """Units leave by a cell beside the building; an exit with no cell serves aircraft, which need none."""
    exits = {
        "Exit": _node(ExitCell=_node("3, 1")),
        "Exit@below": _node(ExitCell=_node("2,2")),
        "Exit@left": _node(ExitCell=_node("-1,0")),
        "Exit@above": _node(ExitCell=_node("0,-1")),
        "Exit@pad": _node(SpawnOffset=_node("0,0,0")),
    }
    tree, summary = _footprints(
        _PLANT, _ART, {"tplant": _node(Building=_TWO_BY_TWO, **exits)}, {"tplant": "TPLANTART"}
    )
    assert tree == {"tplant": {"Building": {"Footprint": "xxx xxx", "Dimensions": "3,2"}}}
    assert summary.kept == []


def test_a_building_of_one_cell_is_not_sized_over_one_of_its_exits() -> None:
    """A building its rules leave at one cell is sized by the same rule as one drawn from its art."""
    tree, summary = _footprints(
        _PLANT, _ART, {"tplant": _node(Building=_node(), Exit=_node(ExitCell=_node("1,1")))}
    )
    assert tree == {}
    assert summary.kept == [
        "tplant: its Exit would lie on its art's foundation, so its size stays hand-written"
    ]


@pytest.mark.parametrize("cell", ["2", "2,1,0", "two,1"])
def test_an_exit_cell_that_is_no_offset_is_an_error(cell: str) -> None:
    """The engine's index never holds one, so one would mean the index is broken, not a building to skip."""
    exits = {"Exit@door": _node(ExitCell=_node(cell))}
    with pytest.raises(r.RulesImportError, match=r"^tplant: Exit@door: ExitCell '.*' is no cell offset$"):
        _footprints(_PLANT, _ART, {"tplant": _node(Building=_TWO_BY_TWO, **exits)}, {"tplant": "TPLANTART"})


def test_a_building_not_drawn_from_its_art_keeps_the_size_its_rules_give() -> None:
    """Upstream's buildings draw their own images, placed for the sizes their rules give them."""
    rules = "[BuildingTypes]\n1=TPLANT\n2=TPOST\n[TPLANT]\nImage=TPLANTART\n[TPOST]\nImage=TPOSTART\n"
    actors = {"tplant": _node(Building=_TWO_BY_TWO), "tpost": _node(Building=_TWO_BY_TWO)}
    tree, summary = _footprints(rules, _ART + "[TPOSTART]\nFoundation=3x3\n", actors, {"tplant": "TPLANTART"})
    assert tree == {"tplant": {"Building": {"Footprint": "xxx xxx", "Dimensions": "3,2"}}}
    assert summary.kept == []


def test_an_image_drawn_from_art_that_no_building_type_names_is_reported() -> None:
    """Its images would be placed over a foundation that no building stands on."""
    tree, summary = _footprints(
        _PLANT,
        _ART,
        {"tplant": _node(Building=_TWO_BY_TWO)},
        {"TGhost": "TGHOSTART"},
    )
    assert tree == {}
    assert summary.kept == [
        "TGhost: drawn from its art's foundation, but no building of BuildingTypes, so nothing sizes it"
    ]


def test_an_actor_drawn_from_its_art_that_is_no_building_is_reported_and_left_alone() -> None:
    """A size written for it would give it a Building trait of the import's making."""
    tree, summary = _footprints(
        _PLANT,
        _ART,
        {"tplant": _node(HitShape=_node())},
        {"tplant": "TPLANTART"},
    )
    assert tree == {}
    assert summary.kept == ["tplant: drawn from its art's foundation, but it is no building"]


def test_a_building_drawn_from_an_art_section_the_art_lacks_keeps_its_size_and_says_so() -> None:
    tree, summary = _footprints(
        _PLANT,
        _ART,
        {"tplant": _node(Building=_TWO_BY_TWO)},
        {"tplant": "TGONEART"},
    )
    assert tree == {}
    assert summary.kept == ["[TPLANT] art section TGONEART: missing, so its size stays hand-written"]


def test_an_image_drawn_from_art_finds_its_actor_whatever_the_case() -> None:
    """Every name the import matches, it matches without regard to case, as its sources spell them apart."""
    tree, _ = _footprints(
        _PLANT,
        _ART,
        {"tplant": _node(Building=_TWO_BY_TWO)},
        {"TPlant": "TPLANTART"},
    )
    assert tree == {"tplant": {"Building": {"Footprint": "xxx xxx", "Dimensions": "3,2"}}}


def test_the_art_list_gives_each_building_its_art_section() -> None:
    assert r.buildings_drawn_from_art(_ART_LIST) == {"tplant": "TPLANTART", "tyard": "TYARDART"}


def test_an_art_list_that_isnt_toml_is_refused() -> None:
    """A list the importer can't read is an error rather than a list of no buildings."""
    with pytest.raises(sequences_from_art.SequenceImportError, match=r"^list: "):
        r.buildings_drawn_from_art("[[building]\n")


# The support power and cost bonus tables of the mapping


def test_both_new_tables_are_optional() -> None:
    """Both new tables are optional, so a mapping without them has two empty row tuples."""
    mapping = r.load_mapping(_TABLE_LISTS)
    assert mapping.power_rows == ()
    assert mapping.bonus_rows == ()


@pytest.mark.parametrize(
    ("toml", "message"),
    [
        (
            _TABLE_LISTS + _GOOD_POWER_ROW.replace('traits = ["ChargeUp"]\n', ""),
            r"support_power row 1: missing traits",
        ),
        (
            _TABLE_LISTS + _GOOD_POWER_ROW.replace('conversion = "minutes"\n', ""),
            r"support_power row 1: missing conversion",
        ),
        (_TABLE_LISTS + _GOOD_POWER_ROW + 'why = "x"\n', r"support_power row 1: unknown why"),
        (
            _TABLE_LISTS + _GOOD_POWER_ROW.replace('ini = "RechargeTime"', 'ini = ""'),
            r"support_power row 1: ini must be a non-empty string",
        ),
        (
            _TABLE_LISTS + _GOOD_POWER_ROW.replace('field = "Interval"', "field = 3"),
            r"support_power row 1: field must be a non-empty string",
        ),
        (
            _TABLE_LISTS + _GOOD_POWER_ROW.replace('"BuildingTypes"', '"VehicleTypes"'),
            r"^mapping: support_power row 1: list 'VehicleTypes' is not in actor_lists$",
        ),
        (
            _TABLE_LISTS + _GOOD_POWER_ROW.replace('"minutes"', '"nope"'),
            r"^mapping: support_power row 1: unknown conversion 'nope'$",
        ),
        (
            _TABLE_LISTS + _GOOD_POWER_ROW.replace('traits = ["ChargeUp"]\n', "traits = []\n"),
            "traits must be",
        ),
        (
            _TABLE_LISTS + _GOOD_POWER_ROW.replace('traits = ["ChargeUp"]\n', 'traits = "ChargeUp"\n'),
            "traits must be",
        ),
        (
            _TABLE_LISTS + _GOOD_POWER_ROW.replace('traits = ["ChargeUp"]\n', 'traits = ["ChargeUp", " "]\n'),
            "traits must be",
        ),
        (
            _TABLE_LISTS + _GOOD_BONUS_ROW.replace('trait = "TMultiplier@plant"\n', ""),
            "cost_bonus row 1: missing trait",
        ),
        (
            _TABLE_LISTS + _GOOD_BONUS_ROW.replace('list = "UnitTypes"\n', ""),
            r"cost_bonus row 1: missing list",
        ),
        (_TABLE_LISTS + _GOOD_BONUS_ROW + 'why = "x"\n', r"cost_bonus row 1: unknown why"),
        (
            _TABLE_LISTS + _GOOD_BONUS_ROW.replace('ini = "UnitsCostBonus"', 'ini = ""'),
            r"cost_bonus row 1: ini must be a non-empty string",
        ),
        (
            _TABLE_LISTS + _GOOD_BONUS_ROW.replace('field = "Multiplier"', "field = 3"),
            r"cost_bonus row 1: field must be a non-empty string",
        ),
        (
            _TABLE_LISTS + _GOOD_BONUS_ROW.replace('"UnitTypes"', '"VehicleTypes"'),
            r"^mapping: cost_bonus row 1: list 'VehicleTypes' is not in actor_lists$",
        ),
        (
            _TABLE_LISTS + _GOOD_BONUS_ROW.replace('"percent"', '"nope"'),
            r"^mapping: cost_bonus row 1: unknown conversion 'nope'$",
        ),
    ],
)
def test_the_new_tables_are_parsed_as_strictly_as_the_old_ones(toml: str, message: str) -> None:
    """Every key of both new tables is checked as strictly as the existing rows."""
    with pytest.raises(r.RulesImportError, match=message):
        r.load_mapping(toml)


# What the command line reports of powers, discounts and sizes


def test_main_reports_powers_and_discounts(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The command line reports the powers and discounts on a line of its own after the first."""
    rules = tmp_path / "rulesmd.ini"
    rules.write_bytes(TABLE_RULES.encode("cp1252"))
    index = tmp_path / "index.json"
    index.write_text(TABLE_INDEX, encoding="utf-8")
    mapping = tmp_path / "mapping.toml"
    mapping.write_text(_TABLE_LISTS + _GOOD_POWER_ROW + _GOOD_BONUS_ROW, encoding="utf-8")
    rules_out = tmp_path / "out" / "rules.yaml"
    weapons_out = tmp_path / "out" / "weapons.yaml"
    code = r.main(
        [
            "--rules", str(rules), "--art", str(_art_file(tmp_path)), "--csf", str(_csf_file(tmp_path)),
            "--art-list", str(_art_list_file(tmp_path)),
            "--index", str(index), "--mapping", str(mapping),
            "--rules-output", str(rules_out), "--weapons-output", str(weapons_out),
        ]
    )  # fmt: skip
    assert code == 0
    out = capsys.readouterr().out.splitlines()
    assert rules_out.exists() and weapons_out.exists()
    assert out[1] == "3 buildings' powers, 1 actors' discounts and 0 buildings' sizes"


def test_main_reports_the_buildings_it_sized(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The command line counts the buildings it sized, on the line with the other tables."""
    rules = tmp_path / "rulesmd.ini"
    rules.write_bytes(b"[BuildingTypes]\n1=TPLANT\n[TPLANT]\nImage=TPLANTART\n")
    index = tmp_path / "index.json"
    index.write_text(_index(actors={"tplant": _node(Building=_node())}), encoding="utf-8")
    rules_out = tmp_path / "out" / "rules.yaml"
    code = r.main(
        [
            "--rules", str(rules), "--art", str(_art_file(tmp_path, _ART)), "--csf", str(_csf_file(tmp_path)),
            "--art-list", str(_art_list_file(tmp_path)),
            "--index", str(index),
            "--rules-output", str(rules_out), "--weapons-output", str(tmp_path / "out" / "weapons.yaml"),
        ]
    )  # fmt: skip
    assert code == 0
    written = rules_out.read_text(encoding="utf-8")
    assert "\ntplant:\n\tBuilding:\n\t\tFootprint: xxx xxx\n\t\tDimensions: 3,2\n" in written
    assert capsys.readouterr().out.splitlines()[1].endswith(" and 1 buildings' sizes")


def _size_with_art_list(tmp_path: pathlib.Path, art_list: pathlib.Path) -> tuple[int, pathlib.Path]:
    """The command line's exit code and rules output for one building, given `art_list`.

    tplant inherits two cells square, its Image names a 4x2 section, and _ART_LIST names TPLANTART,
    3x2, for it: the size written says which section the command line took, and no size that it took none.
    """
    rules = tmp_path / "rulesmd.ini"
    rules.write_bytes(b"[BuildingTypes]\n1=TPLANT\n[TPLANT]\nImage=OTHERART\n")
    index = tmp_path / "index.json"
    index.write_text(_index(actors={"tplant": _node(Building=_TWO_BY_TWO)}), encoding="utf-8")
    art = _art_file(tmp_path, "[OTHERART]\nFoundation=4x2\n" + _ART)
    rules_out = tmp_path / "out" / "rules.yaml"
    code = r.main(
        [
            "--rules", str(rules), "--art", str(art), "--csf", str(_csf_file(tmp_path)),
            "--art-list", str(art_list),
            "--index", str(index),
            "--rules-output", str(rules_out), "--weapons-output", str(tmp_path / "out" / "weapons.yaml"),
        ]
    )  # fmt: skip
    return code, rules_out


def test_main_sizes_a_listed_building_from_the_section_its_art_list_names(tmp_path: pathlib.Path) -> None:
    """The list, not the building's Image, names the foundation that the sequence import draws it over."""
    code, rules_out = _size_with_art_list(tmp_path, _art_list_file(tmp_path))
    assert code == 0
    written = rules_out.read_text(encoding="utf-8")
    assert "\ntplant:\n\tBuilding:\n\t\tFootprint: xxx xxx\n\t\tDimensions: 3,2\n" in written


def test_main_leaves_a_building_its_art_list_doesnt_name_at_its_size(tmp_path: pathlib.Path) -> None:
    """A building whose images upstream draws keeps the size they were placed for, whatever its art says."""
    other = _ART_LIST.replace('image = "tplant"', 'image = "tother"')
    code, rules_out = _size_with_art_list(tmp_path, _art_list_file(tmp_path, other))
    assert code == 0
    assert "\ntplant:\n" not in rules_out.read_text(encoding="utf-8")


def test_main_refuses_an_art_list_that_isnt_toml(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Without the list it can't tell which buildings to size, so it writes nothing rather than guess."""
    code, rules_out = _size_with_art_list(tmp_path, _art_list_file(tmp_path, "[[building]\n"))
    assert code == 1
    assert capsys.readouterr().err.startswith("rules_from_ini: list: ")
    assert not rules_out.exists()


def test_main_reports_a_missing_art_list(tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    """The list is read as the rules are, so a missing file is an error that names it."""
    code, rules_out = _size_with_art_list(tmp_path, tmp_path / "none.toml")
    assert code == 1
    assert "none.toml" in capsys.readouterr().err
    assert not rules_out.exists()


def test_main_reports_a_missing_art_file(tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    """The art rules are read as the rules are, so a missing file is an error that names it."""
    rules = tmp_path / "rulesmd.ini"
    rules.write_bytes(RULES.encode("cp1252"))
    code = r.main(
        [
            "--rules", str(rules), "--art", str(tmp_path / "none-art.ini"),
            "--index", str(tmp_path / "none.json"),
            "--rules-output", str(tmp_path / "a.yaml"), "--weapons-output", str(tmp_path / "b.yaml"),
        ]
    )  # fmt: skip
    assert code == 1
    assert "none-art.ini" in capsys.readouterr().err


# Names from the string table

NAMED_RULES = """\
[VehicleTypes]
1=TCRAWLER
2=TTANK

[TCRAWLER]
UIName=Name:TCRAWLER

[TTANK]
UIName=Name:TGONE
"""

NAMED_INDEX = _index(
    actors={
        "tcrawler": _node(Tooltip=_node(Name=_node("actor-tcrawler-name"))),
        "ttank": _node(Tooltip=_node(Name=_node("actor-ttank-name"))),
    }
)


def test_a_name_the_string_table_has_a_message_for_is_written() -> None:
    actor_tree, _, _ = _import(NAMED_RULES, NAMED_INDEX, frozenset({"csf-name-tcrawler"}))
    assert actor_tree["tcrawler"] == {"Tooltip": {"Name": "csf-name-tcrawler"}}


def test_a_name_the_string_table_has_no_message_for_keeps_the_hand_written_one() -> None:
    """The engine would show the bare key, so the hand-written name stays, and the import says so."""
    actor_tree, _, summary = _import(NAMED_RULES, NAMED_INDEX, frozenset({"csf-name-tcrawler"}))
    assert "ttank" not in actor_tree
    kept_for_ttank = [entry for entry in summary.kept if entry.startswith("[TTANK]")]
    assert kept_for_ttank == ["[TTANK] UIName: the string table has no message csf-name-tgone"]


def test_main_names_actors_from_the_string_tables_messages(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A label without a string writes no message, so a name that uses it keeps the hand-written one."""
    rules = tmp_path / "rulesmd.ini"
    rules.write_bytes(NAMED_RULES.encode("cp1252"))
    index = tmp_path / "index.json"
    index.write_text(NAMED_INDEX, encoding="utf-8")
    csf = _csf_file(tmp_path, [("Name:TCRAWLER", [("Crawler", None)]), ("Name:TGONE", [])])
    rules_out = tmp_path / "out" / "rules.yaml"
    code = r.main(
        [
            "--rules", str(rules), "--art", str(_art_file(tmp_path)), "--csf", str(csf),
            "--art-list", str(_art_list_file(tmp_path)),
            "--index", str(index),
            "--rules-output", str(rules_out), "--weapons-output", str(tmp_path / "out" / "weapons.yaml"),
        ]
    )  # fmt: skip
    assert code == 0
    written = rules_out.read_text(encoding="utf-8")
    assert "\ntcrawler:\n\tTooltip:\n\t\tName: csf-name-tcrawler\n" in written
    assert "ttank" not in written
    out = capsys.readouterr().out.splitlines()
    assert "kept hand-written: [TTANK] UIName: the string table has no message csf-name-tgone" in out


@pytest.mark.parametrize(
    ("data", "named", "expected"),
    [
        (None, "none.csf", "none.csf"),
        (b"not a table", "bad.csf", "expected tag b' FSC' at byte 0, found b'not '"),
    ],
)
def test_main_reports_a_string_table_it_cannot_read(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str], data: bytes | None, named: str, expected: str
) -> None:
    rules = tmp_path / "rulesmd.ini"
    rules.write_bytes(RULES.encode("cp1252"))
    csf = tmp_path / named
    if data is not None:
        csf.write_bytes(data)
    index = tmp_path / "index.json"
    index.write_text(NAMED_INDEX, encoding="utf-8")
    code = r.main(
        [
            "--rules", str(rules), "--art", str(_art_file(tmp_path)), "--csf", str(csf),
            "--index", str(index),
            "--rules-output", str(tmp_path / "a.yaml"), "--weapons-output", str(tmp_path / "b.yaml"),
        ]
    )  # fmt: skip
    assert code == 1
    err = capsys.readouterr().err
    assert err.startswith("rules_from_ini: ")
    assert expected in err


# Occupiers a garrison would count by weight

_OCCUPIER_RULES = """\
[InfantryTypes]
1=TLIGHT
2=THEAVY
3=TRIDER

[TLIGHT]
Occupier=yes

[THEAVY]
Occupier=yes
Size=3

[TRIDER]
Occupier=no
Size=3
"""

_OCCUPIER_INDEX = _index(
    actors={
        "tlight": _node(Passenger=_node()),
        "theavy": _node(Passenger=_node()),
        "trider": _node(Passenger=_node()),
    },
    weapons={},
)


def test_an_occupier_heavier_than_one_soldier_is_reported() -> None:
    """An occupier whose imported size is above one is reported; a light one and a heavy rider aren't."""
    _, _, summary = _import(_OCCUPIER_RULES, _OCCUPIER_INDEX)
    assert summary.heavy_occupiers == [("theavy", "3")]


def test_the_check_reads_the_values_the_import_leaves() -> None:
    """Hand-written values count where the import writes none and its own where it does; no weight is one."""
    rules = "[InfantryTypes]\n1=TSLIMMED\n2=TJOINED\n\n[TSLIMMED]\nSize=1\n\n[TJOINED]\nOccupier=yes\n"
    index = _index(
        actors={
            "tjoined": _node(Passenger=_node(CargoType=_node("Infantry"), Weight=_node("4"))),
            "thanded": _node(Passenger=_node(CargoType=_node("Occupier"), Weight=_node("2"))),
            "tslimmed": _node(Passenger=_node(CargoType=_node("Occupier"), Weight=_node("2"))),
            "tdefault": _node(Passenger=_node(CargoType=_node("Occupier"))),
            "tpost": _node(Health=_node()),
        },
        weapons={},
    )
    _, _, summary = _import(rules, index)
    assert summary.heavy_occupiers == [("thanded", "2"), ("tjoined", "4")]


def test_main_reports_a_heavy_occupier(tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    """The command line names each heavy occupier and its weight."""
    rules = tmp_path / "rulesmd.ini"
    rules.write_bytes(_OCCUPIER_RULES.encode("cp1252"))
    index = tmp_path / "index.json"
    index.write_text(_OCCUPIER_INDEX, encoding="utf-8")
    code = r.main(
        [
            "--rules", str(rules), "--art", str(_art_file(tmp_path)), "--csf", str(_csf_file(tmp_path)),
            "--art-list", str(_art_list_file(tmp_path)),
            "--index", str(index),
            "--rules-output", str(tmp_path / "a.yaml"), "--weapons-output", str(tmp_path / "b.yaml"),
        ]
    )  # fmt: skip
    assert code == 0
    assert (
        "heavy occupier: theavy weighs 3, so a garrison holds fewer of it than the original"
        in capsys.readouterr().out.splitlines()
    )


# Spawners, missiles and air strikes

MISSILE_RULES = """\
[VehicleTypes]
1=TLAUNCHER

[AircraftTypes]
1=TROCKET
2=TPLANE

[InfantryTypes]
1=TBORIS

[TLAUNCHER]
Strength=500
Spawns=TROCKET
SpawnsNumber=4
SpawnRegenRate=250

[TROCKET]
Strength=40
Speed=40

[TPLANE]
Ammo=3

[TBORIS]
AirstrikeTeam=3
AirstrikeTeamType=TPLANE
AirstrikeRechargeTime=900
EliteAirstrikeTeam=5
EliteAirstrikeTeamType=TPLANE
EliteAirstrikeRechargeTime=600

[General]
V3RocketType=TROCKET
V3RocketPauseFrames=12
V3RocketTiltFrames=30
V3RocketPitchInitial=0.25
V3RocketPitchFinal=0.375
V3RocketAcceleration=2
V3RocketDamage=260
V3RocketEliteDamage=330

[CombatDamage]
V3Warhead=TWH
V3EliteWarhead=TEWH

[V3Launcher]
ROF=300
Range=20
MinimumRange=4.5

[TWH]
Verses=10%,20%,30%,40%,50%,60%,70%,80%,90%,100%,5%

[TEWH]
Verses=15%,25%,35%,45%,55%,65%,75%,85%,95%,100%,10%
"""

_MISSILE_DAMAGE = {"Warhead@1Dam": _node("SpreadDamage", Damage=_node("50"), Versus=_node(Heavy=_node("50")))}

MISSILE_ACTORS: dict[str, Any] = {
    "tlauncher": _node(Health=_node(), MissileSpawnerParent=_node()),
    "trocket": _node(Health=_node(), BallisticMissile=_node()),
    "tplane": _node(AmmoPool=_node()),
    "tboris": _node(**{"AirstrikeOnAttack": _node(), "AirstrikeOnAttack@elite": _node()}),
}

MISSILE_WEAPONS: dict[str, Any] = {
    "V3Rocket": _node(**_MISSILE_DAMAGE),
    "V3RocketE": _node(**_MISSILE_DAMAGE),
}


def _missile_index(actors: dict[str, Any] | None = None, weapons: dict[str, Any] | None = None) -> str:
    """The engine's rules index for MISSILE_RULES."""
    return json.dumps({"actors": actors or MISSILE_ACTORS, "weapons": weapons or MISSILE_WEAPONS})


def _import_missile_rules(
    rules: str = MISSILE_RULES, index: str | None = None
) -> tuple[dict[str, Any], dict[str, Any], r.ImportSummary]:
    """Import `rules`, a variant of MISSILE_RULES, with the committed mapping and the missile index."""
    return _import(rules, index or _missile_index())


def _without_section(rules: str, name: str) -> str:
    """`rules` with its one `[name]` section and the keys below it taken out."""
    start = rules.index(f"[{name}]\n")
    end = rules.find("\n[", start + len(name) + 2)
    return rules[:start] + ("" if end < 0 else rules[end + 1 :])


# Spawners


def test_a_launcher_writes_the_types_it_spawns() -> None:
    """Spawns and SpawnsNumber together name the spawned type, repeated as often as it spawns at once."""
    actor_tree, _, summary = _import_missile_rules()
    assert actor_tree["tlauncher"]["MissileSpawnerParent"] == {
        "Actors": "trocket, trocket, trocket, trocket",
        "RespawnTicks": "250",
    }
    assert summary.spawners == 1


@pytest.mark.parametrize(
    ("rules", "kept"),
    [
        (
            MISSILE_RULES.replace("Spawns=TROCKET\n", "Spawns=TNONE\n"),
            "[TLAUNCHER] Spawns=TNONE: no actor of that name",
        ),
        (
            MISSILE_RULES.replace("SpawnsNumber=4\n", "SpawnsNumber=0\n"),
            "[TLAUNCHER] SpawnsNumber=0: a spawner must carry at least one",
        ),
        (
            MISSILE_RULES.replace("SpawnsNumber=4\n", "SpawnsNumber=x\n"),
            "[TLAUNCHER] SpawnsNumber=x: not an integer: 'x'",
        ),
    ],
)
def test_a_spawner_whose_keys_read_badly_keeps_its_hand_written_actors(rules: str, kept: str) -> None:
    """Each of the two keys read badly on its own keeps Actors and says why."""
    actor_tree, _, summary = _import_missile_rules(rules)
    assert actor_tree["tlauncher"]["MissileSpawnerParent"] == {"RespawnTicks": "250"}
    assert kept in summary.kept


def test_a_spawner_with_only_one_of_the_two_keys_writes_nothing() -> None:
    """Neither key alone says what to spawn, so nothing is written and nothing is reported."""
    rules = MISSILE_RULES.replace("SpawnsNumber=4\n", "")
    actor_tree, _, summary = _import_missile_rules(rules)
    assert actor_tree["tlauncher"]["MissileSpawnerParent"] == {"RespawnTicks": "250"}
    assert not any("Spawns" in entry for entry in summary.kept)


def test_an_actor_without_the_spawner_trait_gets_no_actors() -> None:
    """Only an actor that already has the trait takes Actors, so a merged override can't add one."""
    index = _missile_index(actors={**MISSILE_ACTORS, "tlauncher": _node(Health=_node())})
    actor_tree, _, summary = _import_missile_rules(MISSILE_RULES, index)
    assert "MissileSpawnerParent" not in actor_tree["tlauncher"]
    assert summary.spawners == 0


SLAVE_RULES = """\
[VehicleTypes]
1=TMINER

[InfantryTypes]
1=TSLAVE

[TMINER]
Strength=600
Enslaves=TSLAVE
SlavesNumber=3

[TSLAVE]
Strength=137
"""


SLAVE_INDEX = json.dumps(
    {
        "actors": {
            "tminer": _node(Health=_node(), SlaveMinerParent=_node()),
            "tslave": _node(Health=_node()),
        },
        "weapons": {},
    }
)


_SLAVE_ROW = """\
[[spawner]]
trait = "SlaveMinerParent"
field = "Actors"
type_key = "Enslaves"
count_key = "SlavesNumber"
"""

_SLAVE_LISTS = 'actor_lists = ["InfantryTypes", "VehicleTypes"]\ndamage_warheads = ["SpreadDamage"]\n'


def test_a_row_naming_its_own_keys_writes_the_slaves() -> None:
    """A row that names Enslaves and SlavesNumber writes the slave miner's load like a launcher's does."""
    actor_tree, _, summary = _import_with(_SLAVE_LISTS + _SLAVE_ROW, SLAVE_RULES, SLAVE_INDEX)
    assert actor_tree["tminer"]["SlaveMinerParent"] == {"Actors": "tslave, tslave, tslave"}
    assert summary.spawners == 1


@pytest.mark.parametrize(
    ("rules", "kept"),
    [
        (
            SLAVE_RULES.replace("SlavesNumber=3\n", "SlavesNumber=0\n"),
            "[TMINER] SlavesNumber=0: a spawner must carry at least one",
        ),
        (
            SLAVE_RULES.replace("Enslaves=TSLAVE\n", "Enslaves=TNONE\n"),
            "[TMINER] Enslaves=TNONE: no actor of that name",
        ),
    ],
)
def test_a_slave_row_whose_keys_read_badly_keeps_its_trait_empty(rules: str, kept: str) -> None:
    """Each of the row's two keys read badly on its own leaves Actors unwritten and names the key."""
    actor_tree, _, summary = _import_with(_SLAVE_LISTS + _SLAVE_ROW, rules, SLAVE_INDEX)
    assert "tminer" not in actor_tree
    assert kept in summary.kept


def test_a_slave_row_reads_only_its_own_keys() -> None:
    """A row that names Enslaves and SlavesNumber ignores a section that only names Spawns."""
    rules = SLAVE_RULES.replace("Enslaves=", "Spawns=").replace("SlavesNumber=", "SpawnsNumber=")
    actor_tree, _, summary = _import_with(_SLAVE_LISTS + _SLAVE_ROW, rules, SLAVE_INDEX)
    assert "tminer" not in actor_tree
    assert summary.spawners == 0


@pytest.mark.parametrize(
    ("toml", "message"),
    [
        (_SLAVE_LISTS + _SLAVE_ROW.replace('type_key = "Enslaves"\n', 'type_key = ""\n'), "type_key"),
        (_SLAVE_LISTS + _SLAVE_ROW.replace('count_key = "SlavesNumber"\n', "count_key = 3\n"), "count_key"),
    ],
)
def test_the_spawner_rows_two_keys_are_parsed_strictly(toml: str, message: str) -> None:
    """A row's type_key and count_key are read as strictly as its other keys."""
    with pytest.raises(r.RulesImportError, match=message):
        r.load_mapping(toml)


# Missiles


def test_a_missile_takes_its_flight_values() -> None:
    """[General]'s <prefix>Type names the missile's type; its actor takes every flight row of that prefix."""
    actor_tree, _, summary = _import_missile_rules()
    assert actor_tree["trocket"] == {
        "Health": {"HP": "40"},
        "BallisticMissile": {
            "RestTicks": "12",
            "TiltTicks": "30",
            "InitialPitch": "64",
            "LaunchPitch": "96",
            "Acceleration": "20",
            "Speed": "408",
        },
    }  # fmt: skip
    assert summary.missiles == 1
    assert [line for line in summary.kept if "trocket" in line] == []


@pytest.mark.parametrize(
    ("key", "field"),
    [
        ("V3RocketPauseFrames", "RestTicks"),
        ("V3RocketTiltFrames", "TiltTicks"),
        ("V3RocketPitchInitial", "InitialPitch"),
        ("V3RocketPitchFinal", "LaunchPitch"),
        ("V3RocketAcceleration", "Acceleration"),
    ],
)
def test_a_missile_without_one_of_its_flight_keys_keeps_our_value(key: str, field: str) -> None:
    """The import says so, as of every key of [General] that a row reads."""
    without = "".join(line for line in MISSILE_RULES.splitlines(True) if not line.startswith(f"{key}="))
    actor_tree, _, summary = _import_missile_rules(without)
    assert len(actor_tree["trocket"]["BallisticMissile"]) == 5
    assert field not in actor_tree["trocket"]["BallisticMissile"]
    assert [line for line in summary.kept if "trocket" in line] == [
        f"[General] {key}: missing, so trocket keeps its hand-written {field}"
    ]


def test_a_missile_whose_type_is_missing_is_reported() -> None:
    """The table's later missiles have no type in [General], so the import says so and loads no flight."""
    _, _, summary = _import_missile_rules()
    assert "[General] DMislType: missing" in summary.kept
    assert "[General] CMislType: missing" in summary.kept
    assert summary.unmatched_weapons == 8, (
        "the later missiles' two weapons each, the dominator's blast, the storm's bolt and Ivan's two bombs"
    )


def test_a_missile_actor_without_the_flight_trait_still_counts_as_one_missile() -> None:
    """The flight rows go only into traits the missile already has, but it is still one loaded missile."""
    index = _missile_index(actors={**MISSILE_ACTORS, "trocket": _node(Health=_node())})
    actor_tree, _, summary = _import_missile_rules(MISSILE_RULES, index)
    assert actor_tree["trocket"] == {"Health": {"HP": "40"}}
    assert summary.missiles == 1


def test_a_missile_type_with_no_actor_counts_one_more_unmatched_type() -> None:
    """A missile whose type names no actor is an unmatched type, like any other listed INI type."""
    rules = MISSILE_RULES.replace("V3RocketType=TROCKET\n", "V3RocketType=TNONE\n")
    _, _, one = _import_missile_rules(rules)
    _, _, none = _import_missile_rules()
    assert one.unmatched_types == none.unmatched_types + 1


# Missile weapons

_TWH_VERSES = {
    "None": "10", "Flak": "20", "Plate": "30", "Light": "40", "Medium": "50", "Heavy": "60",
    "Wood": "70", "Steel": "80", "Concrete": "90", "Drone": "100", "Rocket": "5",
}  # fmt: skip

_TEWH_VERSES = {
    "None": "15", "Flak": "25", "Plate": "35", "Light": "45", "Medium": "55", "Heavy": "65",
    "Wood": "75", "Steel": "85", "Concrete": "95", "Drone": "100", "Rocket": "10",
}  # fmt: skip


def test_a_missile_weapon_takes_its_launcher_section_and_its_warhead() -> None:
    """The weapon takes every row of its launcher's INI section, and the damage and Verses named for it."""
    _, weapon_tree, summary = _import_missile_rules()
    assert weapon_tree["V3Rocket"] == {
        "ReloadDelay": "300",
        "Range": "20c0",
        "MinRange": "4c512",
        "Warhead@1Dam": ("SpreadDamage", {"Damage": "260", "Versus": _TWH_VERSES, **NO_SPREAD}),
    }  # fmt: skip
    assert weapon_tree["V3RocketE"] == {
        "ReloadDelay": "300",
        "Range": "20c0",
        "MinRange": "4c512",
        "Warhead@1Dam": ("SpreadDamage", {"Damage": "330", "Versus": _TEWH_VERSES, **NO_SPREAD}),
    }  # fmt: skip
    assert summary.weapons == 2


def test_a_missile_whose_launcher_section_is_missing_keeps_range_and_reload() -> None:
    """Without the launcher's INI section there is no ROF, Range or MinimumRange to read."""
    rules = _without_section(MISSILE_RULES, "V3Launcher")
    _, weapon_tree, summary = _import_missile_rules(rules)
    assert set(weapon_tree["V3Rocket"]) == {"Warhead@1Dam"}
    assert set(weapon_tree["V3RocketE"]) == {"Warhead@1Dam"}
    assert weapon_tree["V3Rocket"]["Warhead@1Dam"][1]["Damage"] == "260"
    assert weapon_tree["V3RocketE"]["Warhead@1Dam"][1]["Damage"] == "330"
    assert any("[V3Launcher]: missing, so V3Rocket keeps its range and reload" in e for e in summary.kept)
    assert any("so V3RocketE keeps its range and reload" in entry for entry in summary.kept)


def test_a_missile_without_combat_damage_keeps_the_versus() -> None:
    """The Verses come from the warhead [CombatDamage] names. Without it the hand-written Versus stays, and
    the import says so."""
    rules = _without_section(MISSILE_RULES, "CombatDamage")
    _, weapon_tree, summary = _import_missile_rules(rules)
    assert weapon_tree["V3Rocket"]["Warhead@1Dam"][1] == {"Damage": "260"}
    assert weapon_tree["V3RocketE"]["Warhead@1Dam"][1] == {"Damage": "330"}
    assert [entry for entry in summary.kept if "V3" in entry] == [
        "V3Rocket: the files name no warhead, so it keeps its hand-written blast",
        "V3RocketE: the files name no warhead, so it keeps its hand-written blast",
    ]
    # The sections of high bridges (D-415), the reveal's camera, the bonuses of the tank bunker and of
    # garrisons and Ivan's bomb read [CombatDamage] too, and report its absence for their own traits.
    combat_damage = [entry for entry in summary.kept if "CombatDamage" in entry]
    missing = "[CombatDamage]: missing, so "
    assert combat_damage == [
        missing + "camera.psychicreveal's RevealsShroud keeps its hand-written Range",
        *(
            missing + f"{section}'s Health keeps its hand-written HP"
            for section in ("bridge1", "bridge2", "bridgb1", "bridgb2")
        ),
        missing + "every FirepowerMultiplier@bunkered keeps its hand-written Modifier",
        missing + "every ReloadDelayMultiplier@bunkered keeps its hand-written Modifier",
        missing + "every FirepowerMultiplier@garrisoned keeps its hand-written Modifier",
        missing + "every ReloadDelayMultiplier@garrisoned keeps its hand-written Modifier",
        missing + "every Garrisoner keeps its hand-written Reach",
        missing + "every RangeMultiplier@bunkered keeps its hand-written Modifier",
        missing + "IvanBomber keeps its hand-written damage and Versus",
        missing + "IvanBomberE keeps its hand-written damage and Versus",
    ]


def test_a_missile_weapon_with_two_damage_warheads_takes_no_damage() -> None:
    """A weapon whose index node has two damage warheads keeps its hand-written damage."""
    weapons = {
        "V3Rocket": _node(
            **{
                "Warhead@a": _node("SpreadDamage", Damage=_node("50")),
                "Warhead@b": _node("TargetDamage", Damage=_node("25")),
            }
        ),
        "V3RocketE": MISSILE_WEAPONS["V3RocketE"],
    }
    _, weapon_tree, summary = _import_missile_rules(MISSILE_RULES, _missile_index(weapons=weapons))
    assert weapon_tree["V3Rocket"] == {"ReloadDelay": "300", "Range": "20c0", "MinRange": "4c512"}
    assert summary.without_one_damage_warhead == 1


def test_rules_without_general_keep_the_missiles_hand_written() -> None:
    """With no [General] there is neither a missile type nor a damage, so no missile row writes anything."""
    rules = _without_section(MISSILE_RULES, "General")
    actor_tree, weapon_tree, summary = _import_missile_rules(rules)
    assert "[General]: missing, so the missiles keep their hand-written values" in summary.kept
    assert actor_tree["trocket"]["BallisticMissile"] == {"Speed": "408"}, (
        "the missile's own section still sets it"
    )
    assert "V3Rocket" not in weapon_tree and "V3RocketE" not in weapon_tree


# Air strikes and ammo


def test_an_airstrike_soldier_writes_its_team_and_the_plane_its_ammo() -> None:
    """AirstrikeTeam* sets the squad, and its type's name is written in lower case as the actor name."""
    actor_tree, _, _ = _import_missile_rules()
    assert actor_tree["tboris"] == {
        "AirstrikeOnAttack": {"SquadSize": "3", "UnitType": "tplane", "RechargeTicks": "900"},
        "AirstrikeOnAttack@elite": {"SquadSize": "5", "UnitType": "tplane", "RechargeTicks": "600"},
    }  # fmt: skip
    assert actor_tree["tplane"] == {"AmmoPool": {"Ammo": "3"}}


def test_minimum_range_is_written_into_every_weapon() -> None:
    """MinimumRange is a weapon row, so it reaches every INI weapon section that has one."""
    rules = RULES.replace("ROF=17\nRange=3.25", "ROF=17\nRange=3.25\nMinimumRange=1")
    _, weapon_tree, _ = _import(rules)
    assert weapon_tree["TGUN"]["MinRange"] == "1c0"


# The spawner, missile and flight tables of the mapping

_SPAWNER_ROW = '[[spawner]]\ntrait = "MissileSpawnerParent"\nfield = "Actors"\n'

_MISSILE_ROW = """\
[[missile]]
prefix = "TMISS"
warhead_prefix = "TMW"
launcher_weapon = "TML"
weapon = "TMISL"
elite_weapon = "TMISE"
"""

_FLIGHT_ROW = """\
[[missile_flight]]
ini = "PauseFrames"
trait = "BallisticMissile"
field = "RestTicks"
conversion = "frames"
"""


@pytest.mark.parametrize(
    ("toml", "message"),
    [
        (_LISTS + _SPAWNER_ROW.replace('field = "Actors"\n', ""), "field"),
        (_LISTS + _MISSILE_ROW.replace("elite_weapon = ", "wrong = "), "elite_weapon"),
        (_LISTS + _MISSILE_ROW.replace('prefix = "TMISS"', 'prefix = ""'), "prefix"),
        (_LISTS + _FLIGHT_ROW + 'why = "x"\n', "why"),
    ],
)
def test_the_spawner_and_missile_tables_are_parsed_strictly(toml: str, message: str) -> None:
    """Every key of the three new tables is checked as strictly as the existing rows."""
    with pytest.raises(r.RulesImportError, match=message):
        r.load_mapping(toml)


def test_a_spawner_limited_to_another_list_writes_nothing() -> None:
    """A spawner row's lists limit it to the types found first in those lists, as an actor row's do."""
    lists = 'actor_lists = ["InfantryTypes", "VehicleTypes"]\ndamage_warheads = ["SpreadDamage"]\n'
    row = _SPAWNER_ROW.replace('field = "Actors"\n', 'field = "Actors"\nlists = ["InfantryTypes"]\n')
    _, _, every_list = _import_with(lists + _SPAWNER_ROW, MISSILE_RULES, _missile_index())
    assert every_list.spawners == 1, "without the limit, the vehicle launcher's load is written"
    actor_tree, _, summary = _import_with(lists + row, MISSILE_RULES, _missile_index())
    assert "tlauncher" not in actor_tree
    assert summary.spawners == 0


# What the command line reports of spawners and missiles


def test_main_reports_the_spawners_and_missiles_it_loaded(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The command line reports both counts on a line of their own."""
    rules = tmp_path / "rulesmd.ini"
    rules.write_bytes(MISSILE_RULES.encode("cp1252"))
    index = tmp_path / "index.json"
    index.write_text(_missile_index(), encoding="utf-8")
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
    assert (
        "1 spawners' loads, 1 missiles' flights and 0 gattlings' stages"
        in capsys.readouterr().out.splitlines()
    )


# A leap's speed, what a flag takes away and the erase rate

FIELD_LISTS = 'actor_lists = ["UnitTypes"]\ndamage_warheads = ["SpreadDamage", "TargetDamage"]\n'

FIELD_RULES = """\
[UnitTypes]
1=TLEAPER
2=TNOWEAPON
3=TNOKEY
4=TNOLEAP
5=TDRONEPROOF
6=TWARPED
7=TFLAGTRUE
8=TUNREADABLE

[TLEAPER]
Primary=TJUMP

[TNOWEAPON]
Speed=9

[TNOKEY]
Primary=TGUN

[TNOLEAP]
Primary=TJUMP

[TDRONEPROOF]
Parasiteable=no

[TWARPED]
Parasiteable=yes
Warpable=no

[TFLAGTRUE]
Parasiteable=yes

[TUNREADABLE]
Parasiteable=maybe

[TJUMP]
Speed=64

[TGUN]
Damage=10
Warhead=TWARHEAD

[TBEAM]
Damage=5
Warhead=TTEMPORAL
"""

FIELD_INDEX = json.dumps(
    {
        "actors": {
            "tleaper": _node(AttackLeap=_node(Speed=_node("100"))),
            "tnoweapon": _node(AttackLeap=_node()),
            "tnokey": _node(AttackLeap=_node(Speed=_node("64"))),
            "tnoleap": _node(Infestable=_node()),
            "tdroneproof": _node(Infestable=_node()),
            "twarped": _node(Erasable=_node(), **{"Targetable@erasable": _node()}),
            "tflagtrue": _node(Infestable=_node()),
            "tunreadable": _node(Infestable=_node()),
        },
        "weapons": {
            "TBEAM": _node(
                **{
                    "Warhead@1Beam": _node("Temporal", ErasePerTick=_node("0")),
                    "Warhead@2Eff": _node("CreateEffect"),
                }
            ),
        },
    }
)

_LEAP_ROW = (
    'ini = "Speed"\nweapon = "Primary"\ntrait = "AttackLeap"\nfield = "Speed"\nconversion = "leptons"\n'
)
_INFEST_ROW = (
    '[[removal]]\nini = "Parasiteable"\ntraits = ["Infestable", "Targetable@infestable"]\n'
    'lists = ["UnitTypes"]\n'
)
_WARP_ROW = (
    '[[removal]]\nini = "Warpable"\ntraits = ["Erasable", "Targetable@erasable"]\nlists = ["UnitTypes"]\n'
)
_BEAM_ROW = (
    '[[warhead_field]]\nini = "Damage"\nwarhead = "Temporal"\n'
    'field = "ErasePerTick"\nconversion = "integer"\n'
)


def test_a_leaping_unit_takes_its_speed_from_the_weapon_it_names() -> None:
    """Only TLEAPER writes: TNOWEAPON names no weapon, TNOKEY's weapon has no Speed and TNOLEAP can't leap."""
    actor_tree, _, summary = _import_with(
        FIELD_LISTS + "[[actor_weapon]]\n" + _LEAP_ROW, FIELD_RULES, FIELD_INDEX
    )
    assert actor_tree == {"tleaper": {"AttackLeap": {"Speed": "256"}}}
    assert (summary.values, summary.changed, summary.kept) == (1, 1, [])


def test_a_cleared_flag_removes_the_traits_of_its_row_the_actor_has() -> None:
    """TDRONEPROOF has no Targetable@infestable; TWARPED's Parasiteable is set and its Warpable clear."""
    actor_tree, _, summary = _import_with(FIELD_LISTS + _INFEST_ROW + _WARP_ROW, FIELD_RULES, FIELD_INDEX)
    assert actor_tree == {
        "tdroneproof": {"-Infestable": None},
        "twarped": {"-Erasable": None, "-Targetable@erasable": None},
    }
    assert (summary.values, summary.changed) == (3, 3)


def test_a_removal_is_not_limited_to_its_lists() -> None:
    """The lists say whose types have the ability by default; a flag takes it from a type of any list."""
    lists = FIELD_LISTS.replace('["UnitTypes"]', '["UnitTypes", "OtherTypes"]', 1)
    row = _INFEST_ROW.replace('["UnitTypes"]', '["OtherTypes"]')
    actor_tree, _, _ = _import_with(lists + row, FIELD_RULES, FIELD_INDEX)
    assert actor_tree == {"tdroneproof": {"-Infestable": None}}


@pytest.mark.parametrize(
    ("text", "removes_if", "removes"),
    [
        pytest.param("no", False, True, id="cleared-ability"),
        pytest.param("yes", False, False, id="kept-ability"),
        pytest.param(None, False, False, id="ability-left-out"),
        pytest.param("maybe", False, False, id="unreadable-ability"),
        pytest.param("yes", True, True, id="set-immunity"),
        pytest.param("no", True, False, id="cleared-immunity"),
        pytest.param(None, True, False, id="immunity-left-out"),
    ],
)
def test_a_flag_removes_what_its_row_says(text: str | None, removes_if: bool, removes: bool) -> None:
    """A flag left out, or that isn't a boolean, leaves the ability as the type has it."""
    row = r.RemovalRow("Flag", ("Ability",), ("UnitTypes",), removes_if)
    flag = None if text is None else ini.IniValue(text, 1)
    assert row.removes(flag) is removes


def test_a_removal_is_written_as_the_engine_reads_one() -> None:
    """A removal is the trait's key after a dash, with no value."""
    actors, weapons = r.index_from_json(FIELD_INDEX)
    actor_tree, _, _ = r.import_rules(
        ini.parse_ini(FIELD_RULES, "rulesmd.ini"),
        r.load_mapping(FIELD_LISTS + _INFEST_ROW),
        actors,
        weapons,
        frozenset(),
    )
    assert "\ntdroneproof:\n\t-Infestable:\n" in r.render(actor_tree)


def test_a_set_missing_or_unreadable_flag_removes_nothing() -> None:
    """The original reads these flags as true unless they say otherwise (TFLAGTRUE, TNOLEAP, TUNREADABLE)."""
    actor_tree, _, _ = _import_with(FIELD_LISTS + _INFEST_ROW, FIELD_RULES, FIELD_INDEX)
    assert set(actor_tree) == {"tdroneproof"}


def test_a_temporal_warhead_takes_the_weapons_damage_as_its_erase_rate() -> None:
    """The row writes the warheads of its type only, repeating the type, and the weapon isn't reported as
    lacking a damage warhead."""
    _, weapon_tree, summary = _import_with(FIELD_LISTS + _BEAM_ROW, FIELD_RULES, FIELD_INDEX)
    assert weapon_tree == {"TBEAM": {"Warhead@1Beam": ("Temporal", {"ErasePerTick": "5"})}}
    assert (summary.values, summary.without_one_damage_warhead) == (1, 0)


# Which keys the import used: what the faithfulness harness sets against the sections (m5-skirmish.md)


def _used(summary: r.ImportSummary, section: str) -> set[str]:
    """The keys of one section that the import took into account."""
    return {key for name, key in summary.used if name == section.casefold()}


def test_a_row_uses_a_key_only_where_our_rules_have_its_trait() -> None:
    """TCRAWLER has no RevealsShroud, so its Sight goes unread. TPET's Speed is reported, so it is used."""
    rules = RULES.replace("[TCRAWLER]\n", "[TCRAWLER]\nSight=5\n")
    _, _, summary = _import(rules)
    assert _used(summary, "TINFANTRY") == {"strength", "cost", "sight", "speed", "armor"}
    assert _used(summary, "TPET") == {"strength", "speed"}
    assert _used(summary, "TCRAWLER") == {"strength", "speed", "rot", "armor"}


def test_a_section_that_is_no_actor_of_ours_is_not_used() -> None:
    _, _, summary = _import(RULES + "\n[TGONE]\nStrength=5\n")
    assert _used(summary, "TGONE") == set()


def test_a_weapon_uses_its_warhead_only_with_one_damage_warhead_of_ours() -> None:
    """TPair has two, so its damage and its warhead stay ours, and nothing of either is used."""
    _, _, summary = _import()
    assert {"damage", "rof", "range", "warhead"} <= _used(summary, "TGUN")
    assert "verses" in _used(summary, "TWARHEAD")
    assert _used(summary, "TPair").isdisjoint({"damage", "warhead"})


def test_a_warhead_without_a_section_is_used_and_reported() -> None:
    """Its weapon's damage is imported all the same, against every armour alike."""
    _, weapon_tree, summary = _import()
    assert weapon_tree["TMend"]["Warhead"] == ("TargetDamage", {"Damage": "-40"})
    assert "warhead" in _used(summary, "TMend")
    assert "[Nowhere]: missing, so TMend keeps its hand-written Versus" in summary.kept
    assert not any("so TGUN keeps" in entry for entry in summary.kept)


def test_a_removal_flag_is_used_where_it_changes_or_confirms_what_our_actor_has() -> None:
    """TWARPED's section keeps an ability that our actor lacks, which the import can't give it."""
    _, _, summary = _import_with(FIELD_LISTS + _INFEST_ROW + _WARP_ROW, FIELD_RULES, FIELD_INDEX)
    assert _used(summary, "TDRONEPROOF") == {"parasiteable"}
    assert _used(summary, "TFLAGTRUE") == {"parasiteable"}
    assert _used(summary, "TWARPED") == {"warpable"}


def test_a_building_uses_its_power_only_with_a_trait_for_it() -> None:
    """TBEACON has no trait of the row's types; two powers, or one without a section, are reported."""
    _, _, summary = _import_with(_TABLE_LISTS + _GOOD_POWER_ROW)
    assert _used(summary, "TSILO") == {"superweapon"}
    assert _used(summary, "TRechargePower") == {"rechargetime"}
    assert _used(summary, "TBEACON") == set()
    assert _used(summary, "TSECOND") == {"superweapon", "superweapon2"}
    assert _used(summary, "TMISSING") == {"superweapon"}


def test_a_second_power_without_a_first_is_not_used() -> None:
    """The import finds a building's power by its first key, so it never reads a second one alone."""
    rules = TABLE_RULES.replace("[TSILO]\nSuperWeapon=", "[TSILO]\nSuperWeapon2=")
    _, _, summary = _import_with(_TABLE_LISTS + _GOOD_POWER_ROW, rules)
    assert _used(summary, "TSILO") == set()


def test_a_factory_plants_flag_and_discount_are_used() -> None:
    """A type that says it is no plant is taken at its word, and its discount is left alone."""
    _, _, summary = _import_with(_TABLE_LISTS + _GOOD_BONUS_ROW)
    assert _used(summary, "TPLANT") == {"factoryplant", "unitscostbonus"}
    assert _used(summary, "TREFINERY") == {"factoryplant"}


def test_a_spawner_uses_both_its_keys_or_neither() -> None:
    """One of the two keys alone says nothing, and neither does anything to an actor that spawns nothing."""
    keys = {"spawns", "spawnsnumber"}
    _, _, both = _import_missile_rules()
    assert keys <= _used(both, "TLAUNCHER")
    _, _, one = _import_missile_rules(MISSILE_RULES.replace("SpawnsNumber=4\n", ""))
    assert _used(one, "TLAUNCHER").isdisjoint(keys)
    index = _missile_index(actors={**MISSILE_ACTORS, "tlauncher": _node(Health=_node())})
    _, _, no_trait = _import_missile_rules(MISSILE_RULES, index)
    assert _used(no_trait, "TLAUNCHER").isdisjoint(keys)


def test_an_aircraft_turns_at_its_rot_and_a_jumpjet_keeps_its_rate() -> None:
    """A jumpjet's turn rate is a key of its own, so its ROT says nothing of how it flies (D-134)."""
    rules = "[InfantryTypes]\n1=THOPPER\n[AircraftTypes]\n1=TPLANE\n[THOPPER]\nROT=4\n[TPLANE]\nROT=3\n"
    actors = {
        "thopper": _node(Aircraft=_node(TurnSpeed=_node("20"))),
        "tplane": _node(Aircraft=_node(TurnSpeed=_node("20"))),
    }
    actor_tree, _, summary = _import(rules, _index(actors=actors))
    assert actor_tree == {"tplane": {"Aircraft": {"TurnSpeed": "12"}}}
    assert _used(summary, "THOPPER") == set()
