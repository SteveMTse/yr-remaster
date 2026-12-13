"""What the delegation runner does with replies and servers that aren't as expected."""

from __future__ import annotations

import math
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "llm"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from fake_lmstudio import FakeLMStudio, Fault, Model
from runner_support import SHORT, SYSTEM, USER, check_clean, events, make_runner, numbered_code, small_window

pytestmark = pytest.mark.usefixtures("this_mac")


def test_notes_that_come_back_empty_twice_end_the_run(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """A delegation whose compactions keep writing no notes must fail loudly instead of spinning."""
    fake.model = Model(steps=40)
    fake.empty_notes = 5

    result = make_runner(fake, tmp_path, small_window(2048)).run()

    assert result.failure == "exhausted"
    assert result.diagnostic.startswith("Compaction failed 2 times: the model wrote no notes.")
    assert [row["count"] for row in events(tmp_path, "compaction-failed")] == [1, 2]


def test_notes_that_come_back_empty_once_are_retried(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """One empty note is a hiccup of the model, not a dead delegation: it asks again and still finishes."""
    fake.model = Model(steps=40)
    fake.empty_notes = 1

    result = make_runner(fake, tmp_path, small_window(2048)).run()

    assert result.validated
    assert result.compactions == 2
    (failed,) = events(tmp_path, "compaction-failed")
    assert (failed["reason"], failed["count"]) == ("the notes came back empty", 1)


def test_an_unknown_finish_reason_is_logged_not_fatal(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """An engine that ends a reply on some other reason must not be read as a cut-off delegation."""
    fake.faults = {1: Fault("odd-finish")}

    result = make_runner(fake, tmp_path, SHORT).run()

    assert result.validated
    (odd,) = events(tmp_path, "finish-unknown")
    assert (odd["kind"], odd["finish"]) == ("chat", "content_filter")


def test_a_delta_that_is_not_an_object_is_skipped(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """A stray non-object delta in a stream must not garble or lose the reasoning of an otherwise good run."""
    fake.faults = {1: Fault("odd-delta")}

    result = make_runner(fake, tmp_path, SHORT).run()

    assert result.validated
    assert result.reasoning == fake.model.reasoning_from(1)


def test_an_uncounted_prompt_is_estimated_and_reported(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """A server that counts nothing leaves the prompt's size unknown: the runner says what it guessed."""
    fake.count_usage = False

    result = make_runner(fake, tmp_path, SHORT).run()

    assert result.validated
    (estimated,) = events(tmp_path, "prompt-estimated")
    # Before the server has counted anything, the runner assumes three characters a token.
    assert estimated["tokens"] == result.prompt_tokens == math.ceil(len(SYSTEM + USER) / 3)


def test_a_refused_parity_check_runs_the_task_on_chat(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """When the raw rendering's count is refused, the delegation still has to run — over chat requests."""
    fake.parity_status = 400

    result = make_runner(fake, tmp_path, SHORT).run()

    assert result.validated
    (raw_format,) = events(tmp_path, "raw-format")
    assert (raw_format["ok"], raw_format["raw_tokens"]) == (False, 0)
    for request in fake.streamed():
        assert request.kind in ("chat", "compaction", "restart")


def test_a_reply_quoting_a_control_token_stays_on_chat(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """A reply holding one of the template's control tokens can't be trusted as raw context again."""
    fake.model = Model(quoted=fake.fmt.end_of_turn)

    result = make_runner(fake, tmp_path, SHORT).run()

    assert result.validated
    assert fake.fmt.end_of_turn in result.reasoning
    unavailable = events(tmp_path, "raw-unavailable")
    assert any(row["reason"] == "the reply holds the template's control tokens" for row in unavailable)
    for request in fake.streamed()[1:]:
        assert request.kind in ("compaction", "restart")


def test_an_answer_past_the_window_is_asked_for_again(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """An engine that overcounts usage must not leave the runner trusting an answer's unread tail."""
    fake.model = Model(answer=numbered_code(30))
    fake.faults = {8: Fault("overcount")}

    result = make_runner(fake, tmp_path, SHORT).run()

    assert result.validated
    (overflow,) = events(tmp_path, "overflow")
    assert overflow["tokens"] == 100
    forced = events(tmp_path, "force-answer")
    assert any(row["reason"] == "the answer ran past the window" for row in forced)
    assert result.answer == fake.model.answer.strip()
    assert result.answer_attempts == 1


def test_a_server_with_no_models_api_assumes_a_window(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """With neither models API answering, a delegation still starts on a window it assumes and records."""
    fake.has_v1 = False
    fake.has_v0 = False

    result = make_runner(fake, tmp_path, SHORT).run()

    assert result.validated
    (plan,) = events(tmp_path, "plan")
    assert (plan["window"], plan["format"]) == (8192, None)


def test_an_unloaded_model_on_the_old_api_is_refused(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """A model listed but not loaded is refused before any request goes out, not in the middle of the run."""
    fake.has_v1 = False
    fake.model.loaded = False

    result = make_runner(fake, tmp_path, SHORT).run()

    assert result.failure == "refused"
    assert "is not loaded" in result.diagnostic
    assert fake.requests == []


def test_a_long_answer_gets_room_from_compaction(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """A long answer needs room: the runner compacts, then trims and drops the notes, without garbling it."""
    fake.model = Model(steps=12, answer=numbered_code(120))

    result = make_runner(fake, tmp_path, small_window(2048)).run()

    assert result.validated
    assert result.answer == fake.model.answer.strip()
    assert result.compactions == 1
    (trimmed,) = events(tmp_path, "notes-trimmed")
    (dropped,) = events(tmp_path, "notes-dropped")
    assert trimmed["reason"] == dropped["reason"] == "the answer needs the room"
    steps = [(row["event"], row.get("kind")) for row in events(tmp_path)]
    assert steps.index(("segment-start", "answer")) < steps.index(("compaction", None))
    check_clean(fake, tmp_path)
