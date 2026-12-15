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


def test_user_message_names_the_files_the_model_keeps() -> None:
    """The request names the files it leaves out, so that the notes don't take them for missing."""
    message = compaction.user_message(
        "Task", "", "Reasoning", 1000, looped=False, files=["a.py", "docs/b.md"]
    )
    note = compaction.FILES_NOTE.format(files="a.py, docs/b.md")
    assert "# TASK (for reference only: don't solve it)\nTask\n\n" + note + "\n\n# EARLIER NOTES" in message


def test_user_message_names_no_files_for_a_task_without_them() -> None:
    """A task without context files gets the request it always had, with no note about files."""
    message = compaction.user_message("Task", "", "Reasoning", 1000, looped=False)
    assert "# TASK (for reference only: don't solve it)\nTask\n\n# EARLIER NOTES" in message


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


def test_mark_cut_says_when_the_notes_were_cut_where_they_repeated() -> None:
    """Notes cut where they fell into a loop end in LOOP_CUT_NOTE, the block they left open closed all the
    same."""
    notes = "## Results\nr\n## Code\n```\nc"
    assert compaction.mark_cut(notes, compaction.LOOP_CUT_NOTE) == notes + "\n```" + compaction.LOOP_CUT_NOTE


@pytest.mark.parametrize("note", [compaction.CUT_NOTE, compaction.LOOP_CUT_NOTE])
def test_the_cut_mark_holds_what_either_note_adds(note: str) -> None:
    """The room kept for a cut mark must hold the most mark_cut adds with either note, or notes cut at their
    cap would go past it."""
    notes = "## Results\nr\n## Code\n```\nc"
    assert len(compaction.mark_cut(notes, note)) - len(notes) <= len(compaction.CUT_MARK)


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


@pytest.mark.parametrize(
    ("reasoning", "first", "rest", "expected"),
    [("abc", 5, 5, ["abc"]), ("abcde", 5, 5, ["abcde"]), ("", 3, 3, [""])],
)
def test_text_within_the_first_limit_is_one_piece(
    reasoning: str, first: int, rest: int, expected: list[str]
) -> None:
    """Each piece costs a compaction request: text one request can take whole is not cut."""
    assert compaction.cut_for_compaction(reasoning, first, rest) == expected


@pytest.mark.parametrize(
    ("reasoning", "first", "rest", "expected"),
    [
        ("aaaa\n\nbbbbbb", 8, 8, ["aaaa", "\n\nbbbbbb"]),
        ("ab\n\ncd\n\nefghij", 9, 9, ["ab\n\ncd", "\n\nefghij"]),
        ("abcde\n\nf\n\nghij", 10, 10, ["abcde\n\nf", "\n\nghij"]),
    ],
)
def test_a_piece_ends_at_the_last_paragraph_break_in_the_second_half_of_its_limit(
    reasoning: str, first: int, rest: int, expected: list[str]
) -> None:
    """A piece cut mid-paragraph hands its compaction a broken thought; of the breaks that keep the piece at
    least half its limit long, the last keeps it longest."""
    assert compaction.cut_for_compaction(reasoning, first, rest) == expected


@pytest.mark.parametrize(
    ("reasoning", "first", "rest", "expected"),
    [
        ("abcdefghij", 4, 4, ["abcd", "efgh", "ij"]),
        ("a\n\nbcdefghij", 8, 8, ["a\n\nbcdef", "ghij"]),
        ("\n\nabcdef", 3, 3, ["\n\na", "bcd", "ef"]),
        ("abc", 1, 1, ["a", "b", "c"]),
    ],
)
def test_a_piece_with_no_break_in_the_second_half_of_its_limit_ends_at_the_limit(
    reasoning: str, first: int, rest: int, expected: list[str]
) -> None:
    """Cut at a break in the first half, a piece would be far shorter than its request can take, and the
    pieces more than the run's requests can pay for; with no break at all it must still end at its limit."""
    assert compaction.cut_for_compaction(reasoning, first, rest) == expected


def test_the_first_piece_has_a_limit_of_its_own() -> None:
    """The first piece goes with the notes as they are, the later ones with notes up to their cap: sized by
    one limit, either would be too long for its request or needlessly short."""
    assert compaction.cut_for_compaction("abcdefghij", 2, 4) == ["ab", "cdef", "ghij"]


def test_the_pieces_join_back_into_the_reasoning() -> None:
    """A character lost or repeated between pieces would corrupt the reasoning the notes are made from."""
    text = "\n\n".join(f"Step {n}: " + "x" * 40 for n in range(1, 21))
    pieces = compaction.cut_for_compaction(text, 100, 300)
    assert "".join(pieces) == text
    assert len(pieces[0]) <= 100
    assert all(len(piece) <= 300 for piece in pieces[1:])


@pytest.mark.parametrize(("first", "rest"), [(0, 5), (5, 0)])
def test_a_limit_below_one_is_refused(first: int, rest: int) -> None:
    """With a limit of 0 every piece would be empty, and the cutting would never end."""
    with pytest.raises(ValueError, match="piece limits must be positive"):
        compaction.cut_for_compaction("abc", first, rest)
