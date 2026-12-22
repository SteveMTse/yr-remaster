"""Runs the HD art batch: one job per classic art file, resumable, with a progress log and an
error report.

See docs/design/hd-art.md ("The batch").
"""

from __future__ import annotations

import contextlib
import fcntl
import hashlib
import json
import multiprocessing
import os
import pathlib
import threading
from collections import Counter
from collections.abc import Callable, Generator, Iterable, Iterator, Sequence
from concurrent.futures import FIRST_COMPLETED, Future, ProcessPoolExecutor, wait
from concurrent.futures.process import BrokenProcessPool
from dataclasses import asdict, dataclass, field
from itertools import islice

from output_paths import check_output_path, write_atomically, write_bytes_atomically
from shp_ts import ShpError
from tmp_ts import TmpError
from upscale import UpscaleError

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
STATE_FILE = "state.json"
LOG_FILE = "progress.log"
ERRORS_FILE = "errors.txt"

# When the upscaler has failed on this many files since the last that it made, it is broken, and not they.
BROKEN_AFTER = 3


# The errors by which a file's art can't be made, while other files' may.
ArtError = ShpError | TmpError | UpscaleError


class BatchError(ValueError):
    """The batch can't start, as its jobs or its saved state are wrong or another run is at work, or it can't
    go on, as its upscaler is broken or a worker was killed."""


@dataclass(frozen=True)
class Job:
    """One classic art file to make HD: its name, its file, the path of the HD file it becomes, and what that
    depends on besides its source and the batch's recipe, such as its palettes."""

    name: str
    source: pathlib.Path
    output: pathlib.Path
    recipe: str = ""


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


def forget_failures(state_dir: pathlib.Path) -> None:
    """Forget which jobs failed, so that the next runs try them again, as once the upscaler works. No option
    of `run` does it, since runs with a limit would then never get past the files that fail every time."""
    with _only_run(state_dir):
        state = load_state(state_dir)
        save_state(state_dir, BatchState(state.done))
        (state_dir / ERRORS_FILE).unlink(missing_ok=True)


