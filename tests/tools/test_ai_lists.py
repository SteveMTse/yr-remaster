"""Checks that each bot list the mod gives again repeats upstream's whole, in upstream's order, before the
names it adds, since a list given again replaces the base mod's."""

from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))

from content_spec import YamlNode, parse_miniyaml

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]


def _modules(relative: str) -> dict[str, YamlNode]:
    """The bot modules of a rules file of the repository, by key."""
    path = REPO_ROOT / relative
    nodes = parse_miniyaml(path.read_text(encoding="utf-8"), str(path))
    (player,) = [node for node in nodes if node.key == "Player"]
    return {module.key: module for module in player.children}


def _lists(modules: dict[str, YamlNode]) -> dict[tuple[str, str], list[str]]:
    """Each field of the modules that has a value, as the names it lists, by module and field."""
    return {
        (key, field.key): [name.strip() for name in field.value.split(",")]
        for key, module in modules.items()
        for field in module.children
        if field.value
    }


UPSTREAM_LISTS = _lists(_modules("mods/ra2/rules/ai.yaml"))
# What the mod gives a bot that upstream's has none of: three difficulties, and modules upstream doesn't use.
OUR_OWN = {
    "ModularBot@easyai",
    "ModularBot@brutalai",
    "GrantConditionOnBotOwner@easy",
    "GrantConditionOnBotOwner@brutal",
    "ProvidesPrerequisite@easybot",
    "ResourcePurifier@brutalbot",
    "SlaveMinerBotModule",
    "GrinderBotModule",
    "CaptureManagerBotModule@test",
}
# The values the mod puts in the place of upstream's: the name of upstream's bot, now one of three, and the
# numbers by which its squads gather waves and defend its base (D-421).
REPLACED = {
    ("ModularBot@testai", "Name"),
    ("SquadManagerBotModule@test", "SquadSize"),
    ("SquadManagerBotModule@test", "MinimumAttackForceDelay"),
    ("SquadManagerBotModule@test", "RushInterval"),
    ("SquadManagerBotModule@test", "ProtectUnitScanRadius"),
}
ALL_OURS = _modules("mods/yr/rules/ai.yaml")
OUR_LISTS = _lists({key: module for key, module in ALL_OURS.items() if key not in OUR_OWN})
for replaced in REPLACED:
    del OUR_LISTS[replaced]


def test_the_mods_own_modules_are_those_upstream_lacks() -> None:
    """A module that upstream has too can't pass for the mod's own, and so escape the checks of its lists."""
    assert set(ALL_OURS) - set(_modules("mods/ra2/rules/ai.yaml")) == OUR_OWN


def test_each_list_the_mod_gives_is_one_upstream_gives() -> None:
    """A list the mod gives is one upstream gives, so it replaces rather than adds."""
    assert set(OUR_LISTS) <= set(UPSTREAM_LISTS)


@pytest.mark.parametrize(("module", "field"), sorted(OUR_LISTS))
def test_a_list_given_again_starts_with_upstreams_whole(module: str, field: str) -> None:
    """The mod's list starts with upstream's, whole and in its order."""
    upstream = UPSTREAM_LISTS[(module, field)]
    assert OUR_LISTS[(module, field)][: len(upstream)] == upstream


@pytest.mark.parametrize(("module", "field"), sorted(OUR_LISTS))
def test_no_list_names_a_type_twice(module: str, field: str) -> None:
    """No list names a type twice."""
    names = OUR_LISTS[(module, field)]
    assert len(names) == len(set(names))


@pytest.mark.parametrize(("module", "field"), sorted(REPLACED - {("ModularBot@testai", "Name")}))
def test_a_replaced_squad_setting_is_one_number(module: str, field: str) -> None:
    """A squad setting the mod replaces is a single number, not a list that should have kept upstream's."""
    (value,) = _lists(ALL_OURS)[(module, field)]
    assert value.isdigit()
