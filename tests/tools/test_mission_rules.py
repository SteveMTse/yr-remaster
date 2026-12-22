"""Tests for tools/import/mission_rules.py: what a map changes of the rules, on small rules of ours."""

from __future__ import annotations

import pathlib
import sys
from dataclasses import replace
from typing import Any

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))

import ini
import mission_numbers
import mission_rules as m
import rules_from_ini
from miniyaml import Node, Tree, render

MAPPING = """
actor_lists = ["BuildingTypes", "VehicleTypes"]
damage_warheads = ["SpreadDamage"]

[[actor]]
ini = "Strength"
trait = "Health"
field = "HP"
conversion = "integer"

[[actor]]
ini = "Cost"
trait = "Valued"
field = "Cost"
conversion = "integer"
default = "0"

[[weapon]]
ini = "ROF"
field = "ReloadDelay"
conversion = "frames"
"""

RULES = """[General]
PrerequisiteFactory=GONE,SOUTHWORKS,NORTHWORKS

[SOUTHWORKS]
Owner=South

[NORTHWORKS]
Owner=North

[Countries]
1=North
2=South

[North]
Side=GDI

[South]
Side=Nod
MultiplayPassive=yes

[BuildingTypes]
1=HALL

[VehicleTypes]
1=CART
2=TANK

[Popgun]
ROF=20
Warhead=Shell

[Shell]
Verses=100%

[HALL]
Strength=110
Cost=70

[CART]
Strength=20
Cost=30
TechLevel=2
Owner=North,South
Prerequisite=HALL

[TANK]
Primary=Popgun
Strength=50
Cost=60
TechLevel=5
Owner=South
Prerequisite=HALL
"""


def _node(value: str | None = None, **nodes: Node) -> Node:
    return Node(value, dict(nodes))


def _actor(prerequisites: str | None = None) -> Node:
    nodes = {"Health": _node(HP=_node("1")), "Valued": _node(Cost=_node("1")), "RenderSprites": _node()}
    if prerequisites is not None:
        nodes["Buildable"] = _node(Prerequisites=_node(prerequisites))
    return Node(None, nodes)


def _building(*provided: str) -> Node:
    """An actor of ours that provides itself, and the prerequisites that are given."""
    nodes = {f"ProvidesPrerequisite@{name}": _node(Prerequisite=_node(name)) for name in provided}
    return Node(None, {**_actor().nodes, "ProvidesPrerequisite": Node(None, {}), **nodes})


ACTORS = {
    "hall": _building("refinery", "power", "barracks", "radar"),
    "northworks": _building(),
    "southworks": _building(),
    "cart": _actor("~vehicles.allies, hall"),
    "tank": _actor("~vehicles.south, hall"),
}
BOOK = m.RuleBook(
    ini.parse_ini(RULES, "rules.ini"),
    rules_from_ini.load_mapping(MAPPING),
    ACTORS,
    {"Popgun": Node(None, {"ReloadDelay": Node("1", {})})},
    {},
    frozenset(),
)


def _dump(rules: str = "", **changes: Any) -> dict[str, Any]:
    """The dump of a map with the rules `rules`, whose player has the house Us of the North at level 3."""
    sections = [section.name for section in ini.parse_ini(rules).sections()]
    dump: dict[str, Any] = {
        "own-rules": sections,
        "basic": {"Player": "Us"},
        "houses": {"Us": {"country": "North", "tech-level": 3}},
        "triggers": {},
    }
    return {**dump, **changes}


def _own(rules: str = "", **changes: Any) -> m.OwnRules:
    return m.own_rules(BOOK, ini.parse_ini(rules, "a.map"), _dump(rules, **changes))


def _prerequisites(rules: str, actor: str, **changes: Any) -> str | None:
    """What a map with `rules` writes as an actor's prerequisites, or None if it leaves them as they are."""
    node = _own(rules, **changes).actors.get(actor)
    buildable = None if node is None else node.nodes.get("Buildable")
    return None if buildable is None else buildable.nodes["Prerequisites"].value


OPEN_ROW = """
[[flag_inherit]]
ini = "CanBeOccupied"
list = "BuildingTypes"
key = "Inherits@open"
template = "^Open"
default = false
inherits_if = true
"""


