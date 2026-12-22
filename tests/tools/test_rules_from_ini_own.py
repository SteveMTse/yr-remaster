"""Tests for tools/import/rules_from_ini.py's reading of each rules node's own keys from the index, and for
the removals it writes once the removals of the actors an actor inherits are merged (D-103), on small rules of
ours."""

from __future__ import annotations

import json
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))

import ini
import rules_from_ini as r

LISTS = 'actor_lists = ["BuildingTypes", "VehicleTypes"]\ndamage_warheads = ["SpreadDamage"]\n'
ROW = '[[removal]]\nini = "BaseNormal"\ntraits = ["GivesBuildableArea"]\nlists = ["BuildingTypes"]\n'
AREA_ROW = (
    '[[flag_inherit]]\nini = "BaseNormal"\nlist = "BuildingTypes"\ninherits_if = true\ndefault = false\n'
    'key = "Inherits@area"\ntemplate = "^Area"\n'
)

RULES = """[BuildingTypes]
1=TPARENT
2=TCHILD
3=TOTHER

[TPARENT]
BaseNormal=no

[TCHILD]
BaseNormal=no

[TOTHER]
BaseNormal=no
"""

INDEX = json.dumps(
    {
        "actors": {name: {"nodes": {"GivesBuildableArea": {}}} for name in ("tparent", "tchild", "tother")},
        "weapons": {},
    }
)

# The own keys of the two actors that declare the trait themselves.
PLAIN: r.OwnKeys = dict.fromkeys(("tparent", "tother"), (("GivesBuildableArea", None),))


def _removals(
    rules: str, own: r.OwnKeys | None, rows: str = ROW
) -> tuple[dict[str, set[str]], r.ImportSummary]:
    """Import `rules` by the mapping's `rows` and return each actor's written keys with the summary."""
    actors, weapons = r.index_from_json(INDEX)
    tree, _, summary = r.import_rules(
        ini.parse_ini(rules, "rulesmd.ini"),
        r.load_mapping(LISTS + rows),
        actors,
        weapons,
        frozenset(),
        own=own,
    )

    return {key: set(node.nodes) for key, node in tree.items()}, summary


def test_without_own_keys_every_actor_gets_removal() -> None:
    """Without own keys every actor's removal is written."""
    written, _ = _removals(RULES, None)

    assert written == {name: {"-GivesBuildableArea"} for name in ("tparent", "tchild", "tother")}


def test_tchild_inherits_tparent() -> None:
    """tchild with Inherits tparent only writes tparent and tother's own keys."""
    own: r.OwnKeys = {**PLAIN, "tchild": (("Inherits", "tparent"),)}
    written, _ = _removals(RULES, own)

    assert written == {name: {"-GivesBuildableArea"} for name in ("tparent", "tother")}


def test_tchild_inherits_template() -> None:
    """tchild inherits through a template actor."""
    own: r.OwnKeys = {**PLAIN, "tchild": (("Inherits", "^T"),), "^T": (("Inherits", "tparent"),)}
    written, _ = _removals(RULES, own)

    assert written == {name: {"-GivesBuildableArea"} for name in ("tparent", "tother")}


def test_tchild_brings_trait_back() -> None:
    """A child whose own key brings the trait back writes all three."""
    own: r.OwnKeys = {**PLAIN, "tchild": (("Inherits", "tparent"), ("GivesBuildableArea", None))}
    written, _ = _removals(RULES, own)

    assert written == {name: {"-GivesBuildableArea"} for name in ("tparent", "tchild", "tother")}


def test_tchild_with_second_parent_keeping_trait() -> None:
    """A second parent that keeps the trait results in all three being written."""
    own: r.OwnKeys = {
        **PLAIN,
        "tchild": (("Inherits", "tparent"), ("Inherits@b", "^B")),
        "^B": (("GivesBuildableArea", None),),
    }
    written, _ = _removals(RULES, own)

    assert written == {name: {"-GivesBuildableArea"} for name in ("tparent", "tchild", "tother")}


