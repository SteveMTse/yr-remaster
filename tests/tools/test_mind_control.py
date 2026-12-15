"""Tests for tools/import/mind_control.py: how a controller holds units (D-056) and the overload (D-057)."""

from __future__ import annotations

import pathlib
import sys
from collections.abc import Sequence

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))

import mind_control as mc
from conversions import ConversionError


def test_a_capacity_of_one_lets_its_unit_go_to_take_another() -> None:
    assert mc.controller(1, False) == mc.Controller(1, True, None)


def test_a_larger_capacity_refuses_when_full_and_stops_firing() -> None:
    assert mc.controller(3, False) == mc.Controller(3, False, 3)


@pytest.mark.parametrize("damage", [5, 0])
def test_an_infinite_weapon_holds_without_limit_whatever_its_damage(damage: int) -> None:
    assert mc.controller(damage, True) == mc.Controller(0, False, None)


@pytest.mark.parametrize("damage", [0, -2])
def test_a_weapon_that_could_hold_no_unit_is_an_error(damage: int) -> None:
    with pytest.raises(ConversionError):
        mc.controller(damage, False)


def test_a_gate_alone_lets_the_armament_fire_below_the_count() -> None:
    assert mc.fire_gate("mindcontrolling", 3, None) == "mindcontrolling < 3"


@pytest.mark.parametrize("existing", ["", "   "])
def test_an_empty_existing_condition_counts_as_none(existing: str) -> None:
    assert mc.fire_gate("mindcontrolling", 3, existing) == "mindcontrolling < 3"


def test_an_existing_condition_keeps_its_meaning_in_parentheses() -> None:
    assert mc.fire_gate("mindcontrolling", 3, "!empdisable || ammo") == (
        "(!empdisable || ammo) && mindcontrolling < 3"
    )


def test_the_blanks_around_an_existing_condition_go() -> None:
    assert mc.fire_gate("held", 2, "  ammo ") == "(ammo) && held < 2"


def test_the_lowest_gate_lets_an_armament_fire_while_it_holds_none() -> None:
    assert mc.fire_gate("held", 1, None) == "held < 1"


@pytest.mark.parametrize("below", [0, -1])
def test_a_gate_below_one_is_an_error_as_the_armament_could_never_fire(below: int) -> None:
    with pytest.raises(ValueError):
        mc.fire_gate("held", below, None)


def test_three_harmful_levels_are_read_by_position() -> None:
    assert mc.overload_levels((2, 5, 9), (10, 20, 40), (30, 20, 10)) == (
        mc.OverloadLevel(0, 2, 10, 30),
        mc.OverloadLevel(2, 5, 20, 20),
        mc.OverloadLevel(5, None, 40, 10),
    )


def test_a_level_of_zero_damage_is_left_out() -> None:
    assert mc.overload_levels((2, 5, 9), (0, 20, 40), (30, 20, 10)) == (
        mc.OverloadLevel(2, 5, 20, 20),
        mc.OverloadLevel(5, None, 40, 10),
    )


def test_every_damage_zero_leaves_no_harmful_level() -> None:
    assert mc.overload_levels((2, 5), (0, 0), (30, 20)) == ()


def test_a_first_count_of_zero_leaves_the_first_level_out() -> None:
    assert mc.overload_levels((0, 4), (5, 7), (10, 12)) == (mc.OverloadLevel(0, None, 7, 12),)


def test_a_single_level_holds_above_none_with_no_upper_bound() -> None:
    assert mc.overload_levels((3,), (8,), (15,)) == (mc.OverloadLevel(0, None, 8, 15),)


def test_the_lists_are_taken_as_any_sequences() -> None:
    assert mc.overload_levels([2, 5], [1, 2], [3, 4]) == mc.overload_levels((2, 5), (1, 2), (3, 4))


@pytest.mark.parametrize(
    ("counts", "damages", "intervals"),
    [
        ([], [], []),
        ((2, 5), (1,), (3, 4)),
        ((5, 5), (1, 2), (2, 3)),
        ((5, 3), (1, 2), (2, 3)),
        ((-1, 4), (1, 2), (2, 3)),
        ((2, 5), (-1, 2), (2, 3)),
        ((2, 5), (0, 3), (0, 10)),
    ],
)
def test_bad_overload_lists_raise_a_conversion_error(
    counts: Sequence[int], damages: Sequence[int], intervals: Sequence[int]
) -> None:
    with pytest.raises(ConversionError):
        mc.overload_levels(counts, damages, intervals)


def test_the_first_level_needs_more_than_none_and_no_more_than_its_count() -> None:
    assert mc.overload_condition("mindcontrolling", mc.OverloadLevel(0, 2, 10, 30)) == (
        "mindcontrolling > 0 && mindcontrolling <= 2"
    )


def test_a_later_level_needs_more_than_the_count_before_and_no_more_than_its_own() -> None:
    assert mc.overload_condition("mindcontrolling", mc.OverloadLevel(2, 5, 20, 20)) == (
        "mindcontrolling > 2 && mindcontrolling <= 5"
    )


def test_the_last_level_has_no_upper_bound() -> None:
    assert mc.overload_condition("mindcontrolling", mc.OverloadLevel(5, None, 40, 10)) == (
        "mindcontrolling > 5"
    )


def test_the_condition_takes_its_name_as_given() -> None:
    assert mc.overload_condition("held", mc.OverloadLevel(1, None, 2, 3)) == "held > 1"
