"""Tests for tools/import/conversions.py, worked by hand from the original's arithmetic."""

from __future__ import annotations

import pathlib
import sys
from collections.abc import Callable

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))

import conversions as c

ONE = 1 << 16


@pytest.mark.parametrize(
    ("text", "raw"),
    [
        ("0", 0),
        ("1", ONE),
        ("2.5", 2 * ONE + ONE // 2),
        (".5", ONE // 2),
        ("5.", 5 * ONE),
        ("1.83", ONE + 83 * ONE // 100),
        ("0.333", 333 * ONE // 1000),
        ("50%", ONE // 2),
        ("33%", 33 * ONE // 100),
        ("150%", 3 * ONE // 2),
        (" 7 ", 7 * ONE),
        ("65535", 65535 * ONE),
    ],
)
def test_fixed_reads_like_the_original(text: str, raw: int) -> None:
    assert c.fixed(text) == raw


def test_fixed_truncates_the_fraction() -> None:
    assert c.fixed("0.99999999") == 65535
    assert c.fixed("0.00001") == 0


@pytest.mark.parametrize(
    "text", ["", ".", "%", "-1", "+1", "1.2.3", "1 .5", "5 %", "1e3", "65536", "٣", "1,5", "x"]
)
def test_fixed_rejects(text: str) -> None:
    with pytest.raises(c.ConversionError, match="fixed point"):
        c.fixed(text)


@pytest.mark.parametrize(
    ("cells", "wdist"),
    [
        ("0", "0c0"),
        ("1", "1c0"),
        ("5", "5c0"),
        ("1.5", "1c512"),
        # 1.83 -> 1 + 54394/65536 cells -> 468.48 leptons -> 468 -> 1872 WDist.
        ("1.83", "1c848"),
        # 5.75 is exact: 1472 leptons.
        ("5.75", "5c768"),
        # 0.002 cells -> 131/65536 -> 0.51 leptons, rounded half up to 1.
        ("0.002", "0c4"),
        ("12", "12c0"),
    ],
)
def test_cells_to_wdist(cells: str, wdist: str) -> None:
    assert c.cells_to_wdist(cells) == wdist


def test_rounding_is_half_up_on_whole_leptons() -> None:
    # 1/512 cell is exactly half a lepton: 128 * 256 / 65536 = 0.5 -> 1.
    assert c.cells_to_wdist(".001953125") == "0c4"
    # One unit of the fraction less is below half.
    assert c.cells_to_wdist(".0019531") == "0c0"


@pytest.mark.parametrize("text", ["50%", "-2", "x", ""])
def test_cells_reject(text: str) -> None:
    with pytest.raises(c.ConversionError):
        c.cells_to_wdist(text)


@pytest.mark.parametrize(
    ("text", "value"),
    [("100%", 100), ("0%", 0), ("33%", 33), ("250%", 250), ("0", 0), ("1", 100), (".5", 50), ("0.333", 33)],
)
def test_percent(text: str, value: int) -> None:
    assert c.percent(text) == value


@pytest.mark.parametrize(("text", "value"), [("0", 0), ("125", 125), ("-100", -100), ("+5", 5), (" 42 ", 42)])
def test_integer(text: str, value: int) -> None:
    assert c.integer(text) == value


@pytest.mark.parametrize("text", ["", "1.5", "1 0", "0x10", "٣", "--1"])
def test_integer_rejects(text: str) -> None:
    with pytest.raises(c.ConversionError, match="integer"):
        c.integer(text)


def test_scaled_values() -> None:
    assert c.frames_to_ticks("60") == 60
    assert c.speed("4") == 60
    assert c.speed("0") == 0
    assert c.facing_rate("5") == 20


@pytest.mark.parametrize("function", [c.frames_to_ticks, c.speed, c.facing_rate])
def test_scaled_values_reject_negatives(function: Callable[[str], int]) -> None:
    with pytest.raises(c.ConversionError):
        function("-1")


def test_armor_names() -> None:
    assert c.ARMOR_ORDER[0] == "none"
    assert c.ARMOR_ORDER[-2:] == ("special_1", "special_2")
    assert len(c.ARMOR_ORDER) == 11
    assert c.armor("steel") == "Steel"
    assert c.armor(" Concrete ") == "Concrete"
    assert c.armor("SPECIAL_1") == "Drone"
    assert c.armor("special_2") == "Rocket"
    assert list(c.ARMOR_NAMES.values()) == [
        "None",
        "Flak",
        "Plate",
        "Light",
        "Medium",
        "Heavy",
        "Wood",
        "Steel",
        "Concrete",
        "Drone",
        "Rocket",
    ]
    with pytest.raises(c.ConversionError, match="armor"):
        c.armor("special_3")


def test_versus() -> None:
    table = c.versus("100%,80%,70%,50%,25%,25%,75%,50%,25%,0,1")
    assert table == {
        "None": 100,
        "Flak": 80,
        "Plate": 70,
        "Light": 50,
        "Medium": 25,
        "Heavy": 25,
        "Wood": 75,
        "Steel": 50,
        "Concrete": 25,
        "Drone": 0,
        "Rocket": 100,
    }
    assert list(table) == list(c.ARMOR_NAMES.values())


@pytest.mark.parametrize("text", ["100%," * 9 + "100%", "100%," * 11 + "100%", "100%," * 10 + "x"])
def test_versus_rejects(text: str) -> None:
    with pytest.raises(c.ConversionError):
        c.versus(text)


def test_conversions_by_name() -> None:
    values = c.CONVERSIONS
    assert set(values) == {"integer", "cells", "frames", "speed", "facing_rate", "armor"}
    assert values["integer"]("-50") == "-50"
    assert values["cells"]("1.5") == "1c512"
    assert values["frames"]("20") == "20"
    assert values["speed"]("6") == "90"
    assert values["facing_rate"]("5") == "20"
    assert values["armor"]("wood") == "Wood"
