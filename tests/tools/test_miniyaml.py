"""Tests for tools/import/miniyaml.py."""

from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))
import miniyaml
from miniyaml import Node

HEADER = "# A test header.\n"


def leaf(value: str) -> Node:
    """A node with a value and no children."""
    return Node(value, {})


def test_render_sorts_top_level_keys_and_indents_children() -> None:
    """An import that changes nothing must rewrite its file byte for byte, whatever order it built it in."""
    tree = {
        "b": Node(None, {"Health": Node(None, {"HP": leaf("1")})}),
        "a": Node(None, {"Valued": Node(None, {"Cost": leaf("2")}), "X": leaf("y")}),
    }
    assert miniyaml.render(tree, HEADER) == (
        HEADER + "\na:\n\tValued:\n\t\tCost: 2\n\tX: y\n" + "\nb:\n\tHealth:\n\t\tHP: 1\n"
    )


def test_render_keeps_the_order_of_a_list_that_is_shown_in_it() -> None:
    tree = {"b": leaf("1"), "a": leaf("2")}
    assert miniyaml.render(tree, HEADER, keeps_order=True) == HEADER + "\nb: 1\n" + "\na: 2\n"


def test_render_writes_a_value_and_children_on_one_node() -> None:
    """A warhead names its type on its own line and holds its fields below it."""
    tree = {"TGUN": Node(None, {"Warhead@1Dam": Node("SpreadDamage", {"Damage": leaf("27")})})}
    assert miniyaml.render(tree, HEADER) == HEADER + "\nTGUN:\n\tWarhead@1Dam: SpreadDamage\n\t\tDamage: 27\n"


def test_render_of_nothing_is_the_header() -> None:
    """An import with nothing to write still writes a file the engine can load."""
    assert miniyaml.render({}, HEADER) == HEADER


def test_a_hash_in_a_value_starts_no_comment() -> None:
    tree = {"waltz": Node("Waltz #2 #3", {"Name": leaf("#1")})}
    assert miniyaml.render(tree, HEADER) == HEADER + "\nwaltz: Waltz \\#2 \\#3\n\tName: \\#1\n"


@pytest.mark.parametrize(
    "tree",
    [
        {"a": Node(None, {"B": leaf(" x")})},
        {"a": Node(None, {"B": leaf("")})},
        {"a": Node(None, {"B": leaf("x\ny")})},
        {"a": Node(None, {"B:C": leaf("x")})},
        {"a": Node(None, {"B#C": leaf("x")})},
        {"a b\n": Node(None, {"B": leaf("x")})},
        {"a\nb": Node(None, {"B": leaf("x")})},
        {"": Node(None, {})},
    ],
)
def test_render_refuses_text_miniyaml_cannot_hold(tree: miniyaml.Tree) -> None:
    """MiniYaml has no quoting, so such text would be read back as something else."""
    with pytest.raises(miniyaml.MiniYamlError, match="cannot write"):
        miniyaml.render(tree, HEADER)