def test_a_type_that_a_map_closes_to_soldiers_loses_what_the_template_brought() -> None:
    """The engine finds nothing to remove where it is told to remove the inheritance itself."""
    rules = ini.parse_ini(RULES.replace("[HALL]\n", "[HALL]\nCanBeOccupied=yes\n"), "rules.ini")
    templates: rules_from_ini.OwnKeys = {
        "hall": (("RenderSprites", None),),
        "^Open": (("Inherits", "^Room"), ("Doors", None), ("RenderSprites", None), ("-Lock", None)),
        "^Room": (("Beds", None), ("Lock", None)),
    }
    book = replace(BOOK, rules=rules, mapping=rules_from_ini.load_mapping(MAPPING + OPEN_ROW), own=templates)
    closed = ini.parse_ini("[HALL]\nCanBeOccupied=no\n", "a.map")

    own = m.own_rules(book, closed, _dump("[HALL]\nCanBeOccupied=no\n"))

    assert list(own.actors["hall"].nodes) == ["-Beds", "-Doors"]
    assert own.left_out == ["type hall: its RenderSprites stays as ^Open has it"]


def test_a_flag_takes_its_trait_away_though_our_own_rules_have_it_too() -> None:
    """The flag that brought the template removes the trait by a row of its own, so nothing of it stays."""
    removal = '[[removal]]\nini = "CanBeOccupied"\ntraits = ["Doors"]\ndefault = false\n'
    rules = ini.parse_ini(RULES.replace("[HALL]\n", "[HALL]\nCanBeOccupied=yes\n"), "rules.ini")
    hall = ACTORS["hall"]
    book = replace(
        BOOK,
        rules=rules,
        mapping=rules_from_ini.load_mapping(MAPPING + OPEN_ROW + removal),
        actors={**ACTORS, "hall": Node(None, {**hall.nodes, "Doors": Node(None, {})})},
        own={"hall": (("Doors", None),), "^Open": (("Doors", None),)},
    )
    closed = ini.parse_ini("[HALL]\nCanBeOccupied=no\n", "a.map")

    own = m.own_rules(book, closed, _dump("[HALL]\nCanBeOccupied=no\n"))

    assert list(own.actors["hall"].nodes) == ["-Doors"]
    assert own.left_out == []


def test_a_flag_takes_its_trait_from_a_type_and_from_one_that_inherits_it() -> None:
    """The import takes it from the first alone, with which the second one loses it, but for what a template
    of its own brings."""
    occupied = "CanBeOccupied=yes\n"
    rules = RULES.replace("1=HALL\n", "1=HALL\n2=ANNEX\n").replace(
        "[HALL]\n", f"[ANNEX]\nStrength=90\n{occupied}\n[HALL]\n{occupied}"
    )
    removal = '[[removal]]\nini = "CanBeOccupied"\ntraits = ["Doors"]\ndefault = false\n'
    hall = Node(None, {**ACTORS["hall"].nodes, "Doors": Node(None, {})})
    book = replace(
        BOOK,
        rules=ini.parse_ini(rules, "rules.ini"),
        mapping=rules_from_ini.load_mapping(MAPPING + OPEN_ROW + removal),
        actors={**ACTORS, "hall": hall, "annex": hall},
        own={"hall": (("Doors", None),), "annex": (("Inherits", "hall"),), "^Open": (("Doors", None),)},
    )
    closed = "[HALL]\nCanBeOccupied=no\n\n[ANNEX]\nCanBeOccupied=no\n"

    own = m.own_rules(book, ini.parse_ini(closed, "a.map"), _dump(closed))

    assert [list(own.actors[name].nodes) for name in ("hall", "annex")] == [["-Doors"], ["-Doors"]]
    assert own.left_out == []


# --- the difference of two imports --------------------------------------------


def test_nothing_is_written_for_what_two_trees_share() -> None:
    tree: Tree = {"a": _node(T=_node(F=_node("1")))}

    assert m.difference(tree, dict(tree), {}) == {}


def test_only_the_changed_field_is_written_under_its_parents() -> None:
    plain: Tree = {"a": _node(T=_node(F=_node("1"), G=_node("2")), U=_node())}
    changed: Tree = {"a": _node(T=_node(F=_node("9"), G=_node("2")), U=_node())}

    assert m.difference(plain, changed, {}) == {"a": _node(T=_node(F=_node("9")))}


def test_a_node_only_the_change_has_is_written_whole() -> None:
    added = _node(T=_node(F=_node("1")))

    assert m.difference({}, {"a": added}, {}) == {"a": added}


