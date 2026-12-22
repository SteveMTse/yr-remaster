"""Tests for the gas's wind step in tools/import/conversions.py, worked by hand from ModEnc's offsets."""

from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))
import conversions as c


@pytest.mark.parametrize(
    "direction,effect,wind",
    [
        ("0", "1", "6, -6, 0"),
        ("1", "1", "11, 0, 0"),
        ("2", "1", "6, 6, 0"),
        ("3", "1", "0, 11, 0"),
        ("4", "1", "-6, 6, 0"),
        ("5", "1", "-11, 0, 0"),
        ("6", "1", "-6, -6, 0"),
        ("7", "1", "0, -11, 0"),
        ("4", "10", "-57, 57, 0"),
        ("1", "3", "34, 0, 0"),
    ],
)
def test_the_wind_moves_a_puff_by_its_direction_and_effect(direction: str, effect: str, wind: str) -> None:
    assert c.gas_wind(direction, effect) == wind


@pytest.mark.parametrize(
    "direction,wind",
    [
        ("1", "91, 0, 0"),
        ("5", "-91, 0, 0"),
    ],
)
def test_a_tie_rounds_away_from_nothing(direction: str, wind: str) -> None:
    assert c.gas_wind(direction, "8") == wind


@pytest.mark.parametrize("direction", ["0", "3", "6"])
def test_no_wind_effect_leaves_a_puff_still(direction: str) -> None:
    assert c.gas_wind(direction, "0") == "0, 0, 0"


@pytest.mark.parametrize("direction", ["8", "-1", "north"])
def test_a_direction_off_the_compass_is_refused(direction: str) -> None:
    with pytest.raises(c.ConversionError):
        c.gas_wind(direction, "1")


@pytest.mark.parametrize("effect", ["11", "-1", "strong"])
def test_a_wind_effect_out_of_range_is_refused(effect: str) -> None:
    with pytest.raises(c.ConversionError):
        c.gas_wind("0", effect)
