"""Token budgets: how much a delegation's requests may hold and generate within the model's window.

Every request holds the task prompt and what the run has kept (notes, reasoning, answer so far), plus a margin
for counts that are estimates; what is left of the window is the most it may generate. Two more rules shape
the reasoning: a segment must be one that a single compaction can take (task, notes, segment and the notes it
writes, all in one window), and the notes must leave an answer pass room for its answer.

Each rule is a test of whether some size fits, and each limit is the largest size that passes its test, so
the limit and the test can't disagree. Everything here counts tokens; nothing talks to a server.
See docs/design/llm-continuation.md, "Budgets".
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

MARGIN_TOKENS = 64
# The margin grows by one token in this many held: 2 %, for counts estimated from characters.
MARGIN_DIVISOR = 50
# The notes' framing, and the markers around the reasoning, in tokens.
FRAMING_TOKENS = 64
# A compaction request's system prompt and headings, on top of the task, notes and reasoning it carries.
COMPACTION_OVERHEAD = 480
MIN_NOTES = 256
MAX_NOTES = 8192
MIN_SEGMENT = 512
MIN_ANSWER_RESERVE = 1024


def largest(fits: Callable[[int], bool], upper: int) -> int:
    """The largest n in 0..upper with fits(n), if fits holds up to some n and not above; -1 if none."""
    low, high = -1, upper
    while low < high:
        middle = (low + high + 1) // 2
        if fits(middle):
            low = middle
        else:
            high = middle - 1
    return low


@dataclass(frozen=True)
class Budget:
    """The fixed sizes of one run, from which every request's limits follow."""

    # The window in use: the model's, or --context-limit if smaller.
    window: int
    # The task's chat prompt, counted by the server.
    prompt: int
    # The task text every compaction request carries, estimated.
    task: int
    # Kept free for the answer: --answer-reserve, or a quarter of the window.
    answer_reserve: int
    # Added to the margin after an overflow or an undercount.
    margin_extra: int = 0

    def margin(self, held: int) -> int:
        """Tokens kept free below the window when `held` tokens of the prompt are estimates."""
        return MARGIN_TOKENS + -(-held // MARGIN_DIVISOR) + self.margin_extra

    @property
    def min_segment(self) -> int:
        """The shortest reasoning segment worth a request."""
        return max(MIN_SEGMENT, self.window // 16)

    def fed(self, notes: int, reasoning: int) -> int:
        """Tokens the run feeds back into the reply: the notes in their framing, and the reasoning since."""
        return (notes + FRAMING_TOKENS if notes else 0) + reasoning

    def room(self, fed: int) -> int:
        """What a request that resumes the reply after `fed` tokens may generate."""
        return self.window - self.prompt - FRAMING_TOKENS - fed - self.margin(fed)

    def compaction_fits(self, notes: int, reasoning: int, cap: int) -> bool:
        """Whether one compaction request can take `reasoning` and `notes`, and write notes of up to `cap`."""
        held = COMPACTION_OVERHEAD + self.task + notes + reasoning
        return held + cap + self.margin(held) <= self.window

    def notes_cap(self) -> int:
        """The largest the notes may grow, an answer pass behind them keeping its reserve; -1 if none fit."""
        upper = min(MAX_NOTES, max(MIN_NOTES, self.window // 5))
        return largest(lambda notes: self.room(self.fed(notes, 0)) >= self.answer_reserve, upper)

    def reasoning_room(self, notes: int, reasoning: int) -> int:
        """The next reasoning segment's length: what fits the window, and what one compaction can take."""
        room = self.room(self.fed(notes, reasoning))
        cap = self.notes_cap()
        compactable = largest(lambda more: self.compaction_fits(notes, reasoning + more, cap), max(room, 0))
        return min(room, compactable)

    def answer_room(self, notes: int, reasoning: int, answer: int) -> int:
        """What the answer may grow by, after the notes, the reasoning and `answer` tokens of it."""
        return self.room(self.fed(notes, reasoning) + answer)

    def problem(self) -> str | None:
        """Why a run can't work in this window, or None when it can."""
        if self.notes_cap() < MIN_NOTES:
            return f"too little for the answer ({self.answer_reserve} tokens) and notes"
        first = self.reasoning_room(0, 0)
        if first < self.min_segment:
            return (
                f"only {max(first, 0)} tokens to reason in before the reasoning must be compacted, "
                f"less than the {self.min_segment} a segment needs"
            )
        return None