def test_a_node_the_change_lacks_goes_back_to_our_own_or_away() -> None:
    plain: Tree = {"a": _node(T=_node(F=_node("1"), G=_node("2")))}
    changed: Tree = {"a": _node(T=_node())}
    hand: Tree = {"a": _node(T=_node(F=_node("7")))}

    expected = Node(None, {"F": _node("7"), "-G": Node(None, {})})
    assert m.difference(plain, changed, hand) == {"a": _node(T=expected)}


def test_our_own_node_comes_back_without_what_the_plain_import_wrote_under_it() -> None:
    plain: Tree = {"a": _node(T=_node(F=_node("1"), G=_node("2")))}
    hand: Tree = {"a": _node(T=_node(F=_node("7")))}

    expected = Node(None, {"F": _node("7"), "-G": Node(None, {})})
    assert m.difference(plain, {"a": Node(None, {})}, hand) == {"a": _node(T=expected)}


def test_a_removal_the_change_lacks_brings_our_own_node_back() -> None:
    plain: Tree = {"a": Node(None, {"-T": Node(None, {}), "-U": Node(None, {})})}
    hand: Tree = {"a": _node(T=_node(F=_node("7")))}

    assert m.difference(plain, {"a": Node(None, {})}, hand) == {"a": _node(T=_node(F=_node("7")))}


def test_a_node_that_the_change_removes_is_only_removed() -> None:
    plain: Tree = {"a": _node(T=_node(F=_node("1")))}
    changed: Tree = {"a": Node(None, {"-T": Node(None, {})})}
    hand: Tree = {"a": _node(T=_node(F=_node("7")))}

    assert m.difference(plain, changed, hand) == changed


def test_a_removed_node_that_the_change_has_comes_back_with_the_rest_of_our_own() -> None:
    plain: Tree = {"a": Node(None, {"-T": Node(None, {})})}
    changed: Tree = {"a": _node(T=_node(F=_node("9")))}
    hand: Tree = {"a": _node(T=_node(F=_node("7"), G=_node("2")))}

    assert m.difference(plain, changed, hand) == {"a": _node(T=_node(F=_node("9"), G=_node("2")))}


# --- a map's rules ------------------------------------------------------------


def test_a_map_without_rules_changes_only_what_its_player_may_build() -> None:
    own = _own()

    assert render(own.actors, "") == render(
        {"tank": _node(Buildable=_node(Prerequisites=_node("~disabled.player")))}, ""
    )
    assert own.weapons == {}
    assert own.left_out == []


def test_a_map_changes_a_value() -> None:
    assert _own("[HALL]\nStrength=333\n").actors["hall"] == _node(Health=_node(HP=_node("333")))


def test_a_map_changes_a_weapon_and_only_that() -> None:
    own = _own("[Popgun]\nROF=45\n")

    assert own.weapons == {"Popgun": _node(ReloadDelay=_node("45"))}
    assert _own("[HALL]\nStrength=333\n").weapons == {}


def test_a_section_that_the_dump_does_not_list_as_rules_changes_nothing() -> None:
    own = _own("[HALL]\nStrength=333\n", **{"own-rules": []})

    assert "hall" not in own.actors


def test_a_type_of_the_maps_own_is_the_twin_of_its_image() -> None:
    own = _own("[BuildingTypes]\n9=BIGHALL\n[BIGHALL]\nImage=HALL\nStrength=444\nCost=70\n")

    assert own.actors["bighall"] == Node(
        None,
        {
            "Inherits": _node("hall"),
            "RenderSprites": _node(Image=_node("hall")),
            "Health": _node(HP=_node("444")),
        },
    )
    assert own.left_out == []


