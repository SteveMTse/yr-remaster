"""Checks on a local model's reply: is the answer whole, and is the model stuck repeating itself?

Delegation accepts an answer only when it passes check_answer (docs/design/llm-continuation.md). find_loop
watches a reply while it streams, so a model caught in a repetition loop is stopped instead of filling its
window.
"""

from __future__ import annotations

import re
from collections.abc import Iterator, Sequence
from dataclasses import dataclass

_FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")

# A loop is a unit of text repeated back to back at the end of the reply...
LOOP_MIN_PERIOD = 50
LOOP_MAX_PERIOD = 400
LOOP_REPEATS = 5
# An answer must repeat its unit four times as often: code and data repeat rows legitimately (a table of 16
# identical rows was cut after its fifth), while a reply caught in a loop goes on far longer.
ANSWER_LOOP_REPEATS = 20
# ...or, in reasoning, one long line making up two thirds of the last lines. Answers are spared this test:
# code and YAML repeat lines legitimately.
LOOP_WINDOW_LINES = 24
LOOP_MIN_LINE = 24


@dataclass(frozen=True)
class Problem:
    """Why an answer is not accepted: a short code and a sentence for the log and the diagnostic."""

    code: str
    detail: str


def fence_states(text: str) -> Iterator[tuple[str, str | None]]:
    """Each line of `text`, with the fence of the code block open after it (None outside every block).

    Fences follow CommonMark's rules: a block closes only at a fence of its own character, at least as long.
    """
    open_fence: str | None = None
    for line in text.splitlines():
        match = _FENCE.match(line)
        if match:
            run, rest = match.groups()
            if open_fence is None:
                # A backtick fence's info string can't hold a backtick: such a line is no fence.
                if not (run[0] == "`" and "`" in rest):
                    open_fence = run
            elif run[0] == open_fence[0] and len(run) >= len(open_fence) and not rest.strip():
                open_fence = None
        yield line, open_fence


def _scan_fences(text: str) -> tuple[int, str | None]:
    """(how many fenced code blocks open, the fence of the one left open at the end, if any)."""
    opened = 0
    fence: str | None = None
    for _, after in fence_states(text):
        if fence is None and after is not None:
            opened += 1
        fence = after
    return opened, fence


def fences_balanced(text: str) -> bool:
    """True when every fenced code block that opens also closes."""
    return _scan_fences(text)[1] is None


def open_fence(text: str) -> str | None:
    """The fence of the code block `text` leaves open, such as three backticks; None when all close."""
    return _scan_fences(text)[1]


def count_code_blocks(text: str) -> int:
    """How many fenced code blocks `text` opens."""
    return _scan_fences(text)[0]


def find_loop(text: str, *, lines: bool = True, repeats: int = LOOP_REPEATS) -> int | None:
    """Where to cut `text` if it ends in a repetition loop (keeping the loop's first round), else None.

    A unit of 50 to 400 characters repeated `repeats` times back to back at the end is a loop. With `lines`,
    so is one line of 24 characters or more that makes up two thirds of the last 24 non-empty lines.
    """
    end = len(text)
    for period in range(LOOP_MIN_PERIOD, LOOP_MAX_PERIOD + 1):
        if period * repeats > end:
            break
        unit = text[end - period :]
        if all(text[end - period * (k + 1) : end - period * k] == unit for k in range(1, repeats)):
            # Walk back to where the repetition began, which may be well before the last rounds.
            start = end - period * repeats
            while start > 0 and text[start - 1] == text[start - 1 + period]:
                start -= 1
            return start + period
    return _line_loop(text) if lines else None


def _line_loop(text: str) -> int | None:
    lines: list[tuple[int, str]] = []
    offset = 0
    for line in text.splitlines(keepends=True):
        stripped = line.strip()
        if stripped:
            lines.append((offset, stripped))
        offset += len(line)
    recent = lines[-LOOP_WINDOW_LINES:]
    if len(recent) < LOOP_WINDOW_LINES:
        return None
    counts: dict[str, int] = {}
    for _, line in recent:
        counts[line] = counts.get(line, 0) + 1
    repeated = [line for line, n in counts.items() if len(line) >= LOOP_MIN_LINE and n * 3 >= len(recent) * 2]
    if not repeated:
        return None
    # Cut where the repeated line comes back for the first time within the recent lines.
    return [start for start, line in recent if line == repeated[0]][1]


def check_answer(
    answer: str,
    *,
    finished: bool,
    expect_regex: Sequence[re.Pattern[str]] = (),
    expect_code_blocks: int = 0,
) -> list[Problem]:
    """Every reason `answer` isn't acceptable; empty when it is.

    `finished` says the reply ended with the model's end of sequence, not a token limit or a broken stream.
    """
    problems: list[Problem] = []
    if not answer.strip():
        return [Problem("empty", "the answer is empty")]
    if not finished:
        problems.append(Problem("unfinished", "the answer stopped before the model ended it"))
    if not fences_balanced(answer):
        problems.append(Problem("fences", "a fenced code block opens and never closes"))
    if find_loop(answer, lines=False, repeats=ANSWER_LOOP_REPEATS) is not None:
        problems.append(Problem("loop", "the answer ends in a repetition loop"))
    blocks = count_code_blocks(answer)
    if blocks < expect_code_blocks:
        problems.append(
            Problem(
                "code-blocks",
                f"the answer has {blocks} fenced code blocks, the task expects {expect_code_blocks}",
            )
        )
    problems.extend(
        Problem("expect-regex", f"the answer doesn't match /{pattern.pattern}/")
        for pattern in expect_regex
        if not pattern.search(answer)
    )
    return problems
