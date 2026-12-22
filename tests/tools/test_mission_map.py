"""Tests for tools/import/mission_map.py: the players and the frame of a map, on houses of ours."""

from __future__ import annotations

import pathlib
import sys
from typing import Any

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))

import mission_map as m
from ini import IniFile, parse_ini
from miniyaml import Tree

RULES = """[Colors]
Crimson=0,255,255
Meadow=85,255,255
Slate=30,0,128
Broken=1,2
Bright=30,0,256

[Americans]
Side=GDI

[Russians]
Side=Nod

[Northland]
ParentCountry=Americans

[Plumland]
Side=ThirdSide

[Drifters]
Side=Mutant

[Alliance]
Side=GDI

[British]
Side=GDI

[Africans]
Side=Nod

[Confederation]
Side=Nod

[Arabs]
Side=Nod

[French]
Side=GDI

[Germans]
Side=GDI

[Villagers]
Side=Civilian
MultiplayPassive=yes
"""


def rules(text: str = RULES) -> IniFile:
    return parse_ini(text, "rules")


def house(
    country: str = "Americans",
    color: str | None = "Crimson",
    allies: tuple[str, ...] = (),
    is_commanded: bool | None = None,
) -> dict[str, Any]:
    """A house as the dump holds it, as far as the frame looks at it."""
    return {"country": country, "color": color, "allies": list(allies), "player": is_commanded}


def dump(player: str, **houses: dict[str, Any]) -> dict[str, Any]:
    return {"basic": {"Player": player}, "houses": houses}


def fields(tree: Tree, name: str) -> dict[str, str | None]:
    return {key: node.value for key, node in tree[f"PlayerReference@{name}"].nodes.items()}


def players(player: str, **houses: dict[str, Any]) -> Tree:
    return m.players(dump(player, **houses), rules())


WAR = {
    "Hero": house(allies=("Friend", "Hero", "Nobody")),
    "Friend": house("Russians"),
    "Foe": house("Russians", allies=("Friend",)),
    "Village": house("Villagers", allies=("Hero",)),
}


def test_every_house_is_a_player_and_one_owns_the_world() -> None:
    """And one takes the units that nobody controls any more."""
    tree = players("Hero", **WAR)
    assert list(tree) == [
        f"PlayerReference@{name}" for name in ("Neutral", "Creeps", "Hero", "Friend", "Foe", "Village")
    ]
    assert fields(tree, "Creeps") == {"Name": "Creeps", "Faction": "america", "NonCombatant": "True"}
    assert fields(tree, "Neutral") == {
        "Name": "Neutral",
        "Faction": "america",
        "OwnsWorld": "True",
        "NonCombatant": "True",
    }


def test_a_house_called_as_the_world_owns_it() -> None:
    """A second player of that name would have the engine refuse the map, and its lint wants the world's
    owner without friends."""
    tree = players("Hero", Hero=house(), Neutral=house("Villagers", allies=("Hero",)))
    assert list(tree) == [f"PlayerReference@{name}" for name in ("Creeps", "Hero", "Neutral")]
    assert fields(tree, "Neutral")["OwnsWorld"] == "True"
    assert "Allies" not in fields(tree, "Neutral")


def test_the_worlds_owner_has_no_enemies_even_of_a_country_that_fights() -> None:
    tree = players("Hero", Hero=house(), Neutral=house("Russians"))
    assert "Enemies" not in fields(tree, "Neutral")


def test_only_the_players_house_can_be_played_and_nothing_of_it_chosen() -> None:
    tree = players("Hero", **WAR)
    assert {name for name in WAR if "Playable" in fields(tree, name)} == {"Hero"}
    hero = fields(tree, "Hero")
    assert (hero["Playable"], hero["Required"], hero["AllowBots"]) == ("True", "True", "False")
    assert all(hero[key] == "True" for key in ("LockFaction", "LockColor", "LockSpawn", "LockTeam"))


def test_a_second_house_under_the_players_orders_names_them_as_its_commander() -> None:
    """The map says of the player's own house too that they command it, or leaves that out."""
    tree = players(
        "Hero",
        Hero=house(is_commanded=True),
        Scouts=house(is_commanded=True, allies=("Hero",)),
        Friend=house(is_commanded=False),
        Foe=house("Russians"),
    )
    commanders = {name: fields(tree, name).get("Commander") for name in ("Hero", "Scouts", "Friend", "Foe")}
    assert commanders == {"Hero": None, "Scouts": "Hero", "Friend": None, "Foe": None}
    assert "Playable" not in fields(tree, "Scouts")


def test_whoever_is_no_ally_is_an_enemy() -> None:
    """Neither the house itself nor a house that the map lacks is an ally of it."""
    hero = fields(players("Hero", **WAR), "Hero")
    assert (hero["Allies"], hero["Enemies"]) == ("Friend", "Foe")


def test_an_ally_is_known_in_any_case_and_a_house_may_have_none() -> None:
    houses = {"Hero": house(allies=("FRIEND",)), "Friend": {**house(), "allies": None}}
    tree = players("Hero", **houses)
    assert (fields(tree, "Hero")["Allies"], "Enemies" in fields(tree, "Hero")) == ("Friend", False)
    assert fields(tree, "Friend")["Enemies"] == "Hero"