@pytest.mark.parametrize(
    ("drawing", "expected"),
    [
        pytest.param({"RenderSprites": _node()}, {"RenderSprites": "cart"}, id="sprites"),
        pytest.param(
            {"RenderSprites": _node(), "RenderVoxels": _node()},
            {"RenderSprites": "cart", "RenderVoxels": "cart"},
            id="a voxel model too",
        ),
        pytest.param({"RenderVoxels@TOP": _node()}, {"RenderVoxels@TOP": "cart"}, id="a trait with a name"),
        pytest.param(
            {"RenderSprites": _node(Image=_node("sled")), "RenderVoxels": _node()},
            {"RenderVoxels": "cart"},
            id="an image that it inherits",
        ),
    ],
)
def test_a_twin_looks_like_its_model(drawing: dict[str, Node], expected: dict[str, str]) -> None:
    cart = Node(None, {**{k: v for k, v in ACTORS["cart"].nodes.items() if k != "RenderSprites"}, **drawing})
    wagon = m.own_rules(
        replace(BOOK, actors={**ACTORS, "cart": cart}), ini.parse_ini(TWIN, "a.map"), _dump(TWIN)
    ).actors["wagon"]

    images = {
        trait: node.nodes["Image"].value for trait, node in wagon.nodes.items() if "Image" in node.nodes
    }
    assert images == expected


def test_a_type_that_only_the_map_lists_may_be_one_of_ours() -> None:
    book = replace(BOOK, actors={**ACTORS, "shed": _actor()})
    rules = "[BuildingTypes]\n9=SHED\n[SHED]\nStrength=4\n"

    own = m.own_rules(book, ini.parse_ini(rules, "a.map"), _dump(rules))

    assert own.actors["shed"].nodes["Health"] == _node(HP=_node("4"))
    assert "Inherits" not in own.actors["shed"].nodes
    assert own.left_out == []


@pytest.mark.parametrize("section", ["", "[SHED]\nStrength=4\n", "[SHED]\nImage=BARN\n"])
def test_a_type_whose_image_ours_lack_is_left_out(section: str) -> None:
    own = _own(f"[BuildingTypes]\n9=SHED\n{section}")

    assert "shed" not in own.actors
    assert own.left_out == ["type SHED: ours have no actor of its image"]


# --- what the player may build ------------------------------------------------


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        ("", None),
        ("TechLevel=3", None),
        ("TechLevel=4", "~disabled.player"),
        ("TechLevel=-1", "~disabled"),
        ("Owner=South", "~disabled.player"),
        ("RequiredHouses=South", "~disabled.player"),
        ("RequiredHouses=south, north", None),
        ("ForbiddenHouses=North", "~disabled.player"),
        ("ForbiddenHouses=South", None),
        ("Prerequisite=HALL,Proc", "~vehicles.allies, hall, refinery"),
        ("Prerequisite=FACTORY", "~vehicles.allies, northworks"),
        ("Prerequisite=POWER,Barracks,RADAR", "~vehicles.allies, power, barracks, radar"),
    ],
)
def test_who_builds_a_type_of_our_side(change: str, expected: str | None) -> None:
    assert _prerequisites(f"[CART]\n{change}\n" if change else "", "cart") == expected


def test_a_kind_that_the_map_fills_anew_is_asked_for_by_what_is_in_it() -> None:
    """Though the type's own section says the same as ever."""
    book = replace(
        BOOK,
        rules=ini.parse_ini(RULES.replace("Prerequisite=HALL\n\n[TANK]", "Prerequisite=FACTORY\n\n[TANK]")),
        actors={**ACTORS, "cart": _actor("~vehicles.allies, northworks")},
    )
    rules = "[General]\nPrerequisiteFactory=SOUTHWORKS\n[SOUTHWORKS]\nOwner=North\n"

    own = m.own_rules(book, ini.parse_ini(rules, "a.map"), _dump(rules))

    cart = own.actors["cart"].nodes["Buildable"].nodes["Prerequisites"]
    assert cart.value == "~vehicles.allies, southworks"
    assert "cart" not in m.own_rules(book, ini.parse_ini("", "a.map"), _dump()).actors


@pytest.mark.parametrize("kind", ["TANK", "TECH"])
def test_what_nothing_of_ours_provides_is_refused(kind: str) -> None:
    with pytest.raises(m.MissionRulesError, match=rf"\[CART\] needs {kind}, and nothing of ours provides"):
        _own(f"[CART]\nPrerequisite={kind}\n")


def test_a_needed_building_that_the_original_doesnt_have_is_left_out() -> None:
    rules = "[CART]\nPrerequisite=PROC,NAVALYARD\n"

    assert _prerequisites(rules, "cart") == "~vehicles.allies, refinery"
    assert _own(rules).left_out == ["rules: [CART] Prerequisite=NAVALYARD: no such building"]


