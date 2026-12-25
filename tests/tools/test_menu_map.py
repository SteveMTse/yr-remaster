"""The menu's map (docs/design/ios-layouts.md, "The menu's base") and its drawn copy, kept alike.

The engine shows mods/yr/maps/menu/base behind main menu 2, and the test runner plays only the maps in
maps/test, so the test map menu-base copies it with a player to watch it from. These tests keep the copy true
to the menu's map: the same ground, the same players besides the watcher, the same actors, and the menu map's
own script.
"""

from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))

from content_spec import YamlNode, parse_miniyaml

MAPS = pathlib.Path(__file__).resolve().parents[2] / "mods" / "yr" / "maps"
MENU = MAPS / "menu" / "base"
COPY = MAPS / "test" / "menu-base"

# The copy's player, whom the test runner plays as; it owns nothing.
WATCHER = "PlayerReference@Tester"

# The header fields that place the ground, which the two maps share.
GROUND = ("MapFormat", "Tileset", "MapSize", "Bounds")


def _nodes(folder: pathlib.Path, name: str) -> list[YamlNode]:
    path = folder / name
    return parse_miniyaml(path.read_text(encoding="utf-8"), str(path))


def _section(folder: pathlib.Path, key: str) -> list[YamlNode]:
    (section,) = [node for node in _nodes(folder, "map.yaml") if node.key == key]
    return section.children


def _lines(nodes: list[YamlNode], depth: int = 0) -> list[tuple[int, str, str | None]]:
    """The nodes as (depth, key, value) in order, without the line numbers, which differ between files."""
    lines: list[tuple[int, str, str | None]] = []
    for node in nodes:
        lines.append((depth, node.key, node.value))
        lines.extend(_lines(node.children, depth + 1))
    return lines


def _header(folder: pathlib.Path) -> dict[str, str | None]:
    return {node.key: node.value for node in _nodes(folder, "map.yaml")}


def test_the_copy_stands_on_the_menus_ground() -> None:
    assert (COPY / "map.bin").read_bytes() == (MENU / "map.bin").read_bytes()
    assert [_header(COPY)[key] for key in GROUND] == [_header(MENU)[key] for key in GROUND]


def test_the_copy_has_the_menus_players_and_a_watcher() -> None:
    players = _section(COPY, "Players")
    assert _lines([node for node in players if node.key != WATCHER]) == _lines(_section(MENU, "Players"))
    assert [node.key for node in players].count(WATCHER) == 1


def test_the_copy_has_the_menus_actors() -> None:
    assert _lines(_section(COPY, "Actors")) == _lines(_section(MENU, "Actors"))


def test_the_copy_plays_the_menu_maps_script() -> None:
    def scripts(folder: pathlib.Path) -> list[str]:
        (world,) = [node for node in _nodes(folder, "rules.yaml") if node.key == "World"]
        (lua,) = [node for node in world.children if node.key == "LuaScript"]
        (listed,) = [node for node in lua.children if node.key == "Scripts"]
        return [name.strip() for name in (listed.value or "").split(",")]

    assert scripts(MENU) == ["base.lua"]
    assert "yr|maps/menu/base/base.lua" in scripts(COPY)


def test_the_menus_map_is_its_mods_own_shellmap() -> None:
    """The engine shows a shellmap made for the running mod where it has one (engine patch 0139)."""
    header = _header(MENU)
    assert (header["RequiresMod"], header["Visibility"]) == ("yr", "Shellmap")
