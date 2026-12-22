"""Tests of the HD art batch: resume, limits, failures, the progress log and the error report."""

from __future__ import annotations

import json
import multiprocessing
import os
import pathlib
import re
import signal
import sys
import time
from collections.abc import Callable
from dataclasses import replace

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "art"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))

import batch
from batch import (
    ERRORS_FILE,
    LOG_FILE,
    REPO_ROOT,
    STATE_FILE,
    BatchError,
    BatchState,
    Job,
    Standing,
    fingerprint,
    forget_failures,
    load_state,
    run,
    save_state,
    standing,
)
from output_paths import OutputPathError
from shp_ts import ShpError
from tmp_ts import TmpError
from upscale import UpscaleError


def job(tmp_path: pathlib.Path, name: str, source: bytes = b"classic") -> Job:
    """A job whose source is tmp_path/src/<name> and whose HD file goes to tmp_path/out/<name>.png."""
    src_dir = tmp_path / "src"
    src_dir.mkdir(exist_ok=True)
    (src_dir / name).write_bytes(source)
    return Job(name, src_dir / name, tmp_path / "out" / f"{name}.png")


class Maker:
    """A make function that records the names it was given and returns b"hd:" + the data,
    raising `errors[name]` for the names listed there."""

    def __init__(self, errors: dict[str, Exception] | None = None) -> None:
        self.calls: list[str] = []
        self.errors = errors or {}

    def __call__(self, job: Job, data: bytes) -> bytes:
        self.calls.append(job.name)
        if job.name in self.errors:
            raise self.errors[job.name]
        return b"hd:" + data


def test_fingerprint() -> None:
    """The fingerprint is the SHA-256 of recipe and source, kept apart, and changes with either."""
    expected = "37379985ab999335bc5fc2812e8bf1cdcbac61308e0024c05eafae735e312b05"
    assert fingerprint("esrgan x2", b"abc") == expected
    assert fingerprint("esrgan x2", b"abc") != fingerprint("esrgan x3", b"abc")
    assert fingerprint("esrgan x2", b"abc") != fingerprint("esrgan x2", b"abd")
    assert fingerprint("ab", b"c") != fingerprint("a", b"bc")


def test_state_round_trip(tmp_path: pathlib.Path) -> None:
    """A saved state loads back whole, with no temporary file left; no state loads as empty."""
    state = BatchState({"a": "h1"}, {"b": ("h2", "bad")}, 2)
    save_state(tmp_path, state)
    assert list(tmp_path.glob("*.tmp")) == []
    assert load_state(tmp_path) == state
    assert load_state(tmp_path / "nonexistent") == BatchState()
    saved = json.loads((tmp_path / STATE_FILE).read_text(encoding="utf-8"))
    assert saved == {"done": {"a": "h1"}, "failed": {"b": ["h2", "bad"]}, "upscaler_failures": 2}


@pytest.mark.parametrize(
    "garbage",
    [
        b"",
        b"{not json",
        b"\xff\xfe\x00",
        b"[1, 2]",
        b'{"a": "hash"}',
        b'{"done": {"a": 1}, "failed": {}, "upscaler_failures": 0}',
        b'{"done": {}, "failed": {"a": "x"}, "upscaler_failures": 0}',
        b'{"done": {}, "failed": {}, "upscaler_failures": "2"}',
    ],
)
def test_state_refuses_garbage(tmp_path: pathlib.Path, garbage: bytes) -> None:
    """A state that isn't an object of strings, isn't JSON or isn't even text is refused."""
    (tmp_path / STATE_FILE).write_bytes(garbage)
    with pytest.raises(BatchError, match="delete it to start the batch over"):
        load_state(tmp_path)


def test_makes_every_job(tmp_path: pathlib.Path) -> None:
    """A first run makes every job and records each source's fingerprint."""
    jobs = [job(tmp_path, "a"), job(tmp_path, "b"), job(tmp_path, "c")]
    maker = Maker()
    report = run(jobs, maker, tmp_path, recipe="r1")

    assert report.made == ("a", "b", "c")
    assert report.skipped == ()
    assert report.failed == ()
    assert report.remaining == 0
    for j in jobs:
        assert j.output.read_bytes() == b"hd:classic"
    fp = fingerprint("r1", b"classic")
    state = load_state(tmp_path)
    assert state.done == {"a": fp, "b": fp, "c": fp}
    assert not (tmp_path / ERRORS_FILE).exists()