def test_a_type_that_only_needs_such_a_building_needs_what_ours_say() -> None:
    book = replace(BOOK, actors={**ACTORS, "tank": _actor("~disabled, ~barracks, ~vehicles.south")})
    rules = "[TANK]\nTechLevel=1\nOwner=North\nPrerequisite=NAVALYARD\n"

    tank = m.own_rules(book, ini.parse_ini(rules, "a.map"), _dump(rules)).actors["tank"]

    assert tank.nodes["Buildable"].nodes["Prerequisites"].value == "~barracks"


def test_a_building_that_nothing_asked_for_yet_counts_by_its_name() -> None:
    """As every building of the original's does, and beside whatever else the map changes of it."""
    shed = Node(None, {**_actor().nodes, "Building": _node()})
    book = replace(BOOK, actors={**ACTORS, "shed": shed})
    rules = "[BuildingTypes]\n9=SHED\n[SHED]\nStrength=5\n[CART]\nPrerequisite=SHED\n"

    own = m.own_rules(book, ini.parse_ini(rules, "a.map"), _dump(rules)).actors

    assert own["cart"].nodes["Buildable"].nodes["Prerequisites"].value == "~vehicles.allies, shed"
    assert own["shed"].nodes == {"Health": _node(HP=_node("5")), "ProvidesPrerequisite@mission": _node()}


@pytest.mark.parametrize(
    ("who", "expected"),
    [("TechLevel=-1", "~disabled"), ("TechLevel=4", "~disabled.player"), ("Owner=South", "~disabled.player")],
)
def test_nobody_asks_what_a_type_needs_that_the_player_doesnt_build(who: str, expected: str) -> None:
    assert _prerequisites(f"[CART]\nPrerequisite=TANK\n{who}\n", "cart") == expected


@pytest.mark.parametrize("group", ["aircraft", "infantry", "structures", "vehicles"])
def test_every_kind_of_a_countrys_own_goes_when_the_player_may_build_it(group: str) -> None:
    book = replace(BOOK, actors={**ACTORS, "tank": _actor(f"~{group}.south, hall")})
    rules = "[TANK]\nTechLevel=1\nOwner=North\n"

    tank = m.own_rules(book, ini.parse_ini(rules, "a.map"), _dump(rules)).actors["tank"]

    assert tank.nodes["Buildable"].nodes["Prerequisites"].value == "hall"


def test_a_type_of_another_country_loses_its_country_when_the_player_may_build_it() -> None:
    assert _prerequisites("[TANK]\nTechLevel=1\nOwner=North\n", "tank") == "hall"


@pytest.mark.parametrize(
    "ours", ["~disabled", "~vehicles.south", "~!vehicles.south, hall", "~aircraft.south", "~disabled, hall"]
)
def test_a_type_that_ours_only_withhold_needs_what_the_original_says(ours: str) -> None:
    book = replace(BOOK, actors={**ACTORS, "tank": _actor(ours)})
    rules = "[TANK]\nTechLevel=1\nOwner=North\n"

    own = m.own_rules(book, ini.parse_ini(rules, "a.map"), _dump(rules))

    assert own.actors["tank"].nodes["Buildable"].nodes["Prerequisites"].value == "hall"


def test_a_type_that_nobody_builds_in_ours_either_stays_as_it_is() -> None:
    book = replace(BOOK, actors={**ACTORS, "tank": _actor("~disabled, hall")})
    rules = "[TANK]\nTechLevel=-1\n"

    assert "tank" not in m.own_rules(book, ini.parse_ini(rules, "a.map"), _dump(rules)).actors


TWIN = "[VehicleTypes]\n9=WAGON\n[WAGON]\nImage=CART\nStrength=20\nCost=30\n"


@pytest.mark.parametrize(
    ("rules", "expected"),
    [
        pytest.param("", "~disabled", id="nobody builds it"),
        pytest.param("TechLevel=2\nOwner=South\n", "~disabled.player", id="another country does"),
        pytest.param(
            "TechLevel=2\nOwner=North\nPrerequisite=HALL\n", "~vehicles.allies, hall", id="as its model"
        ),
        pytest.param(
            "TechLevel=2\nOwner=North\nPrerequisite=PROC\n", "~vehicles.allies, refinery", id="its own"
        ),
    ],
)
def test_a_type_of_the_maps_own_is_built_by_its_own_section(rules: str, expected: str) -> None:
    assert _prerequisites(TWIN + rules, "wagon") == expected


