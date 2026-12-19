"""Runs the HD art batch: one job per classic art file, resumable, with a progress log and an
error report.

See docs/design/hd-art.md ("The batch").
"""

from __future__ import annotations

import hashlib
import json
import pathlib
from collections import Counter
from collections.abc import Callable, Iterable, Sequence
from dataclasses import asdict, dataclass, field

from output_paths import write_atomically, write_bytes_atomically
from upscale import UpscaleError

STATE_FILE = "state.json"
LOG_FILE = "progress.log"
ERRORS_FILE = "errors.txt"

# When the upscaler has failed on this many files since the last that it made, it is broken, and not they.
BROKEN_AFTER = 3


class BatchError(ValueError):
    """The batch can't start, as its jobs or its saved state are wrong, or it can't go on, as its upscaler is
    broken."""


@dataclass(frozen=True)
class Job:
    """One classic art file to make HD: its name, its file, and the path of the HD file it becomes."""

    name: str
    source: pathlib.Path
    output: pathlib.Path


@dataclass
class BatchState:
    """What the runs so far left, by job name: the fingerprint that each finished file was made from, and the
    fingerprint and the error message of each job that failed when it was last tried. And how many files the
    upscaler has failed on since the last that it made, whichever runs those were in."""

    done: dict[str, str] = field(default_factory=dict)
    failed: dict[str, tuple[str, str]] = field(default_factory=dict)
    upscaler_failures: int = 0


@dataclass(frozen=True)
class BatchReport:
    """What one run did: the jobs made, those skipped as done before, those that failed in this run or before
    it, each with its error, and how many jobs the run didn't reach because of its limit."""

    made: tuple[str, ...]
    skipped: tuple[str, ...]
    failed: tuple[tuple[str, str], ...]
    remaining: int


def fingerprint(recipe: str, source: bytes) -> str:
    """The SHA-256 of all an HD file is made from: the recipe, and its source's bytes."""
    return hashlib.sha256(recipe.encode("utf-8") + b"\0" + source).hexdigest()


def load_state(state_dir: pathlib.Path) -> BatchState:
    """The state that the last run saved in `state_dir`, empty when there is none."""
    path = state_dir / STATE_FILE
    if not path.exists():
        return BatchState()
    try:
        saved = json.loads(path.read_text(encoding="utf-8"))
    except ValueError:  # Not JSON, or not even text.
        saved = None
    if not _is_state(saved):
        raise BatchError(f"{path}: not a batch state; delete it to start the batch over")
    failed = {name: (mark, message) for name, (mark, message) in saved["failed"].items()}
    return BatchState(saved["done"], failed, saved["upscaler_failures"])


def _is_state(saved: object) -> bool:
    if not isinstance(saved, dict) or saved.keys() != {"done", "failed", "upscaler_failures"}:
        return False
    done, failed = saved["done"], saved["failed"]
    return (
        isinstance(done, dict)
        and isinstance(failed, dict)
        and all(isinstance(mark, str) for mark in done.values())
        and all(_is_failure(failure) for failure in failed.values())
        and isinstance(saved["upscaler_failures"], int)
    )


def _is_failure(saved: object) -> bool:
    match saved:
        case [str(), str()]:
            return True
    return False


def save_state(state_dir: pathlib.Path, state: BatchState) -> None:
    """Save `state` so that a cut while saving leaves the old state whole."""
    text = json.dumps(asdict(state), indent=1, sort_keys=True)
    write_atomically(state_dir / STATE_FILE, text + "\n")


