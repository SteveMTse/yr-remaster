"""Tests for the limits in tools/llm/budget.py: compactions, notes, segments, the answer and refusals."""

from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "llm"))

import budget

B = budget.Budget(window=8192, prompt=1000, task=500, answer_reserve=2048)
NOTES_CAP = 1638
SEGMENT_STARTS = [(0, 0), (1000, 0), (1000, 2000), (1638, 3000)]


@pytest.mark.parametrize(("reasoning", "fits"), [(4000, True), (4400, False)])
def test_a_compaction_fits_when_what_it_holds_and_writes_leave_its_margin(reasoning: int, fits: bool) -> None:
    """A compaction request past the window would be cut by the server, and the notes lost with it."""
    assert B.compaction_fits(1000, reasoning, NOTES_CAP) is fits


@pytest.mark.parametrize(("prompt", "expected"), [(1000, 1638), (5000, 932), (7000, -1)])
def test_the_notes_cap_leaves_an_answer_pass_its_reserve(prompt: int, expected: int) -> None:
    """Notes that grew past this would leave the answer pass too little room to write the answer."""
    limits = budget.Budget(window=8192, prompt=prompt, task=500, answer_reserve=2048)
    assert limits.notes_cap() == expected


@pytest.mark.parametrize(
    ("notes", "reasoning", "expected"), [(0, 0, 5382), (1000, 0, 4382), (1000, 2000, 2382), (1638, 3000, 744)]
)
def test_a_segment_is_as_long_as_the_window_and_the_next_compaction_allow(
    notes: int, reasoning: int, expected: int
) -> None:
    """The model reasons as long as it can between compactions, and no longer."""
    assert B.reasoning_room(notes, reasoning) == expected


@pytest.mark.parametrize(("notes", "reasoning"), SEGMENT_STARTS)
def test_a_full_segment_compacts_in_one_request(notes: int, reasoning: int) -> None:
    """A segment one token longer would need its compaction split in two, as 23 of 29 live ones once were."""
    room = B.reasoning_room(notes, reasoning)
    assert B.compaction_fits(notes, reasoning + room, NOTES_CAP)
    assert not B.compaction_fits(notes, reasoning + room + 1, NOTES_CAP)


def test_the_answer_may_use_what_the_notes_reasoning_and_answer_so_far_leave() -> None:
    """An answer pass continues the answer after everything held, within the same window."""
    assert B.answer_room(1000, 0, 500) == 5468


def test_a_task_that_fits_has_no_problem() -> None:
    """A task with room for notes, reasoning and its answer must be run, not refused."""
    assert B.problem() is None


def test_a_prompt_that_crowds_out_the_answer_is_a_problem() -> None:
    """A run whose answer can't fit would spend its reasoning for nothing."""
    limits = budget.Budget(window=8192, prompt=7000, task=500, answer_reserve=2048)
    assert limits.problem() == "too little for the answer (2048 tokens) and notes"


def test_a_task_too_long_to_reason_beside_is_a_problem() -> None:
    """A task leaving less than a segment before each compaction would reason a few tokens at a time."""
    limits = budget.Budget(window=8192, prompt=2000, task=5500, answer_reserve=2048)
    assert limits.problem() == (
        "only 382 tokens to reason in before the reasoning must be compacted, "
        "less than the 512 a segment needs"
    )
