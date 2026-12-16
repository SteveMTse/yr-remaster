"""Runs the HD art batch: one job per classic art file, resumable, with a progress log and an
error report.

See docs/design/hd-art.md ("Batch").
"""

from __future__ import annotations

import hashlib
import json
import pathlib
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from upscale import UpscaleError

STATE_FILE = "state.json"
LOG_FILE = "progress.log"
ERRORS_FILE = "errors.txt"


class BatchError(ValueError):
    """The batch can't start: its jobs or its saved state are wrong."""


@dataclass(frozen=True)
class Job:
    """One classic art file to make HD: its name, its bytes and the path of the sheet it becomes."""

    name: str
    source: bytes
    output: pathlib.Path


@dataclass(frozen=True)
class BatchReport:
    """What one run did: the jobs made, skipped as already done, and failed with their errors,
    and how many jobs it didn't reach because of its limit."""

    made: tuple[str, ...]
    skipped: tuple[str, ...]
    failed: tuple[tuple[str, str], ...]
    remaining: int


def source_hash(data: bytes) -> str:
    """The SHA-256 of a source file, as lowercase hex."""
    return hashlib.sha256(data).hexdigest()


def load_state(state_dir: pathlib.Path) -> dict[str, str]:
    """The saved state: each finished job's name and its source's hash."""
    path = state_dir / STATE_FILE
    if not path.exists():
        return {}
    try:
        loaded = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise BatchError(f"{path}: not a batch state") from error
    if not isinstance(loaded, dict):
        raise BatchError(f"{path}: not a batch state")
    state: dict[str, str] = {}
    for key, value in loaded.items():
        if not isinstance(key, str) or not isinstance(value, str):
            raise BatchError(f"{path}: not a batch state")
        state[key] = value
    return state


def save_state(state_dir: pathlib.Path, state: dict[str, str]) -> None:
    """Saves the state so that a cut while saving leaves the old state whole."""
    tmp = state_dir / (STATE_FILE + ".tmp")
    tmp.write_text(json.dumps(state, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    tmp.replace(state_dir / STATE_FILE)


def _produce(
    job: Job,
    make: Callable[[Job], bytes],
    state: dict[str, str],
    state_dir: pathlib.Path,
) -> str | None:
    """Makes one job and saves the state, returning the error message when it failed."""
    try:
        data = make(job)
    except (ValueError, OSError, UpscaleError) as error:
        state.pop(job.name, None)
        job.output.unlink(missing_ok=True)
        save_state(state_dir, state)
        return str(error)
    job.output.parent.mkdir(parents=True, exist_ok=True)
    tmp = job.output.with_name(job.output.name + ".tmp")
    tmp.write_bytes(data)
    tmp.replace(job.output)
    state[job.name] = source_hash(job.source)
    save_state(state_dir, state)
    return None


def run(
    jobs: Sequence[Job],
    make: Callable[[Job], bytes],
    state_dir: pathlib.Path,
    *,
    limit: int | None = None,
) -> BatchReport:
    """Runs the jobs in order, at most `limit` of them made or failed when given."""
    if limit is not None and limit < 1:
        raise ValueError(f"limit {limit} is below 1")
    seen: set[str] = set()
    for job in jobs:
        if job.name in seen:
            raise BatchError(f"job {job.name} is listed twice")
        seen.add(job.name)
    state_dir.mkdir(parents=True, exist_ok=True)
    state = load_state(state_dir)
    made: list[str] = []
    skipped: list[str] = []
    failed: list[tuple[str, str]] = []
    remaining = 0
    with (state_dir / LOG_FILE).open("a", encoding="utf-8") as log:
        for index, job in enumerate(jobs, 1):
            if limit is not None and len(made) + len(failed) >= limit:
                remaining = len(jobs) - index + 1
                break
            if job.output.exists() and state.get(job.name) == source_hash(job.source):
                skipped.append(job.name)
                log.write(f"[{index}/{len(jobs)}] skipped {job.name}\n")
            else:
                error = _produce(job, make, state, state_dir)
                if error is None:
                    made.append(job.name)
                    log.write(f"[{index}/{len(jobs)}] made {job.name}\n")
                else:
                    failed.append((job.name, error))
                    log.write(f"[{index}/{len(jobs)}] failed {job.name}: {error}\n")
            log.flush()
        log.write(
            f"run: {len(made)} made, {len(skipped)} skipped, {len(failed)} failed, {remaining} remaining\n"
        )
        log.flush()
    errors = state_dir / ERRORS_FILE
    if failed:
        errors.write_text("".join(f"{name}: {error}\n" for name, error in failed), encoding="utf-8")
    elif errors.exists():
        errors.unlink()
    return BatchReport(tuple(made), tuple(skipped), tuple(failed), remaining)