def test_keys_in_order() -> None:
    """Keys in order: removal then inheritance results in only parent/other's keys."""
    own: r.OwnKeys = {
        **PLAIN,
        "tchild": (("GivesBuildableArea", None), ("-GivesBuildableArea", None), ("Inherits", "tparent")),
    }
    written, _ = _removals(RULES, own)

    assert written == {name: {"-GivesBuildableArea"} for name in ("tparent", "tother")}


def test_child_keeps_trait_under_removing_parent() -> None:
    """A child that keeps the trait under a removing parent is not written and reports in summary."""
    rules = RULES.replace("[TCHILD]\nBaseNormal=no", "[TCHILD]\nBaseNormal=yes")
    own: r.OwnKeys = {**PLAIN, "tchild": (("Inherits", "tparent"),)}
    written, summary = _removals(rules, own)

    assert "tchild" not in written
    assert summary.kept == [
        "[TCHILD] BaseNormal: tchild loses GivesBuildableArea with a removal it inherits,"
        " which the import can't undo"
    ]


def test_a_child_has_the_trait_back_from_its_flags_own_template() -> None:
    """The template is merged after what the child inherits, so nothing is lost and nothing is told."""
    rules = RULES.replace("[TCHILD]\nBaseNormal=no", "[TCHILD]\nBaseNormal=yes")
    own: r.OwnKeys = {
        **PLAIN,
        "tchild": (("Inherits", "tparent"),),
        "^Area": (("GivesBuildableArea", None),),
    }
    written, summary = _removals(rules, own, ROW + AREA_ROW)

    assert written["tchild"] == {"Inherits@area"}
    assert summary.kept == []


@pytest.mark.parametrize(
    ("removed", "area", "told"),
    [
        pytest.param(ROW, ["GivesBuildableArea"], [], id="all-of-it"),
        pytest.param(
            ROW,
            ["GivesBuildableArea", "Capturable"],
            [
                "[TCHILD] BaseNormal: tchild takes ^Area from tparent, which the import can't undo",
            ],
            id="a-part-of-it",
        ),
        pytest.param(
            "",
            ["GivesBuildableArea"],
            [
                "[TCHILD] BaseNormal: tchild takes ^Area from tparent, which the import can't undo",
            ],
            id="none-of-it",
        ),
    ],
)
def test_a_child_takes_away_what_its_parents_template_brings(
    removed: str, area: list[str], told: list[str]
) -> None:
    """Only what its own flag leaves of the template is told."""
    rules = RULES.replace("[TPARENT]\nBaseNormal=no", "[TPARENT]\nBaseNormal=yes")
    own: r.OwnKeys = {
        **PLAIN,
        "tchild": (("Inherits", "tparent"),),
        "^Area": tuple((trait, None) for trait in area),
    }
    written, summary = _removals(rules, own, removed + AREA_ROW)

    assert written["tparent"] == {"Inherits@area"}
    assert ("-GivesBuildableArea" in written.get("tchild", set())) == bool(removed)
    assert summary.kept == told


def test_a_template_for_another_list_gives_a_child_nothing_back() -> None:
    rules = RULES.replace("[TCHILD]\nBaseNormal=no", "[TCHILD]\nBaseNormal=yes")
    own: r.OwnKeys = {
        **PLAIN,
        "tchild": (("Inherits", "tparent"),),
        "^Area": (("GivesBuildableArea", None),),
    }
    template = AREA_ROW.replace("BuildingTypes", "VehicleTypes")
    written, summary = _removals(f"{rules}\n[VehicleTypes]\n1=TCART\n", own, ROW + template)

    assert "tchild" not in written
    assert summary.kept == [
        "[TCHILD] BaseNormal: tchild loses GivesBuildableArea with a removal it inherits, which the import"
        " can't undo"
    ]


