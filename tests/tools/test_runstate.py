"""Tests for tools/llm/runstate.py: a delegation's checkpoint and its event log."""

from __future__ import annotations

import json
import os
import pathlib
import sys
from typing import Any

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "llm"))
import runstate


def create_valid_state(
    task_id: str = "t1",
    prompt_hash: str = "h1",
    model: str = "coder",
    **kwargs: Any,
) -> runstate.RunState:
    """A RunState with its required fields, and `kwargs` for the rest."""
    return runstate.RunState(
        task_id=task_id,
        prompt_hash=prompt_hash,
        model=model,
        **kwargs,
    )


def test_save_load_roundtrip(tmp_path: pathlib.Path) -> None:
    """A killed run resumes from its checkpoint only if every field reads back exactly."""
    path = tmp_path / "subdir" / "state.json"
    state = create_valid_state(
        task_id="task-123",
        prompt_hash="hash-abc",
        model="model-x",
        phase="reasoning",
        reasoning="thinking...",
        reasoning_tokens=10,
        notes="some notes",
        notes_tokens=5,
        answer="final answer",
        answer_tokens=20,
        answer_finished=True,
        archive=["part1", "part2"],
        force_answer=True,
        must_compact=False,
        looped=True,
        rounds=5,
        continuations=2,
        compactions=1,
        recoveries=0,
        answer_attempts=1,
        loops=2,
        stalled_compactions=0,
        compute_errors=1,
        empty_segments=0,
        budget_scale=0.5,
        margin_extra=10,
        prompt_tokens=50,
        raw_verified=True,
        effort="high",
        model_key="key-1",
        model_window=4096,
        model_parallel=2,
        model_local=True,
        totals={"prompt": 50, "completion": 20, "reasoning": 10, "answer": 5},
        generated_chars=100,
        counted_tokens=20,
        peak_context=0.75,
        compaction_failures=0,
        failure=None,
        diagnostic="all good",
        problems=["p1", "p2"],
    )

    runstate.save_state(path, state)
    assert path.exists()
    assert not any(path.parent.glob("*.partial"))

    loaded = runstate.load_state(path)
    assert loaded == state
    assert isinstance(loaded, runstate.RunState)


def test_load_state_missing_file(tmp_path: pathlib.Path) -> None:
    """A task that never ran has no checkpoint and starts fresh."""
    assert runstate.load_state(tmp_path / "missing.json") is None


def test_load_state_invalid_json(tmp_path: pathlib.Path) -> None:
    """A checkpoint cut short by a power failure is ignored, not a crash."""
    path = tmp_path / "not_json.txt"
    path.write_text("not json")
    assert runstate.load_state(path) is None


def test_load_state_not_an_object(tmp_path: pathlib.Path) -> None:
    """Only an object can be a checkpoint."""
    path = tmp_path / "list.json"
    path.write_text("[1, 2, 3]")
    assert runstate.load_state(path) is None


def test_load_state_wrong_version(tmp_path: pathlib.Path) -> None:
    """A checkpoint from another version of the runner may mean other things: start fresh."""
    path = tmp_path / "wrong_version.json"
    path.write_text(json.dumps({"version": 999, "task_id": "t", "prompt_hash": "h", "model": "m"}))
    assert runstate.load_state(path) is None


@pytest.mark.parametrize(
    "missing_field",
    ["task_id", "prompt_hash", "model"],
)
def test_load_state_missing_required_fields(tmp_path: pathlib.Path, missing_field: str) -> None:
    """Without its identity a checkpoint can't be matched to its task."""
    data = {"version": runstate.STATE_VERSION, "task_id": "t", "prompt_hash": "h", "model": "m"}
    del data[missing_field]
    path = tmp_path / "missing_field.json"
    path.write_text(json.dumps(data))
    assert runstate.load_state(path) is None


def test_load_state_ignores_unknown_keys(tmp_path: pathlib.Path) -> None:
    """A field added by a later runner doesn't make an older one discard the checkpoint."""
    data = {
        "version": runstate.STATE_VERSION,
        "task_id": "t",
        "prompt_hash": "h",
        "model": "m",
        "unknown_key": "should_be_ignored",
    }
    path = tmp_path / "unknown_keys.json"
    path.write_text(json.dumps(data))
    loaded = runstate.load_state(path)
    assert loaded is not None
    assert loaded.task_id == "t"


def test_save_state_overwrites_existing(tmp_path: pathlib.Path) -> None:
    """Each checkpoint replaces the last, so a resume continues from the latest step."""
    path = tmp_path / "overwrite.json"
    state1 = create_valid_state(task_id="first")
    state2 = create_valid_state(task_id="second")

    runstate.save_state(path, state1)
    runstate.save_state(path, state2)

    loaded = runstate.load_state(path)
    assert loaded is not None
    assert loaded.task_id == "second"


