"""Turn Red Alert 2 INI values into OpenRA rule values.

The arithmetic here follows the way the original game reads these numbers, i.e. EA's
GPL Red Alert source: ``fixed::Set_ASCII`` in FIXED.CPP for the 16.16 fixed point and
``Get_Lepton`` in CCINI.CPP for distances in cells. The factors used below and their
basis are documented in docs/design/importers.md ("Unit conversions").
"""

from __future__ import annotations

import math
import re
from collections.abc import Callable
from fractions import Fraction

from csf_to_fluent import fluent_key

FIXED_ONE = 1 << 16
MOST_SIGHT = 10  # cells
LEPTONS_PER_CELL = 256
WDIST_PER_LEPTON = 4
# The original reads a type's Speed as a share of a top speed of 256 leptons a frame, and keeps the leptons
# whole and under 256 (D-153).
SPEED_SHARE_WHOLE = 100
LEPTONS_AT_WHOLE_SPEED = 256
MOST_SPEED_LEPTONS = 255
FACING_RATE_FACTOR = 4
# The original turns a body or a turret by at most this many of its 256 facings a frame, whatever ROT says
# (YRpp, `FacingClass::SetROT`).
MOST_FACING_RATE = 127
TICKS_PER_MINUTE = 1500
# The minute that the original counts its production and its animations by.
FRAMES_PER_MINUTE = 900
CREDITS_PER_BUILD_SPEED = 1000
# The percentage of its cost, in ticks, that a type takes to build unless its rules give another.
ENGINE_BUILD_DURATION = 60
# Up to how many factories of a kind we give their own pace, as the engine's own list does; more make nothing
# faster.
MAX_FACTORIES = 7
HUNDRED_PERCENT = 100
# The shares of a hit that our soldiers know to take lying down: every tenth up to the double of it.
PRONE_STEP = 10
MOST_PRONE_SHARE = 200
# WAngle steps in a right angle: the original's pitches are fractions of one.
QUARTER_TURN = 256
# The lowest jumpjet height, in leptons, that ModEnc doesn't call void.
JUMPJET_HEIGHT_FLOOR = 208
# Each frame a gas particle moves by its wind direction's offset times its WindEffect, in leptons along the
# map's cell axes, North first and then clockwise (ModEnc, "Particles and ParticleSystems").
GAS_WIND_OFFSETS: tuple[tuple[int, int], ...] = (
    (0, -2),
    (2, -2),
    (2, 0),
    (2, 2),
    (0, 2),
    (-2, 2),
    (-2, 0),
    (-2, -2),
)
MAX_WIND_EFFECT = 10
# A step of a cell along either axis of an isometric map adds 724 to both world coordinates
# (Map.CenterOfCell).
ISOMETRIC_STEP = 724

# The original stores the whole part of a fixed point number in 16 bits.
_MAX_WHOLE = 0xFFFF

ARMOR_ORDER: tuple[str, ...] = (
    "none",
    "flak",
    "plate",
    "light",
    "medium",
    "heavy",
    "wood",
    "steel",
    "concrete",
    "special_1",
    "special_2",
)

_SPECIAL_ARMOR_NAMES: dict[str, str] = {"special_1": "Drone", "special_2": "Rocket"}

ARMOR_NAMES: dict[str, str] = {
    name: _SPECIAL_ARMOR_NAMES.get(name, name.capitalize()) for name in ARMOR_ORDER
}

# A passenger has one cargo type. Garrisons take only Occupier, which infantry the original lets occupy
# buildings board with; transports take it and Infantry, which every other infantry boards with.
OCCUPIER_CARGO_TYPE = "Occupier"
INFANTRY_CARGO_TYPE = "Infantry"

# Every vehicle is in the crush class vehicle; those an omni-crusher may crush are also in omnicrushable,
# the class only the omni-crusher's locomotor crushes.
VEHICLE_CRUSH_CLASS = "vehicle"
OMNI_CRUSH_CLASS = "omnicrushable"

