"""Tests for the basics of tools/llm/budget.py: the search, the margin and the sizes a request holds."""

from __future__ import annotations

import dataclasses
import pathlib
import sys
from collections.abc import Callable

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "llm"))

import budget

Predicate = Callable[[int], bool]


@pytest.mark.parametrize(
    ("fits", "upper", "expected"),
    [
        (lambda n: n * n <= 50, 100, 7),
        (lambda _n: False, 10, -1),
        (lambda _n: True, 10, 10),
        (lambda n: n <= 0, 0, 0),
    ],
)
def test_largest_returns_the_last_n_where_fits_holds(fits: Predicate, upper: int, expected: int) -> None:
    """Every limit in a run is the largest size passing its fit test: an off-by-one here is one everywhere."""
    assert budget.largest(fits, upper) == expected


def test_largest_never_asks_outside_the_range() -> None:
    """The fit tests don't know the cap, so a size above it must never be tried."""
    seen: list[int] = []

    def fits(n: int) -> bool:
        seen.append(n)
        return n * n <= 50

    assert budget.largest(fits, 100) == 7
    assert seen, "largest never probed the predicate"
    assert all(0 <= n <= 100 for n in seen)


@pytest.mark.parametrize(
    ("held", "expected"),
    [(0, 64), (1, 65), (50, 65), (51, 66)],
)
def test_the_margin_is_64_plus_two_percent_rounded_up(held: int, expected: int) -> None:
    """The margin covers recounting differences; rounding its 2 % down would leave a request a token over."""
    b = budget.Budget(window=8192, prompt=1000, compaction_base=980, answer_reserve=2048)
    assert b.margin(held) == expected


def test_the_margin_includes_its_extra() -> None:
    """A margin widened after the server counted more than we did must hold for every later request."""
    b = budget.Budget(window=8192, prompt=1000, compaction_base=980, answer_reserve=2048, margin_extra=100)
    assert b.margin(100) == 166


@pytest.mark.parametrize(
    ("window", "expected"),
    [(2048, 512), (8192, 512), (131072, 8192)],
)
def test_the_minimum_segment_grows_with_large_windows(window: int, expected: int) -> None:
    """A shorter segment would spend a request on too little reasoning; a large window affords longer ones."""
    b = budget.Budget(window=window, prompt=100, compaction_base=530, answer_reserve=1024)
    assert b.min_segment == expected


@pytest.mark.parametrize(
    ("notes", "reasoning", "expected"),
    [(0, 300, 300), (200, 300, 564)],
)
def test_fed_adds_the_framing_only_when_there_are_notes(notes: int, reasoning: int, expected: int) -> None:
    """The notes come framed as the model's own, and the framing costs tokens only when there are notes."""
    b = budget.Budget(window=8192, prompt=1000, compaction_base=980, answer_reserve=2048)
    assert b.fed(notes, reasoning) == expected


@pytest.mark.parametrize(
    ("fed", "expected"),
    [(0, 7064), (564, 6488)],
)
def test_room_is_the_window_less_what_a_request_holds(fed: int, expected: int) -> None:
    """A request may generate only what the prompt, the re-fed text and the margin on it leave free."""
    b = budget.Budget(window=8192, prompt=1000, compaction_base=980, answer_reserve=2048)
    assert b.room(fed) == expected


def test_budget_is_frozen() -> None:
    """A budget is worked out from the run's state for each request; one changed underway would go stale."""
    b = budget.Budget(window=8192, prompt=1000, compaction_base=980, answer_reserve=2048)
    with pytest.raises(dataclasses.FrozenInstanceError):
        b.window = 4096  # type: ignore[misc]