def test_resume_skips_done_jobs(tmp_path: pathlib.Path) -> None:
    """A run cut short by its limit is finished by the next run, which skips what is done."""
    jobs = [job(tmp_path, "a"), job(tmp_path, "b"), job(tmp_path, "c")]
    first = run(jobs, Maker(), tmp_path, recipe="r1", limit=2)
    assert first.made == ("a", "b")
    assert first.remaining == 1

    maker2 = Maker()
    report = run(jobs, maker2, tmp_path, recipe="r1")

    assert report.made == ("c",)
    assert report.skipped == ("a", "b")
    assert report.remaining == 0
    assert maker2.calls == ["c"]


def test_recipe_change_makes_all_again(tmp_path: pathlib.Path) -> None:
    """The same jobs with a different recipe are all made again, and their HD files overwritten."""
    jobs = [job(tmp_path, "a"), job(tmp_path, "b")]
    run(jobs, Maker(), tmp_path, recipe="r1")

    maker = Maker()
    report = run(jobs, maker, tmp_path, recipe="r2")

    assert report.made == ("a", "b")
    assert report.skipped == ()
    assert maker.calls == ["a", "b"]


def test_changed_source_is_made_again(tmp_path: pathlib.Path) -> None:
    """A job whose source changed is made again, and only that job."""
    jobs = [job(tmp_path, "a"), job(tmp_path, "b")]
    run(jobs, Maker(), tmp_path, recipe="r1")

    jobs[1].source.write_bytes(b"new")
    maker = Maker()
    report = run(jobs, maker, tmp_path, recipe="r1")

    assert maker.calls == ["b"]
    assert report.skipped == ("a",)
    assert jobs[1].output.read_bytes() == b"hd:new"


def test_a_missing_file_is_made_again(tmp_path: pathlib.Path) -> None:
    """A job whose HD file is gone is made again, and only that job."""
    jobs = [job(tmp_path, "a"), job(tmp_path, "b")]
    run(jobs, Maker(), tmp_path, recipe="r1")

    jobs[0].output.unlink()
    maker = Maker()
    report = run(jobs, maker, tmp_path, recipe="r1")

    assert maker.calls == ["a"]
    assert report.skipped == ("b",)
    assert jobs[0].output.read_bytes() == b"hd:classic"


@pytest.mark.parametrize("error", [ShpError("bad frame"), TmpError("bad tile"), UpscaleError("gpu")])
def test_failure_goes_on(tmp_path: pathlib.Path, error: Exception) -> None:
    """A job that fails is reported and left out of the state, and the batch goes on."""
    jobs = [job(tmp_path, "a"), job(tmp_path, "b"), job(tmp_path, "c")]
    maker = Maker(errors={"b": error})
    report = run(jobs, maker, tmp_path, recipe="r1")

    assert report.made == ("a", "c")
    assert report.failed == (("b", str(error)),)
    assert not job(tmp_path, "b").output.exists()
    state = load_state(tmp_path)
    assert "b" not in state.done
    assert state.failed["b"] == (fingerprint("r1", b"classic"), str(error))
    assert (tmp_path / ERRORS_FILE).read_text() == f"b: {error}\n"


def test_a_jobs_own_recipe_makes_it_alone_again(tmp_path: pathlib.Path) -> None:
    """A job whose own recipe changed is made again, and the others aren't."""
    jobs = [job(tmp_path, "a"), job(tmp_path, "b")]
    run(jobs, Maker(), tmp_path, recipe="r1")

    report = run([jobs[0], replace(jobs[1], recipe="other palettes")], Maker(), tmp_path, recipe="r1")

    assert report.made == ("b",)
    assert report.skipped == ("a",)


def test_a_batchs_recipe_counts_beside_the_jobs_own(tmp_path: pathlib.Path) -> None:
    jobs = [replace(job(tmp_path, "a"), recipe="palettes")]
    run(jobs, Maker(), tmp_path, recipe="r1")

    assert run(jobs, Maker(), tmp_path, recipe="r2").made == ("a",)