@pytest.mark.parametrize("flag", ["", "BaseNormal=maybe"])
def test_a_child_whose_flag_says_nothing_may_lose_the_trait_with_its_parent(flag: str) -> None:
    rules = RULES.replace("[TCHILD]\nBaseNormal=no", f"[TCHILD]\n{flag}")
    own: r.OwnKeys = {**PLAIN, "tchild": (("Inherits", "tparent"),)}
    written, summary = _removals(rules, own)

    assert "tchild" not in written
    assert summary.kept == []


def test_parent_keeps_trait() -> None:
    """A parent that keeps the trait leaves the child's removal written."""
    rules = RULES.replace("[TPARENT]\nBaseNormal=no", "[TPARENT]\nBaseNormal=yes")
    own: r.OwnKeys = {**PLAIN, "tchild": (("Inherits", "tparent"),)}
    written, _ = _removals(rules, own)

    assert "-GivesBuildableArea" in written["tchild"]


OWN_REMOVAL: r.OwnKeys = {
    **PLAIN,
    "^T": (("Inherits", "tparent"), ("-GivesBuildableArea", None)),
    "tchild": (("Inherits", "^T"),),
}


@pytest.mark.parametrize(
    "own",
    [
        pytest.param(OWN_REMOVAL, id="that-a-listed-type-inherits"),
        pytest.param({**OWN_REMOVAL, "tchild": PLAIN["tother"]}, id="that-no-listed-type-inherits"),
    ],
)
def test_a_removal_of_our_own_that_is_left_without_its_trait_is_refused(own: r.OwnKeys) -> None:
    """The engine refuses it as it loads the rules, wherever it stands: here in a template."""
    message = r"^\^T removes GivesBuildableArea, which the import has taken off all that it inherits"
    with pytest.raises(r.RulesImportError, match=message):
        _removals(RULES, own)


def test_a_removal_of_our_own_that_still_has_its_trait_stands() -> None:
    written, _ = _removals(
        RULES.replace("[TPARENT]\nBaseNormal=no", "[TPARENT]\nBaseNormal=yes"), OWN_REMOVAL
    )
    assert written == {"tother": {"-GivesBuildableArea"}}


def test_tchild_inherits_itself() -> None:
    """tchild inherits tparent which inherits tchild."""
    own: r.OwnKeys = {**PLAIN, "tchild": (("Inherits", "tparent"),), "tparent": (("Inherits", "tchild"),)}
    with pytest.raises(r.RulesImportError, match=r"inherits itself"):
        _removals(RULES, own)


def test_tchild_inherits_missing_own_keys() -> None:
    """tchild inherits a node that lacks own keys."""
    own: r.OwnKeys = {**PLAIN, "tchild": (("Inherits", "^Missing"),)}
    with pytest.raises(r.RulesImportError, match=r"^index: no own keys for \^Missing$"):
        _removals(RULES, own)


def test_own_keys_from_json() -> None:
    """own_keys_from_json reads valid and empty indexes."""
    text = '{"actors": {}, "weapons": {}, "own": {"a": [["Inherits", "b"], ["Health", null]]}}'
    assert r.own_keys_from_json(text) == {"a": (("Inherits", "b"), ("Health", None))}
    assert r.own_keys_from_json('{"actors": {}, "weapons": {}}') == {}


@pytest.mark.parametrize(
    "text",
    [
        "{",
        "[]",
        '{"own": []}',
        '{"own": {"a": "b"}}',
        '{"own": {"a": [["b"]]}}',
        '{"own": {"a": [[1, null]]}}',
        '{"own": {"a": [["Inherits", null]]}}',
    ],
)
def test_own_keys_from_json_refusals(text: str) -> None:
    """own_keys_from_json refuses invalid index formats."""
    with pytest.raises(r.RulesImportError, match=r"^index: "):
        r.own_keys_from_json(text)


def test_index_from_json_accepts_own() -> None:
    """index_from_json accepts an index with own and returns actors."""
    text = json.dumps(
        {"actors": {"a": {}}, "weapons": {}, "own": {"a": [["Inherits", "b"], ["Health", None]]}}
    )
    actors, _ = r.index_from_json(text)

    assert "a" in actors