# The original looks no farther than this for a target, whatever a section asks for (ModEnc, GuardRange).
MAX_GUARD_RANGE_CELLS = 16

_INTEGER_PATTERN = re.compile(r"[+-]?[0-9]+")
_PERCENT_PATTERN = re.compile(r"([0-9]+)%")
_DECIMAL_PATTERN = re.compile(r"(?P<whole>[0-9]*)(?:\.(?P<fraction>[0-9]*))?")
_TYPE_NAME_PATTERN = re.compile(r"[A-Za-z0-9_-]+")
_ANNOUNCEMENT_PATTERN = re.compile(r"EVA_([A-Za-z0-9_]+)", re.IGNORECASE)

# The first letters the original reads as true, and those it reads as false.
_TRUE_INITIALS = frozenset("yYtT1")
_FALSE_INITIALS = frozenset("nNfF0")


class ConversionError(ValueError):
    """An INI value this conversion can't read."""


def integer(text: str) -> int:
    """Read an optionally signed decimal integer."""
    stripped = text.strip()
    if _INTEGER_PATTERN.fullmatch(stripped) is None:
        raise ConversionError(f"not an integer: {text!r}")
    return int(stripped)


def fixed(text: str) -> int:
    """Read a non-negative number as the original's 16.16 fixed point.

    Accepts ``N%``, ``W``, ``W.F``, ``.F`` and ``W.``, truncating the fraction rather
    than rounding it, exactly like ``fixed::Set_ASCII``.
    """
    stripped = text.strip()
    percent_match = _PERCENT_PATTERN.fullmatch(stripped)
    if percent_match is not None:
        return int(percent_match.group(1)) * FIXED_ONE // 100

    decimal_match = _DECIMAL_PATTERN.fullmatch(stripped)
    whole, fraction = "", ""
    if decimal_match is not None:
        whole = decimal_match.group("whole") or ""
        fraction = decimal_match.group("fraction") or ""
    if not (whole or fraction):
        raise ConversionError(f"not a fixed point number: {text!r}")

    value = int(whole) if whole else 0
    if value > _MAX_WHOLE:
        raise ConversionError(f"fixed point whole part out of range: {text!r}")

    result = value * FIXED_ONE
    if fraction:
        result += int(fraction) * FIXED_ONE // 10 ** len(fraction)
    return result


