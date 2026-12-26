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


@pytest.mark.parametrize(
    ("cells", "wdist"), [("1.5", "1c512"), ("10", "10c0"), ("10.5", "10c0"), ("11", "10c0"), ("400", "10c0")]
)
def test_nobody_sees_farther_than_the_table_of_the_original(cells: str, wdist: str) -> None:
    assert c.sight(cells) == wdist


@pytest.mark.parametrize("text", ["50%", "-2", "x", ""])
def test_cells_reject(text: str) -> None:
    for convert in (c.cells_to_wdist, c.sight):
        with pytest.raises(c.ConversionError):
            convert(text)


@pytest.mark.parametrize(
    ("text", "value"),
    [("100%", 100), ("0%", 0), ("33%", 33), ("250%", 250), ("0", 0), ("1", 100), (".5", 50), ("0.333", 33)],
)
def test_percent(text: str, value: int) -> None:
    assert c.percent(text) == value


@pytest.mark.parametrize(
    ("text", "value"),
    [("0", 0), ("100", 100), ("37", 37), (" 37 ", 37), ("+5", 5), ("37%", 37), ("100%", 100)],
)
def test_whole_percent(text: str, value: int) -> None:
    assert c.whole_percent(text) == value


@pytest.mark.parametrize(
    ("text", "value"),
    [
        ("1", 100),
        ("2", 50),
        ("4", 25),
        ("0.5", 200),
        (".25", 400),
        ("1.25", 80),
        ("1.5", 67),
        ("3", 33),
        ("8", 13),
        (" 2 ", 50),
        ("200", 1),
    ],
)
def test_reciprocal_percent(text: str, value: int) -> None:
    assert c.reciprocal_percent(text) == value


@pytest.mark.parametrize("text", ["0", "0.0", "-2", "", "x", "50%", "201"])
def test_reciprocal_percent_rejects(text: str) -> None:
    with pytest.raises(c.ConversionError):
        c.reciprocal_percent(text)


def test_reciprocal_percent_is_a_mapping_conversion() -> None:
    assert c.CONVERSIONS["reciprocal_percent"]("2") == "50"


@pytest.mark.parametrize("text", ["101", "-1", "0.5", ".5", "150%", "-5%", "", "x"])
def test_whole_percent_rejects(text: str) -> None:
    with pytest.raises(c.ConversionError):
        c.whole_percent(text)


@pytest.mark.parametrize(("text", "value"), [("0", 0), ("125", 125), ("-100", -100), ("+5", 5), (" 42 ", 42)])
def test_integer(text: str, value: int) -> None:
    assert c.integer(text) == value


@pytest.mark.parametrize("text", ["", "1.5", "1 0", "0x10", "٣", "--1"])
def test_integer_rejects(text: str) -> None:
    with pytest.raises(c.ConversionError, match="integer"):
        c.integer(text)


@pytest.mark.parametrize(("text", "value"), [("1", 1), (" 3 ", 3), ("+2", 2)])
def test_build_limit(text: str, value: int) -> None:
    assert c.build_limit(text) == value


@pytest.mark.parametrize(
    ("text", "message"),
    [("0", "not a limit"), ("-1", "not a limit"), ("x", "not an integer"), ("", "not an integer")],
)
def test_build_limit_rejects(text: str, message: str) -> None:
    with pytest.raises(c.ConversionError, match=message):
        c.build_limit(text)


def test_build_limit_is_registered() -> None:
    assert c.CONVERSIONS["build_limit"]("4") == "4"


@pytest.mark.parametrize(("text", "value"), [("0", 0), (" 5 ", 5), ("16", 16), ("17", 16), ("40", 16)])
def test_guard_range_ends_where_the_original_looks_no_farther(text: str, value: int) -> None:
    assert c.guard_range(text) == value


def test_guard_range_rejects_what_isnt_a_number_of_cells() -> None:
    with pytest.raises(c.ConversionError, match="not an integer"):
        c.guard_range("5.5")


def test_guard_range_is_registered() -> None:
    assert c.CONVERSIONS["guard_range"]("40") == "16"


def test_scaled_values() -> None:
    assert c.frames_to_ticks("60") == 60
    assert c.speed("0") == 0
    assert c.facing_rate("5") == 20
    assert c.leptons("64") == 256
    assert c.leptons(" 7 ") == 28


