"""Compaction: condensing a model's reasoning into notes it continues from (docs/design/llm-continuation.md).

The same model writes the notes, with its reasoning off, under fixed headings that keep what a later step
needs: results with their derivations, assumptions and constraints, rejected approaches, open problems, code.
The next segment starts from the notes, framed as the model's own, so it does not redo the finished steps.
"""

from __future__ import annotations

import difflib
from collections.abc import Sequence

import answers

# Code comes last: it is the longest section, so notes that outrun their cap lose the end of the code, which
# the model can write again, rather than the open problems and the next step.
SYSTEM = """\
You condense a model's private working notes so that it can continue a task with less context. You don't \
solve the task and you add nothing that isn't in the earlier notes or the new reasoning.

The model goes on with the task, and any files given with it, still in front of it: the notes replace only \
its reasoning. Never note that something given with the task is missing, and plan no step that opens a file \
or calls a tool, which the model can't do.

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
# Follows the task in a compaction request whose task came with context files, which the request leaves
# out: notes that took the files for missing sent the model looking for them.
FILES_NOTE = "(The files given with the task are left out here. The model still has them: {files}.)"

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
# Ends notes cut where they fell into a loop, which keep the loop's first round and lose its repeats.
LOOP_CUT_NOTE = "\n[These notes were cut here, where they repeated.]\n"
# What mark_cut adds to notes cut inside a code block, the most it adds: a three-backtick fence and the longer
# note. Notes end with their code, so that is where their limit cuts them.
CUT_MARK = "\n```" + max(CUT_NOTE, LOOP_CUT_NOTE, key=len)

# Notes that gain fewer new or changed characters than this show no progress.
NO_PROGRESS_CHARS = 200
# Words per token, to turn the notes' token cap into a length the model can aim for.
WORDS_PER_TOKEN = 0.6
# The share of the cap the notes aim for. Aimed at the whole cap, live notes reached it every time and were
# cut, losing the end of their code: models overshoot a word count.
NOTES_AIM = 0.75


def user_message(
    task: str, notes: str, reasoning: str, notes_cap: int, *, looped: bool, files: Sequence[str] = ()
) -> str:
    """The compaction request for `reasoning`, given the task, the paths of the context files it came with
    and the earlier notes."""
    words = max(100, int(notes_cap * WORDS_PER_TOKEN * NOTES_AIM))
    loop = f"\n\n{LOOP_NOTE}" if looped else ""
    kept = f"{FILES_NOTE.format(files=', '.join(files))}\n\n" if files else ""
    return (
        f"# TASK (for reference only: don't solve it)\n{task.strip()}\n\n{kept}"
        f"# EARLIER NOTES\n{notes.strip() or '(none)'}\n\n"
        f"# NEW REASONING\n{reasoning.strip()}\n\n"
        f"# YOUR REPLY\nThe merged notes, under the five headings, in at most {words} words.{loop}"
    )


def notes_block(notes: str) -> str:
    """The notes as the opening of the model's own reasoning."""
    return f"{NOTES_OPEN}{notes.strip()}{NOTES_CLOSE}" if notes.strip() else ""


def mark_cut(notes: str, note: str = CUT_NOTE) -> str:
    """Notes cut short, with a code block left open closed, and `note` saying where and why they were cut."""
    fence = answers.open_fence(notes)
    closing = f"\n{fence}" if fence else ""
    return f"{notes.rstrip()}{closing}{note}"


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


def cut_for_compaction(reasoning: str, first: int, rest: int) -> list[str]:
    """`reasoning` in pieces: the first at most `first` characters long, each later one at most `rest`.

    A piece ends at the last paragraph break within its limit when one lies in the limit's second half, so
    that no piece is cut much shorter than it may be, and at the limit otherwise.
    """
    if first < 1 or rest < 1:
        raise ValueError(f"piece limits must be positive, not {first} and {rest}")
    pieces = []
    limit = first
    while len(reasoning) > limit:
        cut = reasoning.rfind("\n\n", limit // 2, limit)
        if cut < 0:
            cut = limit
        pieces.append(reasoning[:cut])
        reasoning = reasoning[cut:]
        limit = rest
    pieces.append(reasoning)
    return pieces
