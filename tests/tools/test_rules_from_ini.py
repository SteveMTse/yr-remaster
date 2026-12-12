"""Tests for tools/import/rules_from_ini.py, on small rules and indexes of our own."""

from __future__ import annotations

import json
import pathlib
import subprocess
import sys
from typing import Any

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))

import ini
import rules_from_ini as r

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


def _plain(tree: r.Tree) -> dict[str, Any]:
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


def _tree(plain: dict[str, Any]) -> r.Tree:
    """The inverse of _plain."""
    tree: r.Tree = {}
    for key, entry in plain.items():
        if isinstance(entry, str):
            tree[key] = r.Node(entry, {})
        elif isinstance(entry, tuple):
            tree[key] = r.Node(entry[0], _tree(entry[1]))
        else:
            tree[key] = r.Node(None, _tree(entry))
    return tree


def _import(
    rules: str = RULES, index: str | None = None
) -> tuple[dict[str, Any], dict[str, Any], r.ImportSummary]:
    actors, weapons = r.index_from_json(index or _index())
    actor_tree, weapon_tree, summary = r.import_rules(
        ini.parse_ini(rules, "rulesmd.ini"), MAPPING, actors, weapons
    )
    return _plain(actor_tree), _plain(weapon_tree), summary


# Mapping


def test_the_committed_mapping_loads() -> None:
    assert MAPPING.actor_lists == ("InfantryTypes", "VehicleTypes", "AircraftTypes", "BuildingTypes")
    assert MAPPING.damage_warheads == ("SpreadDamage", "TargetDamage")
    assert r.Row("Strength", "HP", "integer", "Health") in MAPPING.actor_rows
    assert r.Row("Speed", "Speed", "speed", "Aircraft", ("AircraftTypes",)) in MAPPING.actor_rows
    assert MAPPING.weapon_rows[0] == r.Row("ROF", "ReloadDelay", "frames")
    assert MAPPING.damage_warhead_rows == (r.Row("Damage", "Damage", "integer"),)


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
    assert actors["tinfantry"].nodes["Health"].nodes["HP"] == r.Node("100", {})
    assert actors["tpet"].nodes["Mobile"] == r.Node(None, {})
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


# Render


def test_render() -> None:
    tree = _tree({"b": {"Health": {"HP": "1"}}, "a": {"Valued": {"Cost": "2"}, "X": "y"}})
    assert r.render(tree) == (
        r.HEADER + "\na:\n\tValued:\n\t\tCost: 2\n\tX: y\n" + "\nb:\n\tHealth:\n\t\tHP: 1\n"
    )


def test_render_writes_a_value_and_children_on_one_node() -> None:
    tree = _tree({"TGUN": {"Warhead@1Dam": ("SpreadDamage", {"Damage": "27"})}})
    assert r.render(tree) == r.HEADER + "\nTGUN:\n\tWarhead@1Dam: SpreadDamage\n\t\tDamage: 27\n"
    assert r.render({}) == r.HEADER


@pytest.mark.parametrize(
    "tree",
    [
        {"a": {"B": " x"}},
        {"a": {"B": "x#y"}},
        {"a": {"B": ""}},
        {"a": {"B:C": "x"}},
        {"a b\n": {"B": "x"}},
        {"": {}},
    ],
)
def test_render_refuses_text_miniyaml_cannot_hold(tree: dict[str, Any]) -> None:
    with pytest.raises(r.RulesImportError, match="cannot write"):
        r.render(_tree(tree))


# Command line


def _run_main(tmp_path: pathlib.Path, *extra: str) -> tuple[int, pathlib.Path, pathlib.Path]:
    rules = tmp_path / "rulesmd.ini"
    rules.write_bytes(RULES.encode("cp1252"))
    index = tmp_path / "index.json"
    index.write_text(_index(), encoding="utf-8")
    rules_out = tmp_path / "out" / "rules.yaml"
    weapons_out = tmp_path / "out" / "weapons.yaml"
    code = r.main(
        [
            "--rules", str(rules), "--index", str(index),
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
    assert out[1] == f"wrote {rules_out} and {weapons_out}"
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
    assert capsys.readouterr().out.splitlines()[1].startswith("would write ")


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
    ) -> tuple[dict[str, r.Node], dict[str, r.Node]]:
        calls.append({"root": str(repo_root), "mod": mod, "dotnet": dotnet})
        return r.index_from_json(_index())

    monkeypatch.setattr(r, "load_index", load_index)
    rules = tmp_path / "rulesmd.ini"
    rules.write_bytes(RULES.encode("cp1252"))
    code = r.main(
        [
            "--rules", str(rules), "--mod", "m", "--dotnet", "dn", "--dry-run",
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