@pytest.mark.parametrize(("text", "expected"), [("0", 0), ("0.2", 20), (".05", 5), ("1.5", 150), ("2", 200)])
def test_an_exact_share_is_a_whole_percentage(text: str, expected: int) -> None:
    assert c.exact_percent(text) == expected


@pytest.mark.parametrize("text", ["0.125", "-0.2", "20%", "x", ""])
def test_a_share_that_a_percentage_cant_hold_is_refused(text: str) -> None:
    with pytest.raises(c.ConversionError):
        c.exact_percent(text)


@pytest.mark.parametrize(("text", "expected"), [("0", 0), ("0.99", 0), ("1", 1), ("2.5", 2), ("3.999", 3)])
def test_whole_cells_drop_the_fraction(text: str, expected: int) -> None:
    assert c.whole_cells(text) == expected


@pytest.mark.parametrize("text", ["50%", "x", ""])
def test_whole_cells_refuse_what_isnt_a_distance(text: str) -> None:
    with pytest.raises(c.ConversionError):
        c.whole_cells(text)


@pytest.mark.parametrize(("text", "expected"), [("1", 0), ("2", 0), ("3", 1), ("450", 448)])
def test_a_trickle_pays_after_the_frames_given(text: str, expected: int) -> None:
    assert c.trickle_interval(text) == expected


@pytest.mark.parametrize("text", ["0", "-1", "x"])
def test_a_trickle_needs_a_frame_between_payments(text: str) -> None:
    with pytest.raises(c.ConversionError):
        c.trickle_interval(text)


@pytest.mark.parametrize(("text", "expected"), [("126", 504), ("127", 508), ("128", 508), ("255", 508)])
def test_a_turn_rate_is_held_to_the_originals_most(text: str, expected: int) -> None:
    assert c.facing_rate(text) == expected


@pytest.mark.parametrize("function", [c.frames_to_ticks, c.speed, c.facing_rate, c.leptons])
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


@pytest.mark.parametrize(
    ("text", "written"),
    [("0.35", "0.35"), ("-0.15", "-0.15"), ("0,075", "0.075"), (" 2 ", "2"), (".5", "0.5"), ("-0", "0")],
)
def test_light(text: str, written: str) -> None:
    """A lamp may take light away, and a comma counts as a point."""
    assert c.CONVERSIONS["light"](text) == written


@pytest.mark.parametrize("text", ["", "-", "--1", "1.2.3", "bright"])
def test_light_rejects(text: str) -> None:
    with pytest.raises(c.ConversionError, match="an amount of light"):
        c.light(text)


@pytest.mark.parametrize(
    ("text", "chance"),
    [("BuildingType", "25"), (" buildingtype ", "25"), ("UnitType", "0"), ("AircraftType", "0"), ("", "0")],
)
def test_engineer_chance(text: str, chance: str) -> None:
    """Only a building that builds buildings may let an engineer out (D-155)."""
    assert c.CONVERSIONS["engineer_chance"](text) == chance


def test_conversions_by_name() -> None:
    """The mapping table may name exactly these conversions."""
    assert set(c.CONVERSIONS) == {
        "integer",
        "count",
        "engineer_chance",
        "prone_type",
        "yes_percent",
        "rank_percent",
        "cells",
        "sight",
        "frames",
        "trickle_interval",
        "build_limit",
        "guard_range",
        "leptons",
        "light",
        "speed",
        "facing_rate",
        "armor",
        "minutes",
        "percent",
        "exact_percent",
        "whole_cells",
        "reciprocal_percent",
        "whole_percent",
        "build_pace",
        "build_duration",
        "factory_paces",
        "csf_key",
        "announcement",
        "actor_name",
        "pitch",
        "launch_pitch",
        "acceleration",
        "lepton_rate",
        "climb_rate",
        "jumpjet_height",
        "occupier_cargo",
        "omni_crush_classes",
        "powerup_share",
        "powerup_amount",
        "boolean",
        "period_minutes",
    }


def test_build_pace() -> None:
    assert c.build_pace("1.0") == 150
    assert c.build_pace(".25") == 38
    assert c.CONVERSIONS["build_pace"]("2") == "300"


@pytest.mark.parametrize("text", ["", "0", "quick", ".001"])
def test_build_pace_rejects(text: str) -> None:
    with pytest.raises(c.ConversionError):
        c.build_pace(text)