def test_standing_goes_by_what_the_jobs_would_make_now(tmp_path: pathlib.Path) -> None:
    jobs = [job(tmp_path, name) for name in "abcde"]
    run(jobs[:4], Maker(errors={"d": ShpError("odd")}), tmp_path, recipe="r1")
    jobs[1].output.unlink()
    jobs[2].source.write_bytes(b"another")

    now = standing(jobs, tmp_path, recipe="r1")
    assert [[j.name for j in its] for its in (now.made, now.failed, now.left)] == [
        ["a"],
        ["d"],
        ["b", "c", "e"],
    ]
    assert standing(jobs, tmp_path, recipe="r2") == Standing((), (), tuple(jobs))


def shout(job: Job, data: bytes) -> bytes:
    """A make function that a worker's process can find."""
    if data == b"odd":
        raise ShpError(f"{job.name} is odd")
    if data == b"broken":
        raise UpscaleError("no GPU")
    if data == b"fault":
        raise ZeroDivisionError("a fault of the tools")
    return data.upper()


def test_workers_do_what_one_run_does(tmp_path: pathlib.Path) -> None:
    jobs = [job(tmp_path, name, b"odd" if name == "c" else name.encode()) for name in "abcdefgh"]

    first = run(jobs, shout, tmp_path, recipe="r1", limit=5, workers=3)
    second = run(jobs, shout, tmp_path, recipe="r1", workers=3)

    assert (sorted(first.made), first.failed, first.remaining) == (
        ["a", "b", "d", "e"],
        (("c", "c is odd"),),
        3,
    )
    assert (sorted(second.made), second.skipped) == (["f", "g", "h"], ("a", "b", "d", "e"))
    assert jobs[7].output.read_bytes() == b"H"


@pytest.mark.parametrize(("data", "error"), [(b"broken", BatchError), (b"fault", ZeroDivisionError)])
def test_what_ends_a_run_ends_its_workers(
    tmp_path: pathlib.Path, data: bytes, error: type[Exception]
) -> None:
    jobs = [job(tmp_path, str(number), data) for number in range(20)]

    with pytest.raises(error):
        run(jobs, shout, tmp_path, recipe="r1", workers=2)

    assert multiprocessing.active_children() == []
    for each in jobs:
        each.source.write_bytes(b"mended")
    assert len(run(jobs, shout, tmp_path, recipe="r1", workers=2).made) == 20


def die_of_bee(job: Job, data: bytes) -> bytes:
    if job.name == "bee":
        os.kill(os.getpid(), signal.SIGKILL)
    return data


@pytest.mark.parametrize("writing", [0, 0.5], ids=["at once", "while the run writes a file"])
def test_a_killed_worker_ends_the_run_and_the_files_at_work_are_named(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch, writing: float
) -> None:
    def write(path: pathlib.Path, data: bytes) -> None:
        time.sleep(writing)
        path.write_bytes(data)

    monkeypatch.setattr(batch, "write_bytes_atomically", write)
    (tmp_path / "out").mkdir()
    jobs = [job(tmp_path, name) for name in ("ant", "asp", "bee", *(f"cat{i}" for i in range(9)))]

    with pytest.raises(BatchError, match=r"killed.*bee"):
        run(jobs, die_of_bee, tmp_path, recipe="r1", workers=2)
    assert "run: ended, as a worker was killed" in (tmp_path / LOG_FILE).read_text()


def linger(job: Job, data: bytes) -> bytes:
    (job.source.parent / f"{os.getpid()}.worker").touch()
    time.sleep(40)
    return data


def test_a_killed_run_takes_its_workers_with_it(tmp_path: pathlib.Path) -> None:
    jobs = [job(tmp_path, name) for name in "abc"]
    doomed = multiprocessing.get_context("spawn").Process(
        target=run, args=(jobs, linger, tmp_path), kwargs={"recipe": "r1", "workers": 2}
    )
    doomed.start()
    pids = eventually(lambda: [int(p.stem) for p in tmp_path.rglob("*.worker")], lambda pids: len(pids) == 2)
    doomed.kill()
    doomed.join()

    left = eventually(lambda: [pid for pid in pids if is_alive(pid)], lambda left: not left)
    for pid in left:
        os.kill(pid, signal.SIGKILL)
    assert len(pids) == 2
    assert left == []


def eventually(look: Callable[[], list[int]], enough: Callable[[list[int]], bool]) -> list[int]:
    """What `look` sees once it is enough, or after half a minute."""
    for _ in range(300):
        if enough(look()):
            break
        time.sleep(0.1)
    return look()


