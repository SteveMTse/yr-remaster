"""Tests for tools/llm/answers.py: fence bookkeeping, repetition loops and answer checks."""

from __future__ import annotations

import pathlib
import re
import subprocess
import sys
import time

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "llm"))

import answers

# A 60-character unit whose characters are all different, so its smallest period is itself.
UNIT = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ01234567"

# Prefix for the loop fixtures; its last character differs from UNIT's last one.
PREFIX = "The answer is 42.\n\n"

# A line of 46 characters, longer than LOOP_MIN_LINE, used as the repeated filler line.
REPEATED_LINE = "the model repeats this same line over and over"

# A YAML line of 30 characters: answers in YAML repeat lines like it as a matter of course.
YAML_LINE = "\t\tRequiresCondition: !disabled"


def _repeated_pairs(repeated: str, rounds: int) -> str:
    """`rounds` groups of two copies of `repeated`, each group followed by a distinct filler line."""
    lines: list[str] = []
    for index in range(rounds):
        lines.append(repeated)
        lines.append(repeated)
        lines.append(f"filler line number {index}")
    return "\n".join(lines)


def _filler_between(repeated: str, rounds: int) -> str:
    """`rounds` copies of `repeated`, each separated from the next by a distinct filler line."""
    lines: list[str] = []
    for index in range(rounds):
        lines.append(repeated)
        lines.append(f"filler line number {index}")
    return "\n".join(lines)


def _line_offsets(text: str, wanted: str) -> list[int]:
    """Character offset in `text` where each line equal to `wanted` starts."""
    offsets: list[int] = []
    cursor = 0
    for part in text.split("\n"):
        if part == wanted:
            offsets.append(cursor)
        cursor += len(part) + 1
    return offsets


@pytest.mark.parametrize(
    ("text", "balanced", "count"),
    [
        ("plain prose\nwith two lines", True, 0),
        ("```py\nx = 1\n```\n", True, 1),
        ("```py\nx = 1\n```\nand more\n```py\ny = 2\n```\n", True, 2),
    ],
)
def test_fence_helpers_count_closed_blocks(text: str, balanced: bool, count: int) -> None:
    """Text without fences and text with closed blocks are whole and counted."""
    assert answers.fences_balanced(text) is balanced
    assert answers.count_code_blocks(text) == count


@pytest.mark.parametrize(
    "text",
    [
        "```python\nx = 1",
        "Here you go:\n\n```\nx = 1\n",
    ],
)
def test_fence_helpers_report_an_unclosed_block(text: str) -> None:
    """A block that never closes is one opened block and unbalanced fences."""
    assert answers.fences_balanced(text) is False
    assert answers.count_code_blocks(text) == 1


@pytest.mark.parametrize(
    ("text", "balanced"),
    [
        ("```\nx = 1\n````\n", True),
        ("````\nx = 1\n```\n", False),
    ],
)
def test_a_closing_fence_must_be_at_least_as_long(text: str, balanced: bool) -> None:
    """A longer fence of the same character closes a block; a shorter one does not."""
    assert answers.fences_balanced(text) is balanced
    assert answers.count_code_blocks(text) == 1


@pytest.mark.parametrize(
    ("text", "balanced"),
    [
        ("~~~\nx = 1\n```\n", False),
        ("```\nx = 1\n``` x\ny = 2\n```\n", True),
    ],
)
def test_only_a_matching_fence_line_closes_a_block(text: str, balanced: bool) -> None:
    """Backticks do not close tildes, and a fence line with text after it closes nothing."""
    assert answers.fences_balanced(text) is balanced
    assert answers.count_code_blocks(text) == 1


def test_a_backtick_in_the_info_string_opens_nothing() -> None:
    """A backtick fence whose info string holds a backtick is not a fence at all."""
    text = "``` a`b\nx = 1\n"
    assert answers.fences_balanced(text) is True
    assert answers.count_code_blocks(text) == 0


@pytest.mark.parametrize(
    ("text", "count"),
    [
        ("   ```\nx = 1\n   ```\n", 1),
        ("    ```\nx = 1\n    ```\n", 0),
    ],
)
def test_a_fence_indented_by_three_spaces_counts_but_four_do_not(text: str, count: int) -> None:
    """Up to three spaces of indentation still make a fence; four leave only prose."""
    assert answers.fences_balanced(text) is True
    assert answers.count_code_blocks(text) == count


@pytest.mark.parametrize(
    "text",
    [
        "plain prose\nwith two lines",
        "```py\nx = 1\n```\n",
    ],
)
def test_open_fence_is_none_when_every_block_closes(text: str) -> None:
    """Balanced text leaves no fence open, with or without fences."""
    assert answers.open_fence(text) is None