def test_a_checkpoint_reaches_the_disk_before_it_replaces_the_old_one(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """After a power cut, the checkpoint is the old one or the new one, never an empty file."""
    path = tmp_path / "state.json"
    path.write_text("old", encoding="utf-8")
    held_at_each_sync: list[str] = []
    monkeypatch.setattr(runstate, "sync_to_disk", lambda _fd: held_at_each_sync.append(path.read_text()))
    runstate.write_atomically(path, "new")
    # The data is synced while the old checkpoint still stands; the folder, for the rename, after it.
    assert held_at_each_sync == ["old", "new"]
    assert [p.name for p in tmp_path.iterdir()] == ["state.json"]


def test_fsync_is_the_sync_where_there_is_no_full_sync(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Off macOS, fsync is what reaches the disk."""
    synced: list[int] = []
    monkeypatch.setattr(runstate, "_FULL_SYNC", None)
    monkeypatch.setattr(os, "fsync", synced.append)
    with (tmp_path / "file").open("w") as file:
        runstate.sync_to_disk(file.fileno())
        assert synced == [file.fileno()]


def test_chars_per_token_assumes_three_before_counting() -> None:
    """Before the server has counted tokens, estimates assume few characters a token, to come out high."""
    state = create_valid_state(counted_tokens=0, generated_chars=100)
    assert state.chars_per_token() == 3.0

    state = create_valid_state(counted_tokens=10, generated_chars=0)
    assert state.chars_per_token() == 3.0


def test_chars_per_token_normal() -> None:
    """Estimates follow the ratio the server's counts showed."""
    state = create_valid_state(counted_tokens=100, generated_chars=400)
    assert state.chars_per_token() == 4.0


def test_full_reasoning_archive_and_reasoning() -> None:
    """The raw record keeps all the reasoning, with each compaction marked."""
    sep = "\n\n[… compacted into notes here …]\n\n"
    # archive ["a", "b"], reasoning "c" -> "a" + sep + "b" + sep + "c"
    state = create_valid_state(archive=["a", "b"], reasoning="c")
    assert state.full_reasoning() == f"a{sep}b{sep}c"

    # archive [] and reasoning "c" -> "c"
    state = create_valid_state(archive=[], reasoning="c")
    assert state.full_reasoning() == "c"

    # archive ["a"] and reasoning "" -> "a"
    state = create_valid_state(archive=["a"], reasoning="")
    assert state.full_reasoning() == "a"


def test_runstate_totals_defaults() -> None:
    """Token totals start at zero under the keys the summary reports."""
    state = runstate.RunState(task_id="t", prompt_hash="h", model="m")
    expected_totals = {"prompt": 0, "completion": 0, "reasoning": 0, "answer": 0}
    assert state.totals == expected_totals


def test_runstate_totals_independence() -> None:
    """One run's token totals must not leak into another's."""
    state1 = runstate.RunState(task_id="t1", prompt_hash="h1", model="m1")
    state2 = runstate.RunState(task_id="t2", prompt_hash="h2", model="m2")

    state1.totals["prompt"] = 10
    assert state2.totals["prompt"] == 0


def test_event_log_write(tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Each event goes to the log file and, the same line, to stderr for whoever watches the run."""
    path = tmp_path / "events.log"
    log = runstate.EventLog(path, "t1")
    log.write("segment", kind="chat", n=3)

    # Check file content
    lines = path.read_text().splitlines()
    assert len(lines) == 1
    data = json.loads(lines[0])
    assert data["task"] == "t1"
    assert data["event"] == "segment"
    assert data["kind"] == "chat"
    assert data["n"] == 3
    assert "time" in data

    # Check stderr
    captured = capsys.readouterr()
    assert captured.err.strip() == f"[delegate] {lines[0]}"


def test_event_log_multiple_writes(tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Events append, so a resumed run's log keeps the earlier attempt."""
    path = tmp_path / "events.log"
    log = runstate.EventLog(path, "t1")
    log.write("e1")
    log.write("e2")

    lines = path.read_text().splitlines()
    assert len(lines) == 2
    assert json.loads(lines[0])["event"] == "e1"
    assert json.loads(lines[1])["event"] == "e2"

    captured = capsys.readouterr()
    assert "[delegate]" in captured.err


def test_event_log_none_path(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Without a log file, events still reach stderr and nothing is written."""
    monkeypatch.chdir(tmp_path)
    log = runstate.EventLog(None, "t1")
    log.write("event")

    captured = capsys.readouterr()
    assert captured.err.startswith("[delegate] {")
    assert list(tmp_path.iterdir()) == []
