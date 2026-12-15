"""Tests for the limits in tools/llm/budget.py: compactions, notes, segments, the answer and refusals."""

from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "llm"))

import budget

B = budget.Budget(window=8192, prompt=1000, compaction_base=980, answer_reserve=2048)
NOTES_CAP = 1638
SEGMENT_STARTS = [(0, 0), (1000, 0), (1000, 2000), (1638, 3000)]


@pytest.mark.parametrize(("reasoning", "fits"), [(4000, True), (4402, False)])
def test_a_compaction_fits_when_what_it_holds_and_writes_leave_its_margin(reasoning: int, fits: bool) -> None:
    """A compaction request past the window would be cut by the server, and the notes lost with it."""
    assert B.compaction_fits(1000, reasoning, NOTES_CAP) is fits


@pytest.mark.parametrize(("notes", "expected"), [(0, 5401), (1000, 4401), (1638, 3763), (5000, 401)])
def test_the_compaction_room_is_the_most_reasoning_that_fits(notes: int, expected: int) -> None:
    """A piece sized by more would run past the window, and one sized by less would cost the run requests."""
    assert B.compaction_room(notes, NOTES_CAP) == expected
    assert B.compaction_fits(notes, expected, NOTES_CAP) is True
    assert B.compaction_fits(notes, expected + 1, NOTES_CAP) is False


@pytest.mark.parametrize("notes", [5402, 7000])
def test_notes_that_fill_the_window_leave_a_compaction_no_room(notes: int) -> None:
    """Notes written for a larger window may leave a compaction no room: the runner must see that and stop."""
    assert B.compaction_room(notes, NOTES_CAP) == -1


def test_a_wider_margin_leaves_a_compaction_less_room() -> None:
    """After an overflow the margin grows, and pieces sized without it would run past the window again."""
    b = budget.Budget(window=8192, prompt=1000, compaction_base=980, answer_reserve=2048, margin_extra=100)
    assert b.compaction_room(1000, NOTES_CAP) == 4303


@pytest.mark.parametrize("window", [4096, 8192, 32768, 131072])
def test_notes_at_their_cap_leave_a_compaction_room_for_a_minimum_segment(window: int) -> None:
    """Every piece after the first is merged with notes of up to the cap and sized by this room: less would
    cut the reasoning into pieces too small to be worth their requests."""
    b = budget.Budget(window=window, prompt=1000, compaction_base=980, answer_reserve=2048)
    cap = b.notes_cap()
    assert b.compaction_room(cap, cap) >= b.min_segment


@pytest.mark.parametrize(("prompt", "expected"), [(1000, 1638), (5000, 932), (7000, -1)])
def test_the_notes_cap_leaves_an_answer_pass_its_reserve(prompt: int, expected: int) -> None:
    """Notes that grew past this would leave the answer pass too little room to write the answer."""
    limits = budget.Budget(window=8192, prompt=prompt, compaction_base=980, answer_reserve=2048)
    assert limits.notes_cap() == expected


@pytest.mark.parametrize(
    ("notes", "reasoning", "expected"), [(0, 0, 5401), (1000, 0, 4401), (1000, 2000, 2401), (1638, 3000, 763)]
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
    limits = budget.Budget(window=8192, prompt=7000, compaction_base=980, answer_reserve=2048)
    assert limits.problem() == (
        "too little for the answer (2048 tokens), notes (256 at least) "
        "and a segment of reasoning (512 at least) between compactions"
    )


def test_a_task_too_long_to_reason_beside_is_a_problem() -> None:
    """A task leaving less than a segment before each compaction would reason a few tokens at a time."""
    limits = budget.Budget(window=8192, prompt=2000, compaction_base=7100, answer_reserve=2048)
    assert limits.problem() == (
        "too little for the answer (2048 tokens), notes (256 at least) "
        "and a segment of reasoning (512 at least) between compactions"
    )


@pytest.mark.parametrize(("prompt", "compaction_base"), [(1000, 980), (5000, 980), (3313, 4819)])
def test_notes_at_the_cap_keep_both_rules(prompt: int, compaction_base: int) -> None:
    """Notes may grow as far as the cap: there they must still leave the answer its reserve, and a segment
    room in the compaction that follows it."""
    b = budget.Budget(window=8192, prompt=prompt, compaction_base=compaction_base, answer_reserve=2048)
    cap = b.notes_cap()
    assert b.room(b.fed(cap, 0)) >= max(b.answer_reserve, b.min_segment)
    assert b.compaction_fits(cap, b.min_segment, cap)


def test_the_cap_stops_where_the_answer_would_lose_its_reserve() -> None:
    """A token more of notes would leave the answer pass less than its reserve to write the answer in."""
    b = budget.Budget(window=8192, prompt=5000, compaction_base=980, answer_reserve=2048)
    assert b.notes_cap() == 932
    assert b.room(b.fed(933, 0)) < b.answer_reserve


def test_the_cap_stops_where_a_compaction_could_no_longer_take_a_segment() -> None:
    """A token more of notes, and the next compaction couldn't take them, a segment and notes as large."""
    b = budget.Budget(window=8192, prompt=3313, compaction_base=4819, answer_reserve=2048)
    assert b.notes_cap() == 1379
    assert not b.compaction_fits(1380, b.min_segment, 1380)


def test_a_run_at_the_cap_still_reasons_a_whole_segment() -> None:
    """The long task whose grown notes once left it 323 tokens between compactions keeps a whole segment."""
    b = budget.Budget(window=8192, prompt=3313, compaction_base=4819, answer_reserve=2048)
    steady = b.reasoning_room(b.notes_cap(), 0)
    assert steady == 513
    assert steady >= b.min_segment
    assert b.reasoning_room(0, 0) == 1892


def test_the_cap_is_at_most_a_fifth_of_the_window() -> None:
    """Notes past a fifth of the window would crowd out the task and the answer for no gain."""
    b = budget.Budget(window=8192, prompt=1000, compaction_base=980, answer_reserve=2048)
    assert b.notes_cap() == 8192 // 5 == 1638
