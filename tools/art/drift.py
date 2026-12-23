"""How far an HD file's colours lie from its classic file's. Installing draws a file with Scale2x instead
where its model has turned a pattern finer than it can follow into another one, in other colours (D-166).
See docs/design/hd-art.md ("Colours that drift").

Offline tooling: the floats here never reach the simulation.
"""

from __future__ import annotations

import itertools
import math
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from colour import OkLab

# A frame with fewer drawn pixels doesn't count: a few pixels move the spread of its colours too easily.
FEWEST_PIXELS = 64


@dataclass(frozen=True)
class Look:
    """A palette that draws a frame: what each of its entries looks like in OkLab, and the entries that the
    game doesn't draw in their own colour (nothing, the shadow and the player's colour), which are left
    out."""

    colours: Sequence[OkLab]
    left_out: frozenset[int]


def file_drift(classic: Sequence[bytes], larger: Sequence[bytes], looks: Sequence[Sequence[Look]]) -> float:
    """How far off the frame that lies farthest from its classic one is, of those that count; 0 for a file
    without one. Each frame comes with the palettes that draw it, and its larger version in the same place."""
    if len(larger) != len(classic):
        raise ValueError(f"the larger file has {len(larger)} frames, the classic one {len(classic)}")
    drifts = (
        frame_drift(small, big, its_looks)
        for small, big, its_looks in zip(classic, larger, looks, strict=True)
    )
    return max((drift for drift in drifts if drift is not None), default=0.0)


def frame_drift(classic: bytes, larger: bytes, looks: Sequence[Look]) -> float | None:
    """How far a frame's larger version lies from its classic one in the palette where it lies farthest, or
    None if the frame doesn't count in any of them: it has fewer than FEWEST_PIXELS drawn pixels in each."""
    small, big = Counter(classic), Counter(larger)
    drifts = [drift for look in looks if (drift := _drift(small, big, look)) is not None]
    return max(drifts, default=None)


def _drift(classic: Counter[int], larger: Counter[int], look: Look) -> float | None:
    """The earth mover's distance between the colours of the two versions' drawn pixels, on each axis of
    OkLab, added up, or None where the classic version has too few drawn pixels to count. A larger version
    without drawn pixels, of a classic one that counts, lies infinitely far off."""
    small = _drawn(classic, look.left_out)
    if sum(small.values()) < FEWEST_PIXELS:
        return None
    big = _drawn(larger, look.left_out)
    if not big:
        return math.inf
    return sum(_spread_distance(small, big, [colour[axis] for colour in look.colours]) for axis in range(3))


def _drawn(counts: Counter[int], left_out: frozenset[int]) -> dict[int, int]:
    return {entry: count for entry, count in counts.items() if entry not in left_out}


def _spread_distance(first: Mapping[int, int], second: Mapping[int, int], values: Sequence[float]) -> float:
    """The earth mover's distance between two counts of entries that `values` places on a line: the area
    between their cumulative distributions."""
    first_total, second_total = sum(first.values()), sum(second.values())
    area = first_below = second_below = 0.0
    for here, beyond in itertools.pairwise(sorted({*first, *second}, key=values.__getitem__)):
        first_below += first.get(here, 0) / first_total
        second_below += second.get(here, 0) / second_total
        area += abs(first_below - second_below) * (values[beyond] - values[here])
    return area