@pytest.mark.parametrize(
    ("text", "fence"),
    [
        ("```python\nx = 1", "```"),
        ("~~~~\nx = 1", "~~~~"),
        ("````\n```\n", "````"),
    ],
)
def test_open_fence_returns_the_fence_left_open(text: str, fence: str) -> None:
    """The block left open reports its own fence, even when a shorter one follows."""
    assert answers.open_fence(text) == fence


def test_fence_states_pairs_each_line_with_the_open_fence() -> None:
    """Every line comes back with the fence open after it, so streaming can watch the state."""
    text = "a\n```py\nb\n```\nc"
    expected: list[tuple[str, str | None]] = [
        ("a", None),
        ("```py", "```"),
        ("b", "```"),
        ("```", None),
        ("c", None),
    ]
    assert list(answers.fence_states(text)) == expected


def test_find_loop_cuts_a_fivefold_repeated_unit_at_its_second_round() -> None:
    """Five back-to-back copies of a unit are a loop, and the cut keeps its first round."""
    text = PREFIX + UNIT * answers.LOOP_REPEATS
    assert len(UNIT) == 60
    assert answers.find_loop(text) == len(PREFIX) + len(UNIT)


def test_find_loop_ignores_a_unit_repeated_only_four_times() -> None:
    """Four copies are one short of a loop, so the reply is left alone."""
    text = PREFIX + UNIT * (answers.LOOP_REPEATS - 1)
    assert answers.find_loop(text) is None


def test_find_loop_keeps_one_round_of_a_short_periodic_tail() -> None:
    """A tail with a period below LOOP_MIN_PERIOD is caught at the smallest period that fits."""
    text = "ab" * 200
    assert answers.find_loop(text) == 50


def test_find_loop_cuts_a_line_that_fills_the_last_window() -> None:
    """One line filling two thirds of the last window is a loop even when no unit repeats."""
    text = "Here is the plan:\n" + _repeated_pairs(REPEATED_LINE, 8)
    offsets = _line_offsets(text, REPEATED_LINE)
    assert len(offsets) == 16
    assert answers.find_loop(text, lines=True) == offsets[1]


def test_find_loop_ignores_repeated_lines_without_the_line_rule() -> None:
    """The same text is not a loop once the line rule is switched off."""
    text = "Here is the plan:\n" + _repeated_pairs(REPEATED_LINE, 8)
    assert answers.find_loop(text, lines=False) is None


def test_find_loop_ignores_a_repeated_line_shorter_than_the_minimum() -> None:
    """A repeated line below LOOP_MIN_LINE says nothing about a loop."""
    text = "Here is the plan:\n" + _repeated_pairs("same line again", 8)
    assert answers.find_loop(text, lines=True) is None


def test_find_loop_ignores_fewer_than_a_full_window_of_lines() -> None:
    """Without a full window of non-empty lines there is nothing to judge."""
    text = _filler_between(REPEATED_LINE, 6)
    assert len([line for line in text.split("\n") if line.strip()]) < answers.LOOP_WINDOW_LINES
    assert answers.find_loop(text, lines=True) is None


def test_find_loop_ignores_ordinary_prose() -> None:
    """Distinct sentences repeat nothing, so a normal answer is never cut."""
    prose = "\n".join(
        (
            "The parser reads one line at a time and keeps no state.",
            "Each section starts with a heading and ends at the next one.",
            "Values are checked against their declared range on load.",
            "A missing key falls back to the default the schema names.",
            "Errors carry the line number, so they are easy to find.",
            "The writer sorts nothing: it keeps the order it was given.",
        ),
    )
    assert answers.find_loop(prose) is None


@pytest.mark.parametrize("answer", ["", "   ", "\n\t \n"])
def test_check_answer_reports_only_empty_for_blank_answers(answer: str) -> None:
    """A blank answer is reported as empty and nothing else is checked."""
    problems = answers.check_answer(answer, finished=True)
    assert [problem.code for problem in problems] == ["empty"]

    problems = answers.check_answer(answer, finished=False, expect_code_blocks=1)
    assert [problem.code for problem in problems] == ["empty"]


def test_check_answer_accepts_an_answer_that_repeats_a_unit_nineteen_times() -> None:
    """Validation allows what the stream allowed: code and data repeat rows legitimately, so an answer
    may repeat a unit 19 times."""
    answer = PREFIX + UNIT * (answers.ANSWER_LOOP_REPEATS - 1)
    assert answers.check_answer(answer, finished=True) == []


def test_check_answer_reports_a_loop_of_twenty_repeats() -> None:
    """Twenty copies of a unit at an answer's end are a loop, as they are while the answer streams."""
    answer = PREFIX + UNIT * answers.ANSWER_LOOP_REPEATS
    problems = answers.check_answer(answer, finished=True)
    assert [problem.code for problem in problems] == ["loop"]


