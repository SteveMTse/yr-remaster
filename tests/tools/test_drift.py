"""Tests of drift.py: how far an HD file's colours lie from its classic file's (docs/design/hd-art.md,
"Colours that drift")."""

from __future__ import annotations

import math
import pathlib
import random
import sys
from collections import Counter
from fractions import Fraction

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "art"))

from colour import OkLab
from drift import FEWEST_PIXELS, Look, file_drift, frame_drift

SHADOW = 1
PLAYER = 7
# Entries placed by hand, so that every distance is plain to see: greys whose lightness is the entry's
# share of 255, and two colours that differ from each other on the other two axes alone.
REDDISH = 200
BLUISH = 201


def colours() -> list[OkLab]:
    placed: list[OkLab] = [(entry / 255, 0.0, 0.0) for entry in range(256)]
    placed[REDDISH] = (0.5, 0.1, 0.0)
    placed[BLUISH] = (0.5, 0.0, -0.2)
    return placed


PLAIN = Look(colours(), frozenset({0, SHADOW, PLAYER}))


def frame(*runs: tuple[int, int]) -> bytes:
    """A frame's pixels: so many of each entry, one run after the other."""
    return b"".join(bytes([entry]) * count for entry, count in runs)


def lightness(steps: int) -> float:
    return steps / 255


def test_a_frame_that_keeps_its_colours_does_not_drift() -> None:
    assert frame_drift(frame((100, 64)), frame((100, 256)), [PLAIN]) == 0


def test_where_the_pixels_lie_does_not_matter() -> None:
    """A model that sharpens an edge or moves it by a pixel leaves the spread of colours as it was."""
    stripes = frame((80, 32), (120, 32))
    checks = bytes([80, 120]) * 128

    assert frame_drift(stripes, checks, [PLAIN]) == 0


def test_a_colour_that_moves_drifts_by_how_far_it_moves() -> None:
    assert frame_drift(frame((100, 64)), frame((150, 256)), [PLAIN]) == pytest.approx(lightness(50))


def test_the_distances_on_each_axis_are_added() -> None:
    assert frame_drift(frame((REDDISH, 64)), frame((BLUISH, 256)), [PLAIN]) == pytest.approx(0.1 + 0.2)


def test_stripes_that_spread_apart_drift_although_their_average_stays() -> None:
    """The pyramid's case: two browns become black and yellow, which average out alike."""
    browns = frame((110, 32), (130, 32))
    black_and_yellow = frame((70, 128), (170, 128))

    assert frame_drift(browns, black_and_yellow, [PLAIN]) == pytest.approx(lightness(40))


def test_a_part_that_drifts_counts_by_its_share() -> None:
    whole = frame((100, 128))
    a_quarter_lighter = frame((100, 384), (180, 128))

    assert frame_drift(whole, a_quarter_lighter, [PLAIN]) == pytest.approx(lightness(80) / 4)


def test_nothing_the_shadow_and_the_players_colour_do_not_count() -> None:
    """The kinds keep those entries in their places, and the palette doesn't give the colour that they are
    drawn in."""
    classic = frame((0, 50), (100, 64), (SHADOW, 20), (PLAYER, 10))
    larger = frame((0, 9), (100, 256), (SHADOW, 3), (PLAYER, 90))

    assert frame_drift(classic, larger, [PLAIN]) == 0


@pytest.mark.parametrize(("drawn", "counts"), [(FEWEST_PIXELS - 1, False), (FEWEST_PIXELS, True)])
def test_a_frame_of_too_few_drawn_pixels_does_not_count(drawn: int, counts: bool) -> None:
    classic = frame((100, drawn), (SHADOW, 100))

    assert (frame_drift(classic, frame((150, 4 * drawn)), [PLAIN]) is not None) == counts


def test_a_frame_of_shadow_alone_does_not_count() -> None:
    shadow = frame((SHADOW, 500))

    assert frame_drift(shadow, frame((SHADOW, 1000), (150, 1000)), [PLAIN]) is None
    assert file_drift([shadow], [frame((150, 2000))], [[PLAIN]]) == 0


def test_a_frame_that_lost_every_drawn_pixel_lies_infinitely_far_off() -> None:
    assert frame_drift(frame((100, 64)), frame((0, 200), (SHADOW, 56)), [PLAIN]) == math.inf


def test_a_frame_lies_as_far_off_as_in_the_palette_where_it_lies_farthest() -> None:
    """In the second palette entry 150 looks as entry 100 does, so there the frame keeps its colours."""
    same = colours()
    same[150] = same[100]
    alike = Look(same, PLAIN.left_out)

    assert frame_drift(frame((100, 64)), frame((150, 256)), [alike, PLAIN]) == pytest.approx(lightness(50))
    assert frame_drift(frame((100, 64)), frame((150, 256)), [PLAIN, alike]) == pytest.approx(lightness(50))
    assert frame_drift(frame((100, 64)), frame((150, 256)), [alike]) == 0