def test_an_alliance_of_one_side_holds_for_that_one() -> None:
    tree = players("Hero", **WAR)
    friend = fields(tree, "Friend")
    assert "Allies" not in friend
    assert friend["Enemies"] == "Hero, Foe"


@pytest.mark.parametrize(("name", "ours"), [("NEUTRAL", "Neutral"), ("creeps", "Creeps")])
def test_a_house_that_differs_from_a_player_of_ours_only_in_case_is_refused(name: str, ours: str) -> None:
    with pytest.raises(m.MissionMapError, match=f"house {name}: the engine knows it as {ours} alone"):
        players("Hero", Hero=house(), **{name: house("Villagers")})


def test_the_passive_fight_nobody_and_nobody_fights_them() -> None:
    tree = players("Hero", **WAR)
    village = fields(tree, "Village")
    assert (village["NonCombatant"], village["Allies"]) == ("True", "Hero")
    assert "Enemies" not in village
    assert all("Village" not in str(fields(tree, name).get("Enemies")) for name in WAR)


# A country that builds as the Americans do and fights for the other side, which ours can't have both of.
TURNCOATS = RULES.replace("ParentCountry=Americans\n", "ParentCountry=Americans\nSide=Nod\n")


def test_the_player_cant_be_on_another_side_than_the_country_they_build_as() -> None:
    with pytest.raises(m.MissionMapError, match="country Northland is on another side than Americans"):
        m.players(dump("Hero", Hero=house("Northland")), rules(TURNCOATS))


def test_a_house_of_the_computers_goes_by_its_side_if_it_builds_as_a_country_of_another() -> None:
    war = m.players(dump("Hero", Hero=house(), Foe=house("Northland")), rules(TURNCOATS))
    assert fields(war, "Foe")["Faction"] == "russia"


@pytest.mark.parametrize(
    ("country", "faction"),
    [
        pytest.param("RUSSIANS", "russia", id="the same one"),
        pytest.param("Alliance", "korea", id="Korea"),
        pytest.param("British", "england", id="England"),
        pytest.param("Africans", "libya", id="Libya"),
        pytest.param("Arabs", "iraq", id="Iraq"),
        pytest.param("French", "france", id="France"),
        pytest.param("Germans", "germany", id="Germany"),
        pytest.param("Confederation", "cuba", id="Cuba"),
        pytest.param("Northland", "america", id="the one that it stems from"),
        pytest.param("Plumland", "yuri", id="the one of its side"),
        pytest.param("Villagers", "america", id="the passive have one too"),
    ],
)
def test_the_faction_of_a_country(country: str, faction: str) -> None:
    assert fields(players("Hero", Hero=house(country)), "Hero")["Faction"] == faction


def test_a_country_on_a_side_that_ours_lack_is_refused() -> None:
    with pytest.raises(m.MissionMapError, match="country Drifters: no country of ours is on the side Mutant"):
        players("Hero", Hero=house("Drifters"))


@pytest.mark.parametrize(
    ("color", "written"), [("Crimson", "FF0000"), ("Meadow", "00FF00"), ("slate", "808080")]
)
def test_the_colour_of_a_house_is_the_rules(color: str, written: str) -> None:
    assert fields(players("Hero", Hero=house(color=color)), "Hero")["Color"] == written


@pytest.mark.parametrize(
    ("color", "message"),
    [
        ("Puce", "the rules have no colour Puce"),
        (None, "the rules have no colour None"),
        ("Broken", "colour Broken: 1,2 is no hue, saturation and value"),
        ("Bright", "colour Bright: 30,0,256 is no hue, saturation and value"),
    ],
)
def test_a_colour_that_the_rules_dont_tell_is_refused(color: str | None, message: str) -> None:
    with pytest.raises(m.MissionMapError, match=message):
        players("Hero", Hero=house(color=color))


def test_rules_without_colours_are_refused() -> None:
    with pytest.raises(m.MissionMapError, match="no colour Crimson"):
        m.players(dump("Hero", Hero=house()), rules("[Americans]\nSide=GDI\n"))


def test_the_frame_names_the_files_of_the_missions_rules() -> None:
    """Ours comes last, so that it can change what the import wrote."""
    tree = m.frame(dump("Hero", **WAR), rules(), "Harvest", [2, 5, 60, 70], [])
    values = {key: node.value for key, node in tree.items()}
    assert values == {
        "Title": "Harvest",
        "Author": "Westwood",
        "Categories": "Campaign",
        "Visibility": "MissionSelector",
        "Bounds": "3, 26, 60, 142",
        "Players": None,
        "Rules": "yr|rules/campaign.yaml, rules.yaml, triggers.yaml, mission.yaml",
        "FluentMessages": "yr|fluent/campaign.ftl",
    }
    assert "PlayerReference@Hero" in tree["Players"].nodes


def test_the_frame_names_the_weapons_of_a_map_that_changes_some() -> None:
    tree = m.frame(dump("Hero", **WAR), rules(), "Harvest", [0, 0, 60, 70], ["a.yaml", "b.yaml"])
    assert tree["Weapons"].value == "a.yaml, b.yaml"
