"""What the delegation runner does with replies and servers that aren't as expected."""

from __future__ import annotations

import math
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "llm"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from fake_lmstudio import HTTP_FAULTS, FakeLMStudio, Fault, Model
from runner_support import (
    FAST,
    SHORT,
    SYSTEM,
    USER,
    check_clean,
    events,
    make_runner,
    numbered_code,
    small_window,
)

pytestmark = pytest.mark.usefixtures("this_mac")

CODE = "The train arrives at 19:49.\n\n```python\nprint('19:49')\n```\n"
NO_CODE = "The train arrives at 19:49, as worked out above.\n"


def test_notes_that_come_back_empty_twice_end_the_run(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """A delegation whose compactions keep writing no notes must fail loudly instead of spinning."""
    fake.model = Model(steps=40)
    fake.empty_compactions = {1, 2, 3, 4, 5}

    result = make_runner(fake, tmp_path, small_window(2048)).run()

    assert result.failure == "exhausted"
    assert result.diagnostic.startswith(
        "Compaction failed 2 times, the last because the notes came back empty."
    )
    assert [row["count"] for row in events(tmp_path, "compaction-failed")] == [1, 2]


def test_notes_that_come_back_empty_once_are_retried(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """One empty note is a hiccup of the model, not a dead delegation: it asks again and still finishes."""
    fake.model = Model(steps=40)
    fake.empty_compactions = {1}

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


@pytest.mark.parametrize("status", [408, 429, 500])
def test_one_engine_error_at_the_parity_check_is_asked_again(
    fake: FakeLMStudio, tmp_path: pathlib.Path, status: int
) -> None:
    """A server too busy for the parity check, or failing it once, says nothing about raw prompts: taken for a
    refusal, it would send the whole run over chats, each continuation starting again from notes."""
    fake.parity_errors = [(status, "Invalid request")]

    result = make_runner(fake, tmp_path, SHORT).run()

    assert result.validated
    assert result.recoveries == 1
    assert [r.kind for r in fake.requests].count("parity") == 2
    assert events(tmp_path, "raw-count-failed") == []
    assert fake.streamed("raw-reasoning")
    check_clean(fake, tmp_path)


def test_a_memory_guard_at_the_parity_check_is_waited_out(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """oMLX's memory guard turns a prompt down for the memory another model holds, not for its form: taken for
    a refusal, it would send the whole run over chats, each continuation starting again from notes."""
    fake.parity_errors = [HTTP_FAULTS["memory400"]]
    sleeps: list[float] = []

    result = make_runner(fake, tmp_path, SHORT, sleep=sleeps.append).run()

    assert result.validated
    assert result.recoveries == 1
    assert sleeps == [10]
    assert [r.kind for r in fake.requests].count("parity") == 2
    assert events(tmp_path, "raw-count-failed") == []
    (raw_format,) = events(tmp_path, "raw-format")
    assert raw_format["ok"]
    assert fake.streamed("raw-reasoning")
    check_clean(fake, tmp_path)


@pytest.mark.parametrize(("status", "recoveries"), [(400, 0), (500, 1)])
def test_a_failed_parity_check_runs_the_task_on_chat(
    fake: FakeLMStudio, tmp_path: pathlib.Path, status: int, recoveries: int
) -> None:
    """When the raw rendering's count fails, the delegation still has to run, over chat requests: after a
    refusal, or once an engine error has failed the check twice in a row, since a check sent again each time
    would only use up the recoveries."""
    fake.parity_status = status

    result = make_runner(fake, tmp_path, SHORT).run()

    assert result.validated
    assert result.recoveries == recoveries
    assert [r.kind for r in fake.requests].count("parity") == recoveries + 1
    (failed,) = events(tmp_path, "raw-count-failed")
    assert failed["status"] == status
    (raw_format,) = events(tmp_path, "raw-format")
    assert (raw_format["ok"], raw_format["raw_tokens"]) == (False, 0)
    for request in fake.streamed():
        assert request.kind in ("chat", "compaction", "restart")


def test_a_reply_quoting_a_control_token_goes_on_with_a_stand_in(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """Sent back as written, a control token the model quoted would be read as the token itself: the server
    parses them even inside a message. The fake fails any request that holds one."""
    fake.model = Model(quoted=fake.fmt.end_of_turn)

    result = make_runner(fake, tmp_path, SHORT).run()

    assert result.validated
    assert fake.fmt.end_of_turn in result.reasoning
    raw = fake.streamed("raw-reasoning")
    assert raw, "the run went off raw prompts"
    assert all(fake.fmt.defused(fake.fmt.end_of_turn) in str(r.payload["prompt"]) for r in raw)


def test_reasoning_quoting_a_control_token_is_compacted_with_a_stand_in(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """A compaction sends the reasoning back to the model inside a chat message, where the server would read
    a quoted control token as the token itself."""
    fake.model = Model(quoted=fake.fmt.end_of_turn, steps=200)

    result = make_runner(fake, tmp_path, FAST).run()

    assert result.validated
    assert fake.streamed("compaction")
    check_clean(fake, tmp_path)


def test_an_answer_quoting_a_control_token_goes_on_with_a_stand_in(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """An answer cut at its token limit goes on from a raw prompt that holds it: a control token it quotes
    must go back as a stand-in, and come out of the answer as written."""
    fake.model = Model(quoted="<tool_call>", answer="Call it as <tool_call> shows.\n\n" + numbered_code(30))

    result = make_runner(fake, tmp_path, SHORT).run()

    assert result.validated
    assert fake.streamed("raw-answer")
    assert result.answer.startswith("Call it as <tool_call> shows.")
    check_clean(fake, tmp_path)


def test_notes_quoting_a_control_token_go_back_over_chats_with_a_stand_in(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """On a server without raw prompts, the notes go back in the chats that restart the reasoning and ask for
    the answer again: a control token they quote must be a stand-in there too."""
    fake.parity_status = 500
    fake.model = Model(quoted=fake.fmt.end_of_turn, notes_quote=True, steps=200, answer=NO_CODE)
    fake.answers = [CODE]

    result = make_runner(fake, tmp_path, FAST, expect_code_blocks=1).run()

    assert result.validated
    assert fake.streamed("restart")
    assert fake.streamed("answer-pass-chat")
    check_clean(fake, tmp_path)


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


def test_a_model_loaded_under_a_numbered_name_is_found(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """A model loaded again beside an instance LM Studio hasn't freed is named `<key>:2`; its key finds it."""
    fake.model.instance = f"{fake.model.id}:2"

    result = make_runner(fake, tmp_path, SHORT).run()

    assert result.validated
    (plan,) = events(tmp_path, "plan")
    assert plan["window"] == fake.model.window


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
