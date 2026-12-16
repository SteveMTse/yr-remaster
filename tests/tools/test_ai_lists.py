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
OUR_LISTS = _lists(_modules("mods/yr/rules/ai.yaml"))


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
