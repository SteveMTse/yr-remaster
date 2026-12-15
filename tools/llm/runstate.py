"""What a delegation run keeps on disk: its checkpoint, so a killed run resumes, and its event log.

docs/design/llm-continuation.md describes the run; this module only stores it. The checkpoint is written whole
through a temporary file, so a power cut leaves either the old one or the new one.
"""

from __future__ import annotations

import dataclasses
import datetime as _dt
import fcntl
import json
import os
import pathlib
import sys
from dataclasses import dataclass, field
from typing import Any

STATE_VERSION = 1
# Joins the stretches of the run's reasoning in its full record, where each was taken out of the context.
SET_ASIDE_MARK = "\n\n[… taken out of the context here …]\n\n"


@dataclass
class RunState:
    """Everything needed to resume a run where it stopped."""

    task_id: str
    prompt_hash: str
    model: str
    # "reasoning" until the reasoning closes, then "answer"; "done" or "failed" at the end.
    phase: str = "reasoning"
    # Reasoning since the last compaction: it is in the context of the next request.
    reasoning: str = ""
    reasoning_tokens: int = 0
    notes: str = ""
    notes_tokens: int = 0
    answer: str = ""
    answer_tokens: int = 0
    # The last answer segment ended with the model's end of sequence.
    answer_finished: bool = False
    # Reasoning folded into notes by compactions, kept for the raw file.
    archive: list[str] = field(default_factory=list)
    force_answer: bool = False
    must_compact: bool = False
    looped: bool = False
    rounds: int = 0
    continuations: int = 0
    compactions: int = 0
    recoveries: int = 0
    # Answer passes whose reply has ended. The pass under way or last sent, counted from 1 (0 before the
    # first), counts once its reply ends, so a pass cut short is sent again as the same pass.
    answer_attempts: int = 0
    answer_pass: int = 0
    # Times this answer stopped inside an open code block and went on from a line break.
    stop_nudges: int = 0
    loops: int = 0
    stalled_compactions: int = 0
    compute_errors: int = 0
    # oMLX memory-guard refusals in a row: each waits twice as long as the last.
    memory_waits: int = 0
    # Seconds spent polling for a model in the outage under way; --max-wait bounds them.
    model_waited: float = 0.0
    empty_segments: int = 0
    budget_scale: float = 1.0
    # Times the budget was halved for compute errors, and requests in a row that succeeded since the last
    # halving or restore: each halving makes the next restore wait twice as long.
    budget_halvings: int = 0
    budget_successes: int = 0
    margin_extra: int = 0
    # The chat prompt's exact token count, and whether our rendering of it matched the server's.
    prompt_tokens: int | None = None
    # A compaction request's count without notes or reasoning: its instructions and the task text.
    compaction_base_tokens: int | None = None
    raw_verified: bool | None = None
    effort: str | None = None
    # The model's control token that the prompt quotes, if any: found with the model, and kept so that a
    # rerun that needs no model still warns of it.
    quoted_token: str | None = None
    # The model's load config when the run started, to reload it as it was.
    model_key: str | None = None
    model_window: int | None = None
    model_parallel: int | None = None
    model_local: bool = False
    totals: dict[str, int] = field(
        default_factory=lambda: {"prompt": 0, "completion": 0, "reasoning": 0, "answer": 0}
    )
    # Generated characters and tokens of the segments whose tokens the server counted.
    generated_chars: int = 0
    counted_tokens: int = 0
    peak_context: float = 0.0
    # Compactions in a row whose notes couldn't be used.
    compaction_failures: int = 0
    # The compaction under way, across the steps it can take: the notes as they stood when it began (None
    # between compactions), so that its progress is judged whole, and how many of its pieces have landed.
    notes_before_compaction: str | None = None
    compaction_pieces: int = 0
    failure: str | None = None
    # The notes as they were before an answer needed their room. An answer pass, which starts the answer
    # over, takes them back if they leave it its reserve; a compaction merges them whole.
    kept_notes: str = ""
    kept_notes_tokens: int = 0
    # The phase of a run that lost its server or model, ran out of recoveries or reached a limit, to take it
    # up there when the task runs again.
    resume_phase: str | None = None
    # The limit a run reached, as `Limits` names it, and its value then: a rerun with it raised goes on.
    limit_reached: str | None = None
    limit_at: int = 0
    diagnostic: str = ""
    problems: list[str] = field(default_factory=list)

    def chars_per_token(self) -> float:
        """Characters per generated token so far, for text whose token count the server didn't report."""
        if self.counted_tokens <= 0 or self.generated_chars <= 0:
            return 3.0
        return self.generated_chars / self.counted_tokens

    def full_reasoning(self) -> str:
        """All the reasoning of the run, in order, marked where it was taken out of the context: condensed
        into notes, or dropped to make room for the answer."""
        parts = [*self.archive, self.reasoning]
        return SET_ASIDE_MARK.join(p for p in parts if p)


def load_state(path: pathlib.Path) -> RunState | None:
    """The checkpoint at `path`, or None when there is none or it can't be read as one."""
    try:
        data: Any = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or data.get("version") != STATE_VERSION:
        return None
    fields = {f.name for f in dataclasses.fields(RunState)}
    try:
        return RunState(**{k: v for k, v in data.items() if k in fields})
    except TypeError:
        return None


def save_state(path: pathlib.Path, state: RunState) -> None:
    """Write the checkpoint whole, so that a power cut leaves the old one or the new one."""
    write_atomically(path, json.dumps({"version": STATE_VERSION, **dataclasses.asdict(state)}))


def write_atomically(path: pathlib.Path, text: str) -> None:
    """Write `text` to `path` whole, even across a power cut.

    The text goes to a file in the same folder, which replaces `path` once it is on the disk; the folder is
    synced after, for the rename. Without the syncs the rename can reach the disk before the data does, and a
    power cut then leaves `path` empty.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(path.name + ".partial")
    with partial.open("w", encoding="utf-8") as file:
        file.write(text)
        file.flush()
        sync_to_disk(file.fileno())
    partial.replace(path)
    folder = os.open(path.parent, os.O_RDONLY)
    try:
        sync_to_disk(folder)
    finally:
        os.close(folder)


def sync_to_disk(fd: int) -> None:
    """Flush `fd` to the disk itself. On macOS, fsync stops at the drive's cache; F_FULLFSYNC doesn't."""
    if _FULL_SYNC is None:
        os.fsync(fd)
    else:
        fcntl.fcntl(fd, _FULL_SYNC)


_FULL_SYNC: int | None = getattr(fcntl, "F_FULLFSYNC", None)


class EventLog:
    """One JSON line per event, to the run's event file and to standard error."""

    def __init__(self, path: pathlib.Path | None, task_id: str) -> None:
        self._path = path
        self._task_id = task_id
        if path is not None:
            path.parent.mkdir(parents=True, exist_ok=True)

    def write(self, event: str, **fields: Any) -> None:
        """Record `event` with its fields and the time."""
        entry = {
            "time": _dt.datetime.now().isoformat(timespec="seconds"),
            "task": self._task_id,
            "event": event,
        }
        entry.update(fields)
        line = json.dumps(entry)
        if self._path is not None:
            with self._path.open("a", encoding="utf-8") as fh:
                fh.write(line + "\n")
        print(f"[delegate] {line}", file=sys.stderr)