class _Progress:
    """What a run has done so far: the end of each job that it tries goes into the state, the log and the
    list of errors at once, so that a run that is cut short loses nothing."""

    def __init__(self, state_dir: pathlib.Path, jobs: Sequence[Job]) -> None:
        self.made: list[str] = []
        self.skipped: list[str] = []
        self.failed: list[tuple[str, str]] = []
        self.remaining = 0
        self._state_dir = state_dir
        self._state = load_state(state_dir)
        self._places = {job.name: f"[{number}/{len(jobs)}]" for number, job in enumerate(jobs, 1)}
        self._write_errors()  # An earlier run may have had other jobs.

    def is_done(self, job: Job, mark: str) -> bool:
        return self._state.done.get(job.name) == mark and job.output.exists()

    def earlier_failure(self, job: Job, mark: str) -> str | None:
        """The message `job` failed with before, if it failed with this fingerprint."""
        failed_mark, message = self._state.failed.get(job.name, (None, ""))
        return message if failed_mark == mark else None

    def finish(self, job: Job, mark: str) -> None:
        self.made.append(job.name)
        self._state.done[job.name] = mark
        self._state.failed.pop(job.name, None)
        self._state.upscaler_failures = 0
        self._save(f"{self._places[job.name]} made {job.name}")

    def fail(self, job: Job, mark: str, error: UpscaleError | ValueError) -> None:
        """Raises BatchError if the job failed because the upscaler is broken."""
        self.failed.append((job.name, str(error)))
        self._state.failed[job.name] = (mark, str(error))
        self._state.done.pop(job.name, None)
        if isinstance(error, UpscaleError):
            self._state.upscaler_failures += 1
        self._save(f"{self._places[job.name]} failed {job.name}: {error}")
        if isinstance(error, UpscaleError) and self._state.upscaler_failures >= BROKEN_AFTER:
            reason = f"the upscaler failed on {self._state.upscaler_failures} files in a row"
            self._log(f"run: ended, as {reason}")
            raise BatchError(
                f"{reason}, at last with: {error}; try the failed files again once it works"
            ) from error

    def report(self) -> BatchReport:
        self._log(
            f"run: {len(self.made)} made, {len(self.skipped)} skipped, {len(self.failed)} failed, "
            f"{self.remaining} remaining"
        )
        return BatchReport(tuple(self.made), tuple(self.skipped), tuple(self.failed), self.remaining)

    def _save(self, line: str) -> None:
        save_state(self._state_dir, self._state)
        self._write_errors()
        self._log(line)

    def _write_errors(self) -> None:
        """List the jobs that failed when they were last tried, whichever run that was."""
        failed = [(name, self._state.failed[name][1]) for name in self._places if name in self._state.failed]
        path = self._state_dir / ERRORS_FILE
        if failed:
            write_atomically(path, "".join(f"{name}: {message}\n" for name, message in failed))
        else:
            path.unlink(missing_ok=True)

    def _log(self, line: str) -> None:
        with (self._state_dir / LOG_FILE).open("a", encoding="utf-8") as log:
            log.write(f"{line}\n")


def run(
    jobs: Sequence[Job],
    make: Callable[[Job, bytes], bytes],
    state_dir: pathlib.Path,
    *,
    recipe: str,
    limit: int | None = None,
    retry_failed: bool = False,
) -> BatchReport:
    """Make the HD files that aren't made yet, in order, trying at most `limit` jobs; `make` turns a job and
    its source's bytes into its HD file's bytes.

    `recipe` names everything but the source that an HD file depends on: a new one makes every file again.
    A job whose art can't be made, which `make` says with an UpscaleError or a ValueError, fails alone and
    loses any old HD file, so that its art stays classic. It isn't tried again, and doesn't count towards a
    later run's limit, until its source or the recipe changes, or with `retry_failed`. Any other exception
    ends the run, since the other jobs would meet it too: a missing program, a full disk, a source that
    can't be read. So does an upscaler that fails on one job after the other, in this run or over several,
    with a BatchError. The next run goes on from there.
    """
    if limit is not None and limit < 1:
        raise ValueError(f"limit {limit} is below 1")
    _check_once((job.name for job in jobs), "job {} is listed twice")
    _check_once((job.output for job in jobs), "two jobs write {}")

    state_dir.mkdir(parents=True, exist_ok=True)
    progress = _Progress(state_dir, jobs)
    tried = 0
    for job in jobs:
        source = job.source.read_bytes()
        mark = fingerprint(recipe, source)
        earlier = None if retry_failed else progress.earlier_failure(job, mark)
        if progress.is_done(job, mark):
            progress.skipped.append(job.name)
        elif earlier is not None:
            progress.failed.append((job.name, earlier))
        elif tried == limit:
            progress.remaining += 1
        else:
            tried += 1
            try:
                made = make(job, source)
            except (UpscaleError, ValueError) as error:
                job.output.unlink(missing_ok=True)
                progress.fail(job, mark, error)
            else:
                write_bytes_atomically(job.output, made)
                progress.finish(job, mark)
    return progress.report()


def _check_once(things: Iterable[object], message: str) -> None:
    """Raise BatchError with the first of `things` that is listed more than once."""
    for thing, count in Counter(things).items():
        if count > 1:
            raise BatchError(message.format(thing))