def test_a_palette_in_which_the_frame_is_too_small_does_not_count() -> None:
    """Most of the frame is the player's colour in the second palette, which leaves too few pixels there."""
    mostly_the_players = Look(colours(), frozenset({0, SHADOW, 100}))
    classic = frame((100, 60), (120, 10))
    larger = frame((100, 240), (220, 40))

    assert frame_drift(classic, larger, [mostly_the_players]) is None
    assert frame_drift(classic, larger, [mostly_the_players, PLAIN]) == pytest.approx(
        lightness(100) * 40 / 280
    )


def test_a_file_drifts_as_far_as_its_farthest_frame() -> None:
    classic = [frame((100, 64)), frame((100, 64)), frame((100, 8))]
    larger = [frame((110, 256)), frame((130, 256)), frame((250, 32))]

    assert file_drift(classic, larger, [[PLAIN]] * 3) == pytest.approx(lightness(30))


def test_a_file_without_a_frame_that_counts_does_not_drift() -> None:
    assert file_drift([frame((100, 8)), b""], [frame((250, 32)), b""], [[PLAIN], [PLAIN]]) == 0
    assert file_drift([], [], []) == 0


def test_each_frame_is_measured_in_its_own_palettes() -> None:
    same = colours()
    same[150] = same[100]
    alike = Look(same, PLAIN.left_out)
    classic = [frame((100, 64)), frame((100, 64))]
    larger = [frame((150, 256)), frame((150, 256))]

    assert file_drift(classic, larger, [[alike], [alike]]) == 0
    assert file_drift(classic, larger, [[alike], [PLAIN]]) == pytest.approx(lightness(50))


def test_frames_and_their_larger_versions_pair_up() -> None:
    with pytest.raises(ValueError, match="the larger file has 0 frames, the classic one 1"):
        file_drift([frame((100, 64))], [], [[PLAIN]])


@pytest.mark.parametrize(
    ("first", "second"),
    [
        (frame((100, 64)), frame((60, 30), (140, 34))),
        (frame((REDDISH, 40), (30, 40)), frame((BLUISH, 10), (90, 70))),
        (frame((10, 64), (250, 1)), frame((10, 1), (250, 64))),
    ],
)
def test_the_distance_is_the_same_both_ways(first: bytes, second: bytes) -> None:
    assert frame_drift(first, second, [PLAIN]) == pytest.approx(frame_drift(second, first, [PLAIN]))


def quantile_distance(first: Counter[int], second: Counter[int], values: list[float]) -> float:
    """The same distance by another road: the area between the two quantile functions, in exact steps."""

    def steps(counts: Counter[int]) -> list[tuple[float, Fraction]]:
        total = sum(counts.values())
        return sorted((values[entry], Fraction(count, total)) for entry, count in counts.items())

    ours, theirs = steps(first), steps(second)
    area, i, j = 0.0, 0, 0
    left_ours, left_theirs = ours[0][1], theirs[0][1]
    while i < len(ours) and j < len(theirs):
        step = min(left_ours, left_theirs)
        area += float(step) * abs(ours[i][0] - theirs[j][0])
        left_ours, left_theirs = left_ours - step, left_theirs - step
        if left_ours == 0 and (i := i + 1) < len(ours):
            left_ours = ours[i][1]
        if left_theirs == 0 and (j := j + 1) < len(theirs):
            left_theirs = theirs[j][1]
    return area


def test_the_distance_follows_the_colours_not_the_entries() -> None:
    """Lightness in an order that has nothing to do with the entries', and only lightness, so that the
    frame's drift is the distance on that axis alone."""
    shuffled = random.Random(117)  # noqa: S311 - only reproducible
    for _ in range(300):
        values = [shuffled.random() for _ in range(13)]
        look = Look([(value, 0.0, 0.0) for value in values], frozenset({0}))
        classic = Counter({entry: shuffled.randint(1, 40) for entry in shuffled.sample(range(1, 13), 4)})
        classic[shuffled.randrange(1, 13)] += FEWEST_PIXELS
        larger = Counter({entry: shuffled.randint(1, 90) for entry in shuffled.sample(range(1, 13), 5)})

        measured = frame_drift(bytes(classic.elements()), bytes(larger.elements()), [look])

        assert measured == pytest.approx(quantile_distance(classic, larger, values), rel=1e-9, abs=1e-12)