def test_a_type_may_need_a_building_of_the_maps_own() -> None:
    own = "[BuildingTypes]\n9=BIGHALL\n[BIGHALL]\nImage=HALL\n[CART]\nPrerequisite=BIGHALL\n"

    assert _prerequisites(own, "cart") == "~vehicles.allies, bighall"


def test_a_twin_has_its_own_values_where_the_map_changes_its_model_too() -> None:
    """It inherits the model as the map changes that, so what it has as the game's own has to be written."""
    own = _own(TWIN + "[CART]\nStrength=99\n")

    assert own.actors["cart"].nodes["Health"] == _node(HP=_node("99"))
    assert own.actors["wagon"].nodes["Health"] == _node(HP=_node("20"))


@pytest.mark.parametrize(
    ("rules", "expected"),
    [
        pytest.param("[HALL]\nStrength=5\nSmell=bad\nCost=70\n", ["Smell"], id="a key"),
        pytest.param("[Sky]\nHue=1\nDepth=2\n", ["Hue", "Depth"], id="a section"),
        pytest.param(
            "[CART]\nTechLevel=1\nRequiredHouses=North\nForbiddenHouses=South\n", [], id="who builds it"
        ),
        pytest.param("[AI]\nTeamDelays=1,2,3\n", [], id="a number of the computer's"),
        pytest.param("[General]\nStray=4\nPrerequisiteTech=HALL\n", [], id="a number and a list"),
        pytest.param("[North]\nSide=Nod\nMultiplayPassive=yes\nParentCountry=South\n", [], id="a country's"),
        pytest.param("[CART]\nImage=TANK\n", ["Image"], id="the image of a type of the game's"),
        pytest.param(
            "[HALL]\nTechLevel=1\nOwner=North\n", ["TechLevel", "Owner"], id="who builds what nobody can"
        ),
        pytest.param("[CART]\nStray=4\nSide=Nod\n", ["Stray", "Side"], id="where nothing looks for it"),
        pytest.param("[Colors]\nMud=1,2,3\n[VehicleTypes]\n9=HALL\n", [], id="colours and lists"),
        pytest.param("[TANK]\nPrimary=Popgun\n", [], id="unchanged"),
    ],
)
def test_what_nothing_of_ours_reads_is_told(rules: str, expected: list[str]) -> None:
    lines = [line for line in _own(rules).left_out if line.startswith("rules: ")]

    name = rules[1 : rules.index("]")]
    assert lines == ([f"rules: [{name}]: nothing of ours reads {', '.join(expected)}"] if expected else [])


@pytest.mark.parametrize("key", [*mission_numbers.KEYS, "PrerequisiteFactory", "PrerequisiteTech"])
@pytest.mark.parametrize("section", mission_numbers.SECTIONS)
def test_every_number_of_a_mission_is_read(section: str, key: str) -> None:
    """The game has some of these in one section and some in the other, and older maps differ from it."""
    assert _own(f"[{section}]\n{key}=HALL\n").left_out == []


def test_a_map_adds_to_a_list_whatever_its_number() -> None:
    """The game's own type of that number stays in the list."""
    rules = "[BuildingTypes]\n1=BIGHALL\n[BIGHALL]\nImage=HALL\n[HALL]\nStrength=333\n"
    own = _own(rules)

    assert own.actors["hall"].nodes["Health"] == _node(HP=_node("333"))
    assert "bighall" in own.actors


def test_what_a_map_writes_of_one_thing_leaves_the_rest_of_it() -> None:
    """The prerequisites go beside what the import writes under the same trait, and the levels beside the
    other traits of the player."""
    mapping = MAPPING + '[[actor]]\nini = "Limit"\ntrait = "Buildable"\nfield = "BuildLimit"\n'
    mapping += 'conversion = "integer"\n'
    book = replace(BOOK, mapping=rules_from_ini.load_mapping(mapping))
    rules = "[CART]\nLimit=4\nOwner=South\n"

    cart = m.own_rules(book, ini.parse_ini(rules, "a.map"), _dump(rules)).actors["cart"]

    assert cart.nodes["Buildable"] == _node(BuildLimit=_node("4"), Prerequisites=_node("~disabled.player"))


