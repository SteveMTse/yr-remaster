"""Tests of the HD art batch: resume, limits, failures, the progress log and the error report."""

from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "art"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))

from batch import (
    ERRORS_FILE,
    LOG_FILE,
    STATE_FILE,
    BatchError,
    Job,
    load_state,
    run,
    save_state,
    source_hash,
)
from upscale import UpscaleError


def job(tmp_path: pathlib.Path, name: str, source: bytes = b"classic") -> Job:
    """A job whose sheet goes to tmp_path/out/<name>.png."""
    return Job(name, source, tmp_path / "out" / f"{name}.png")


class Maker:
    """A make function that records the names it was given and returns b"hd:" + the source,
    raising `errors[name]` for the names listed there."""

    def __init__(self, errors: dict[str, Exception] | None = None) -> None:
        self.calls: list[str] = []
        self.errors = errors or {}

    def __call__(self, job: Job) -> bytes:
        self.calls.append(job.name)
        if job.name in self.errors:
            raise self.errors[job.name]
        return b"hd:" + job.source


def test_source_hash() -> None:
    """The hash is SHA-256, as lowercase hex."""
    assert source_hash(b"abc") == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"


def test_state_round_trip(tmp_path: pathlib.Path) -> None:
    """A saved state loads back whole, with no temporary file left; no state loads as empty."""
    state = {"a": "hash1", "b": "hash2"}
    save_state(tmp_path, state)
    assert list(tmp_path.glob("*.tmp")) == []
    assert load_state(tmp_path) == state
    assert load_state(tmp_path / "nonexistent") == {}


@pytest.mark.parametrize("garbage", ["[1, 2]", '{"a": 1}', "{not json"])
def test_state_refuses_garbage(tmp_path: pathlib.Path, garbage: str) -> None:
    """A state that isn't an object of strings, or isn't JSON, is refused."""
    (tmp_path / STATE_FILE).write_text(garbage)
    with pytest.raises(BatchError, match="not a batch state"):
        load_state(tmp_path)


def test_makes_every_job(tmp_path: pathlib.Path) -> None:
    """A first run makes every job and records each source's hash."""
    jobs = [job(tmp_path, "a"), job(tmp_path, "b"), job(tmp_path, "c")]
    maker = Maker()
    report = run(jobs, maker, tmp_path)

    assert report.made == ("a", "b", "c")
    assert report.skipped == ()
    assert report.failed == ()
    assert report.remaining == 0
    for j in jobs:
        assert j.output.read_bytes() == b"hd:classic"
    assert load_state(tmp_path) == dict.fromkeys(("a", "b", "c"), source_hash(b"classic"))
    assert not (tmp_path / ERRORS_FILE).exists()


def test_resume_skips_done_jobs(tmp_path: pathlib.Path) -> None:
    """A run cut short by its limit is finished by the next run, which skips what is done."""
    jobs = [job(tmp_path, "a"), job(tmp_path, "b"), job(tmp_path, "c")]
    first = run(jobs, Maker(), tmp_path, limit=2)
    assert first.made == ("a", "b")
    assert first.remaining == 1

    maker2 = Maker()
    report = run(jobs, maker2, tmp_path)

    assert report.made == ("c",)
    assert report.skipped == ("a", "b")
    assert report.remaining == 0
    assert maker2.calls == ["c"]


def test_changed_source_is_made_again(tmp_path: pathlib.Path) -> None:
    """A job whose source changed is made again."""
    j = job(tmp_path, "a")
    maker = Maker()
    run([j], maker, tmp_path)

    j_new = Job("a", b"new", j.output)
    run([j_new], maker, tmp_path)

    assert j_new.output.read_bytes() == b"hd:new"
    assert load_state(tmp_path)["a"] == source_hash(b"new")


