"""Tests for tools/llm/compaction.py: the compaction request, the notes and how they are cut and split."""

from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "llm"))

import compaction

HEADINGS = (
    "## Results",
    "## Assumptions and constraints",
    "## Rejected",
    "## Open problems and next step",
    compaction.CODE_HEADING,
)
LONG_LINE = "x" * 250


@pytest.mark.parametrize(
    ("notes", "notes_cap", "notes_section", "words"),
    [
        ("  Notes  \n", 1000, "# EARLIER NOTES\nNotes\n", 450),
        (" \n", 1000, "# EARLIER NOTES\n(none)\n", 450),
        ("Notes", 50, "# EARLIER NOTES\nNotes\n", 100),
    ],
)
def test_user_message_holds_the_task_notes_reasoning_and_length(
    notes: str, notes_cap: int, notes_section: str, words: int
) -> None:
    """The request holds the stripped task, notes and reasoning, and caps the notes in words."""
    message = compaction.user_message("\n Task \n", notes, "\n Reasoning \n", notes_cap, looped=False)
    assert "# TASK (for reference only: don't solve it)\nTask\n" in message
    assert notes_section in message
    assert "# NEW REASONING\nReasoning\n" in message
    assert message.endswith(f"in at most {words} words.")


@pytest.mark.parametrize("looped", [True, False])
def test_user_message_asks_to_drop_a_loop_only_when_there_is_one(looped: bool) -> None:
    """The loop note is added for reasoning that was cut at a loop, and only then."""
    message = compaction.user_message("Task", "Notes", "Reasoning", 1000, looped=looped)
    assert (compaction.LOOP_NOTE in message) is looped


@pytest.mark.parametrize(
    ("notes", "expected"),
    [
        ("", ""),
        (" \n\t", ""),
        ("\nNotes\n", compaction.NOTES_OPEN + "Notes" + compaction.NOTES_CLOSE),
    ],
)
def test_notes_block_wraps_notes_and_leaves_out_blank_ones(notes: str, expected: str) -> None:
    """Notes open the model's reasoning between their markers; blank notes add nothing."""
    assert compaction.notes_block(notes) == expected


@pytest.mark.parametrize(
    ("old", "new", "expected"),
    [
        ("", "Some notes", True),
        (" \n", "Some notes", True),
        ("Old\nnotes", "Old\nnotes", False),
        ("Old", "Old\n" + "a" * 199, False),
        ("Old", "Old\n" + "a" * 200, True),
        ("Old", f"Old\n{LONG_LINE}", True),
        ("Old", "Old\n" + "a" * 50, False),
        (f"Old\n{'b' * 250}", f"Old\n{LONG_LINE}", True),
        (f"Old\n{LONG_LINE}\nmore", "Old", False),
    ],
)
def test_made_progress_counts_new_and_changed_lines(old: str, new: str, expected: bool) -> None:
    """Notes progress when their new or changed lines reach NO_PROGRESS_CHARS; deleted lines add nothing."""
    assert compaction.NO_PROGRESS_CHARS == 200
    assert compaction.made_progress(old, new) is expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("aaaa\n\nbbbb\n\ncccc", ("aaaa\n\nbbbb", "\n\ncccc")),
        ("abcd", ("ab", "cd")),
        ("abc", ("a", "bc")),
        ("\n\nabcdef", ("\n\nab", "cdef")),
        ("", ("", "")),
    ],
)
def test_split_for_compaction_cuts_at_the_paragraph_break_nearest_the_middle(
    text: str, expected: tuple[str, str]
) -> None:
    """The cut is at the paragraph break nearest the middle, or at the middle when none follows the start."""
    head, tail = compaction.split_for_compaction(text)
    assert head + tail == text
    assert (head, tail) == expected


def test_the_notes_have_five_headings_with_the_code_last() -> None:
    """SYSTEM names the five headings in order, each opening a line; the chat texts open with a blank line."""
    lines = compaction.SYSTEM.splitlines()
    positions = [next(i for i, line in enumerate(lines) if line.startswith(h)) for h in HEADINGS]
    assert positions == sorted(positions)
    assert compaction.CHAT_NOTES.startswith("\n\n")
    assert compaction.CHAT_ANSWER_NOW.startswith("\n\n")


@pytest.mark.parametrize(
    ("notes", "expected"),
    [
        ("## Results\nx = 1", "## Results\nx = 1"),
        ("## Code\n```python\nx = 1\n", "## Code\n```python\nx = 1\n```"),
        ("## Code\n````\n```\nx", "## Code\n````\n```\nx\n````"),
        ("## Code\n~~~\nx", "## Code\n~~~\nx\n~~~"),
    ],
)
def test_mark_cut_closes_the_open_block_and_says_where_the_notes_were_cut(notes: str, expected: str) -> None:
    """Cut notes keep their text, close the block left open with its own fence, and end in CUT_NOTE."""
    assert compaction.mark_cut(notes) == expected + compaction.CUT_NOTE


@pytest.mark.parametrize(
    ("notes", "expected"),
    [
        (
            "## Results\nr\n\n## Open problems and next step\nn\n\n## Code\n```\nc\n```\n",
            "## Results\nr\n\n## Open problems and next step\nn",
        ),
        ("## Results\nr\n\n## Code\n```\nc\n```\n\n## Rejected\nnone", "## Results\nr\n\n## Rejected\nnone"),
        (
            "## Results\nr\n## Code\n```\n## not a heading\n```\n## Rejected\nnone",
            "## Results\nr\n## Rejected\nnone",
        ),
        ("## Results\nr\n\n## Rejected\nnone\n", "## Results\nr\n\n## Rejected\nnone"),
        ("## Results\nr\n## Code review\nfine", "## Results\nr\n## Code review\nfine"),
    ],
)
def test_without_code_removes_the_code_section(notes: str, expected: str) -> None:
    """The section ends at the next heading outside a code block; "## Code review" is not the code section."""
    assert compaction.without_code(notes) == expected


def test_without_code_takes_the_cut_marker_with_the_code() -> None:
    """Notes cut inside their code lose the code and the marker together."""
    notes = compaction.mark_cut("## Results\nr\n## Code\n```\nc")
    assert compaction.without_code(notes) == "## Results\nr"
