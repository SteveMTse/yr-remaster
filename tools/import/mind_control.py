"""What the rules importer makes of the original's mind control (docs/design/mind-control.md).

Pure functions of the rules' values, apart from the importer's walk over the INI files so that each is tested
on its own: how a controller holds the units it takes (D-056), and the levels of the Mastermind's overload
(D-057).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from conversions import ConversionError


@dataclass(frozen=True)
class Controller:
    """How a controller holds the units it takes: its `MindController`'s fields, and its armaments' gate."""

    capacity: int
    """`MindController.Capacity`: how many units it holds at once, or 0 for no limit."""

    discard_oldest: bool
    """`MindController.DiscardOldest`: whether a take past its capacity lets the oldest unit it holds go."""

    fires_below: int | None
    """Its control armaments fire only while it holds fewer units than this; None if they always may."""


def controller(damage: int, infinite: bool) -> Controller:
    """How a controller holds units, from its primary control weapon's `Damage` and `InfiniteMindControl`.

    A weapon with `InfiniteMindControl` holds any number of units, whatever its damage, and never lets one go
    to take another. Any other weapon holds as many as its damage: a capacity of one lets its unit go to take
    another, and a larger one takes no other while full, so its armaments stop firing then.

    Raises `ConversionError` if a weapon without `InfiniteMindControl` has a damage below one, as it could
    hold no unit.
    """
    if infinite:
        return Controller(capacity=0, discard_oldest=False, fires_below=None)

    if damage < 1:
        raise ConversionError(f"Damage: {damage} isn't above zero, so the weapon could hold no unit")

    if damage == 1:
        return Controller(capacity=1, discard_oldest=True, fires_below=None)

    return Controller(capacity=damage, discard_oldest=False, fires_below=damage)


def fire_gate(condition: str, below: int, existing: str | None) -> str:
    """An armament's `RequiresCondition` that lets it fire only while `condition` numbers fewer than `below`.

    `existing` is the condition the armament already requires, if any. The gate joins it with `&&`, and the
    existing expression goes in parentheses, without the blanks around it, so that its own operators keep
    their meaning; an empty or blank one counts as none.

    Raises `ValueError` if `below` is below one, since the armament could then never fire.
    """
    if below < 1:
        raise ValueError(f"below: {below} isn't above zero, so the armament could never fire")

    gate = f"{condition} < {below}"
    if existing is None or not existing.strip():
        return gate

    return f"({existing.strip()}) && {gate}"


@dataclass(frozen=True)
class OverloadLevel:
    """A level of the Mastermind's overload that does harm."""

    above: int
    """The level holds while the Mastermind holds more units than this..."""

    up_to: int | None
    """...and no more than this, or however many more for the last level, which has None."""

    damage: int
    """The hit points the Mastermind loses at each hit, above zero."""

    interval: int
    """The ticks from one hit to the next, at least one."""


def overload_levels(
    counts: Sequence[int], damages: Sequence[int], intervals: Sequence[int]
) -> tuple[OverloadLevel, ...]:
    """The levels of the Mastermind's overload that do harm, in order.

    The levels are read by position from `OverloadCount`, `OverloadDamage` and `OverloadFrames`, the last as
    ticks. Level `i` holds while the Mastermind holds more units than `counts[i - 1]`, or more than none for
    the first level, and no more than `counts[i]`; the last level has no upper bound. A level whose damage is
    zero does no harm and is left out, and so is one that no number of units reaches, which only a first
    count of zero makes.

    Raises `ConversionError` if the three lists are empty or differ in length, a count is negative or isn't
    above the one before it, a damage is negative, or an interval is below one, the last two checked at every
    level.
    """
    if not len(counts) == len(damages) == len(intervals):
        raise ConversionError(
            "OverloadCount, OverloadDamage and OverloadFrames differ in length: "
            f"{len(counts)}, {len(damages)} and {len(intervals)}"
        )

    if not counts:
        raise ConversionError(
            "OverloadCount, OverloadDamage and OverloadFrames are empty, so there are no levels"
        )

    for item, count in enumerate(counts, start=1):
        if count < 0:
            raise ConversionError(f"OverloadCount: item {item}, {count}, is negative")
        if item > 1 and count <= counts[item - 2]:
            raise ConversionError(
                f"OverloadCount: item {item}, {count}, isn't above the one before it, {counts[item - 2]}"
            )

    for item, damage in enumerate(damages, start=1):
        if damage < 0:
            raise ConversionError(f"OverloadDamage: item {item}, {damage}, is negative")

    for item, interval in enumerate(intervals, start=1):
        if interval < 1:
            raise ConversionError(f"OverloadFrames: item {item}, {interval}, is below one")

    last = len(counts) - 1
    levels: list[OverloadLevel] = []
    for index, (count, damage, interval) in enumerate(zip(counts, damages, intervals, strict=True)):
        above = counts[index - 1] if index > 0 else 0
        up_to = None if index == last else count
        if damage > 0 and (up_to is None or up_to > above):
            levels.append(OverloadLevel(above, up_to, damage, interval))

    return tuple(levels)


def overload_condition(condition: str, level: OverloadLevel) -> str:
    """The `RequiresCondition` under which `level` applies.

    `condition` must number more than the level's `above` and, unless it is the last level, no more than its
    `up_to`.
    """
    gate = f"{condition} > {level.above}"
    if level.up_to is not None:
        gate = f"{gate} && {condition} <= {level.up_to}"

    return gate