def test_build_duration() -> None:
    assert c.build_duration("1.0") == 60
    assert c.build_duration("2.5") == 150
    assert c.CONVERSIONS["build_duration"](".42") == "25"


@pytest.mark.parametrize("text", ["", "0", "slow"])
def test_build_duration_rejects(text: str) -> None:
    with pytest.raises(c.ConversionError):
        c.build_duration(text)


def test_factory_paces() -> None:
    assert c.factory_paces(".5") == [100, 50, 25, 13, 6, 3, 2]
    assert c.factory_paces("1") == [100] * 7
    assert c.CONVERSIONS["factory_paces"](".5") == "100, 50, 25, 13, 6, 3, 2"


@pytest.mark.parametrize("text", ["", "0", "many", ".1"])
def test_factory_paces_rejects(text: str) -> None:
    with pytest.raises(c.ConversionError):
        c.factory_paces(text)


def test_announcement() -> None:
    assert c.announcement(" EVA_UnitLost ") == "UnitLost"
    assert c.announcement("eva_UnitLost") == "UnitLost"


@pytest.mark.parametrize("text", ["", "UnitLost", "EVA_", "EVA_Unit Lost"])
def test_announcement_rejects(text: str) -> None:
    with pytest.raises(c.ConversionError, match="announcer's event"):
        c.announcement(text)


@pytest.mark.parametrize(
    ("text", "ticks"),
    [
        ("10", 15000),
        ("0.5", 750),
        (" 7 ", 10500),
        # 187.5 ticks exactly, rounded up.
        ("0.125", 188),
        # 1.5 ticks as written, but the fraction reads as 65/65536 of a minute: 1.49 ticks.
        ("0.001", 1),
    ],
)
def test_minutes_to_ticks(text: str, ticks: int) -> None:
    """Support powers charge for the time the original gives them, its rounding included."""
    assert c.minutes_to_ticks(text) == ticks


@pytest.mark.parametrize("text", ["-1", "abc", "5%"])
def test_minutes_to_ticks_rejects(text: str) -> None:
    """A time the original can't read must stop the import, not charge a power for some other time."""
    with pytest.raises(c.ConversionError):
        c.minutes_to_ticks(text)


@pytest.mark.parametrize(
    ("text", "key"),
    [
        ("Name:GuardianGI", "csf-name-guardiangi"),
        (" Name:E1 ", "csf-name-e1"),
        # Characters outside [a-z0-9_-] become dashes; the rest is lower-cased.
        ("Name_E1", "csf-name_e1"),
        ("A-B c", "csf-a-b-c"),
    ],
)
def test_csf_key(text: str, key: str) -> None:
    """An actor's name must point at the key the string import wrote its label under."""
    assert c.csf_key(text) == key


@pytest.mark.parametrize("text", ["", " ", "  "])
def test_csf_key_rejects(text: str) -> None:
    """A missing label has no key to point at."""
    with pytest.raises(c.ConversionError):
        c.csf_key(text)


@pytest.mark.parametrize(
    ("text", "name"),
    [("BPLN", "bpln"), (" V3ROCKET ", "v3rocket"), ("DMisl", "dmisl"), ("E1_2", "e1_2"), ("a-b", "a-b")],
)
def test_actor_name(text: str, name: str) -> None:
    """A key that names another type must name the actor the YAML defines."""
    assert c.actor_name(text) == name


@pytest.mark.parametrize("text", ["", "  ", "BPLN,BPLN", "B PLN", "BPLN;", "\u00c4X"])
def test_actor_name_rejects(text: str) -> None:
    """A value that isn't one plain type name names no actor."""
    with pytest.raises(c.ConversionError):
        c.actor_name(text)


@pytest.mark.parametrize(
    ("text", "steps"),
    [("0", 0), ("1", 256), ("0.25", 64), (".75", 192), ("0.3", 77), ("0.123", 31), (" 1. ", 256)],
)
def test_pitch(text: str, steps: int) -> None:
    """A pitch is a fraction of a right angle, written in WAngle steps and rounded half up."""
    assert c.pitch(text) == steps


@pytest.mark.parametrize("text", ["1.01", "-0.1", "25%", "", ".", "x"])
def test_pitch_rejects(text: str) -> None:
    """Only a plain decimal from level to straight up is a pitch."""
    with pytest.raises(c.ConversionError):
        c.pitch(text)


