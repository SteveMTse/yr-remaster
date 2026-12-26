"""Checks that every voice and notification set that the mod plays by country names every country a player
may take, the Yuri one and China among them. The engine plays such a set's sound under the prefix of its
player's country, and for a country the set doesn't name it looks for a file that doesn't exist, so the
player hears nothing."""

from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))

from content_spec import YamlNode, parse_miniyaml

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
MANIFEST = REPO_ROOT / "mods" / "yr" / "mod.yaml"


def _parse(path: pathlib.Path) -> list[YamlNode]:
    """The top-level nodes of a MiniYAML file."""
    return parse_miniyaml(path.read_text(encoding="utf-8"), str(path))


def _files(section: str) -> list[pathlib.Path]:
    """The hand-written files that a list of the mod's manifest names, each `mod|path` as its path in the
    repository. The imported ones hold the game's values, name no country, and are missing wherever the import
    hasn't run, as in CI's Python job."""
    (node,) = [node for node in _parse(MANIFEST) if node.key == section]
    mods = {"ra2": REPO_ROOT / "mods" / "ra2", "yr": REPO_ROOT / "mods" / "yr"}
    files = []
    for entry in node.children:
        mod, _, relative = entry.key.partition("|")
        if "imported" not in pathlib.PurePosixPath(relative).parts:
            files.append(mods[mod] / relative)
    return files


def _countries() -> set[str]:
    """The internal names of the countries a player may take: every faction of the rules but those that pick
    one of the others at random."""
    countries = set()
    for path in _files("Rules"):
        for actor in _parse(path):
            for trait in actor.children:
                fields = {field.key: field.value for field in trait.children}
                if trait.key.startswith("Faction@") and "RandomFactionMembers" not in fields:
                    name = fields.get("InternalName")
                    if name:
                        countries.add(name)
    return countries


def _prefixed_sets(section: str) -> dict[str, set[str]]:
    """The countries that each set of the manifest's list prefixes, its own and those of the sets it
    inherits, for every set that prefixes any."""
    own: dict[str, set[str]] = {}
    parents: dict[str, set[str]] = {}
    for path in _files(section):
        for sound_set in _parse(path):
            for field in sound_set.children:
                if field.key == "Prefixes":
                    own.setdefault(sound_set.key, set()).update(prefix.key for prefix in field.children)
                elif field.key.split("@")[0] == "Inherits" and field.value:
                    parents.setdefault(sound_set.key, set()).add(field.value)

    def prefixes(name: str) -> set[str]:
        inherited = [prefixes(parent) for parent in parents.get(name, set())]
        return own.get(name, set()).union(*inherited)

    names = set(own) | set(parents)
    return {name: prefixes(name) for name in names if prefixes(name)}


COUNTRIES = _countries()
PREFIXED = {
    (section, name): countries
    for section in ("Voices", "Notifications")
    for name, countries in _prefixed_sets(section).items()
}


def test_the_countries_are_the_nine_of_upstream_the_yuri_one_and_china() -> None:
    """The countries read from the rules are those a player may take, so the checks below are not vacuous."""
    assert len(COUNTRIES) == 11
    assert {"america", "russia", "yuri", "china"} <= COUNTRIES


def test_the_engineers_voices_and_the_announcer_are_played_by_country() -> None:
    """The sets that upstream and the mod prefix by country are among those checked."""
    expected = {("Voices", "EngineerVoice"), ("Voices", "SEngineerVoice"), ("Notifications", "Speech")}
    assert expected <= set(PREFIXED)


@pytest.mark.parametrize(("section", "name"), sorted(PREFIXED))
def test_a_set_played_by_country_names_every_country(section: str, name: str) -> None:
    """A player of any country hears the set's sounds."""
    assert COUNTRIES - PREFIXED[(section, name)] == set()