def cells_to_wdist(text: str) -> str:
    """Read a distance in cells and write it as OpenRA WDist text.

    The original converts to leptons rounding half up, then scales by four WDist per
    lepton (1024 WDist per cell).
    """
    stripped = text.strip()
    if stripped.endswith("%"):
        raise ConversionError(f"not a distance in cells: {text!r}")

    leptons = (fixed(stripped) * LEPTONS_PER_CELL + FIXED_ONE // 2) // FIXED_ONE
    wdist = leptons * WDIST_PER_LEPTON
    return f"{wdist // 1024}c{wdist % 1024}"


def sight(text: str) -> str:
    """Read how far somebody sees, in cells, as OpenRA WDist text.

    The original looks the cells up in a table that ends at MOST_SIGHT, and takes a larger number for that
    (D-204).
    """
    wdist = cells_to_wdist(text)
    return wdist if fixed(text) <= MOST_SIGHT * FIXED_ONE else f"{MOST_SIGHT}c0"


def leptons(text: str) -> int:
    """Read an INI count of leptons and scale it to WDist, four per lepton.

    One frame is one tick, so a speed in leptons per frame comes out in WDist per tick.
    """
    value = integer(text)
    if value < 0:
        raise ConversionError(f"not a count of leptons: {text!r}")
    return value * WDIST_PER_LEPTON


def percent(text: str) -> int:
    """Read a percentage or fraction and write it as an OpenRA percentage.

    ``N%`` is taken literally; anything else goes through the fixed point round trip.
    """
    stripped = text.strip()
    percent_match = _PERCENT_PATTERN.fullmatch(stripped)
    if percent_match is not None:
        return int(percent_match.group(1))
    return (fixed(stripped) * 100 + FIXED_ONE // 2) // FIXED_ONE


# The chance, in percent, that a member of the crew of a building that builds buildings is an engineer: Yuri's
# Revenge's own, as Ares's reading of its crew code gives it (D-155).
ENGINEER_CHANCE = 25


def engineer_chance(text: str) -> str:
    """Read a building's `Factory` as the chance, in percent, that a member of its crew is an engineer."""
    return str(ENGINEER_CHANCE if text.strip().casefold() == "buildingtype" else 0)


def count(text: str) -> str:
    """Read how many of something there are: at least one."""
    value = integer(text)
    if value < 1:
        raise ConversionError(f"not a count of at least 1: {text!r}")
    return str(value)


# A crate's powerup has a share, an animation and whether it comes on water, and some an amount after them.
POWERUP_FIELDS = 3
POWERUP_FIELDS_WITH_AMOUNT = 4


def _powerup_fields(text: str) -> list[str]:
    """Split a crate's powerup into its fields."""
    fields = [field.strip() for field in text.split(",")]
    if not POWERUP_FIELDS <= len(fields) <= POWERUP_FIELDS_WITH_AMOUNT:
        raise ConversionError(f"not a powerup's share, animation, water and amount: {text!r}")
    return fields


def powerup_share(text: str) -> str:
    """Read how often a crate gives a powerup: its share against the other powerups', none or more."""
    share = integer(_powerup_fields(text)[0])
    if share < 0:
        raise ConversionError(f"not a share of none or more: {text!r}")
    return str(share)


def powerup_amount(text: str) -> str:
    """Read the amount a powerup gives, its fourth field, as a whole number of none or more."""
    fields = _powerup_fields(text)
    if len(fields) < POWERUP_FIELDS_WITH_AMOUNT:
        raise ConversionError(f"a powerup without an amount: {text!r}")
    amount = integer(fields[3])
    if amount < 0:
        raise ConversionError(f"not an amount of none or more: {text!r}")
    return str(amount)


def prone_type(text: str) -> str:
    """Read the share of a hit that a soldier takes lying down as the damage type that ours knows it by.

    Our soldiers know every tenth from nothing to MOST_PRONE_SHARE percent (docs/design/blasts.md); a damage
    type they don't know would count as the whole.
    """
    share = percent(text)
    if share % PRONE_STEP != 0 or not 0 <= share <= MOST_PRONE_SHARE:
        raise ConversionError(f"not a tenth from 0 to {MOST_PRONE_SHARE} %: {text!r}")
    return f"Prone{share}Percent"


def whole_percent(text: str) -> int:
    """Read a percentage the original writes as a whole number, ``N`` or ``N%``, from 0 to 100.

    Unlike `percent`, a plain number is the percentage itself: read as a fraction, it would come out a
    hundred times too large.
    """
    stripped = text.strip()
    percent_match = _PERCENT_PATTERN.fullmatch(stripped)
    value = int(percent_match.group(1)) if percent_match is not None else integer(stripped)
    if not 0 <= value <= HUNDRED_PERCENT:
        raise ConversionError(f"not a percentage from 0 to {HUNDRED_PERCENT}: {text!r}")
    return value


def reciprocal_percent(text: str) -> int:
    """Read a multiplier of how often something happens as the percentage of its delay, ``2`` as ``50``.

    The result is rounded half up. A multiplier so large that the delay would round to nothing is refused,
    since OpenRA reads a delay percentage of 0 as no delay at all.
    """
    value = _decimal(text, "a multiplier")
    if value == 0:
        raise ConversionError(f"not a multiplier above zero: {text!r}")
    result = _round_half_up(Fraction(HUNDRED_PERCENT) / value)
    if result < 1:
        raise ConversionError(f"a multiplier too large for a delay percentage: {text!r}")
    return result


def rank_percent(text: str) -> int:
    """Read a multiplier that a rank brings, as an OpenRA percentage: ``1.2`` as ``120``.

    One that leaves nothing is refused, and with it the rank's bonus: a veteran who stood still, did no harm,
    fired without pause or saw nothing would be no better a unit, so the original's rules can't mean that.
    """
    result = percent(text)
    if result < 1:
        raise ConversionError(f"not a multiplier above zero: {text!r}")
    return result


def reach_bonus(text: str) -> Fraction:
    """Read a number of cells the original adds to a weapon's reach, exactly."""
    return _decimal(text, "a reach bonus in cells")


def promotion_ratio(text: str) -> Fraction:
    """Read how many times its own cost a unit has to destroy for each rank, exactly."""
    ratio = _decimal(text, "a multiple of a unit's cost")
    if ratio <= 0:
        raise ConversionError(f"not a multiple above zero: {text!r}")
    return ratio


def promotion_worth(cost: str, ratio: Fraction) -> str:
    """Write the worth of what a unit of this cost has to destroy for each rank.

    It is rounded up: what a unit destroys is worth whole credits, so it reaches the rounded worth exactly
    when it reaches the original's.
    """
    worth = math.ceil(integer(cost) * ratio)
    if worth < 1:
        raise ConversionError(f"a unit that costs nothing would be promoted by anything: {cost!r}")
    return str(worth)


def sight_percent(cells: str, share: int) -> str:
    """Write `share`, a percentage of a sight of `cells`, or the one that leads to MOST_SIGHT if that is less,
    rounded down so as never to see further."""
    seen = min(Fraction(fixed(cells), FIXED_ONE), Fraction(MOST_SIGHT))
    if seen <= 0:
        return str(share)
    return str(min(share, math.floor(Fraction(MOST_SIGHT * HUNDRED_PERCENT) / seen)))


def yes_percent(text: str) -> int:
    """Read a flag that is set unless it says otherwise as the whole, or as nothing."""
    return HUNDRED_PERCENT if ini_bool(text, default=True) else 0


def range_bonus_percent(reach: str, bonus: Fraction) -> int:
    """Write the percentage of a reach of `reach` cells that adds `bonus` cells to it, rounded half up.

    The original adds the bonus to a weapon's reach, while the engine multiplies a unit's reach by a
    percentage.
    """
    cells = _decimal(reach, "a reach in cells")
    if cells == 0:
        raise ConversionError(f"not a reach above zero: {reach!r}")
    return _round_half_up((cells + bonus) * HUNDRED_PERCENT / cells)


def frames_to_ticks(text: str) -> int:
    """Read a frame count as ticks; one RA2 frame is one OpenRA tick."""
    value = integer(text)
    if value < 0:
        raise ConversionError(f"not a frame count: {text!r}")
    return value


def trickle_interval(text: str) -> int:
    """Read a building's `ProduceCashDelay` as the engine's `CashTrickler` interval.

    The original pays when its timer of that many frames has one left, and starts it anew, so it pays every
    frame short of the delay, and every frame for a delay of one; the engine pays one tick after its interval
    runs out.
    """
    value = integer(text)
    if value < 1:
        raise ConversionError(f"not a time between payments: {text!r}")
    return max(value - 2, 0)


def build_limit(text: str) -> int:
    """Read how many of a type a player may have at once.

    The original reads a negative limit as how many may ever be built, which OpenRA's `Buildable` can't
    express, and `Buildable` reads 0 as no limit at all, so both are refused.
    """
    value = integer(text)
    if value <= 0:
        raise ConversionError(f"not a limit on how many a player has at once: {text!r}")
    return value


def guard_range(text: str) -> int:
    """Read how many cells off a unit looks for a target, as far as the original looks at most."""
    return min(integer(text), MAX_GUARD_RANGE_CELLS)


def speed(text: str) -> int:
    """Read an INI speed, a share of the original's top speed, as the WDist a tick it moves (D-153).

    The share is turned into leptons a frame by integer division, which drops the fraction as the original's
    `int` arithmetic does, and cut below 256; a frame is a tick.
    """
    value = integer(text)
    if value < 0:
        raise ConversionError(f"not a speed: {text!r}")
    leptons = value * LEPTONS_AT_WHOLE_SPEED // SPEED_SHARE_WHOLE
    return min(leptons, MOST_SPEED_LEPTONS) * WDIST_PER_LEPTON


def facing_rate(text: str) -> int:
    """Read an INI turn rate, held to the original's most, and scale it from 256 RA2 facings to WAngle."""
    value = integer(text)
    if value < 0:
        raise ConversionError(f"not a facing rate: {text!r}")
    return min(value, MOST_FACING_RATE) * FACING_RATE_FACTOR


def _decimal(text: str, what: str) -> Fraction:
    """Read a non-negative decimal exactly, for the keys the original reads as floating point numbers."""
    stripped = text.strip()
    match = _DECIMAL_PATTERN.fullmatch(stripped)
    if match is None or not (match.group("whole") or match.group("fraction")):
        raise ConversionError(f"not {what}: {text!r}")
    return Fraction(stripped)


def light(text: str) -> Fraction:
    """Read what a lamp adds to the light on the ground, or takes from it if it is negative.

    A comma counts as a point, as it does for the engine's importer of maps.
    """
    amount = text.strip().replace(",", ".")
    size = _decimal(amount.removeprefix("-"), "an amount of light")
    return -size if amount.startswith("-") else size


def exact_percent(text: str) -> int:
    """Read a share that the original holds as a floating point number, such as how much each level of
    radiation harms, as a whole percentage, refusing one that a percentage can't hold exactly."""
    share = _decimal(text, "a share") * HUNDRED_PERCENT
    if share.denominator != 1:
        raise ConversionError(f"not a whole percentage: {text!r}")
    return int(share)


def whole_cells(text: str) -> int:
    """Read a distance in cells as the whole cells that the original counts a radiation site's reach in,
    dropping the fraction."""
    return math.floor(_decimal(text, "a distance in cells"))


def _round_half_up(value: Fraction) -> int:
    """Round a fraction to the nearest integer, breaking ties up."""
    return math.floor(value + Fraction(1, 2))


def pitch(text: str) -> int:
    """Read an INI pitch, a fraction of a right angle with 1.0 straight up, and write it in WAngle steps.

    The steps are rounded half up; a pitch past straight up is refused.
    """
    value = _decimal(text, "a pitch") * QUARTER_TURN
    if value > QUARTER_TURN:
        raise ConversionError(f"a pitch past straight up: {text!r}")
    return _round_half_up(value)


def launch_pitch(text: str) -> int:
    """Read the INI pitch a missile is launched at, as `pitch` does, but short of straight up.

    The missile's arc rises from its launch and falls on its target, which no missile fired straight up
    can do; the trait refuses one at rules load, so the import names the INI value instead.
    """
    steps = pitch(text)
    if steps >= QUARTER_TURN:
        raise ConversionError(f"a launch pitch of straight up, from which no arc reaches a target: {text!r}")
    return steps


def acceleration(text: str) -> int:
    """Read an INI acceleration, the speed a missile gains each frame, as WDist per tick per tick.

    It is read as a speed's share, uncut, and rounded half up, so a missile takes as many ticks to its top
    speed as the original's frames; one too small to move a missile at all is refused.
    """
    share = _decimal(text, "an acceleration")
    value = _round_half_up(share * LEPTONS_AT_WHOLE_SPEED * WDIST_PER_LEPTON / SPEED_SHARE_WHOLE)
    if value == 0:
        raise ConversionError(f"an acceleration too small to move: {text!r}")
    return value


def lepton_rate(text: str) -> int:
    """Read a rate in leptons a frame, which the original reads as a decimal, as WDist a tick.

    Four WDist make a lepton and a frame is a tick; the result is rounded half up, so a rate too small to
    move rounds to zero.
    """
    return _round_half_up(_decimal(text, "a rate in leptons a frame") * WDIST_PER_LEPTON)


def climb_rate(text: str) -> int:
    """Read a climb in leptons a frame as `lepton_rate` does; one too slow to rise at all is refused."""
    value = lepton_rate(text)
    if value == 0:
        raise ConversionError(f"a climb too slow to rise: {text!r}")
    return value


def thousandths(text: str) -> int:
    """Read a share that the original reads as a decimal, such as that of its speed which a particle loses on
    each frame, in thousandths, rounded half up."""
    return _round_half_up(_decimal(text, "a share") * 1000)


def jumpjet_height(text: str) -> int:
    """Read a jumpjet height in leptons as WDist, as `leptons` does.

    ModEnc calls a height under 208 leptons void, so one is refused and the trait keeps its own.
    """
    value = leptons(text)
    if value < JUMPJET_HEIGHT_FLOOR * WDIST_PER_LEPTON:
        raise ConversionError(f"a jumpjet height under {JUMPJET_HEIGHT_FLOOR} leptons: {text!r}")
    return value


def armor(text: str) -> str:
    """Read an INI armor type name and write the OpenRA one."""
    openra_name = ARMOR_NAMES.get(text.strip().lower())
    if openra_name is None:
        raise ConversionError(f"not an armor type: {text!r}")
    return openra_name


def minutes_to_ticks(text: str) -> int:
    """Read a time in minutes as ticks, rounding half up.

    A fraction of a minute is read in 16.16 fixed point, as the importer reads every fraction.
    """
    if text.strip().endswith("%"):
        raise ConversionError(f"not a time in minutes: {text!r}")
    return (fixed(text) * TICKS_PER_MINUTE + FIXED_ONE // 2) // FIXED_ONE


def build_pace(text: str) -> int:
    """Read the minutes that 1000 credits take to build as the percentage of the engine's own build time that
    this is, rounded half up."""
    frames_per_credit = _decimal(text, "a build speed") * FRAMES_PER_MINUTE / CREDITS_PER_BUILD_SPEED
    result = _round_half_up(frames_per_credit * HUNDRED_PERCENT * HUNDRED_PERCENT / ENGINE_BUILD_DURATION)
    if result < 1:
        raise ConversionError(f"not a build speed above zero: {text!r}")
    return result


def build_duration(text: str) -> int:
    """Read a type's multiple of the usual build time as the percentage of its cost, rounded half up."""
    result = _round_half_up(_decimal(text, "a build time's multiplier") * ENGINE_BUILD_DURATION)
    if result < 1:
        raise ConversionError(f"not a multiplier above zero: {text!r}")
    return result


def factory_paces(text: str) -> list[int]:
    """Read what each further factory multiplies a build time by as the percentages of the time that one, two
    and more factories take, each rounded half up."""
    share = _decimal(text, "a build time's multiplier")
    if share == 0:
        raise ConversionError(f"not a multiplier above zero: {text!r}")
    paces = [_round_half_up(share**more * HUNDRED_PERCENT) for more in range(MAX_FACTORIES)]
    if 0 in paces:
        raise ConversionError(f"a multiplier so small that {MAX_FACTORIES} factories take no time: {text!r}")
    return paces


def csf_key(text: str) -> str:
    """Read a string-table label and write the Fluent key the string import gives it."""
    label = text.strip()
    if not label:
        raise ConversionError(f"not a string label: {text!r}")
    return fluent_key(label)


def announcement(text: str) -> str:
    """Read the name of an event the announcer speaks of, such as EVA_UnitLost, and write the notification
    our audio rules have for it, whose name lacks the announcer's."""
    event = _ANNOUNCEMENT_PATTERN.fullmatch(text.strip())
    if event is None:
        raise ConversionError(f"not an announcer's event: {text!r}")
    return event[1]


def actor_name(text: str) -> str:
    """Read an INI type name and write the actor name the YAML gives that type, the same in lower case.

    A list, an empty value or a name with other characters than ASCII letters, digits, ``_`` and ``-`` is
    refused.
    """
    name = text.strip()
    if _TYPE_NAME_PATTERN.fullmatch(name) is None:
        raise ConversionError(f"not a type name: {text!r}")
    return name.lower()


def boolean(text: str) -> str:
    """A yes or no as our rules write it, read from its first letter as the original reads it. Text it can't
    read is refused, since the key's default there isn't known here."""
    if not is_ini_bool(text):
        raise ConversionError(f"{text!r} is neither yes nor no")
    return "true" if ini_bool(text) else "false"


def ini_bool(text: str, *, default: bool = False) -> bool:
    """Read a boolean from its first letter, as the original does; text it can't read keeps `default`, the
    key's default there."""
    initial = text.strip()[:1]
    if initial in _TRUE_INITIALS:
        return True
    if initial in _FALSE_INITIALS:
        return False
    return default


def is_ini_bool(text: str) -> bool:
    """Whether the original reads a boolean from `text`; where it can't, the key keeps its default there."""
    return text.strip()[:1] in _TRUE_INITIALS | _FALSE_INITIALS


def occupier_cargo(text: str) -> str:
    """Read the original's Occupier flag and write the cargo type an infantry type boards with."""
    return OCCUPIER_CARGO_TYPE if ini_bool(text) else INFANTRY_CARGO_TYPE


def omni_crush_classes(text: str) -> str:
    """Read the original's OmniCrushResistant flag and write a vehicle's crush classes.

    A resistant vehicle keeps vehicle rather than no class at all: the engine reads an empty value as a
    missing one, which a crush class list refuses.
    """
    return VEHICLE_CRUSH_CLASS if ini_bool(text) else f"{VEHICLE_CRUSH_CLASS}, {OMNI_CRUSH_CLASS}"


def versus(text: str) -> dict[str, int]:
    """Read a comma separated Verses line into per-armor-type percentages."""
    parts = text.strip().split(",")
    if len(parts) != len(ARMOR_ORDER):
        raise ConversionError(f"not {len(ARMOR_ORDER)} armor types: {text!r}")
    return {ARMOR_NAMES[name]: percent(part) for name, part in zip(ARMOR_ORDER, parts, strict=True)}


def wind_direction(direction_text: str) -> int:
    """Read ``[General] WindDirection``: the way the wind blows, as an index into ``GAS_WIND_OFFSETS``."""
    direction = integer(direction_text)
    if not 0 <= direction < len(GAS_WIND_OFFSETS):
        raise ConversionError(
            f"not a wind direction from 0 to {len(GAS_WIND_OFFSETS) - 1}: {direction_text!r}"
        )
    return direction


def gas_wind(direction_text: str, effect_text: str) -> str:
    """The step a gas puff moves each tick in the wind, as OpenRA WVec text.

    It comes from ``[General] WindDirection`` and a particle's ``WindEffect``; one frame is one tick.
    """
    direction = wind_direction(direction_text)
    effect = integer(effect_text)
    if not 0 <= effect <= MAX_WIND_EFFECT:
        raise ConversionError(f"not a wind effect from 0 to {MAX_WIND_EFFECT}: {effect_text!r}")
    dx, dy = GAS_WIND_OFFSETS[direction]
    x = Fraction((dx - dy) * effect * ISOMETRIC_STEP, LEPTONS_PER_CELL)
    y = Fraction((dx + dy) * effect * ISOMETRIC_STEP, LEPTONS_PER_CELL)
    return f"{_round_half_away(x)}, {_round_half_away(y)}, 0"


def _round_half_away(value: Fraction) -> int:
    """Round a fraction to the nearest integer, ties away from zero, so that opposite winds stay opposite."""
    if value >= 0:
        return math.floor(value + Fraction(1, 2))
    return -math.floor(-value + Fraction(1, 2))


def _integer_yaml(text: str) -> str:
    return str(integer(text))


def _frames_yaml(text: str) -> str:
    return str(frames_to_ticks(text))


def _trickle_interval_yaml(text: str) -> str:
    return str(trickle_interval(text))


def _exact_percent_yaml(text: str) -> str:
    return str(exact_percent(text))


def _whole_cells_yaml(text: str) -> str:
    return str(whole_cells(text))


def _build_limit_yaml(text: str) -> str:
    return str(build_limit(text))


def _leptons_yaml(text: str) -> str:
    return str(leptons(text))


def _speed_yaml(text: str) -> str:
    return str(speed(text))


def _facing_rate_yaml(text: str) -> str:
    return str(facing_rate(text))


def _minutes_yaml(text: str) -> str:
    return str(minutes_to_ticks(text))


def _period_minutes_yaml(text: str) -> str:
    """A time in minutes as ticks, for a period that must last at least a tick; less is refused."""
    ticks = minutes_to_ticks(text)
    if ticks < 1:
        raise ConversionError(f"{text!r} minutes is less than a tick")
    return str(ticks)


def _yes_percent_yaml(text: str) -> str:
    return str(yes_percent(text))


def _percent_yaml(text: str) -> str:
    return str(percent(text))


def _whole_percent_yaml(text: str) -> str:
    return str(whole_percent(text))


def _reciprocal_percent_yaml(text: str) -> str:
    return str(reciprocal_percent(text))


def _build_pace_yaml(text: str) -> str:
    return str(build_pace(text))


def _build_duration_yaml(text: str) -> str:
    return str(build_duration(text))


def _factory_paces_yaml(text: str) -> str:
    return ", ".join(str(share) for share in factory_paces(text))


def _pitch_yaml(text: str) -> str:
    return str(pitch(text))


def _launch_pitch_yaml(text: str) -> str:
    return str(launch_pitch(text))


def _acceleration_yaml(text: str) -> str:
    return str(acceleration(text))


def _lepton_rate_yaml(text: str) -> str:
    return str(lepton_rate(text))


def _guard_range_yaml(text: str) -> str:
    return str(guard_range(text))


def _climb_rate_yaml(text: str) -> str:
    return str(climb_rate(text))


def _rank_percent_yaml(text: str) -> str:
    return str(rank_percent(text))


def _light_yaml(text: str) -> str:
    return f"{float(light(text)):g}"


def _jumpjet_height_yaml(text: str) -> str:
    return str(jumpjet_height(text))


CONVERSIONS: dict[str, Callable[[str], str]] = {
    "integer": _integer_yaml,
    "powerup_share": powerup_share,
    "powerup_amount": powerup_amount,
    "boolean": boolean,
    "cells": cells_to_wdist,
    "sight": sight,
    "frames": _frames_yaml,
    "trickle_interval": _trickle_interval_yaml,
    "build_limit": _build_limit_yaml,
    "guard_range": _guard_range_yaml,
    "leptons": _leptons_yaml,
    "speed": _speed_yaml,
    "facing_rate": _facing_rate_yaml,
    "armor": armor,
    "minutes": _minutes_yaml,
    "period_minutes": _period_minutes_yaml,
    "percent": _percent_yaml,
    "exact_percent": _exact_percent_yaml,
    "whole_cells": _whole_cells_yaml,
    "count": count,
    "engineer_chance": engineer_chance,
    "yes_percent": _yes_percent_yaml,
    "prone_type": prone_type,
    "reciprocal_percent": _reciprocal_percent_yaml,
    "rank_percent": _rank_percent_yaml,
    "whole_percent": _whole_percent_yaml,
    "build_pace": _build_pace_yaml,
    "build_duration": _build_duration_yaml,
    "factory_paces": _factory_paces_yaml,
    "csf_key": csf_key,
    "announcement": announcement,
    "actor_name": actor_name,
    "pitch": _pitch_yaml,
    "launch_pitch": _launch_pitch_yaml,
    "acceleration": _acceleration_yaml,
    "lepton_rate": _lepton_rate_yaml,
    "climb_rate": _climb_rate_yaml,
    "jumpjet_height": _jumpjet_height_yaml,
    "light": _light_yaml,
    "occupier_cargo": occupier_cargo,
    "omni_crush_classes": omni_crush_classes,
}
