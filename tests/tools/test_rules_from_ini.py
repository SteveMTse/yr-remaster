"""Tests for tools/import/rules_from_ini.py, on small rules and indexes of our own."""

from __future__ import annotations

import json
import pathlib
import subprocess
import sys
from typing import Any

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import ini
import miniyaml
import rules_from_ini as r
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
                Mobile=_node(Speed=_node("45")),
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
    assert MAPPING.damage_warheads == ("SpreadDamage", "TargetDamage")
    assert r.Row("Strength", "HP", "integer", "Health") in MAPPING.actor_rows
    assert r.Row("Speed", "Speed", "speed", "Aircraft", ("AircraftTypes",)) in MAPPING.actor_rows
    assert (
        r.Row("Occupier", "CargoType", "occupier_cargo", "Passenger", ("InfantryTypes",))
        in MAPPING.actor_rows
    )
    assert (
        r.Row("OmniCrushResistant", "CrushClasses", "omni_crush_classes", "Crushable", ("VehicleTypes",))
        in MAPPING.actor_rows
    )
    assert (
        r.Row("Passengers", "MaxWeight", "integer", "Cargo", ("VehicleTypes", "AircraftTypes"))
        in MAPPING.actor_rows
    )
    assert (
        r.Row("MaxNumberOccupants", "MaxWeight", "integer", "Cargo", ("BuildingTypes",)) in MAPPING.actor_rows
    )
    assert r.Row("Size", "Weight", "integer", "Passenger") in MAPPING.actor_rows
    assert (
        r.Row("Adjacent", "Adjacent", "integer", "RequiresBuildableArea", ("BuildingTypes",))
        in MAPPING.actor_rows
    )
    assert MAPPING.weapon_rows[0] == r.Row("ROF", "ReloadDelay", "frames")
    assert r.Row("Burst", "Burst", "integer") in MAPPING.weapon_rows
    assert MAPPING.damage_warhead_rows == (r.Row("Damage", "Damage", "integer"),)
    powers = (
        "NukePower",
        "ParatroopersPower",
        "ChronoshiftPower",
        "GrantExternalConditionPower",
        "WeatherControlSupportPower",
        "AirstrikePower",
    )
    assert MAPPING.power_rows == (
        r.PowerRow("RechargeTime", "ChargeInterval", "minutes", "BuildingTypes", powers),
    )
    assert MAPPING.bonus_rows == (
        r.BonusRow(
            "UnitsCostBonus",
            "VehicleTypes",
            "ProductionCostMultiplier@industrialplant",
            "Multiplier",
            "percent",
        ),
    )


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
        (_LISTS + "[[actor]]\n" + _GOOD_ROW + 'trait = "T"\nlists = "InfantryTypes"\n', "lists must be"),
        (
            _LISTS + "[[actor]]\n" + _GOOD_ROW + 'trait = "T"\nlists = ["InfantryTypes", " "]\n',
            "lists must be",
        ),
        (
            _LISTS + "[[actor]]\n" + _GOOD_ROW + 'trait = "T"\nlists = ["VehicleTypes"]\n',
            r"^mapping: actor row 1: list 'VehicleTypes' is not in actor_lists$",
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
    assert command[-2:] == ["yr", "--rules-json"]
    assert kwargs["capture_output"] is True
    assert kwargs["text"] is True
    assert "MOD_SEARCH_PATHS" in kwargs["env"]


def test_load_index_reports_a_failed_run() -> None:
    run = FakeRun(subprocess.CompletedProcess([], 3, "", "first\nSome error\n\n"))
    with pytest.raises(r.RulesImportError, match=r"3.*Some error"):
        r.load_index(ROOT, mod="yr", dotnet="dn", run=run)
    run = FakeRun(subprocess.CompletedProcess([], 1, "out line\n", ""))
    with pytest.raises(r.RulesImportError, match="out line"):
        r.load_index(ROOT, mod="yr", dotnet="dn", run=run)


def test_load_index_reports_a_missing_dotnet() -> None:
    with pytest.raises(r.RulesImportError, match="cannot run dn"):
        r.load_index(ROOT, mod="yr", dotnet="dn", run=FakeRun(FileNotFoundError("dn")))


# Import


def test_actor_fields_are_written_only_into_traits_the_actor_has() -> None:
    actor_tree, _, _ = _import()
    assert actor_tree["tinfantry"] == {
        "Health": {"HP": "123"},
        "Valued": {"Cost": "210"},
        "RevealsShroud": {"Range": "6c0"},
        "Mobile": {"Speed": "45"},
        "Armor": {"Type": "Flak"},
    }
    assert actor_tree["tcrawler"] == {
        "Health": {"HP": "432"},
        "Mobile": {"Speed": "105", "TurnSpeed": "24"},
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


def test_weapons() -> None:
    _, weapon_tree, summary = _import()
    assert weapon_tree["TGUN"] == {
        "ReloadDelay": "17",
        "Range": "3c256",
        "Warhead@1Dam": (
            "SpreadDamage",
            {
            "Damage": "27",
            "Versus": {
                "None": "100", "Flak": "85", "Plate": "65", "Light": "45", "Medium": "30", "Heavy": "20",
                "Wood": "70", "Steel": "55", "Concrete": "35", "Drone": "100", "Rocket": "90",
            },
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
    # TGUN: ReloadDelay (unchanged), Range, Damage, 11 Versus (Heavy unchanged).
    # TMend: ReloadDelay and Damage. TPair: ReloadDelay.
    assert summary.values == 5 + 1 + 5 + 14 + 2 + 1
    assert summary.changed == 1 + 0 + 4 + 12 + 2 + 1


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
    assert out[0] == "3 actors and 3 weapons: 28 values, 20 differ from the hand-written rules"
    assert out[2] == f"wrote {rules_out} and {weapons_out}"
    assert "kept hand-written: [TPET] Speed=x: not an integer: 'x'" in out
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
    assert capsys.readouterr().out.splitlines()[2].startswith("would write ")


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
    assert summary.values == 28


def test_main_runs_the_engine_for_the_index(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    calls: list[dict[str, str]] = []

    def load_index(
        repo_root: pathlib.Path, *, mod: str, dotnet: str
    ) -> tuple[dict[str, miniyaml.Node], dict[str, miniyaml.Node]]:
        calls.append({"root": str(repo_root), "mod": mod, "dotnet": dotnet})
        return r.index_from_json(_index())

    monkeypatch.setattr(r, "load_index", load_index)
    rules = tmp_path / "rulesmd.ini"
    rules.write_bytes(RULES.encode("cp1252"))
    code = r.main(
        [
            "--rules", str(rules), "--art", str(_art_file(tmp_path)), "--csf", str(_csf_file(tmp_path)),
            "--mod", "m", "--dotnet", "dn", "--dry-run",
            "--rules-output", str(tmp_path / "a.yaml"), "--weapons-output", str(tmp_path / "b.yaml"),
        ]
    )  # fmt: skip
    assert code == 0
    assert calls == [{"root": str(r.REPO_ROOT), "mod": "m", "dotnet": "dn"}]
    assert capsys.readouterr().out.startswith("3 actors and 3 weapons: ")


def test_rows_limited_to_lists_skip_types_from_other_lists() -> None:
    rules = "[InfantryTypes]\n1=THOPPER\n[AircraftTypes]\n1=TPLANE\n[THOPPER]\nSpeed=4\n[TPLANE]\nSpeed=9\n"
    index = _index(
        actors={
            "thopper": _node(Aircraft=_node(Speed=_node("140"))),
            "tplane": _node(Aircraft=_node(Speed=_node("100"))),
        }
    )
    actor_tree, _, summary = _import(rules, index)
    assert actor_tree == {"tplane": {"Aircraft": {"Speed": "135"}}}
    assert summary.actors == 2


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
UnitsCostBonus=0.75

[TDock]
FactoryPlant=YES
UnitsCostBonus=0.75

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
    "tguard": _node(**{"TMultiplier@plant": _node(Multiplier=_node("100"))}),
    "tkiller": _node(Barracks=_node(Range=_node("3"))),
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

_GOOD_BONUS_ROW = """\
[[cost_bonus]]
ini = "UnitsCostBonus"
list = "UnitTypes"
trait = "TMultiplier@plant"
field = "Multiplier"
conversion = "percent"
"""


def _import_with(
    mapping_toml: str, rules: str = TABLE_RULES, index: str | None = None
) -> tuple[dict[str, Any], dict[str, Any], r.ImportSummary]:
    """Import `rules` with a mapping read from TOML text and return the plain trees and summary."""
    actors, weapons = r.index_from_json(index or TABLE_INDEX)
    actor_tree, weapon_tree, summary = r.import_rules(
        ini.parse_ini(rules, "rulesmd.ini"), r.load_mapping(mapping_toml), actors, weapons, frozenset()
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


def test_a_building_two_rows_write_counts_once() -> None:
    """A second row writing into the same buildings adds no power times to the count."""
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
    assert actor_tree == {"tguard": {"TMultiplier@plant": {"Multiplier": "75"}}}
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
    rules = TABLE_RULES.replace("UnitsCostBonus=0.75", "UnitsCostBonus=1")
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
    rules = TABLE_RULES.replace("UnitsCostBonus=0.75", "UnitsCostBonus=1")
    actor_tree, _, summary = _import_with(_TABLE_LISTS + _GOOD_BONUS_ROW, rules)
    assert actor_tree == {}
    assert summary.discounted == 0


def test_two_plants_that_agree_write_once() -> None:
    """Two plants with the same bonus write their one value once."""
    _, _, summary = _import_with(_TABLE_LISTS + _GOOD_BONUS_ROW)
    assert summary.values == 1, "TPLANT and TDock both discount by 0.75"


def test_two_plants_that_disagree_are_an_error() -> None:
    """A plant without the bonus key is 100, so it disagrees with a plant at 0.75."""
    rules = TABLE_RULES.replace(
        "[TDock]\nFactoryPlant=YES\nUnitsCostBonus=0.75", "[TDock]\nFactoryPlant=YES\n"
    )
    with pytest.raises(
        r.RulesImportError, match=r"factory plants TPLANT, TDock discount UnitTypes differently"
    ):
        _import_with(_TABLE_LISTS + _GOOD_BONUS_ROW, rules)


def test_the_disagreeing_plants_are_named_in_ini_order() -> None:
    """The error names the plant types in INI order, not in list or index order."""
    rules = TABLE_RULES.replace("1=TPLANT\n2=TDock", "1=TDock\n2=TPLANT").replace(
        "[TDock]\nFactoryPlant=YES\nUnitsCostBonus=0.75", "[TDock]\nFactoryPlant=YES\n"
    )
    with pytest.raises(r.RulesImportError, match=r"factory plants TDock, TPLANT discount"):
        _import_with(_TABLE_LISTS + _GOOD_BONUS_ROW, rules)


def test_a_plant_with_factoryplant_no_is_not_a_plant() -> None:
    """TREFINERY's FactoryPlant=no keeps its own bonus out of the comparison; =1 makes it a plant."""
    _, _, summary = _import_with(_TABLE_LISTS + _GOOD_BONUS_ROW)
    assert summary.discounted == 1, "TPLANT and TDock agree on 0.75 although TREFINERY has 0.25"
    rules = TABLE_RULES.replace("FactoryPlant=no", "FactoryPlant=1")
    with pytest.raises(r.RulesImportError, match=r"factory plants TPLANT, TDock, TREFINERY discount"):
        _import_with(_TABLE_LISTS + _GOOD_BONUS_ROW, rules)


def test_a_plant_whose_bonus_fails_to_convert_counts_as_one_hundred() -> None:
    """A plant whose bonus does not convert counts as 100 and so disagrees with a plant at 75."""
    rules = TABLE_RULES.replace(
        "[TPLANT]\nFactoryPlant=yes\nUnitsCostBonus=0.75", "[TPLANT]\nFactoryPlant=yes\nUnitsCostBonus=x"
    )
    with pytest.raises(r.RulesImportError, match=r"factory plants TPLANT, TDock discount"):
        _import_with(_TABLE_LISTS + _GOOD_BONUS_ROW, rules)


def test_a_plant_whose_bonus_fails_to_convert_is_kept() -> None:
    """A plant whose bonus does not convert is kept; two of them agree on 100 and write nothing."""
    rules = TABLE_RULES.replace("UnitsCostBonus=0.75", "UnitsCostBonus=x")
    actor_tree, _, summary = _import_with(_TABLE_LISTS + _GOOD_BONUS_ROW, rules)
    assert actor_tree == {}
    assert any(entry.startswith("[TPLANT] UnitsCostBonus=x: ") for entry in summary.kept)
    assert any(entry.startswith("[TDock] UnitsCostBonus=x: ") for entry in summary.kept)
    assert summary.discounted == 0


# Buildings' sizes

_ART = "[TPLANTART]\nFoundation=3x2\n"


def _footprints(rules: str, art: str, actors: dict[str, Any]) -> tuple[dict[str, Any], r.ImportSummary]:
    """What importing the sizes of the buildings of `rules` from `art`, given `actors`, writes and reports."""
    index, _ = r.index_from_json(_index(actors=actors))
    tree: miniyaml.Tree = {}
    summary = r.ImportSummary()
    r.import_footprints(
        ini.parse_ini(rules, "rulesmd.ini"), ini.parse_ini(art, "artmd.ini"), index, tree, summary
    )
    return _plain(tree), summary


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
    return _node(
        "Rectangle", LocalYaw=_node("-128"), TopLeft=_node(top_left), BottomRight=_node(bottom_right)
    )


def test_a_sized_buildings_one_cell_rectangle_grows_to_its_size() -> None:
    """Upstream's `^Building` gives every building a one-cell rectangle, too small for a bigger building."""
    shape = _node(UseTargetableCellsOffsets=_node("true"), Type=_rectangle("-512, -512", "512, 512"))
    tree, summary = _footprints(
        "[BuildingTypes]\n1=TSHAPE\n",
        "[TSHAPE]\nFoundation=3x2\n",
        {"tshape": _node(Building=_node(), HitShape=shape)},
    )
    rectangle = ("Rectangle", {"LocalYaw": "-128", "TopLeft": "-1536, -1024", "BottomRight": "1536, 1024"})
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
    rectangle = ("Rectangle", {"LocalYaw": "-128", "TopLeft": "-512, -1536", "BottomRight": "512, 1536"})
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
    assert summary.kept == ["tdome HitShape: a Circle, so it stays hand-written"]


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
    """The command line reports the power times and discounts on a line of its own after the first."""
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
            "--index", str(index), "--mapping", str(mapping),
            "--rules-output", str(rules_out), "--weapons-output", str(weapons_out),
        ]
    )  # fmt: skip
    assert code == 0
    out = capsys.readouterr().out.splitlines()
    assert rules_out.exists() and weapons_out.exists()
    assert out[1] == "3 buildings' power times, 1 actors' discounts and 0 buildings' sizes"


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
            "--index", str(index),
            "--rules-output", str(rules_out), "--weapons-output", str(tmp_path / "out" / "weapons.yaml"),
        ]
    )  # fmt: skip
    assert code == 0
    written = rules_out.read_text(encoding="utf-8")
    assert "\ntplant:\n\tBuilding:\n\t\tFootprint: xxx xxx\n\t\tDimensions: 3,2\n" in written
    assert capsys.readouterr().out.splitlines()[1].endswith(" and 1 buildings' sizes")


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
    assert summary.kept == ["[TTANK] UIName: the string table has no message csf-name-tgone"]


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
            "--index", str(index),
            "--rules-output", str(tmp_path / "a.yaml"), "--weapons-output", str(tmp_path / "b.yaml"),
        ]
    )  # fmt: skip
    assert code == 0
    assert (
        "heavy occupier: theavy weighs 3, so a garrison holds fewer of it than the original"
        in capsys.readouterr().out.splitlines()
    )