def test_check_answer_reports_unfinished_when_the_reply_was_cut_off() -> None:
    """A reply that ends without the end of sequence is reported as unfinished."""
    answer = "Here you go:\n\n```python\nx = 1\n```\n"
    problems = answers.check_answer(answer, finished=False)
    assert [problem.code for problem in problems] == ["unfinished"]


def test_check_answer_reports_an_unclosed_fence() -> None:
    """An answer that ends inside a code block is reported for its fences, and for nothing else."""
    problems = answers.check_answer("```python\nx = 1", finished=True)
    assert [problem.code for problem in problems] == ["fences"]


def test_check_answer_reports_code_blocks_and_missing_regex() -> None:
    """The expected block count and every missing regex are reported once per miss."""
    answer = "Here you go:\n\n```python\nx = 1\n```\n"

    problems = answers.check_answer(answer, finished=True, expect_code_blocks=2)
    assert [problem.code for problem in problems] == ["code-blocks"]

    patterns: tuple[re.Pattern[str], ...] = (re.compile(r"x = 1"), re.compile(r"\bzzz\b"))
    problems = answers.check_answer(answer, finished=True, expect_regex=patterns)
    assert [problem.code for problem in problems] == ["expect-regex"]

    missing: tuple[re.Pattern[str], ...] = (re.compile(r"^def main"), re.compile(r"\bzzz\b"))
    problems = answers.check_answer(answer, finished=True, expect_regex=missing)
    assert [problem.code for problem in problems] == ["expect-regex", "expect-regex"]


def test_check_answer_accepts_a_finished_answer_with_one_closed_block() -> None:
    """A whole answer with a closed block and no expectations passes clean."""
    answer = "Here you go:\n\n```python\nx = 1\n```\n"
    assert answers.check_answer(answer, finished=True) == []


def test_check_answer_ignores_a_repeated_yaml_line_in_the_answer() -> None:
    """Answers are checked without the line rule, so YAML that repeats one line is not a loop."""
    text = _repeated_pairs(YAML_LINE, 8)
    assert len(YAML_LINE) >= answers.LOOP_MIN_LINE
    assert answers.find_loop(text, lines=True) is not None
    assert answers.check_answer(text, finished=True) == []


# Backtracks for hours on this answer, which has fewer headings than it asks for: each heading's line and the
# text after it can be shared out among the two unbounded quantifiers in every way.
STUCK = re.compile(r"[\s\S]*(?:\n## [^\n]+[\s\S]*){8,}", re.MULTILINE)
SEVEN_HEADINGS = "".join(f"\n## Heading {n}\n" + "word " * 20 for n in range(7))


def test_a_pattern_that_backtracks_without_end_is_stopped_and_named() -> None:
    """A pattern that would hang the run is stopped at its time limit, and the error names it, not the quick
    pattern checked before it."""
    quick = re.compile(r"Heading 6")
    start = time.monotonic()
    with pytest.raises(answers.PatternCheckError, match=r"ran past the 0\.5 s allowed") as raised:
        answers.search_all((quick, STUCK), SEVEN_HEADINGS, 0.5)
    assert raised.value.pattern is STUCK
    assert time.monotonic() - start < 5


def test_a_pattern_check_that_dies_names_the_pattern_under_way(monkeypatch: pytest.MonkeyPatch) -> None:
    """A check whose interpreter dies is no verdict on the answer: it is reported, never taken for a
    mismatch."""
    monkeypatch.setattr(answers, "_SEARCH", "print(1, flush=True)\nraise SystemExit(3)\n")
    first, second = re.compile("a"), re.compile("b")
    with pytest.raises(answers.PatternCheckError, match="exit code 3") as raised:
        answers.search_all((first, second), "ab", 5.0)
    assert raised.value.pattern is second


@pytest.mark.parametrize(
    "ending", ["import time\ntime.sleep(60)\n", "raise SystemExit(3)\n"], ids=["past-the-limit", "dying"]
)
def test_a_check_that_ends_badly_after_its_last_result_keeps_its_results(
    monkeypatch: pytest.MonkeyPatch, ending: str
) -> None:
    """Each result is printed as its search ends, so an interpreter that runs past the limit, or dies, after
    the last one has checked the answer all the same."""
    monkeypatch.setattr(answers, "_SEARCH", "print(1, flush=True)\nprint(0, flush=True)\n" + ending)
    assert answers.search_all((re.compile("a"), re.compile("z")), "ab", 1.0) == [True, False]


def test_an_answer_without_patterns_is_checked_in_this_process(monkeypatch: pytest.MonkeyPatch) -> None:
    """Most tasks have no pattern, and their check starts no interpreter."""

    def refuse(*_args: object, **_kwargs: object) -> object:
        raise AssertionError("an interpreter was started")

    monkeypatch.setattr(subprocess, "run", refuse)
    assert answers.search_all((), "Anything.", 5.0) == []
    assert answers.check_answer("A whole answer.", finished=True) == []