def test_a_twin_has_the_traits_that_our_own_rules_give_its_model() -> None:
    """Told whose traits those are, the import takes away what the original's type hasn't got."""
    mapping = f'{MAPPING}\n[[removal]]\nini = "Turret"\ntraits = ["Turreted"]\nlists = ["VehicleTypes"]\n'
    keys: rules_from_ini.OwnKeys = {
        name: tuple((trait, None) for trait in actor.nodes) for name, actor in ACTORS.items()
    }
    keys = {**keys, "cart": (*keys["cart"], ("Turreted", None))}
    book = replace(BOOK, own=keys, mapping=rules_from_ini.load_mapping(mapping))
    rules = TWIN + "Turret=no\n"

    own = m.own_rules(book, ini.parse_ini(rules, "a.map"), _dump(rules))

    assert "-Turreted" in own.actors["wagon"].nodes
    assert own.left_out == []


def test_what_the_games_own_rules_have_that_ours_cant_is_not_told_again() -> None:
    book = replace(BOOK, rules=ini.parse_ini(RULES.replace("Strength=110", "Strength=solid"), "rules.ini"))

    assert m.own_rules(book, ini.parse_ini("[CART]\nCost=5\n"), _dump("[CART]\nCost=5\n")).left_out == []


def test_a_value_that_ours_cant_have_is_told() -> None:
    (line,) = _own("[HALL]\nStrength=solid\n").left_out

    assert line.startswith("rules: [HALL] Strength=solid: ")


@pytest.mark.parametrize("side", ["allies", "soviets", "yuri"])
def test_a_side_is_no_country(side: str) -> None:
    book = replace(BOOK, actors={**ACTORS, "tank": _actor(f"~vehicles.{side}, hall")})
    rules = "[TANK]\nTechLevel=1\nOwner=North\n"

    assert "tank" not in m.own_rules(book, ini.parse_ini(rules, "a.map"), _dump(rules)).actors


def test_a_type_that_only_needs_what_isnt_there_needs_nothing() -> None:
    """Ours say no more than that nobody builds it, so a building that isn't there would be all it needs. The
    one that the map makes after it finds nothing to take away, unless each brings that along."""
    book = replace(BOOK, actors={**ACTORS, "cart": _actor("~disabled")})
    barrow = "[BARROW]\nImage=CART\nPrerequisite=NAVALYARD\nTechLevel=1\nOwner=North\n"
    rules = f"[CART]\nPrerequisite=NAVALYARD\n[VehicleTypes]\n9=BARROW\n{barrow}"
    own = m.own_rules(book, ini.parse_ini(rules, "a.map"), _dump(rules))

    needs_nothing = {"Prerequisites": _node("~disabled"), "-Prerequisites": _node()}
    for name in ("cart", "barrow"):
        assert list(own.actors[name].nodes["Buildable"].nodes.items()) == list(needs_nothing.items())
    assert own.left_out == [
        "rules: [BARROW] Prerequisite=NAVALYARD: no such building",
        "rules: [CART] Prerequisite=NAVALYARD: no such building",
    ]


@pytest.mark.parametrize(
    ("own", "cart"),
    [
        pytest.param({"cart": (("Inherits", "tank"),)}, "~vehicles.allies, hall", id="after-it"),
        pytest.param(
            {"cart": (("Inherits", "^Wheels"),), "^Wheels": (("Inherits@b", "tank"),)},
            "~vehicles.allies, hall",
            id="by-way-of-a-template",
        ),
        pytest.param({"cart": (("Inherits", "^Wheels"), ("Health", None))}, None, id="after-none"),
    ],
)
def test_a_type_of_ours_made_after_another_keeps_what_it_needs(
    own: rules_from_ini.OwnKeys, cart: str | None
) -> None:
    """Without a line of its own it would need what the map has the other one need."""
    book = replace(BOOK, own=own)
    rules = "[TANK]\nTechLevel=1\nOwner=North\n"
    actors = m.own_rules(book, ini.parse_ini(rules, "a.map"), _dump(rules)).actors

    assert actors["tank"].nodes["Buildable"].nodes["Prerequisites"].value == "hall"
    written = actors["cart"].nodes["Buildable"].nodes["Prerequisites"].value if "cart" in actors else None
    assert written == cart


def test_a_type_that_needs_nothing_at_all_is_refused() -> None:
    book = replace(BOOK, actors={**ACTORS, "hall": _actor("~disabled")})
    rules = "[HALL]\nTechLevel=1\nOwner=North\n"

    with pytest.raises(m.MissionRulesError, match=r"\[HALL\] names nothing that it needs"):
        m.own_rules(book, ini.parse_ini(rules, "a.map"), _dump(rules))


