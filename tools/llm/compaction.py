"""Compaction: condensing a model's reasoning into notes it continues from (docs/design/llm-continuation.md).

The same model writes the notes, with its reasoning off, under fixed headings that keep what a later step
needs: results with their derivations, assumptions and constraints, rejected approaches, open problems, code.
The next segment starts from the notes, framed as the model's own, so it does not redo the finished steps.
"""

from __future__ import annotations

import difflib

import answers

# Code comes last: it is the longest section, so notes that outrun their cap lose the end of the code, which
# the model can write again, rather than the open problems and the next step.
SYSTEM = """\
You condense a model's private working notes so that it can continue a task with less context. You don't \
solve the task and you add nothing that isn't in the earlier notes or the new reasoning.

Merge the earlier notes and the new reasoning into one set of notes, under exactly these headings, in this \
order:

## Results
Every conclusion reached, each with the derivation or calculation that supports it, kept exact: numbers, \
formulas, names, file and type names.

## Assumptions and constraints
Every assumption made, and every requirement or limit of the task the reasoning relied on.

## Rejected
Each approach tried and given up, in one line with the reason, so it isn't tried again.

## Open problems and next step
What is still unresolved, and the very next step the reasoning was about to take.

## Code
Every piece of code the reasoning settled on, verbatim, in fenced blocks. Leave out drafts it rejected. If \
it can't all fit in the length you are given, keep the parts that were hardest to get right and name the \
parts left out.

Be terse: drop repetition, hesitation and restatements of the task, and keep everything a later step needs."""

LOOP_NOTE = (
    "The new reasoning ended in a loop, repeating itself. Under 'Open problems and next step', name the "
    "problem it was stuck on and choose a different next step."
)

# The notes, framed as the model's own reasoning, at the start of the next raw segment's reasoning.
NOTES_OPEN = "[My reasoning so far, condensed into notes:]\n"
NOTES_CLOSE = (
    "\n[End of my notes. I continue from the open problems and the next step above, without redoing the "
    "finished steps.]\n"
)

# The notes, for a model that can only be sent chats: appended to the task.
CHAT_NOTES = (
    "\n\n# YOUR NOTES FROM EARLIER WORK ON THIS TASK\n"
    "You already worked on this task, and your reasoning was condensed into these notes. Continue from the "
    "open problems and the next step; don't redo the finished steps.\n\n"
)
CHAT_ANSWER_NOW = "\n\n# NOW\nWrite your final answer to the task, from the notes above."
# What failed in the last answer, for the answer pass that writes it again: at the end of the model's own
# reasoning in a raw prompt, or before CHAT_ANSWER_NOW in a chat.
RETRY_NOTE = "\n[My last answer failed these checks: {problems}. I write it again, whole, and pass them.]\n"
CHAT_RETRY = (
    "\n\n# YOUR LAST ANSWER\nIt failed these checks: {problems}. Write it again, whole, so that it passes."
)

CODE_HEADING = "## Code"
# Ends notes that reached their cap before the model finished them.
CUT_NOTE = "\n[These notes were cut here, at their length limit.]\n"

# Notes that gain fewer new or changed characters than this show no progress.
NO_PROGRESS_CHARS = 200
# Words per token, to turn the notes' token cap into a length the model can aim for.
WORDS_PER_TOKEN = 0.6
# The share of the cap the notes aim for. Aimed at the whole cap, live notes reached it every time and were
# cut, losing the end of their code: models overshoot a word count.
NOTES_AIM = 0.75


def user_message(task: str, notes: str, reasoning: str, notes_cap: int, *, looped: bool) -> str:
    """The compaction request for `reasoning`, given the task and the earlier notes."""
    words = max(100, int(notes_cap * WORDS_PER_TOKEN * NOTES_AIM))
    loop = f"\n\n{LOOP_NOTE}" if looped else ""
    return (
        f"# TASK (for reference only: don't solve it)\n{task.strip()}\n\n"
        f"# EARLIER NOTES\n{notes.strip() or '(none)'}\n\n"
        f"# NEW REASONING\n{reasoning.strip()}\n\n"
        f"# YOUR REPLY\nThe merged notes, under the five headings, in at most {words} words.{loop}"
    )


def notes_block(notes: str) -> str:
    """The notes as the opening of the model's own reasoning."""
    return f"{NOTES_OPEN}{notes.strip()}{NOTES_CLOSE}" if notes.strip() else ""


def mark_cut(notes: str) -> str:
    """Notes cut at their length limit, with a code block left open closed, and the cut marked."""
    fence = answers.open_fence(notes)
    closing = f"\n{fence}" if fence else ""
    return f"{notes.rstrip()}{closing}{CUT_NOTE}"


def without_code(notes: str) -> str:
    """The notes without their code section: once the answer is being written, it holds the code."""
    kept: list[str] = []
    in_code = False
    for line, fence in answers.fence_states(notes):
        # A heading line is never a fence line, so the fence open after it is the one open around it.
        if fence is None and line.startswith("## "):
            in_code = line.strip() == CODE_HEADING
        if not in_code:
            kept.append(line)
    return "\n".join(kept).strip()


def made_progress(old: str, new: str) -> bool:
    """False when the new notes add almost nothing to the old ones: fewer than 200 characters of new lines.

    Compared line by line, which stays fast on notes of thousands of words.
    """
    if not old.strip():
        return True
    new_lines = new.splitlines()
    matcher = difflib.SequenceMatcher(None, old.splitlines(), new_lines, autojunk=False)
    added = sum(
        len(line)
        for tag, _, _, start, end in matcher.get_opcodes()
        if tag in ("replace", "insert")
        for line in new_lines[start:end]
    )
    return added >= NO_PROGRESS_CHARS


def split_for_compaction(reasoning: str) -> tuple[str, str]:
    """Two halves of `reasoning`, cut at the paragraph break nearest its middle."""
    middle = len(reasoning) // 2
    before = reasoning.rfind("\n\n", 0, middle)
    after = reasoning.find("\n\n", middle)
    candidates = [i for i in (before, after) if i > 0]
    cut = min(candidates, key=lambda i: abs(i - middle)) if candidates else middle
    return reasoning[:cut], reasoning[cut:]