@contextlib.contextmanager
def _only_run(state_dir: pathlib.Path) -> Iterator[None]:
    """Make `state_dir` if it isn't there, and keep other runs out of it meanwhile. The system lets them in
    again when this program ends, however it ends. Raises OutputPathError where a tool mustn't write."""
    check_output_path(state_dir, REPO_ROOT)
    state_dir.mkdir(parents=True, exist_ok=True)
    folder = os.open(state_dir, os.O_RDONLY)
    try:
        try:
            fcntl.flock(folder, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise BatchError(f"another run of the batch is at work in {state_dir}") from error
        yield
    finally:
        os.close(folder)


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

    def replace(self, job: Job) -> None:
        """Forget what came of `job` before, as its HD file is about to change: a run cut short before
        `finish` must not leave the new file with a fingerprint that another one had, or failed with."""
        known = (self._state.done.pop(job.name, None), self._state.failed.pop(job.name, None))
        if any(known):
            save_state(self._state_dir, self._state)

    def finish(self, job: Job, mark: str) -> None:
        self.made.append(job.name)
        self._state.done[job.name] = mark
        self._state.failed.pop(job.name, None)
        self._state.upscaler_failures = 0
        self._save(f"{self._places[job.name]} made {job.name}")

    def fail(self, job: Job, mark: str, error: ArtError) -> None:
        """Raises BatchError if the job failed because the upscaler is broken."""
        self.failed.append((job.name, str(error)))
        self._state.failed[job.name] = (mark, str(error))
        self._state.done.pop(job.name, None)
        if isinstance(error, UpscaleError):
            self._state.upscaler_failures += 1
        self._save(f"{self._places[job.name]} failed {job.name}: {error}")
        if isinstance(error, UpscaleError) and self._state.upscaler_failures >= BROKEN_AFTER:
            raise BatchError(
                f"the upscaler failed on {self._state.upscaler_failures} files in a row, "
                f"at last with: {error}; try the failed files again once it works"
            ) from error

    def end(self, error: BatchError) -> None:
        self._log(f"run: ended, as {error}")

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


@dataclass(frozen=True)
class Standing:
    """Which jobs' HD files are made, which can't be, and which are still to be made, or made again."""

    made: tuple[Job, ...]
    failed: tuple[Job, ...]
    left: tuple[Job, ...]


def standing(jobs: Iterable[Job], state_dir: pathlib.Path, *, recipe: str) -> Standing:
    """How far the runs have come with the sources and the recipes as they are now."""
    state = load_state(state_dir)
    made, failed, left = [], [], []
    for job in jobs:
        mark = fingerprint(recipe + job.recipe, job.source.read_bytes())
        if state.done.get(job.name) == mark and job.output.exists():
            made.append(job)
        elif state.failed.get(job.name, ("", ""))[0] == mark:
            failed.append(job)
        else:
            left.append(job)
    return Standing(tuple(made), tuple(failed), tuple(left))


def run(
    jobs: Sequence[Job],
    make: Callable[[Job, bytes], bytes],
    state_dir: pathlib.Path,
    *,
    recipe: str,
    limit: int | None = None,
    workers: int = 1,
) -> BatchReport:
    """Make the HD files that aren't made yet, in order, trying at most `limit` jobs; `make` turns a job and
    its source's bytes into its HD file's bytes. With several `workers`, each calls it in a process of its
    own, so it has to be a thing that pickle can copy, and the files are made in no fixed order.

    `recipe` and the job's own name everything but the source that an HD file depends on: a new one makes its
    files again.
    A job whose art can't be made, which `make` says with a ShpError, a TmpError or an UpscaleError, fails
    alone and loses any old HD file, so that its art stays classic. It isn't tried again, and doesn't count
    towards a later run's limit, until its source or the recipe changes, or after `forget_failures`. Any
    other exception ends the run, since the other jobs would meet it too: a missing program, a full disk, a
    source that can't be read, a fault in the tools. So do, with a BatchError, a worker that is killed and an
    upscaler that fails on one job after the other, in this run or over several. The next run goes on from
    there.

    Raises BatchError or OutputPathError, before anything is made, for jobs that would write over one
    another, over a source or where `check_output_path` forbids it, for such a `state_dir`, and BatchError
    while another run is at work in that.
    """
    if limit is not None and limit < 1:
        raise ValueError(f"limit {limit} is below 1")
    if workers < 1:
        raise ValueError(f"{workers} workers are too few")
    _check_jobs(jobs)

    with _only_run(state_dir):
        progress = _Progress(state_dir, jobs)
        tries = _to_try(jobs, recipe, limit, progress)
        # Closed, so that no worker outlives a run that an error ends.
        with contextlib.closing(_outcomes(tries, make, workers)) as outcomes:
            try:
                for job, mark, outcome in outcomes:
                    if isinstance(outcome, bytes):
                        progress.replace(job)
                        write_bytes_atomically(job.output, outcome)
                        progress.finish(job, mark)
                    else:
                        job.output.unlink(missing_ok=True)
                        progress.fail(job, mark, outcome)
            except BatchError as error:
                progress.end(error)
                raise
        return progress.report()


def _to_try(
    jobs: Sequence[Job], recipe: str, limit: int | None, progress: _Progress
) -> Iterator[tuple[Job, bytes, str]]:
    """The jobs that aren't made yet, each with its source and its fingerprint; the others are noted."""
    tried = 0
    for job in jobs:
        source = job.source.read_bytes()
        mark = fingerprint(recipe + job.recipe, source)
        earlier = progress.earlier_failure(job, mark)
        if progress.is_done(job, mark):
            progress.skipped.append(job.name)
        elif earlier is not None:
            progress.failed.append((job.name, earlier))
        elif tried == limit:
            progress.remaining += 1
        else:
            tried += 1
            yield job, source, mark


def _outcomes(
    tries: Iterator[tuple[Job, bytes, str]], make: Callable[[Job, bytes], bytes], workers: int
) -> Generator[tuple[Job, str, bytes | ArtError]]:
    """What becomes of each job: its HD file's bytes, or why its art can't be made."""
    if workers == 1:
        for job, source, mark in tries:
            yield job, mark, _attempt(make, job, source)
        return

    with ProcessPoolExecutor(workers, initializer=_end_with_the_run) as pool:
        at_work: dict[Future[bytes | ArtError], tuple[Job, str]] = {}
        try:
            while True:
                # As many again wait as are at work, so that no worker does and few sources are in memory.
                for job, source, mark in islice(tries, 2 * workers - len(at_work)):
                    at_work[pool.submit(_attempt, make, job, source)] = (job, mark)
                if not at_work:
                    return
                for ended in wait(at_work, return_when=FIRST_COMPLETED).done:
                    outcome = ended.result()
                    yield *at_work.pop(ended), outcome
        except BrokenProcessPool as error:
            names = ", ".join(job.name for job, _ in at_work.values())
            raise BatchError(
                f"a worker was killed, by one of these files or from outside: {names}"
            ) from error
        finally:
            pool.shutdown(cancel_futures=True)


def _end_with_the_run() -> None:
    """End this worker as soon as the run that started it is gone. One that is killed can't tell its workers,
    which would go on with the files that they have and then wait for ever."""
    run = multiprocessing.parent_process()
    if run is not None:
        threading.Thread(target=_exit_after, args=(run,), daemon=True).start()


def _exit_after(process: multiprocessing.process.BaseProcess) -> None:
    process.join()
    os._exit(1)


def _attempt(make: Callable[[Job, bytes], bytes], job: Job, source: bytes) -> bytes | ArtError:
    try:
        return make(job, source)
    except (ShpError, TmpError, UpscaleError) as error:
        return error


def _check_jobs(jobs: Sequence[Job]) -> None:
    """Raise BatchError or OutputPathError if a job has another's name, or writes where it must not."""
    _check_once((job.name for job in jobs), "job {} is listed twice")
    _check_once((_place(job.output) for job in jobs), "two jobs write {}")
    sources = {_place(job.source): job.name for job in jobs}
    for job in jobs:
        check_output_path(job.output, REPO_ROOT)
        read_by = sources.get(_place(job.output))
        if read_by is not None:
            raise BatchError(f"job {job.name} would write over {job.output}, which job {read_by} reads")


def _place(path: pathlib.Path) -> str:
    """The same text for every way to write a path that a Mac's disk takes for one file."""
    return str(path.resolve()).casefold()


def _check_once(things: Iterable[object], message: str) -> None:
    """Raise BatchError with the first of `things` that is listed more than once."""
    for thing, count in Counter(things).items():
        if count > 1:
            raise BatchError(message.format(thing))