def test_a_player_without_a_level_builds_nothing_above_0() -> None:
    houses = {"Us": {"country": "North", "tech-level": None}}

    assert _prerequisites("", "cart", houses=houses) == "~disabled.player"


def test_a_country_of_the_maps_own_builds_as_the_one_it_stems_from() -> None:
    houses = {"Us": {"country": "Rebels", "tech-level": 3}}
    rules = "[Countries]\n9=Rebels\n[Rebels]\nParentCountry=North\nSide=ThirdSide\n"

    assert _prerequisites(rules, "cart", houses=houses) is None


def test_a_type_whose_level_a_trigger_changes_asks_for_the_mission_instead() -> None:
    action = {"action": "set-tech-level-of", "type": "TANK", "level": 1}
    triggers = {"T1": {"actions": [action, {"action": "win"}]}}
    own = _own("[TANK]\nOwner=North\n", triggers=triggers)

    buildable = own.actors["tank"].nodes["Buildable"]
    assert buildable.nodes["Prerequisites"].value == "~mission.tank, hall"
    levels = own.actors["Player"].nodes["MissionTechLevels"].nodes["Levels"]
    assert levels == _node(tank=_node("5"))
    assert _prerequisites("", "tank", triggers=triggers) == "~disabled.player", (
        "the level gives it to no other country"
    )


def test_a_type_that_nobody_builds_yet_waits_for_its_level_in_another_country() -> None:
    """The computer's houses may build it once a trigger has raised it, so it isn't disabled for everyone."""
    triggers = {"T1": {"actions": [{"action": "set-tech-level-of", "type": "TANK", "level": 1}]}}

    assert _prerequisites("[TANK]\nTechLevel=-1\n", "tank", triggers=triggers) == "~disabled.player"


def test_a_type_without_rules_starts_at_the_level_of_what_nobody_builds() -> None:
    triggers = {"T1": {"actions": [{"action": "set-tech-level-of", "type": "SHED", "level": 1}]}}
    player = _own(triggers=triggers).actors["Player"]

    assert player.nodes["MissionTechLevels"].nodes["Levels"] == _node(shed=_node("-1"))


def test_a_level_that_is_no_number_is_refused() -> None:
    with pytest.raises(
        m.MissionRulesError, match=r"^a\.map over rules\.ini: \[CART\] TechLevel: high is no number"
    ):
        _own("[CART]\nTechLevel=high\n")


# --- houses and countries -----------------------------------------------------


@pytest.mark.parametrize("player", [None, "Them"])
def test_a_map_whose_player_has_no_house_is_refused(player: str | None) -> None:
    with pytest.raises(m.MissionRulesError, match=f"the house {player}"):
        m.played_house(_dump(basic={"Player": player}))


COUNTRIES = ini.parse_ini(
    "[A]\nSide=One\nMultiplayPassive=yes\n[B]\nParentCountry=A\n[C]\nParentCountry=B\nSide=Two\n"
    "[Round]\nParentCountry=About\n[About]\nParentCountry=round\n[Bare]\nX=1\n",
    "rules.ini",
)


@pytest.mark.parametrize(("country", "side"), [("A", "One"), ("B", "One"), ("C", "Two")])
def test_a_countrys_side_is_its_own_or_the_one_it_stems_from(country: str, side: str) -> None:
    assert m.built_as(COUNTRIES, country) == "A"
    assert m.side_of(COUNTRIES, country) == side
    assert m.is_passive(COUNTRIES, country)


def test_a_country_of_the_passive_may_take_part_itself() -> None:
    rules = ini.parse_ini("[A]\nMultiplayPassive=yes\n[B]\nParentCountry=A\nMultiplayPassive=no\n")
    assert not m.is_passive(rules, "B")


def test_a_country_that_stems_from_itself_is_refused() -> None:
    with pytest.raises(m.MissionRulesError, match="stems from itself"):
        m.built_as(COUNTRIES, "Round")


def test_a_country_on_no_side_is_refused_and_not_passive() -> None:
    with pytest.raises(m.MissionRulesError, match="country Bare is on no side"):
        m.side_of(COUNTRIES, "Bare")
    assert not m.is_passive(COUNTRIES, "Bare")
