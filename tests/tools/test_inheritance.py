"""Tests for tools/import/inheritance.py: removals through Inherits, on shapes of our own."""

from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))

import inheritance
from inheritance import InheritanceError, Shape

# A parent with the trait T, a child of it, and a template that also gives T.
PARENT: Shape = (("T", None), ("Health", None))
CHILD: Shape = (("Inherits", "p"),)
TEMPLATE: Shape = (("T", None),)


def _write(
    shapes: dict[str, Shape], traits: dict[str, set[str]], wanted: dict[str, list[str]]
) -> dict[str, tuple[str, ...]]:
    return inheritance.removals_to_write(
        shapes, {name: frozenset(keys) for name, keys in traits.items()}, wanted
    )


# Reading the shapes


def test_shapes_are_read_as_tuples_of_pairs() -> None:
    data = {"c": [["Inherits", "p"], ["Inherits@q", "^Q"], ["-Health", None], ["T", None]], "^Q": []}
    assert inheritance.shapes_from_json(data) == {
        "c": (("Inherits", "p"), ("Inherits@q", "^Q"), ("-Health", None), ("T", None)),
        "^Q": (),
    }


@pytest.mark.parametrize(
    ("data", "message"),
    [
        pytest.param([], "shapes: not an object", id="not an object"),
        pytest.param({"c": {}}, "shapes: c: not an array of [key, parent] pairs", id="shape not an array"),
        pytest.param({"c": [["T"]]}, "shapes: c: not an array of [key, parent] pairs", id="pair too short"),
        pytest.param(
            {"c": [["T", None, None]]}, "shapes: c: not an array of [key, parent] pairs", id="pair too long"
        ),
        pytest.param({"c": ["T"]}, "shapes: c: not an array of [key, parent] pairs", id="pair not an array"),
        pytest.param({"c": [[3, None]]}, "shapes: c: not an array of [key, parent] pairs", id="key not text"),
        pytest.param({"c": [["Inherits", None]]}, "shapes: c: Inherits names no parent", id="no parent"),
        pytest.param(
            {"c": [["Inherits@q", 3]]}, "shapes: c: Inherits@q names no parent", id="parent not text"
        ),
        pytest.param(
            {"c": [["T", "p"]]}, "shapes: c: T names a parent, but isn't an Inherits", id="trait with parent"
        ),
        pytest.param(
            {"c": [["InheritsAll", "p"]]},
            "shapes: c: InheritsAll names a parent, but isn't an Inherits",
            id="key that only starts like Inherits",
        ),
    ],
)
def test_malformed_shapes_are_refused(data: object, message: str) -> None:
    with pytest.raises(InheritanceError) as error:
        inheritance.shapes_from_json(data)
    assert str(error.value) == message


# Whom an actor inherits


def test_ancestors_are_those_inherited_straight_and_through_others() -> None:
    shapes: dict[str, Shape] = {
        "c": (("Inherits", "p"), ("T", None), ("Inherits@q", "^Q")),
        "p": (("Inherits", "g"),),
        "g": (("Inherits", "^Q"),),
        "^Q": (),
        "other": (("Inherits", "c"),),
    }
    assert inheritance.ancestors(shapes, "c") == {"p", "g", "^Q"}


def test_a_parent_that_a_later_inherits_replaces_is_no_ancestor() -> None:
    shapes: dict[str, Shape] = {"c": (("Inherits", "p"), ("Inherits", "q"))}
    assert inheritance.ancestors(shapes, "c") == {"q"}


def test_an_actor_without_a_shape_inherits_no_one() -> None:
    assert inheritance.ancestors({}, "c") == frozenset()


# Writing removals


def test_without_shapes_every_wanted_trait_is_written_in_wanted_order() -> None:
    written = _write({}, {"a": {"T", "U", "V"}}, {"a": ["V", "T"]})
    assert written == {"a": ("V", "T")}


def test_a_child_doesnt_remove_what_its_parents_removal_took() -> None:
    written = _write(
        {"p": PARENT, "c": CHILD}, {"p": {"T", "Health"}, "c": {"T", "Health"}}, {"p": ["T"], "c": ["T"]}
    )
    assert written == {"p": ("T",), "c": ()}


def test_a_removal_reaches_down_through_templates_and_generations() -> None:
    shapes = {
        "p": PARENT,
        "^Mid": (("Inherits", "p"),),
        "c": (("Inherits", "^Mid"),),
        "g": (("Inherits", "c"),),
    }
    traits = {name: {"T", "Health"} for name in ("p", "c", "g")}
    written = _write(shapes, traits, {"g": ["T"], "c": ["T"], "p": ["T"]})
    assert written == {"g": (), "c": (), "p": ("T",)}