@pytest.mark.parametrize(("text", "steps"), [("0", 0), ("0.4", 102), ("0.998", 255)])
def test_launch_pitch(text: str, steps: int) -> None:
    """A launch pitch is a pitch like any other, up to the last step short of straight up."""
    assert c.launch_pitch(text) == steps


@pytest.mark.parametrize(
    ("text", "value"),
    [("4", 40), ("3", 28), ("1", 8), ("99", 1012), ("100", 1020), ("250", 1020), (" 13 ", 132)],
)
def test_speed_is_whole_leptons_a_frame_of_a_share_of_the_top_speed(text: str, value: int) -> None:
    """A speed's share is made whole leptons, cut below 256 of them, four WDist each."""
    assert c.speed(text) == value


@pytest.mark.parametrize("text", ["-1", "4.5", "x", ""])
def test_speed_rejects(text: str) -> None:
    with pytest.raises(c.ConversionError):
        c.speed(text)


@pytest.mark.parametrize("text", ["1", "1.0", "0.999", "1.01", "x"])
def test_launch_pitch_rejects(text: str) -> None:
    """A missile launched straight up, or rounded to it, has no arc to a target: the trait would refuse it."""
    with pytest.raises(c.ConversionError):
        c.launch_pitch(text)


@pytest.mark.parametrize(("text", "value"), [("0.6", 6), ("1.1", 11), ("2", 20), (".05", 1), ("150", 1536)])
def test_acceleration(text: str, value: int) -> None:
    """An acceleration is a speed's share gained each frame, uncut, in WDist and rounded half up."""
    assert c.acceleration(text) == value


@pytest.mark.parametrize("text", ["0", "0.02", ".04", "-1", "1e3", ""])
def test_acceleration_rejects(text: str) -> None:
    """An acceleration has to be a plain decimal that moves a missile at all."""
    with pytest.raises(c.ConversionError):
        c.acceleration(text)


@pytest.mark.parametrize(
    ("text", "value"),
    [
        ("5", 20),
        ("14", 56),
        ("0", 0),
        ("1.5", 6),
        ("2.625", 11),
        ("0.125", 1),
        ("0.1", 0),
        (" 7 ", 28),
        (".5", 2),
    ],
)
def test_lepton_rate(text: str, value: int) -> None:
    """A rate in leptons a frame is four WDist a lepton a tick, rounded half up."""
    assert c.lepton_rate(text) == value


@pytest.mark.parametrize("text", ["-1", "1e3", "", "x", "1,5"])
def test_lepton_rate_rejects(text: str) -> None:
    """A rate has to be a plain decimal, not below zero."""
    with pytest.raises(c.ConversionError):
        c.lepton_rate(text)


@pytest.mark.parametrize(
    ("text", "value"),
    [("0.035", 35), ("0.0125", 13), ("0.0124", 12), ("0", 0), ("1", 1000), (".5", 500), ("1.2", 1200)],
)
def test_thousandths(text: str, value: int) -> None:
    """A share is read exactly and written in thousandths, rounded half up."""
    assert c.thousandths(text) == value


@pytest.mark.parametrize("text", ["-0.1", "1e3", "", "x", "0,5", "5%"])
def test_thousandths_rejects(text: str) -> None:
    """A share has to be a plain decimal, not below zero."""
    with pytest.raises(c.ConversionError, match="a share"):
        c.thousandths(text)


@pytest.mark.parametrize(("text", "value"), [("5", 20), ("0.125", 1), ("2.625", 11)])
def test_climb_rate(text: str, value: int) -> None:
    """A climb is a rate in leptons a frame like any other."""
    assert c.climb_rate(text) == value


@pytest.mark.parametrize("text", ["0", "0.1", "-1", "x"])
def test_climb_rate_rejects(text: str) -> None:
    """A climb that rounds to nothing would never lift its vehicle."""
    with pytest.raises(c.ConversionError):
        c.climb_rate(text)


@pytest.mark.parametrize(("text", "value"), [("208", 832), ("500", 2000), (" 1024 ", 4096)])
def test_jumpjet_height(text: str, value: int) -> None:
    """A jumpjet height is four WDist a lepton, from the lowest one that isn't void."""
    assert c.jumpjet_height(text) == value