def is_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


def test_no_workers_are_refused(tmp_path: pathlib.Path) -> None:
    with pytest.raises(ValueError, match="too few"):
        run([job(tmp_path, "a")], shout, tmp_path, recipe="r1", workers=0)


def test_failure_removes_a_stale_file(tmp_path: pathlib.Path) -> None:
    """A job that fails with a new recipe loses its old HD file, so its art stays classic."""
    jobs = [job(tmp_path, "b")]
    run(jobs, Maker(), tmp_path, recipe="r1")
    run(jobs, Maker(errors={"b": ShpError("fail")}), tmp_path, recipe="r2")

    assert not jobs[0].output.exists()
    assert "b" not in load_state(tmp_path).done


def test_progress_log(tmp_path: pathlib.Path) -> None:
    """Each run logs a line for each job that it tries and a summary, after the earlier runs' lines."""
    j_a = job(tmp_path, "a")
    j_b = job(tmp_path, "b")
    maker = Maker(errors={"b": ShpError("x")})
    run([j_a, j_b], maker, tmp_path, recipe="r1")
    run([j_a, j_b], maker, tmp_path, recipe="r1")

    log = (tmp_path / LOG_FILE).read_text()
    expected = (
        "[1/2] made a\n"
        "[2/2] failed b: x\n"
        "run: 1 made, 0 skipped, 1 failed, 0 remaining\n"
        "run: 0 made, 1 skipped, 1 failed, 0 remaining\n"
    )
    assert log == expected


def test_refuses_bad_runs(tmp_path: pathlib.Path) -> None:
    """A limit below 1, a name listed twice and two jobs that write one file are refused before any job is
    made."""
    a = job(tmp_path, "a")
    maker = Maker()
    with pytest.raises(ValueError, match="limit 0 is below 1"):
        run([a], maker, tmp_path, recipe="r1", limit=0)
    with pytest.raises(BatchError, match="job a is listed twice"):
        run([a, Job("a", a.source, tmp_path / "b.png")], maker, tmp_path, recipe="r1")
    place = re.escape(str(a.output.resolve()).casefold())
    for other in ("out/a.png", "src/../out/a.png", "out/A.PNG"):
        with pytest.raises(BatchError, match=f"two jobs write {place}"):
            run([a, Job("b", a.source, tmp_path / other)], maker, tmp_path, recipe="r1")
    assert maker.calls == []


@pytest.mark.parametrize("output", ["src/a", "out/../src/a", "SRC/A"])
def test_a_job_never_writes_over_a_source(tmp_path: pathlib.Path, output: str) -> None:
    """Neither its own nor another's, however its path is written."""
    (tmp_path / "out").mkdir()
    a, b = job(tmp_path, "a"), job(tmp_path, "b")
    maker = Maker()
    for name, source in (("a", a.source), ("b", b.source)):
        with pytest.raises(BatchError, match=f"job {name} would write over .*, which job a reads"):
            others = [a] if name != "a" else []
            run([*others, Job(name, source, tmp_path / output)], maker, tmp_path, recipe="r1")
    assert maker.calls == []
    assert a.source.read_bytes() == b"classic"


def test_a_job_never_writes_where_git_tracks_files(tmp_path: pathlib.Path) -> None:
    """An HD file is the game's art too."""
    maker = Maker()
    tracked = Job("a", job(tmp_path, "a").source, REPO_ROOT / "mods" / "yr" / "a@2x.shp")
    with pytest.raises(OutputPathError):
        run([tracked], maker, tmp_path, recipe="r1")
    assert maker.calls == []