def test_a_child_that_gives_itself_the_trait_again_removes_it_too() -> None:
    shapes = {"p": PARENT, "c": (("Inherits", "p"), ("T", None))}
    written = _write(shapes, {"p": {"T", "Health"}, "c": {"T", "Health"}}, {"p": ["T"], "c": ["T"]})
    assert written == {"p": ("T",), "c": ("T",)}


@pytest.mark.parametrize(
    "child",
    [
        pytest.param((("Inherits", "p"), ("Inherits@q", "^Q")), id="other parent after"),
        pytest.param((("Inherits@q", "^Q"), ("Inherits", "p")), id="other parent before"),
    ],
)
def test_a_child_that_has_the_trait_from_another_parent_removes_it_too(child: Shape) -> None:
    shapes = {"p": PARENT, "^Q": TEMPLATE, "c": child}
    written = _write(shapes, {"p": {"T", "Health"}, "c": {"T", "Health"}}, {"p": ["T"], "c": ["T"]})
    assert written == {"p": ("T",), "c": ("T",)}


def test_a_child_whose_own_flags_keep_the_trait_is_refused() -> None:
    traits = {"p": {"T", "Health"}, "c": {"T", "Health"}}
    with pytest.raises(InheritanceError, match=r"^c: .*\bT\b"):
        _write({"p": PARENT, "c": CHILD}, traits, {"p": ["T"]})


def test_a_child_that_removes_the_trait_itself_keeps_nothing_to_lose() -> None:
    shapes = {"p": PARENT, "c": (("Inherits", "p"), ("-T", None))}
    written = _write(shapes, {"p": {"T", "Health"}, "c": {"Health"}}, {"p": ["T"]})
    assert written == {"p": ("T",)}


def test_a_later_inherits_with_the_same_key_replaces_the_parent() -> None:
    # The engine merges the two Inherits into one that names q, so c never had p's T.
    shapes = {"p": PARENT, "q": (("U", None),), "c": (("Inherits", "p"), ("Inherits", "q"))}
    written = _write(shapes, {"p": {"T", "Health"}, "q": {"U"}, "c": {"U"}}, {"p": ["T"]})
    assert written == {"p": ("T",)}


def test_a_later_inherits_with_the_same_key_takes_the_earlier_ones_place() -> None:
    # Files that give c its parent twice: the engine merges the later Inherits into the earlier one where it
    # stands, so the removal that follows it takes T from q, the parent that wins.
    shapes = {
        "p": PARENT,
        "q": (("T", None), ("U", None)),
        "c": (("Inherits", "p"), ("-T", None), ("Inherits", "q")),
    }
    written = _write(shapes, {"p": {"T", "Health"}, "q": {"T", "U"}, "c": {"U"}}, {"c": ["U"]})
    assert written == {"c": ("U",)}


def test_shapes_that_resolve_to_other_traits_than_the_index_are_refused() -> None:
    with pytest.raises(InheritanceError, match=r"^c: "):
        _write({"p": PARENT, "c": CHILD}, {"p": {"T", "Health"}, "c": {"U"}}, {})


def test_a_parent_the_shapes_dont_describe_is_refused() -> None:
    with pytest.raises(InheritanceError, match=r"^c: .*\bnobody\b"):
        _write({"c": (("Inherits", "nobody"),)}, {"c": set()}, {})


def test_an_actor_neither_the_shapes_nor_the_index_describe_is_refused() -> None:
    with pytest.raises(InheritanceError, match=r"^ghost: wants removals, but neither a shape nor the index"):
        _write({}, {"a": {"T"}}, {"ghost": ["T"]})


def test_a_shape_that_inherits_itself_is_refused() -> None:
    shapes: dict[str, Shape] = {"a": (("Inherits", "^B"),), "^B": (("Inherits", "a"),)}
    with pytest.raises(InheritanceError, match="inherits itself"):
        _write(shapes, {"a": set()}, {})


def test_a_template_no_actor_inherits_changes_nothing() -> None:
    shapes = {"^Unused": (("Inherits", "p"), ("-Health", None)), "p": PARENT}
    written = _write(shapes, {"p": {"T", "Health"}}, {"p": ["T"]})
    assert written == {"p": ("T",)}