@pytest.mark.parametrize("text", ["207", "0", "-500", "2.5", "x"])
def test_jumpjet_height_rejects(text: str) -> None:
    """A height under 208 leptons is void, and a height is a whole number of leptons."""
    with pytest.raises(c.ConversionError):
        c.jumpjet_height(text)


@pytest.mark.parametrize("text", ["y", "Y", "t", "T", "1", "yes", "True", " y"])
def test_ini_bool_is_true(text: str) -> None:
    """The original reads a flag from its first letter, so any spelling of yes or true counts."""
    assert c.ini_bool(text) is True


@pytest.mark.parametrize("text", ["no", "false", "0", "", " ", "maybe"])
def test_ini_bool_is_false(text: str) -> None:
    """Anything else, an empty value included, reads as no."""
    assert c.ini_bool(text) is False


@pytest.mark.parametrize(
    ("text", "expected"), [("no", False), ("False", False), ("0", False), ("", True), ("maybe", True)]
)
def test_ini_bool_keeps_its_default_for_text_it_cant_read(text: str, expected: bool) -> None:
    """A flag that defaults to true reads as false only from a letter that says so."""
    assert c.ini_bool(text, default=True) is expected


@pytest.mark.parametrize("text", ["yes", "True", "1", " y", "no", "false", "0", " N"])
def test_is_ini_bool_accepts_what_the_original_reads(text: str) -> None:
    """Text whose first letter says yes or no is a boolean, whatever follows it."""
    assert c.is_ini_bool(text) is True


@pytest.mark.parametrize("text", ["", " ", "maybe", "2", "-1"])
def test_is_ini_bool_refuses_anything_else(text: str) -> None:
    """Text the original can't read is no boolean, an empty value among it."""
    assert c.is_ini_bool(text) is False


@pytest.mark.parametrize(
    ("text", "cargo"),
    [
        ("yes", "Occupier"),
        ("True", "Occupier"),
        ("1", "Occupier"),
        ("no", "Infantry"),
        ("false", "Infantry"),
        ("0", "Infantry"),
        ("", "Infantry"),
    ],
)
def test_occupier_cargo_reads_the_original_s_booleans(text: str, cargo: str) -> None:
    """A soldier that may occupy buildings boards with the garrisons' cargo type; any other, Infantry."""
    assert c.occupier_cargo(text) == cargo


@pytest.mark.parametrize(
    ("text", "classes"),
    [
        ("yes", "vehicle"),
        ("True", "vehicle"),
        ("1", "vehicle"),
        ("no", "vehicle, omnicrushable"),
        ("false", "vehicle, omnicrushable"),
        ("0", "vehicle, omnicrushable"),
        ("", "vehicle, omnicrushable"),
    ],
)
def test_omni_crush_resistance_keeps_the_vehicle_class(text: str, classes: str) -> None:
    """A resistant vehicle keeps the class vehicle: the engine reads an empty list as a missing one."""
    assert c.omni_crush_classes(text) == classes


@pytest.mark.parametrize(
    ("name", "text", "expected"),
    [
        ("integer", "-50", "-50"),
        ("cells", "1.5", "1c512"),
        ("sight", "11.5", "10c0"),
        ("frames", "20", "20"),
        ("trickle_interval", "20", "18"),
        ("speed", "6", "60"),
        ("leptons", "64", "256"),
        ("facing_rate", "5", "20"),
        ("armor", "wood", "Wood"),
        ("minutes", "10", "15000"),
        ("percent", "0.75", "75"),
        ("percent", "25%", "25"),
        ("exact_percent", "0.35", "35"),
        ("whole_cells", "2.9", "2"),
        ("whole_percent", "35", "35"),
        ("csf_key", "Name:E1", "csf-name-e1"),
        ("occupier_cargo", "yes", "Occupier"),
        ("occupier_cargo", "no", "Infantry"),
        ("omni_crush_classes", "yes", "vehicle"),
        ("omni_crush_classes", "no", "vehicle, omnicrushable"),
        ("actor_name", "BPLN", "bpln"),
        ("pitch", "0.25", "64"),
        ("acceleration", "0.6", "6"),
        ("lepton_rate", "2.5", "10"),
        ("climb_rate", "5", "20"),
        ("jumpjet_height", "500", "2000"),
    ],
)
def test_conversions_table(name: str, text: str, expected: str) -> None:
    """Each conversion the mapping table names writes the YAML text of its value."""
    assert c.CONVERSIONS[name](text) == expected
