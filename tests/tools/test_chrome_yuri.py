"""Checks the Yuri side's chrome against upstream's Soviet collections and the images that
tools/import/ui_art.py makes."""

from __future__ import annotations

import pathlib
import re
import struct
import sys
import tomllib

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))

from content_spec import YamlNode, parse_miniyaml

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
IMPORTED = "yr|uibits/imported/"
SOVIET = re.compile(r"-soviets(?=-|$)")
YURI = re.compile(r"-yuri(?=-|$)")


def _collections(relative: str) -> dict[str, YamlNode]:
    """The top-level nodes of a chrome file of the repository, by key."""
    path = REPO_ROOT / relative
    return {node.key: node for node in parse_miniyaml(path.read_text(encoding="utf-8"), str(path))}


UPSTREAM = _collections("mods/ra2/chrome.yaml")
OURS = _collections("mods/yr/chrome.yaml")
ART_LIST = tomllib.loads((REPO_ROOT / "tools/import/ui_art.toml").read_text(encoding="utf-8"))


def _child(node: YamlNode, key: str) -> YamlNode:
    """The one child of `node` with that key."""
    found = [child for child in node.children if child.key == key]
    if len(found) != 1:
        pytest.fail(f"{node.key} has {len(found)} children named {key}")
    return found[0]


def _region(collection: YamlNode, name: str) -> tuple[int, int, int, int]:
    """The left, top, width and height of the region `name` of `collection`'s `Regions`."""
    left, top, width, height = (
        int(part) for part in (_child(_child(collection, "Regions"), name).value or "").split(",")
    )
    return left, top, width, height


def _png_size(path: pathlib.Path) -> tuple[int, int]:
    """A PNG file's width and height, from its IHDR chunk."""
    width, height = struct.unpack(">II", path.read_bytes()[16:24])
    return int(width), int(height)


def test_every_soviet_collection_has_a_yuri_twin_and_every_twin_a_soviet_collection() -> None:
    """The suffix logic asks a Yuri player's widgets for each Soviet collection under -yuri, so a missing
    twin would stop the game when drawn, and a stray one would mean a twin of nothing."""
    twins = {SOVIET.sub("-yuri", key) for key in UPSTREAM if SOVIET.search(key)}
    assert twins == {key for key in OURS if YURI.search(key)}


def test_each_twin_but_the_radar_only_inherits_its_soviet_collection() -> None:
    """The side's sidebar is the Soviet side's, so each twin is its Soviet collection and nothing more."""
    for key, node in OURS.items():
        if YURI.search(key) and key != "radar-yuri":
            assert [(child.key, child.value) for child in node.children] == [
                ("Inherits", YURI.sub("-soviets", key))
            ]


def test_the_radar_twin_shows_an_imported_insignia_of_the_soviet_size() -> None:
    """The radar widget draws the insignia over the Soviet radar's place, so the imported image has its
    regions and its size, and the art list must make it."""
    ours, soviet = OURS["radar-yuri"], UPSTREAM["radar-soviets"]
    assert _child(ours, "Image").value == IMPORTED + "radar-yuri.png"
    assert [child.key for child in _child(ours, "Regions").children] == [
        child.key for child in _child(soviet, "Regions").children
    ]
    _, _, width, height = _region(soviet, "insignia")
    assert _region(ours, "insignia") == (0, 0, width, height)
    assert "yuri" in [insignia["suffix"] for insignia in ART_LIST["insignia"]]


def test_the_flags_image_is_upstreams_with_each_listed_flag_in_a_row_below() -> None:
    """ui_art.py copies upstream's flags image and adds the listed flags below it, left to right at
    upstream's flag size, so each region of ours must name a listed flag at its place in that row."""
    assert _child(UPSTREAM["flags"], "Image").value == "buttons.png"
    assert _child(OURS["flags"], "Image").value == IMPORTED + "flags.png"
    factions = [flag["faction"] for flag in ART_LIST["flag"]]
    assert [child.key for child in _child(OURS["flags"], "Regions").children] == factions
    _, _, width, height = _region(UPSTREAM["flags"], "Random")
    _, below = _png_size(REPO_ROOT / "mods/ra2/uibits/buttons.png")
    for index, faction in enumerate(factions):
        assert _region(OURS["flags"], faction) == (index * width, below, width, height)