def test_missing_sheet_is_made_again(tmp_path: pathlib.Path) -> None:
    """A job whose sheet is gone is made again, and only that job."""
    jobs = [job(tmp_path, "a"), job(tmp_path, "b")]
    run(jobs, Maker(), tmp_path)

    jobs[0].output.unlink()
    maker = Maker()
    report = run(jobs, maker, tmp_path)

    assert maker.calls == ["a"]
    assert report.skipped == ("b",)
    assert jobs[0].output.read_bytes() == b"hd:classic"


@pytest.mark.parametrize("error", [ValueError("bad frame"), OSError("disk"), UpscaleError("gpu")])
def test_failure_goes_on(tmp_path: pathlib.Path, error: Exception) -> None:
    """A job that fails is reported and left out of the state, and the batch goes on."""
    jobs = [job(tmp_path, "a"), job(tmp_path, "b"), job(tmp_path, "c")]
    maker = Maker(errors={"b": error})
    report = run(jobs, maker, tmp_path)

    assert report.made == ("a", "c")
    assert report.failed == (("b", str(error)),)
    assert not job(tmp_path, "b").output.exists()
    assert load_state(tmp_path) == dict.fromkeys(("a", "c"), source_hash(b"classic"))
    assert (tmp_path / ERRORS_FILE).read_text() == f"b: {error}\n"


def test_failure_removes_a_stale_sheet(tmp_path: pathlib.Path) -> None:
    """A job that fails loses its old sheet, so its file stays classic."""
    j = job(tmp_path, "b")
    maker = Maker()
    run([j], maker, tmp_path)

    j_new = Job("b", b"new", j.output)
    maker_fail = Maker(errors={"b": ValueError("fail")})
    run([j_new], maker_fail, tmp_path)

    assert not j_new.output.exists()
    assert "b" not in load_state(tmp_path)


def test_other_errors_propagate(tmp_path: pathlib.Path) -> None:
    """An error the batch doesn't expect isn't swallowed."""
    j = job(tmp_path, "a")
    maker = Maker(errors={"a": KeyError("missing")})
    with pytest.raises(KeyError):
        run([j], maker, tmp_path)


def test_errors_file_cleared(tmp_path: pathlib.Path) -> None:
    """A run without failures removes the last run's error report."""
    j = job(tmp_path, "a")
    maker_fail = Maker(errors={"a": ValueError("fail")})
    run([j], maker_fail, tmp_path)
    assert (tmp_path / ERRORS_FILE).exists()

    maker_ok = Maker()
    run([j], maker_ok, tmp_path)
    assert not (tmp_path / ERRORS_FILE).exists()


def test_progress_log(tmp_path: pathlib.Path) -> None:
    """Each run logs a line per job and a summary, after the earlier runs' lines."""
    j_a = job(tmp_path, "a")
    j_b = job(tmp_path, "b")
    maker = Maker(errors={"b": ValueError("x")})
    run([j_a, j_b], maker, tmp_path)
    run([j_a, j_b], maker, tmp_path)

    log = (tmp_path / LOG_FILE).read_text()
    expected = (
        "[1/2] made a\n"
        "[2/2] failed b: x\n"
        "run: 1 made, 0 skipped, 1 failed, 0 remaining\n"
        "[1/2] skipped a\n"
        "[2/2] failed b: x\n"
        "run: 0 made, 1 skipped, 1 failed, 0 remaining\n"
    )
    assert log == expected


@pytest.mark.parametrize(
    ("names", "limit", "error", "message"),
    [
        (["a"], 0, ValueError, "limit 0 is below 1"),
        (["a", "a"], None, BatchError, "job a is listed twice"),
    ],
)
def test_refuses_bad_runs(
    tmp_path: pathlib.Path, names: list[str], limit: int | None, error: type[Exception], message: str
) -> None:
    """A limit below 1 or a name listed twice is refused before any job is made."""
    maker = Maker()
    with pytest.raises(error, match=message):
        run([job(tmp_path, name) for name in names], maker, tmp_path, limit=limit)
    assert maker.calls == []