def test_the_batch_keeps_its_notes_where_tools_may_write(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """They name the game's files, and nothing of ours goes into its folder."""
    monkeypatch.setenv("YR_ORIGINAL_DIR", str(tmp_path / "game"))
    notes = tmp_path / "game" / "notes"
    jobs = [job(tmp_path, "a")]
    maker = Maker()
    for start in (lambda: run(jobs, maker, notes, recipe="r1"), lambda: forget_failures(notes)):
        with pytest.raises(OutputPathError):
            start()
    assert maker.calls == []
    assert not notes.parent.exists()


def test_failure_not_retried_until_it_is_forgotten(tmp_path: pathlib.Path) -> None:
    """A failure isn't tried again with the same recipe and source, unless it is forgotten."""
    j = job(tmp_path, "b")
    maker_fail = Maker(errors={"b": ShpError("bad")})
    run([j], maker_fail, tmp_path, recipe="r1")

    maker_ok = Maker()
    report = run([j], maker_ok, tmp_path, recipe="r1")

    assert report.failed == (("b", "bad"),)
    assert maker_ok.calls == []
    assert (tmp_path / ERRORS_FILE).exists()

    forget_failures(tmp_path)
    assert not (tmp_path / ERRORS_FILE).exists()
    report2 = run([j], maker_ok, tmp_path, recipe="r1")

    assert report2.made == ("b",)
    assert report2.failed == ()
    state = load_state(tmp_path)
    assert "b" in state.done
    assert "b" not in state.failed
    assert not (tmp_path / ERRORS_FILE).exists()


def test_failing_jobs_dont_starve_batch(tmp_path: pathlib.Path) -> None:
    """Failing jobs don't starve the batch: a, b, c always fail, limit 3."""
    jobs = [job(tmp_path, name) for name in "abcdefgh"]
    maker = Maker(errors={"a": ShpError("a"), "b": ShpError("b"), "c": ShpError("c")})

    report1 = run(jobs, maker, tmp_path, recipe="r1", limit=3)
    assert report1.made == ()
    assert report1.failed == (("a", "a"), ("b", "b"), ("c", "c"))
    assert report1.remaining == 5

    report2 = run(jobs, maker, tmp_path, recipe="r1", limit=3)
    assert report2.made == ("d", "e", "f")
    assert report2.failed == (("a", "a"), ("b", "b"), ("c", "c"))
    assert report2.remaining == 2

    report3 = run(jobs, maker, tmp_path, recipe="r1", limit=3)
    assert report3.made == ("g", "h")
    assert report3.failed == (("a", "a"), ("b", "b"), ("c", "c"))
    assert report3.remaining == 0

    report4 = run(jobs, maker, tmp_path, recipe="r1", limit=3)
    assert report4.made == ()
    assert report4.failed == (("a", "a"), ("b", "b"), ("c", "c"))
    assert report4.remaining == 0


def test_forgotten_failures_dont_starve_the_batch_either(tmp_path: pathlib.Path) -> None:
    """Two files that fail every time: once forgotten they are tried once more, and runs of two files get past
    them again."""
    jobs = [job(tmp_path, name) for name in "abcd"]
    maker = Maker(errors=dict.fromkeys("ab", ShpError("bad frame")))
    run(jobs, maker, tmp_path, recipe="r1", limit=2)
    forget_failures(tmp_path)

    run(jobs, maker, tmp_path, recipe="r1", limit=2)
    report = run(jobs, maker, tmp_path, recipe="r1", limit=2)

    assert maker.calls == ["a", "b", "a", "b", "c", "d"]
    assert report.made == ("c", "d")


def test_forgetting_failures_keeps_what_is_done(tmp_path: pathlib.Path) -> None:
    """And there may be nothing to forget, not even a batch."""
    forget_failures(tmp_path / "new")
    assert load_state(tmp_path / "new") == BatchState()

    save_state(tmp_path, BatchState({"a": "h1"}, {"b": ("h2", "bad")}, 3))
    forget_failures(tmp_path)
    assert load_state(tmp_path) == BatchState({"a": "h1"})


@pytest.mark.parametrize("error", [FileNotFoundError("realesrgan-ncnn-vulkan"), ValueError("no such scale")])
def test_an_error_that_every_job_would_meet_ends_the_run(tmp_path: pathlib.Path, error: Exception) -> None:
    """A missing upscaler isn't the file's fault, nor a fault in the tools: no job fails for it, the HD file
    that is there stays, and the next run goes on from there."""
    jobs = [job(tmp_path, name) for name in "abc"]
    run(jobs, Maker(), tmp_path, recipe="r1")

    maker = Maker(errors={"b": error})
    with pytest.raises(type(error), match=str(error)):
        run(jobs, maker, tmp_path, recipe="r2")

    assert jobs[1].output.read_bytes() == b"hd:classic"
    assert load_state(tmp_path).failed == {}
    report = run(jobs, Maker(), tmp_path, recipe="r2")
    assert (report.skipped, report.made) == (("a",), ("b", "c"))


def test_a_broken_upscaler_ends_the_run(tmp_path: pathlib.Path) -> None:
    """It fails on every file, so those behind the first three keep the HD files that they have. A file that
    isn't well formed says nothing of it, either way. Once it works, the three are made with the others."""
    jobs = [job(tmp_path, name) for name in "abcdefg"]
    run(jobs, Maker(), tmp_path, recipe="r1")

    errors: dict[str, Exception] = {name: UpscaleError(f"no GPU for {name}") for name in "bdefg"}
    maker = Maker(errors={**errors, "c": ShpError("bad frame")})
    with pytest.raises(BatchError, match="failed on 3 files in a row, at last with: no GPU for e; try the"):
        run(jobs, maker, tmp_path, recipe="r2")
    assert maker.calls == ["a", "b", "c", "d", "e"]
    assert [j.name for j in jobs if j.output.exists()] == ["a", "f", "g"]
    assert (tmp_path / ERRORS_FILE).read_text().count("no GPU") == 3
    last = (tmp_path / LOG_FILE).read_text().splitlines()[-1]
    assert last.startswith("run: ended, as the upscaler failed on 3 files in a row, at last with: no GPU")

    forget_failures(tmp_path)
    report = run(jobs, Maker(), tmp_path, recipe="r2")
    assert (report.skipped, report.made) == (("a",), ("b", "c", "d", "e", "f", "g"))


@pytest.mark.parametrize("limit", [1, 2, 3])
def test_a_broken_upscaler_ends_a_batch_of_short_chunks(tmp_path: pathlib.Path, limit: int) -> None:
    """Its failures count across the runs, however few files each tries. While it stays broken, each further
    run ends at one more file."""
    jobs = [job(tmp_path, name) for name in "abcdefg"]
    run(jobs, Maker(), tmp_path, recipe="r1")
    broken = Maker(errors=dict.fromkeys("abcdefg", UpscaleError("no GPU")))
    with pytest.raises(BatchError, match="failed on 3 files in a row"):
        for _ in jobs:
            run(jobs, broken, tmp_path, recipe="r2", limit=limit)
    assert [j.name for j in jobs if j.output.exists()] == list("defg")
    with pytest.raises(BatchError, match="failed on 4 files in a row"):
        run(jobs, broken, tmp_path, recipe="r2")
    assert [j.name for j in jobs if j.output.exists()] == list("efg")


def test_files_that_arent_tried_say_nothing_of_the_upscaler(tmp_path: pathlib.Path) -> None:
    """Neither those that an earlier run made nor those that failed in it: three failures in a row end the run
    across them."""
    jobs = [job(tmp_path, name) for name in "abcdefgh"]
    run(jobs, Maker(errors=dict.fromkeys("bd", ShpError("bad frame"))), tmp_path, recipe="r1")
    for made in (j for j in jobs if j.name in "acfh"):
        made.output.unlink()
    maker = Maker(errors=dict.fromkeys("acfh", UpscaleError("no GPU")))
    with pytest.raises(BatchError, match="failed on 3 files in a row"):
        run(jobs, maker, tmp_path, recipe="r1")
    assert maker.calls == ["a", "c", "f"]


def test_a_bad_file_never_ends_the_run(tmp_path: pathlib.Path) -> None:
    """Not even when the upscaler was found broken before: its art is at fault, and the next file tells."""
    jobs = [job(tmp_path, name) for name in "abcdef"]
    with pytest.raises(BatchError):
        run(jobs, Maker(errors=dict.fromkeys("abc", UpscaleError("no GPU"))), tmp_path, recipe="r1")
    report = run(jobs, Maker(errors={"d": ShpError("bad frame")}), tmp_path, recipe="r1")
    assert report.made == ("e", "f")


def test_an_upscaler_that_makes_files_isnt_broken(tmp_path: pathlib.Path) -> None:
    """Files that it can't make lie apart, so however many there are, the run goes on."""
    jobs = [job(tmp_path, name) for name in "abcdefgh"]
    maker = Maker(errors=dict.fromkeys("abdeg", UpscaleError("gpu")))
    report = run(jobs, maker, tmp_path, recipe="r1")
    assert report.made == ("c", "f", "h")
    assert [name for name, _ in report.failed] == list("abdeg")


def test_a_source_that_cant_be_read_ends_the_run(tmp_path: pathlib.Path) -> None:
    """The list of jobs and the files don't belong together."""
    gone = Job("gone", tmp_path / "src" / "gone", tmp_path / "out" / "gone.png")
    with pytest.raises(FileNotFoundError):
        run([job(tmp_path, "a"), gone], Maker(), tmp_path, recipe="r1")
    assert load_state(tmp_path).done.keys() == {"a"}


def test_an_hd_file_that_cant_be_written_ends_the_run(tmp_path: pathlib.Path) -> None:
    """Such as on a full disk, or here under a file."""
    (tmp_path / "file").write_bytes(b"not a folder")
    blocked = Job("z", job(tmp_path, "z").source, tmp_path / "file" / "z.png")
    with pytest.raises(OSError):
        run([blocked], Maker(), tmp_path, recipe="r1")
    assert load_state(tmp_path) == BatchState()


def test_the_list_of_errors_outlives_a_run_that_is_cut_short(tmp_path: pathlib.Path) -> None:
    """It names every listed job that failed when it was last tried, in this run or an earlier one, also one
    that this run didn't reach."""
    jobs = [job(tmp_path, name) for name in "abcd"]
    run(jobs, Maker(errors={"a": ShpError("bad"), "c": ShpError("worse")}), tmp_path, recipe="r1")

    maker = Maker(errors={"a": ShpError("still bad"), "b": KeyError("boom")})
    with pytest.raises(KeyError):
        run(jobs, maker, tmp_path, recipe="r2")
    assert (tmp_path / ERRORS_FILE).read_text() == "a: still bad\nc: worse\n"

    run(jobs[2:], Maker(), tmp_path, recipe="r1")
    assert (tmp_path / ERRORS_FILE).read_text() == "c: worse\n"


def test_a_second_run_stays_out(tmp_path: pathlib.Path) -> None:
    """Two runs at once would each lose what the other noted. The first goes on as if nothing had been, and
    the next one finds the batch free."""
    jobs = [job(tmp_path, "a"), job(tmp_path, "b")]
    refused = []

    def make(job: Job, data: bytes) -> bytes:
        for second in (lambda: run(jobs, Maker(), tmp_path, recipe="r1"), lambda: forget_failures(tmp_path)):
            with pytest.raises(BatchError, match="another run of the batch is at work in"):
                second()
            refused.append(job.name)
        return b"hd:" + data

    assert run(jobs, make, tmp_path, recipe="r1").made == ("a", "b")
    assert refused == ["a", "a", "b", "b"]
    assert run(jobs, Maker(), tmp_path, recipe="r1").skipped == ("a", "b")


def test_a_run_that_ends_in_an_error_lets_the_next_one_in(tmp_path: pathlib.Path) -> None:
    """Also when the error is the one that a lock in use gives."""
    jobs = [job(tmp_path, "a")]
    with pytest.raises(BlockingIOError, match="not the batch's"):
        run(jobs, Maker(errors={"a": BlockingIOError("not the batch's")}), tmp_path, recipe="r1")
    assert run(jobs, Maker(), tmp_path, recipe="r1").made == ("a",)


@pytest.mark.parametrize("before", [{}, {"a": ShpError("bad")}], ids=["made", "failed"])
def test_a_file_never_keeps_what_came_of_the_one_before(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch, before: dict[str, Exception]
) -> None:
    """A run that is cut short once a new recipe's file has its name, but before that is noted, leaves a file
    that nothing is known of. Back with the old recipe, it is made again, also where that failed before."""
    jobs = [job(tmp_path, "a")]
    run(jobs, Maker(before), tmp_path, recipe="r1")

    def write_and_die(path: pathlib.Path, _data: bytes) -> None:
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(b"the new recipe's")
        raise KeyboardInterrupt

    with monkeypatch.context() as patch:
        patch.setattr(batch, "write_bytes_atomically", write_and_die)
        with pytest.raises(KeyboardInterrupt):
            run(jobs, Maker(), tmp_path, recipe="r2")
    assert jobs[0].output.read_bytes() == b"the new recipe's"

    assert run(jobs, Maker(), tmp_path, recipe="r1").made == ("a",)
    assert jobs[0].output.read_bytes() == b"hd:classic"
