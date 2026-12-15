"""Tests for tools/llm/continuation.py against a fake LM Studio (fake_lmstudio.py).

The fake rejects any prompt that doesn't continue its reply exactly, any request that could run past the
window and any request to a model that isn't loaded, and records each as a violation: every test that runs a
task also checks there were none.
"""

from __future__ import annotations

import dataclasses
import itertools
import json
import pathlib
import re
import sys
import typing
from dataclasses import dataclass

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "llm"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import answers
import budget
import compaction
import continuation
import formats
import host
import recovery
import runstate
from fake_lmstudio import LOOP_PARAGRAPH, FakeLMStudio, Fault, Model, free_port, last_step, tokens
from runner_support import (
    FAST,
    IDLE_TIMEOUT,
    SHORT,
    USER,
    Killed,
    check_clean,
    events,
    kill_after,
    make_runner,
    numbered_code,
    small_window,
)

pytestmark = pytest.mark.usefixtures("this_mac")

LLAMA = {
    "engine": "llama.cpp",
    "architecture": "qwen4exp",
    "parallel": 1,
    "options": ("off", "on"),
    "default": "on",
}


@dataclass
class Circling(Model):
    """A model that keeps reasoning without getting anywhere: it never finishes a step, nor repeats itself."""

    def reasoning_from(self, first: int) -> str:
        del first  # It never gets anywhere, so it never resumes anywhere else.
        return "".join(
            f"Case {n}: the platform and the timetable differ by {n} minutes.\n\n" for n in range(400)
        )


def step_numbers(text: str) -> list[int]:
    return [int(n) for n in re.findall(r"Step (\d+):", text)]


# ---------------------------------------------------------------------- one request


def test_a_reply_that_fits_takes_one_request(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """The common case must stay one streamed request, with no parity check or compaction.

    Before it, the compaction request and the prompt are each counted once.
    """
    result = make_runner(fake, tmp_path).run()
    assert result.validated
    assert result.answer == fake.model.answer.strip()
    assert result.reasoning == fake.model.reasoning_from(1)
    assert (result.rounds, result.continuations, result.compactions) == (1, 0, 0)
    assert [r.kind for r in fake.requests] == ["count", "count", "chat"]
    check_clean(fake, tmp_path)


def test_the_highest_reasoning_option_is_sent(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """Delegations run at the model's highest effort, and compaction runs with reasoning off."""
    fake.model = Model(steps=40)
    make_runner(fake, tmp_path, continuation.Limits(first_token_timeout=5, context_limit=2048)).run()
    efforts = {r.kind: r.payload.get("reasoning_effort") for r in fake.requests if r.kind != "parity"}
    assert efforts["chat"] == "xhigh"
    assert efforts["compaction"] == "none"
    check_clean(fake, tmp_path)


def test_a_model_default_effort_is_left_to_the_server(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """Sending an off/on model a value it lacks makes LM Studio fall back silently; its default is "on"."""
    fake.model = Model(options=("off", "on"), default="on")
    result = make_runner(fake, tmp_path).run()
    assert result.effort == "on"
    assert "reasoning_effort" not in fake.streamed("chat")[0].payload


# ---------------------------------------------------------------------- continuation


def test_cut_reasoning_resumes_from_the_exact_token(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """A reply cut by its token budget continues where it stopped, without restarting or losing text."""
    result = make_runner(fake, tmp_path, SHORT).run()
    assert result.validated
    assert result.reasoning == fake.model.reasoning_from(1)
    assert result.answer == fake.model.answer.strip()
    assert result.compactions == 0
    assert result.continuations >= 6
    assert all(r.payload["max_tokens"] <= 100 for r in fake.streamed())
    check_clean(fake, tmp_path)


def taken_up(tmp_path: pathlib.Path, kinds: set[str]) -> int:
    """The requests of these kinds whose replies came back."""
    return sum(1 for row in events(tmp_path, "segment") if row["kind"] in kinds and row["outcome"] == "ok")


def test_a_continuation_sent_again_counts_once(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """A continuation is a request that took the work up: one that failed and was sent again is one."""
    fake.faults = {3: Fault("http500")}
    result = make_runner(fake, tmp_path, SHORT).run()
    assert result.validated
    failed = [row for row in events(tmp_path, "segment") if row["outcome"] != "ok"]
    assert [row["kind"] for row in failed] == ["reasoning"]
    assert result.continuations == taken_up(tmp_path, {"reasoning", "answer"}) >= 6


def test_a_chat_that_starts_again_from_the_notes_is_a_continuation(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """Without raw prompts, a new chat with the notes is how the reasoning goes on."""
    limits = continuation.Limits(first_token_timeout=5, idle_timeout=IDLE_TIMEOUT, max_segment=100, raw=False)
    result = make_runner(fake, tmp_path, limits).run()
    assert result.validated
    assert result.continuations == taken_up(tmp_path, {"restart"}) == len(fake.streamed("restart")) > 0


def test_a_cut_answer_continues_in_the_answer(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """An answer cut mid-way is continued as answer, not asked for again."""
    code = "".join(f"    total += {n}  # minutes of leg {n}\n" for n in range(40))
    fake.model = Model(steps=2, answer=f"The sum of the legs.\n\n```python\ntotal = 0\n{code}```\n")
    result = make_runner(fake, tmp_path, SHORT, expect_code_blocks=1).run()
    assert result.validated
    assert result.answer == fake.model.answer.strip()
    assert len(fake.streamed("raw-answer")) >= 3
    assert result.answer_attempts == 0
    check_clean(fake, tmp_path)


def test_gemma_replies_resume_too(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """Gemma's template has its own markers and trims the messages."""
    fake.model = Model(architecture="gemma4", options=("off", "on"), default="on")
    result = make_runner(fake, tmp_path, SHORT, user="  " + USER + "\n\n").run()
    assert result.validated
    assert result.reasoning == fake.model.reasoning_from(1)
    assert result.continuations >= 6
    check_clean(fake, tmp_path)


def test_hidden_markers_compact_then_ask_for_the_answer(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """llama.cpp hides the reasoning's end in raw text: continued as reasoning, the model started over."""
    fake.model = Model(**LLAMA)  # type: ignore[arg-type]
    result = make_runner(fake, tmp_path, SHORT).run()
    assert result.validated
    assert result.answer == fake.model.answer.strip()
    assert events(tmp_path, "hidden-markers")
    assert len(fake.streamed("answer-pass")) == 1
    segments = events(tmp_path, "segment")
    for before, after in itertools.pairwise(segments):
        if before["kind"] == "reasoning" and before["finish"] == "length":
            assert after["kind"] == "compaction"
    check_clean(fake, tmp_path)


def test_no_completed_step_is_reasoned_twice(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """Compaction must carry the finished work, so the model doesn't redo it."""
    fake.model = Model(steps=40)
    limits = continuation.Limits(first_token_timeout=5, context_limit=2048)
    result = make_runner(fake, tmp_path, limits).run()
    assert result.validated
    numbers = step_numbers(result.reasoning)
    assert numbers == sorted(set(numbers))
    assert numbers[-1] == 40
    check_clean(fake, tmp_path)


# ---------------------------------------------------------------------- compaction


def test_a_small_window_is_never_overrun(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """Reasoning longer than the window is compacted before the window fills, and every request fits."""
    fake.model = Model(steps=40)
    limits = continuation.Limits(first_token_timeout=5, context_limit=2048)
    result = make_runner(fake, tmp_path, limits).run()
    assert result.validated
    assert result.compactions >= 2
    assert result.peak_context <= 1.0
    for request in fake.streamed():
        assert request.prompt_tokens + request.payload["max_tokens"] <= 2048, request.kind
    compactions = events(tmp_path, "compaction")
    assert len(compactions) == result.compactions
    # Each segment is sized for the compaction that follows it: one request takes it whole.
    assert all(event["pieces"] == 1 for event in compactions)
    assert all(event["progressed"] for event in compactions)
    check_clean(fake, tmp_path)


def test_reasoning_that_outgrows_one_compaction_is_compacted_in_pieces(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """A margin widened after the segment was written halves the compaction, each half within the window."""
    fake.model = Model(steps=40)
    fake.faults = {2: Fault("overflow400")}
    limits = continuation.Limits(first_token_timeout=5, context_limit=2048)
    result = make_runner(fake, tmp_path, limits).run()
    assert result.validated
    assert [e["failure"] for e in events(tmp_path, "recovery")] == ["overflow"]
    first, *later = (event["pieces"] for event in events(tmp_path, "compaction"))
    assert first > 1
    assert later
    assert all(pieces == 1 for pieces in later)
    for request in fake.streamed():
        assert request.prompt_tokens + request.payload["max_tokens"] <= 2048, request.kind
    check_clean(fake, tmp_path)


def test_a_model_gone_between_compaction_pieces_is_waited_for(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """Each piece is a request of its own: one sent to a model that left would be lost, or load it anew."""
    fake.model = Model(steps=40)
    fake.faults = {2: Fault("overflow400"), 3: Fault("unload-after")}
    sleeps: list[float] = []

    def sleep(seconds: float) -> None:
        sleeps.append(seconds)
        fake.model.loaded = True

    limits = continuation.Limits(first_token_timeout=5, context_limit=2048)
    assert make_runner(fake, tmp_path, limits, sleep=sleep).run().validated
    assert sleeps == [60]
    assert events(tmp_path, "compaction")[0]["pieces"] > 1
    check_clean(fake, tmp_path)


def test_notes_resume_from_the_next_step(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """The reasoning after a compaction starts where the notes left off, framed as the model's own notes."""
    fake.model = Model(steps=40)
    limits = continuation.Limits(first_token_timeout=5, context_limit=2048)
    make_runner(fake, tmp_path, limits).run()
    resumed = [r for r in fake.streamed("raw-reasoning") if compaction.NOTES_CLOSE in r.payload["prompt"]]
    assert resumed
    for request in resumed:
        prompt = request.payload["prompt"]
        assert compaction.NOTES_OPEN in prompt
        assert prompt.count(compaction.NOTES_CLOSE) == 1


def test_a_loop_is_cut_compacted_and_then_answered(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """A model repeating itself is stopped early; a second loop goes straight to the answer."""
    fake.model = Model(loop_rounds=12)
    result = make_runner(fake, tmp_path).run()
    assert result.validated
    assert result.answer == fake.model.answer.strip()
    looped = [e for e in events(tmp_path, "segment") if e["looped"]]
    assert [e["looped"] for e in looped] == ["reasoning", "reasoning"]
    compaction_users = [r.payload["messages"][1]["content"] for r in fake.streamed("compaction")]
    assert any(compaction.LOOP_NOTE in user for user in compaction_users)
    assert result.reasoning.count(LOOP_PARAGRAPH) == 2
    check_clean(fake, tmp_path)


def test_compaction_that_adds_nothing_twice_goes_to_the_answer(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """Notes that stop growing mean the model is going in circles: ask for the answer."""
    fake.model = Circling()
    limits = continuation.Limits(first_token_timeout=5, context_limit=2048)
    result = make_runner(fake, tmp_path, limits).run()
    assert result.validated
    assert events(tmp_path, "force-answer")
    stalled = [e["progressed"] for e in events(tmp_path, "compaction")]
    assert stalled == [True, False, False]
    assert len(fake.streamed("answer-pass")) == 1
    check_clean(fake, tmp_path)


def test_cut_notes_keep_their_plan_and_say_where_they_were_cut(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """Notes that reach their cap lose the end of their code, which comes last, never the next step."""
    fake.model = Model(steps=30, notes_code_chars=1600)
    result = make_runner(fake, tmp_path, small_window(2048)).run()
    assert result.validated
    assert events(tmp_path, "notes-cut")
    assert "## Open problems and next step" in result.notes
    assert result.notes.endswith(compaction.CUT_NOTE)
    assert answers.fences_balanced(result.notes)
    check_clean(fake, tmp_path)


def test_cut_notes_keep_to_their_cap_with_the_cut_mark(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """Notes cut at their limit get the cut mark on top, so the compaction asks for the cap less the mark:
    over the cap, the notes would leave the reasoning after them less room than it was planned for."""
    fake.model = Model(steps=30, notes_code_chars=1600)
    result = make_runner(fake, tmp_path, small_window(2048)).run()
    assert result.validated
    assert [row["cap"] for row in events(tmp_path, "notes-cut")] == [409]
    assert [r.payload["max_tokens"] for r in fake.streamed("compaction")] == [390]
    assert [row["notes_tokens"] for row in events(tmp_path, "compaction")] == [409]


# ---------------------------------------------------------------------- final answer


def test_reasoning_without_an_answer_is_not_done(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """A reply that ends after its reasoning, with no answer, gets an answer pass."""
    fake.model = Model(first_reply_ends_early=True)
    result = make_runner(fake, tmp_path).run()
    assert result.validated
    assert result.answer == fake.model.answer.strip()
    assert result.answer_attempts == 1
    assert events(tmp_path, "end-without-answer")
    check_clean(fake, tmp_path)


def test_a_reply_that_ends_in_its_reasoning_counts_its_tokens_there(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """LM Studio counted part of such a reply outside its reasoning, though it had no answer. Counted as an
    answer, those tokens went missing from the reasoning, and the answer pass that sent it back was sized for
    fewer tokens than it held, which took it past the window."""
    fake.model = Model(first_reply_ends_early=True)
    fake.faults = {1: Fault("reasoning-count", extra_tokens=-300)}
    result = make_runner(fake, tmp_path).run()
    assert result.validated
    first = events(tmp_path, "segment")[0]
    assert (first["reasoning_tokens"], first["answer_tokens"]) == (first["completion_tokens"], 0)
    check_clean(fake, tmp_path)


def test_a_reply_without_reasoning_counts_its_tokens_in_its_answer(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """Whatever the server says of a reply's reasoning, a reply with none has all its tokens in its answer:
    counted as reasoning, they would leave the answer short, and a request that sent the answer back would be
    sized for fewer tokens than it held."""
    fake.faults = {1: Fault("reasoning-count", extra_tokens=300)}
    result = make_runner(fake, tmp_path, effort="off").run()
    assert result.validated
    (segment,) = events(tmp_path, "segment")
    assert (segment["reasoning_tokens"], segment["answer_tokens"]) == (0, segment["completion_tokens"])


def test_a_reasoning_count_near_the_text_is_taken_as_the_server_gives_it(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """A chat reply with text in both parts has its reasoning counted by the server, which knows the tokens
    the characters' share can only estimate, while the count stays near that share."""
    fake.faults = {1: Fault("reasoning-count", extra_tokens=-20)}
    result = make_runner(fake, tmp_path).run()
    assert result.validated
    first = events(tmp_path, "segment")[0]
    assert first["answer_tokens"] > 0
    assert first["reasoning_tokens"] == first["reported_reasoning"]
    check_clean(fake, tmp_path)


def test_a_reasoning_count_far_below_the_text_is_put_aside(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """LM Studio's oMLX engine counted a fifth of the reasoning of chat replies that had an answer too. Taken
    as given, the rest would pass for answer tokens, and a reasoning sent back would be sized far below what
    it holds: the reply is split by its characters instead, and the server's count is logged beside it."""
    fake.faults = {1: Fault("reasoning-share")}
    result = make_runner(fake, tmp_path).run()
    assert result.validated
    first = events(tmp_path, "segment")[0]
    assert first["answer_tokens"] > 0
    assert first["reasoning_tokens"] >= 4 * first["reported_reasoning"] > 0
    assert first["reasoning_tokens"] + first["answer_tokens"] == first["completion_tokens"]
    check_clean(fake, tmp_path)


def test_an_invalid_answer_is_asked_for_again_hotter(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """An unclosed fence, then a missing block, are retried with rising temperature."""
    fake.model = Model(answer="```python\nprint(1)\n")
    fake.answers = ["Just the time: 19:49.", "```python\nprint('19:49')\n```\n"]
    result = make_runner(fake, tmp_path, expect_code_blocks=1).run()
    assert result.validated
    assert result.answer == "```python\nprint('19:49')\n```"
    assert result.answer_attempts == 2
    temperatures = [r.payload["temperature"] for r in fake.streamed("answer-pass")]
    assert temperatures == pytest.approx([0.2, 0.4])
    problems = [e["problems"] for e in events(tmp_path, "validation")]
    assert problems[0][0].startswith("fences")
    assert problems[1][0].startswith("code-blocks")
    assert problems[2] == []
    # The unclosed answer already ended in a line break: sent again as it was, it would only stop again.
    assert not events(tmp_path, "stopped-in-block")


def test_an_answer_pass_is_told_why_the_last_answer_failed(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """Asked again without the reason, a model tends to write the same answer and fail the same check."""
    fake.model = Model(answer="```python\nprint(1)\n")
    fake.answers = ["Just the time: 19:49.", "```python\nprint('19:49')\n```\n"]
    assert make_runner(fake, tmp_path, expect_code_blocks=1).run().validated
    failed = [e["problems"] for e in events(tmp_path, "validation")][:2]
    assert [e["told"] for e in events(tmp_path, "answer-pass")] == failed
    prompts = [str(r.payload["prompt"]) for r in fake.streamed("answer-pass")]
    for prompt, problems in zip(prompts, failed, strict=True):
        note = compaction.RETRY_NOTE.format(problems="; ".join(problems))
        assert prompt.endswith(note + formats.QWEN4.reasoning_close)


def test_a_chat_answer_pass_is_told_why_the_last_answer_failed(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """A model reached only through chats gets the same reasons, as part of its task."""
    limits = continuation.Limits(first_token_timeout=5, raw=False)
    fake.model = Model(answer="```python\nprint(1)\n")
    fake.answers = ["```python\nprint('19:49')\n```\n"]
    assert make_runner(fake, tmp_path, limits, expect_code_blocks=1).run().validated
    problems = events(tmp_path, "validation")[0]["problems"]
    (request,) = fake.streamed("answer-pass-chat")
    told = compaction.CHAT_RETRY.format(problems="; ".join(problems))
    assert str(request.payload["messages"][1]["content"]).endswith(told + compaction.CHAT_ANSWER_NOW)


def test_notes_given_up_for_an_answer_come_back_for_the_next_pass(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """A pass that starts the answer over has room for the notes again, and needs their code to write it."""
    fake.model = Model(steps=12, answer=numbered_code(120))
    fake.answers = [numbered_code(20) + "\n" + numbered_code(10)]
    assert make_runner(fake, tmp_path, small_window(2048), expect_code_blocks=2).run().validated
    names = [e["event"] for e in events(tmp_path)]
    assert names.index("notes-dropped") < names.index("notes-restored") < names.index("answer-pass")
    (compacted,) = events(tmp_path, "compaction")
    assert events(tmp_path, "notes-restored")[0]["notes_tokens"] == compacted["notes_tokens"]
    (request,) = fake.streamed("answer-pass")
    assert compaction.CODE_HEADING in str(request.payload["prompt"])
    check_clean(fake, tmp_path)


def test_an_answer_that_stops_inside_its_block_goes_on_from_a_line_break(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """The model ends its turn before the closing fence; the answer goes on from a line break."""
    fake.model = Model(block_stops=1)
    result = make_runner(fake, tmp_path, expect_code_blocks=1).run()
    assert result.validated
    assert result.answer == fake.model.answer.strip()
    assert result.answer_attempts == 0
    assert [e["nudges"] for e in events(tmp_path, "stopped-in-block")] == [1]
    [resumed] = fake.streamed("raw-answer")
    assert resumed.payload["prompt"].endswith("print('19:49')\n")
    check_clean(fake, tmp_path)


def test_an_answer_goes_on_from_a_line_break_at_most_twice(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """A third stop inside a block is left to validation, and an answer pass writes the answer again."""
    blocks = "".join(f"```python\nprint({n})\n```\n\n" for n in range(3))
    fake.model = Model(answer=blocks, block_stops=3)
    result = make_runner(fake, tmp_path, expect_code_blocks=3).run()
    assert result.validated
    assert result.answer == blocks.strip()
    nudges = [e["nudges"] for e in events(tmp_path, "stopped-in-block")]
    assert nudges == list(range(1, continuation.MAX_STOP_NUDGES + 1))
    assert result.answer_attempts == 1
    assert events(tmp_path, "validation")[0]["problems"][0].startswith("fences")
    check_clean(fake, tmp_path)


def test_an_answer_that_stops_inside_its_block_without_raw_prompts_is_asked_for_again(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """Without raw prompts the answer can't go on from where it stopped, so it is asked for again."""
    fake.chat_count_offset = 3
    fake.model = Model(block_stops=1)
    result = make_runner(fake, tmp_path, expect_code_blocks=1).run()
    assert result.validated
    assert result.answer == fake.model.answer.strip()
    assert result.answer_attempts == 1
    assert not events(tmp_path, "stopped-in-block")
    assert not fake.streamed("raw-answer")
    check_clean(fake, tmp_path)


def test_expect_regex_must_match(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """A caller's required pattern is part of a valid answer."""
    fake.answers = ["Arrival worked out.\nANSWER: 19:49"]
    pattern = re.compile(r"ANSWER: \d\d:\d\d")
    result = make_runner(fake, tmp_path, expect_regex=(pattern,)).run()
    assert result.validated
    assert result.answer.endswith("ANSWER: 19:49")
    assert result.answer_attempts == 1


def test_a_pattern_too_slow_to_check_keeps_the_answer_for_a_better_one(
    fake: FakeLMStudio, tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A pattern that backtracks without end fails the run, not the answer: a rerun of the same task with a
    pattern that checks in time takes up the kept answer and checks it without the server, which may be gone
    by then."""
    monkeypatch.setattr(answers, "PATTERN_SECONDS", 0.5)
    answer = "".join(f"\n## Heading {n}\n" + "word " * 20 for n in range(7))
    fake.answers = [answer]
    stuck = re.compile(r"[\s\S]*(?:\n## [^\n]+[\s\S]*){8,}")
    result = make_runner(fake, tmp_path, expect_regex=(stuck,)).run()
    assert not result.validated
    assert result.failure == "unchecked"
    assert f"/{stuck.pattern}/" in result.diagnostic
    sent = len(fake.requests)

    mended = re.compile(r"^## Heading 6$", re.MULTILINE)
    gone = f"http://127.0.0.1:{free_port()}"
    result = make_runner(fake, tmp_path, url=gone, expect_regex=(mended,)).run()
    assert result.validated
    assert result.answer.strip() == answer.strip()
    assert len(fake.requests) == sent
    check_clean(fake, tmp_path)


def test_an_empty_answer_ends_in_a_diagnostic(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """Recovery that never yields an answer must say so, never return an empty answer as success."""
    fake.model = Model(answer="")
    result = make_runner(fake, tmp_path).run()
    assert not result.validated
    assert result.failure == "exhausted"
    assert result.answer == ""
    assert result.diagnostic == "3 requests in a row produced no text."
    assert result.answer_attempts == 3
    assert events(tmp_path, "failed")
    assert runstate.load_state(tmp_path / "state.json") is not None


def test_the_request_limit_ends_the_run(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """--max-rounds bounds the requests even when nothing else stops them."""
    fake.model = Model(steps=60, answer="```python\nprint(1)\n")
    fake.answers = ["```python\nprint(2)\n"]
    limits = continuation.Limits(first_token_timeout=5, max_rounds=8, max_segment=40)
    result = make_runner(fake, tmp_path, limits).run()
    assert not result.validated
    assert result.rounds == len(fake.streamed()) == 8
    assert result.diagnostic == (
        "No valid answer within 8 requests (--max-rounds). A rerun with the limit raised goes on from here; "
        "one without starts over. Last problems: fences: a fenced code block opens and never closes."
    )


def test_a_run_that_reached_the_request_limit_goes_on_once_it_is_raised(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """The work of a run stopped by --max-rounds is whole: a rerun with more requests takes it up where it
    stopped, and one with no more starts over, as it would have been stopped in the same place."""
    fake.model = Model(steps=60, answer="```python\nprint(1)\n")
    fake.answers = ["```python\nprint(2)\n"]
    limits = continuation.Limits(first_token_timeout=5, max_rounds=8, max_segment=40)
    assert make_runner(fake, tmp_path, limits).run().failure == "exhausted"

    again = make_runner(fake, tmp_path, limits).run()
    assert (again.failure, again.rounds) == ("exhausted", 8)
    assert [r.kind for r in fake.streamed()].count("chat") == 2
    assert events(tmp_path, "reopen") == []

    fake.answers = [CODE]
    raised = make_runner(fake, tmp_path, dataclasses.replace(limits, max_rounds=10)).run()
    assert raised.validated
    assert raised.answer == CODE.strip()
    assert raised.rounds == 9
    assert [r.kind for r in fake.streamed()].count("chat") == 2
    (reopen,) = events(tmp_path, "reopen")
    assert reopen["after"] == "exhausted"
    check_clean(fake, tmp_path)


def test_a_chat_answer_pass_keeps_its_whole_room_after_engine_errors(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """A chat answer cut short can't be continued, only asked for again: sent with a budget halved for engine
    errors, each pass of a long answer was cut, and the run ended without one."""
    fake.model = Model(first_reply_ends_early=True, answer=numbered_code(400))
    fake.faults = {2: Fault("http500"), 3: Fault("http500")}
    limits = continuation.Limits(first_token_timeout=5, idle_timeout=IDLE_TIMEOUT, raw=False)
    runner = make_runner(fake, tmp_path, limits)

    assert runner.run().validated
    assert runner.state.budget_halvings == 1
    # The room the window leaves it, as in the same run without the errors.
    assert [r.payload["max_tokens"] for r in fake.streamed("answer-pass-chat")] == [7581]
    check_clean(fake, tmp_path)


def test_an_answer_that_outgrows_the_window_drops_the_code_from_its_notes(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """Once the answer is being written it holds the code, so the notes' copy of it makes room first."""
    fake.model = Model(steps=120, notes_code_chars=4000, answer=numbered_code(600))
    result = make_runner(fake, tmp_path).run()
    assert result.validated
    assert result.answer == fake.model.answer.strip()
    assert len(events(tmp_path, "notes-trimmed")) == 1
    assert events(tmp_path, "notes-dropped") == []
    last = str(fake.streamed("raw-answer")[-1].payload["prompt"])
    assert "## Open problems and next step" in last
    assert compaction.CODE_HEADING not in last
    check_clean(fake, tmp_path)


def test_an_answer_that_needs_more_room_drops_the_notes(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """The task still says what is left to write, so the notes go before the answer is given up."""
    fake.model = Model(steps=30, notes_code_chars=1200, answer=numbered_code(120))
    result = make_runner(fake, tmp_path, small_window(2048)).run()
    assert result.validated
    assert result.answer == fake.model.answer.strip()
    made_room = [e["event"] for e in events(tmp_path) if e["event"] in ("notes-trimmed", "notes-dropped")]
    assert made_room == ["notes-trimmed", "notes-dropped"]
    assert compaction.NOTES_OPEN not in str(fake.streamed("raw-answer")[-1].payload["prompt"])
    check_clean(fake, tmp_path)


def test_an_answer_longer_than_the_window_ends_in_a_diagnostic(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """An answer that doesn't fit even without notes can't be finished on this model: say so."""
    fake.model = Model(steps=30, notes_code_chars=1200, answer=numbered_code(400))
    result = make_runner(fake, tmp_path, small_window(2048)).run()
    assert not result.validated
    assert "outgrown the window" in result.diagnostic
    assert len(events(tmp_path, "notes-dropped")) == 1
    check_clean(fake, tmp_path)


# ---------------------------------------------------------------------- recovery


@pytest.mark.parametrize("kind", ["drop", "stall", "error-event"])
def test_a_broken_stream_resumes_from_its_partial_text(
    fake: FakeLMStudio, tmp_path: pathlib.Path, kind: str
) -> None:
    """A dropped, stalled or failed stream keeps what it delivered and continues from there."""
    fake.faults = {2: Fault(kind, after_chars=150)}
    sleeps: list[float] = []
    # An idle timeout below the fake's stall, which the shared limits keep long.
    limits = dataclasses.replace(SHORT, idle_timeout=1.0)
    result = make_runner(fake, tmp_path, limits, sleep=sleeps.append).run()
    assert result.validated
    assert result.reasoning == fake.model.reasoning_from(1)
    assert result.recoveries == 1
    assert sleeps == [10]
    failure = {"drop": "cut", "stall": "stalled", "error-event": "compute"}[kind]
    assert [e["failure"] for e in events(tmp_path, "recovery")] == [failure]
    check_clean(fake, tmp_path)


def test_compute_errors_back_off_and_shrink_requests(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """Repeated engine errors wait longer each time, then halve the requests: GPU memory may be short."""
    fake.faults = {2: Fault("http500"), 3: Fault("http500")}
    sleeps: list[float] = []
    runner = make_runner(fake, tmp_path, SHORT, sleep=sleeps.append)
    result = runner.run()
    assert result.validated
    assert sleeps == [10, 20]
    assert [e["budget_scale"] for e in events(tmp_path, "compute-wait")] == [1.0, 0.5]
    assert fake.streamed()[3].payload["max_tokens"] <= 50
    check_clean(fake, tmp_path)


def test_a_memory_guard_waits_without_touching_the_budget(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """A guard's 400 advises reducing the context length, but another model holds the memory: wait it out."""
    fake.faults = {1: Fault("memory400"), 2: Fault("memory400")}
    sleeps: list[float] = []
    runner = make_runner(fake, tmp_path, SHORT, sleep=sleeps.append)
    result = runner.run()
    assert result.validated
    assert sleeps == [10, 20]
    assert [e["seconds"] for e in events(tmp_path, "memory-wait")] == [10, 20]
    assert not events(tmp_path, "pressure-wait")
    assert result.recoveries == 2
    assert runner.state.budget_scale == 1.0
    assert events(tmp_path, "compute-wait") == []
    check_clean(fake, tmp_path)


def test_a_compaction_between_two_engine_errors_ends_their_row(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """Any request that succeeds ends a row of engine errors, a compaction's too: counted only by replies
    that generate text, two errors with a compaction between them halved every later request."""
    fake.model = Model(first_reply_ends_early=True, answer=numbered_code(400))
    fake.faults = {2: Fault("http500"), 4: Fault("http500")}
    limits = continuation.Limits(first_token_timeout=5, idle_timeout=IDLE_TIMEOUT, raw=False)
    runner = make_runner(fake, tmp_path, limits)

    assert runner.run().validated
    kinds = [r.kind for r in fake.streamed()]
    assert kinds == ["chat", "compaction", "compaction", "answer-pass-chat", "answer-pass-chat"]
    assert [row["seconds"] for row in events(tmp_path, "compute-wait")] == [10, 10]
    assert runner.state.budget_halvings == 0
    check_clean(fake, tmp_path)


def test_an_outage_after_a_compaction_gets_its_own_wait(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """A compaction that succeeds ends an outage as any reply does: the next outage is a recovery of its own,
    with the whole of --max-wait, not what the last one left of it."""
    fake.model = Model(first_reply_ends_early=True, answer=numbered_code(400))
    fake.faults = {n: Fault("http502") for n in (2, 3, 5, 6)}
    sleeps: list[float] = []
    limits = continuation.Limits(first_token_timeout=5, idle_timeout=IDLE_TIMEOUT, raw=False, max_wait=120)

    result = make_runner(fake, tmp_path, limits, sleep=sleeps.append).run()

    assert result.validated
    assert [r.kind for r in fake.streamed()][2:5] == ["compaction", "compaction", "answer-pass-chat"]
    assert sleeps == [60, 60, 60, 60]
    assert result.recoveries == 2
    check_clean(fake, tmp_path)


def test_context_overflow_widens_the_margin_and_compacts(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """An overflow from the server means our count was low: keep more room, and make room by compacting."""
    fake.faults = {3: Fault("overflow400")}
    runner = make_runner(fake, tmp_path, SHORT)
    result = runner.run()
    assert result.validated
    assert [e["failure"] for e in events(tmp_path, "recovery")] == ["overflow"]
    assert runner.state.margin_extra == 256
    assert [r.kind for r in fake.streamed()[2:4]] == ["raw-reasoning", "compaction"]
    assert result.compactions == 1


def test_a_window_overrun_drops_the_untrusted_tail(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """An engine that generated past the window lost context: the text after the window is dropped, and
    the reasoning is condensed from what came before it."""
    fake.faults = {3: Fault("overcount")}
    runner = make_runner(fake, tmp_path, SHORT)
    result = runner.run()
    assert result.validated
    (overflow,) = events(tmp_path, "overflow")
    assert overflow["reasoning_chars_dropped"] > fake.model.step_chars
    assert overflow["answer_chars_dropped"] == 0
    assert runner.state.margin_extra == 8192 // continuation.MAX_MARGIN_DIVISOR
    overrun, after = fake.streamed()[2:4]
    assert (overrun.kind, after.kind) == ("raw-reasoning", "compaction")
    assert last_step(json.dumps(after.payload)) == last_step(json.dumps(overrun.payload))
    assert fake.violations == []


def test_reasoning_that_must_be_condensed_past_the_compaction_limit_goes_to_the_answer(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """Reasoning cut by an overrun is condensed all the same once the compactions are spent, for the answer
    that comes next: the reasoning before the cut is kept, and the run doesn't reason on."""
    fake.faults = {3: Fault("overcount")}
    limits = dataclasses.replace(SHORT, max_compactions=0)

    result = make_runner(fake, tmp_path, limits).run()

    assert result.validated
    (forced,) = events(tmp_path, "force-answer")
    assert forced["reason"] == "the compaction limit is reached"
    assert [r.kind for r in fake.streamed()[3:]] == ["compaction", "answer-pass"]
    assert result.compactions == 1
    assert fake.violations == []


def test_an_overrun_past_the_answer_drops_the_reasoning_tail_too(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """A reply's last tokens are its answer's: an overrun longer than the answer reaches into the reasoning
    before it, which was still going on where the window ended. It is cut there and condensed, and goes on
    to an answer of its own rather than being made to answer from where it was cut."""
    reasoning = fake.model.reasoning_from(1)
    answer_tokens = tokens(reasoning + fake.model.answer) - tokens(reasoning)
    fake.faults = {1: Fault("overrun", extra_tokens=answer_tokens + 25)}
    runner = make_runner(fake, tmp_path)

    result = runner.run()

    assert result.validated
    (overflow,) = events(tmp_path, "overflow")
    assert overflow["answer_chars_dropped"] == len(fake.model.answer)
    assert 0 < overflow["reasoning_chars_dropped"] < fake.model.step_chars
    assert events(tmp_path, "force-answer") == []
    assert events(tmp_path, "end-without-answer") == []
    assert result.answer_attempts == 0
    first, after, then = fake.streamed()[:3]
    assert (first.kind, after.kind, then.kind) == ("chat", "compaction", "raw-reasoning")
    condensed = after.payload["messages"][-1]["content"]
    assert fake.model.step(11) in condensed
    assert fake.model.step(12)[: fake.model.step_chars // 2] in condensed
    assert fake.model.step(12) not in condensed
    # The fault puts the reply past the window by its prompt's count, which is then above ours.
    assert fake.violations == []


def test_an_overrun_that_leaves_the_prompt_too_little_room_keeps_none_of_the_reply(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """The margin an overrun widens may leave a long prompt too little room in the window, which fails the
    run for the same command to take up in a larger one. What the engine wrote past the window is off the
    checkpoint by then, so that the rerun writes it again instead of taking it up."""
    # 4681 tokens: room enough with the margin a run starts with, too little with the widest an overrun gives.
    user = USER + "Note: the timetable is long. " * 635 + "\n"
    # The whole reply lies past the window.
    fake.faults = {1: Fault("overcount")}

    first = make_runner(fake, tmp_path, user=user).run()

    assert first.failure == "outgrown"
    (overflow,) = events(tmp_path, "overflow")
    assert overflow["answer_chars_dropped"] == len(fake.model.answer)
    assert overflow["reasoning_chars_dropped"] > 0
    saved = json.loads((tmp_path / "state.json").read_text())
    kept = {key: saved[key] for key in ("reasoning", "reasoning_tokens", "answer", "answer_tokens")}
    assert kept == {"reasoning": "", "reasoning_tokens": 0, "answer": "", "answer_tokens": 0}
    assert saved["must_compact"] is False

    fake.model.window, fake.faults = 32768, {}
    again = make_runner(fake, tmp_path, user=user).run()

    assert again.validated
    assert [r.kind for r in fake.streamed()] == ["chat", "chat"]
    assert fake.violations == []


def test_reasoning_an_overrun_cut_short_is_condensed_only_where_the_run_goes_on(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """Reasoning left after an overrun is condensed for room only in the window the run goes on in: a run
    whose widened margin outgrows its window is taken up in a larger one, which has room for it as it is."""
    user = USER + "Note: the timetable is long. " * 635 + "\n"
    reply = tokens(fake.model.reasoning_from(1) + fake.model.answer)
    # All but 60 tokens of the reply lie past the window.
    fake.faults = {1: Fault("overrun", extra_tokens=reply - 60)}

    first = make_runner(fake, tmp_path, user=user).run()

    assert first.failure == "outgrown"
    saved = json.loads((tmp_path / "state.json").read_text())
    assert (saved["reasoning_tokens"], saved["must_compact"]) == (60, False)

    fake.model.window, fake.faults = 32768, {}
    sent = len(fake.streamed())
    again = make_runner(fake, tmp_path, user=user).run()

    assert again.validated
    assert fake.streamed()[sent].kind == "raw-reasoning"


def test_a_reply_an_overrun_takes_whole_is_written_again_without_a_compaction(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """An overrun that takes the whole reply leaves no reasoning to condense: the run reasons again from the
    start, with nothing condensed."""
    fake.faults = {1: Fault("overcount")}

    result = make_runner(fake, tmp_path, SHORT).run()

    assert result.validated
    (overflow,) = events(tmp_path, "overflow")
    assert overflow["reasoning_chars_dropped"] > 0
    kinds = [r.kind for r in fake.streamed()]
    assert kinds[:2] == ["chat", "raw-reasoning"]
    assert "compaction" not in kinds


def _reasoning_answer_passes(monkeypatch: pytest.MonkeyPatch) -> None:
    """Make a chat answer pass reason before its answer unless its effort is off, as a model does that has
    no 'off'."""
    chat_reply = FakeLMStudio.chat_reply

    def reasoning_first(self: FakeLMStudio, payload: dict[str, typing.Any]) -> tuple[str, str, str, int]:
        kind, reasoning, answer, prompt_tokens = chat_reply(self, payload)
        if kind == "answer-pass-chat" and self.model.option(payload.get("reasoning_effort")) != "off":
            reasoning = self.model.reasoning_from(10)
        return kind, reasoning, answer, prompt_tokens

    monkeypatch.setattr(FakeLMStudio, "chat_reply", reasoning_first)


def test_an_answer_pass_cut_in_its_reasoning_is_asked_for_again(
    fake: FakeLMStudio, tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A chat answer pass of a model that can't turn its reasoning off reasons toward the answer the run
    asked for: an overrun that reaches into that reasoning has the answer asked for again, rather than the
    reasoning taken up as though no answer had been asked for."""
    _reasoning_answer_passes(monkeypatch)
    # The first answer leaves its code block open, which fails its check.
    fake.model = Model(options=("low", "high"), default="high", answer="```python\nprint(0)\n")
    good = "```python\nprint('19:49')\n```\n"
    fake.answers = [good, good, good]
    # The first answer pass runs past the window by all of its answer and some of its reasoning.
    fake.faults = {3: Fault("overrun", extra_tokens=tokens(good) + 25)}
    limits = continuation.Limits(first_token_timeout=5, idle_timeout=IDLE_TIMEOUT, raw=False)

    result = make_runner(fake, tmp_path, limits).run()

    assert result.validated
    kinds = [r.kind for r in fake.streamed()]
    assert kinds == ["chat", "compaction", "answer-pass-chat", "compaction", "answer-pass-chat"]
    reasons = [event["reason"] for event in events(tmp_path, "force-answer")]
    assert reasons == ["the answer failed validation", "the answer pass's reasoning ran past the window"]
    (overflow,) = events(tmp_path, "overflow")
    assert overflow["reasoning_chars_dropped"] > 0
    assert result.answer_attempts == 2


def test_an_overflow_that_outgrows_the_window_leaves_a_larger_one_nothing_to_condense(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """An overflow the server reports widens the margin, which may leave a long prompt too little room: the
    run fails for the same command to take up in a larger window, which has room for the reasoning as it
    is, so that the rerun goes on with it rather than condensing it first."""
    # 5442 tokens: room enough with the margin a run starts with, too little once the overflow widens it.
    user = USER + "Note: the timetable is long. " * 740 + "\n"
    fake.faults = {2: Fault("overflow400")}

    first = make_runner(fake, tmp_path, SHORT, user=user).run()

    assert first.failure == "outgrown"
    saved = json.loads((tmp_path / "state.json").read_text())
    assert saved["reasoning_tokens"] > 0
    assert saved["must_compact"] is False

    fake.model.window, fake.faults = 32768, {}
    sent = len(fake.streamed())
    again = make_runner(fake, tmp_path, SHORT, user=user).run()

    assert again.validated
    assert fake.streamed()[sent].kind == "raw-reasoning"


def test_a_raw_segment_cut_where_the_markers_hide_is_condensed_in_a_larger_window_too(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """On an engine that hides the markers, a raw segment cut past the window may have closed its reasoning
    unseen, as one stopped at its limit may: the rerun of a run that outgrew its window condenses it before
    it goes on, though the larger window has room for it as it is."""
    fake.model = Model(**LLAMA)  # type: ignore[arg-type]
    # 4681 tokens: room enough with the margin a run starts with, too little with the widest an overrun gives.
    user = USER + "Note: the timetable is long. " * 635 + "\n"
    # The chat, then the first raw segment, which runs 40 tokens past the window.
    fake.faults = {2: Fault("overrun", extra_tokens=40)}

    first = make_runner(fake, tmp_path, SHORT, user=user).run()

    assert first.failure == "outgrown"
    assert fake.streamed()[1].kind == "raw-reasoning"
    saved = json.loads((tmp_path / "state.json").read_text())
    assert saved["reasoning_tokens"] > 0
    assert saved["must_compact"] is True

    fake.model.window, fake.faults = 32768, {}
    sent = len(fake.streamed())
    again = make_runner(fake, tmp_path, SHORT, user=user).run()

    assert again.validated
    assert [r.kind for r in fake.streamed()[sent : sent + 2]] == ["compaction", "raw-reasoning"]


def test_a_model_unloaded_mid_run_is_waited_for(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """No request may load a model by itself; the runner waits until it is loaded again."""
    fake.faults = {1: Fault("unload-after")}
    sleeps: list[float] = []

    def sleep(seconds: float) -> None:
        sleeps.append(seconds)
        fake.model.loaded = len(sleeps) >= 2

    result = make_runner(fake, tmp_path, SHORT, sleep=sleep).run()
    assert result.validated
    assert sleeps == [60, 60]
    assert [e["event"] for e in events(tmp_path) if e["event"].startswith(("model-", "wait-model"))] == [
        "model-gone",
        "wait-model",
        "wait-model",
        "model-back",
        "model-retaken",
    ]
    check_clean(fake, tmp_path)


def test_a_model_back_from_an_outage_has_its_raw_prompt_checked_again(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """Reloaded, a model may have another template, or LM Link may serve it from another Mac: the raw prompt
    that matched before the outage is checked again before it is sent."""
    fake.faults = {2: Fault("unload-after")}

    def sleep(_seconds: float) -> None:
        fake.model.loaded = True

    result = make_runner(fake, tmp_path, SHORT, sleep=sleep).run()

    assert result.validated
    kinds = [r.kind for r in fake.requests if r.kind in ("chat", "parity", "raw-reasoning")]
    assert kinds[:5] == ["chat", "parity", "raw-reasoning", "parity", "raw-reasoning"]
    assert kinds.count("parity") == 2
    check_clean(fake, tmp_path)


def test_a_model_back_where_raw_prompts_are_refused_goes_on_over_chats(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """LM Link may serve a model back from an outage from another Mac, whose engine refuses raw prompts:
    sent the raw prompt it took before, it would fail every request until the recoveries ran out."""
    fake.faults = {2: Fault("unload-after")}

    def sleep(_seconds: float) -> None:
        fake.model.loaded = True
        fake.parity_status = 400

    result = make_runner(fake, tmp_path, SHORT, sleep=sleep).run()

    assert result.validated
    assert result.recoveries == 0
    kinds = [r.kind for r in fake.streamed()]
    assert kinds[:2] == ["chat", "raw-reasoning"]
    assert "raw-reasoning" not in kinds[2:]
    assert fake.streamed("restart")
    check_clean(fake, tmp_path)


def test_a_model_listed_but_not_served_is_polled(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """The model list can't tell when such a model is back; retrying at once spent 25 recoveries in 0.02 s."""
    fake.faults = {2: Fault("not-loaded404"), 3: Fault("not-loaded404")}
    sleeps: list[float] = []
    result = make_runner(fake, tmp_path, SHORT, sleep=sleeps.append).run()
    assert result.validated
    assert sleeps == [60, 60]
    assert result.recoveries == 1
    check_clean(fake, tmp_path)


def test_a_gateway_error_waits_for_the_linked_mac(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """A Mac behind LM Link that sleeps or loses power is waited for; its 502s are no engine failure."""
    fake.faults = {2: Fault("http502"), 3: Fault("http502")}
    sleeps: list[float] = []
    runner = make_runner(fake, tmp_path, SHORT, sleep=sleeps.append)
    assert runner.run().validated
    assert sleeps == [60, 60]
    assert [e["failure"] for e in events(tmp_path, "recovery")] == ["gateway", "gateway"]
    assert events(tmp_path, "compute-wait") == []
    assert all(r.payload["max_tokens"] <= 100 for r in fake.streamed())
    assert runner.state.budget_scale == 1.0
    check_clean(fake, tmp_path)


def test_an_outage_longer_than_the_request_limit_is_waited_out(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """The polls of an outage count toward --max-wait, not --max-rounds: counted as requests, an outage of
    40 minutes failed the run as spent, which the same command doesn't resume."""
    fake.faults = {n: Fault("http502") for n in range(2, 52)}
    sleeps: list[float] = []
    limits = continuation.Limits(first_token_timeout=5, max_segment=100, max_rounds=40)
    result = make_runner(fake, tmp_path, limits, sleep=sleeps.append).run()
    assert result.validated
    assert sleeps == [60] * 50
    assert result.recoveries == 1
    assert result.rounds == len(fake.streamed()) - 50
    assert events(tmp_path, "force-answer") == []
    check_clean(fake, tmp_path)


def test_a_model_outage_is_bounded_by_max_wait(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """However long the outage, polling stops at --max-wait with a diagnostic, and counts as one recovery."""
    fake.faults = {n: Fault("http502") for n in range(2, 60)}
    sleeps: list[float] = []
    limits = continuation.Limits(first_token_timeout=5, max_segment=100, max_wait=180)
    result = make_runner(fake, tmp_path, limits, sleep=sleeps.append).run()
    assert result.failure == "unreachable"
    assert "within 180 s (--max-wait)" in result.diagnostic
    assert sleeps == [60, 60, 60]
    assert result.recoveries == 1


def test_a_model_that_stays_gone_ends_the_run(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """Waiting for a model is bounded by --max-wait."""
    fake.faults = {1: Fault("unload-after")}
    limits = continuation.Limits(first_token_timeout=5, max_segment=100, max_wait=180)
    result = make_runner(fake, tmp_path, limits).run()
    assert not result.validated
    assert result.failure == "unreachable"
    assert "180" in result.diagnostic
    check_clean(fake, tmp_path)


def test_this_macs_model_is_reloaded_when_allowed(
    fake: FakeLMStudio, tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With --allow-reload, a model on this Mac is reloaded with the window and slots it had."""
    calls: list[tuple[object, ...]] = []

    def reload_model(*args: object) -> host.Outcome:
        calls.append(args)
        fake.model.loaded = True
        return host.Outcome(ok=True, detail="loaded")

    monkeypatch.setattr(host, "models_on_this_mac", lambda: {"coder"})
    monkeypatch.setattr(host, "reload_model", reload_model)
    fake.faults = {1: Fault("unload-after")}
    limits = continuation.Limits(first_token_timeout=5, max_segment=100, allow_reload=True)
    result = make_runner(fake, tmp_path, limits).run()
    assert result.validated
    assert calls == [("coder", "coder", 8192, 4)]
    check_clean(fake, tmp_path)


def test_a_model_on_another_mac_is_never_reloaded(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """Models on the linked Macs are not ours to load: wait for them instead."""
    fake.faults = {1: Fault("unload-after")}

    def sleep(_seconds: float) -> None:
        fake.model.loaded = True

    limits = continuation.Limits(first_token_timeout=5, max_segment=100, allow_reload=True)
    result = make_runner(fake, tmp_path, limits, sleep=sleep).run()
    assert result.validated
    assert not events(tmp_path, "reload")


def test_a_changed_window_is_taken_up(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """A model loaded again with another window gets requests sized for the new window."""
    fake.model = Model(steps=40)
    fake.faults = {1: Fault("unload-after")}

    def sleep(_seconds: float) -> None:
        fake.model.loaded, fake.model.window = True, 4096

    result = make_runner(fake, tmp_path, SHORT, sleep=sleep).run()
    assert result.validated
    assert events(tmp_path, "window-changed")[0]["new"] == 4096
    for request in fake.streamed()[1:]:
        assert request.prompt_tokens + request.payload["max_tokens"] <= 4096
    check_clean(fake, tmp_path)


def test_memory_pressure_holds_requests_to_this_mac(
    fake: FakeLMStudio, tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Critical memory pressure on this Mac delays the next request instead of adding to it."""
    pressure = iter([4, 4, 1])
    monkeypatch.setattr(host, "models_on_this_mac", lambda: {"coder"})
    monkeypatch.setattr(host, "memory_pressure", lambda: next(pressure, 1))
    sleeps: list[float] = []
    result = make_runner(fake, tmp_path, sleep=sleeps.append).run()
    assert result.validated
    assert sleeps == [30, 30]
    assert [(e["seconds"], e["waited"]) for e in events(tmp_path, "pressure-wait")] == [(30, 0), (30, 30)]
    assert not events(tmp_path, "memory-wait")


def test_an_unreachable_server_is_retried_then_reported(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """A server that stays down ends the run with a diagnostic after the configured retries."""
    sleeps: list[float] = []
    limits = continuation.Limits(retries=3)
    result = make_runner(
        fake, tmp_path, limits, url=f"http://127.0.0.1:{free_port()}", sleep=sleeps.append
    ).run()
    assert not result.validated
    assert result.failure == "unreachable"
    assert sleeps == [10, 20, 40]
    assert "didn't come back" in result.diagnostic


def test_a_server_that_comes_back_is_used(tmp_path: pathlib.Path) -> None:
    """After a power cut the server returns on the same port; the run carries on."""
    # Another process could take the port before start() binds it, but only within milliseconds. Holding it
    # bound meanwhile doesn't work: macOS drops connections to a port nobody listens on, so they time out
    # after seconds instead of being refused.
    port = free_port()
    fake = FakeLMStudio()

    def sleep(_seconds: float) -> None:
        if not fake.url:
            fake.start(port)

    try:
        result = make_runner(fake, tmp_path, url=f"http://127.0.0.1:{port}", sleep=sleep).run()
    finally:
        fake.stop()
    assert result.validated
    assert events(tmp_path, "server-back")


# ---------------------------------------------------------------------- refusals


def test_a_model_that_is_not_loaded_is_refused_without_loading_it(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """A request to an unloaded model would load it with default settings: refuse instead."""
    fake.model.loaded = False
    result = make_runner(fake, tmp_path).run()
    assert result.failure == "refused"
    assert "is not loaded" in result.diagnostic
    assert fake.requests == []


def test_an_unknown_model_is_refused(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """A model id that LM Studio doesn't have is named in the diagnostic."""
    result = make_runner(fake, tmp_path, model="other").run()
    assert result.failure == "refused"
    assert "has no model 'other'" in result.diagnostic


def test_a_prompt_larger_than_the_window_is_refused(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """A prompt that doesn't fit at all can't be helped by retrying."""
    result = make_runner(fake, tmp_path, user="x" * 40000).run()
    assert result.failure == "refused"
    assert fake.streamed() == []


def test_a_prompt_that_leaves_no_room_to_answer_is_refused(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """A prompt that fits but leaves no room for notes and an answer is refused before generating."""
    result = make_runner(fake, tmp_path, user="x" * 28000).run()
    assert result.failure == "refused"
    assert "Split the task" in result.diagnostic
    assert fake.streamed() == []


@pytest.mark.parametrize("raw", [True, False])
def test_a_long_task_keeps_a_whole_segment_between_compactions(
    fake: FakeLMStudio, tmp_path: pathlib.Path, raw: bool
) -> None:
    """Notes held under their cap leave every segment room to reason in, however long the run.

    Capped for the answer alone, a task this long once grew notes that left 323 tokens between compactions,
    and the run was made to answer before it had finished reasoning.
    """
    fake.model = Model(steps=160, notes_code_chars=3500)
    # Compactions to spare: the run must stop reasoning because it is done, not because it hit their limit.
    limits = continuation.Limits(
        first_token_timeout=5, idle_timeout=IDLE_TIMEOUT, raw=raw, max_compactions=40
    )

    result = make_runner(fake, tmp_path, limits, user="x" * 18000).run()

    assert result.validated
    assert result.compactions >= 2
    assert not events(tmp_path, "force-answer")
    reasoning_kinds = ("chat", "reasoning", "restart")
    starts = [row for row in events(tmp_path, "segment-start") if row["kind"] in reasoning_kinds]
    assert all(row["max_tokens"] >= budget.MIN_SEGMENT for row in starts), starts


# ---------------------------------------------------------------------- chat-only fallback


def test_a_template_mismatch_falls_back_to_chat_requests(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """When our rendering of the template doesn't match the server's, no raw prompt is sent."""
    fake.chat_count_offset = 3
    result = make_runner(fake, tmp_path, SHORT).run()
    assert result.validated
    assert result.answer == fake.model.answer.strip()
    assert events(tmp_path, "raw-format")[0]["ok"] is False
    assert all(r.path == "/v1/chat/completions" for r in fake.streamed())
    assert fake.streamed("restart")
    check_clean(fake, tmp_path)


def test_chat_only_sends_no_raw_prompt(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """--chat-only works through restarts with notes and a chat answer pass."""
    limits = continuation.Limits(first_token_timeout=5, max_segment=100, raw=False)
    fake.model = Model(steps=6)
    result = make_runner(fake, tmp_path, limits).run()
    assert result.validated
    assert not any(r.path == "/v1/completions" for r in fake.requests)


def test_a_prompt_quoting_control_tokens_is_flagged(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """A quoted control token is parsed as a marker and misread by the model: warn, and send no raw prompt."""
    close = formats.QWEN4.reasoning_close
    result = make_runner(fake, tmp_path, SHORT, user=USER + f"Stop at {close}.\n").run()
    assert result.validated
    assert len(result.warnings) == 1
    assert repr(close) in result.warnings[0]
    assert events(tmp_path, "control-tokens")[0]["token"] == close
    assert all(r.path == "/v1/chat/completions" for r in fake.streamed())


def test_a_kept_answer_checked_again_keeps_the_prompts_warning(
    fake: FakeLMStudio, tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A rerun that checks a kept answer again doesn't ask the server for the model, whose control tokens the
    prompt was checked against: what the first run found is kept with the answer."""
    monkeypatch.setattr(answers, "PATTERN_SECONDS", 0.5)
    close = formats.QWEN4.reasoning_close
    user = USER + f"Stop at {close}.\n"
    answer = "".join(f"\n## Heading {n}\n" + "word " * 20 for n in range(7))
    fake.answers = [answer]
    stuck = re.compile(r"[\s\S]*(?:\n## [^\n]+[\s\S]*){8,}")
    first = make_runner(fake, tmp_path, user=user, expect_regex=(stuck,)).run()
    assert first.failure == "unchecked"

    mended = re.compile(r"^## Heading 6$", re.MULTILINE)
    gone = f"http://127.0.0.1:{free_port()}"
    again = make_runner(fake, tmp_path, url=gone, user=user, expect_regex=(mended,)).run()

    assert again.validated
    assert len(again.warnings) == 1
    assert again.warnings == first.warnings


def test_a_prompt_quoting_a_turns_end_is_refused(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """The model would read the task only up to the token, and stop each time it wrote it: no run can pass."""
    end_of_turn = formats.QWEN4.end_of_turn
    result = make_runner(fake, tmp_path, user=f"Split replies on {end_of_turn}.\n" + USER).run()
    assert result.failure == "refused"
    assert f"quotes {end_of_turn!r}" in result.diagnostic
    assert fake.streamed() == []


def test_a_plain_prompt_has_no_warnings(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """Only a prompt that quotes control tokens is flagged."""
    assert make_runner(fake, tmp_path).run().warnings == ()


def test_a_server_without_v1_models_runs_chat_only(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """Before LM Studio 0.4 only /api/v0/models exists, without engines or options."""
    fake.has_v1 = False
    result = make_runner(fake, tmp_path).run()
    assert result.validated
    assert result.effort is None
    assert events(tmp_path, "raw-unavailable")


# ---------------------------------------------------------------------- checkpoints


def test_a_killed_run_resumes_from_its_checkpoint(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """A power cut mid-stream loses at most the last few events: the run resumes from the checkpoint."""
    with pytest.raises(Killed):
        make_runner(fake, tmp_path, clock=kill_after(40)).run()
    saved = runstate.load_state(tmp_path / "state.json")
    assert saved is not None
    assert saved.phase == "reasoning"
    assert saved.reasoning
    result = make_runner(fake, tmp_path).run()
    assert result.validated
    assert result.reasoning == fake.model.reasoning_from(1)
    assert events(tmp_path, "resume")
    check_clean(fake, tmp_path)


def test_a_resumed_run_checks_its_raw_prompt_again(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """The model may have been reloaded in between, with another template: a raw prompt is checked again."""
    with pytest.raises(Killed):
        make_runner(fake, tmp_path, SHORT, clock=kill_after(200)).run()
    saved = runstate.load_state(tmp_path / "state.json")
    assert saved is not None
    assert saved.raw_verified
    assert make_runner(fake, tmp_path, SHORT).run().validated
    assert [event["ok"] for event in events(tmp_path, "raw-format")] == [True, True]
    check_clean(fake, tmp_path)


def test_fresh_ignores_the_checkpoint(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """--fresh starts over even when a checkpoint exists."""
    with pytest.raises(Killed):
        make_runner(fake, tmp_path, clock=kill_after(40)).run()
    result = make_runner(fake, tmp_path, fresh=True).run()
    assert result.validated
    assert result.rounds == 1
    assert not events(tmp_path, "resume")


def test_a_checkpoint_of_another_task_is_ignored(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """A checkpoint resumes only the chat it came from."""
    with pytest.raises(Killed):
        make_runner(fake, tmp_path, clock=kill_after(40)).run()
    result = make_runner(fake, tmp_path, user=USER + "Also print the date.\n").run()
    assert result.validated
    assert result.rounds == 1
    assert not events(tmp_path, "resume")


def test_a_run_that_lost_its_server_resumes_when_run_again(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """An outage past --max-wait ends the run, but its reasoning is kept for when the task runs again."""
    fake.faults = {n: Fault("http502") for n in range(3, 60)}
    limits = continuation.Limits(
        first_token_timeout=5, idle_timeout=IDLE_TIMEOUT, max_segment=100, max_wait=60
    )
    first = make_runner(fake, tmp_path, limits).run()
    assert first.failure == "unreachable"
    saved = runstate.load_state(tmp_path / "state.json")
    assert saved is not None
    assert (saved.phase, saved.resume_phase) == ("failed", "reasoning")
    kept = saved.reasoning
    assert kept
    fake.faults = {}
    result = make_runner(fake, tmp_path, SHORT).run()
    assert result.validated
    assert result.reasoning.startswith(kept)
    assert result.reasoning == fake.model.reasoning_from(1)
    assert [(e["phase"], e["after"]) for e in events(tmp_path, "reopen")] == [("reasoning", "unreachable")]
    assert result.recoveries == 0
    check_clean(fake, tmp_path)


def test_a_run_that_exhausted_its_answers_starts_again(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """Only an outage reopens a failed run: one that hit a limit would hit it again where it stopped."""
    never = (re.compile("never in the answer"),)
    assert make_runner(fake, tmp_path, SHORT, expect_regex=never).run().failure == "exhausted"
    result = make_runner(fake, tmp_path, SHORT).run()
    assert result.validated
    assert not events(tmp_path, "resume")
    assert not events(tmp_path, "reopen")


def test_a_finished_run_is_not_resumed(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """Running a finished task again starts it again rather than returning the old answer unasked."""
    make_runner(fake, tmp_path).run()
    result = make_runner(fake, tmp_path).run()
    assert result.validated
    assert not events(tmp_path, "resume")


# ---------------------------------------------------------------------- logging


def test_the_event_log_accounts_for_tokens_and_context(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """Every segment logs how it ended, its tokens and the share of the window in use."""
    result = make_runner(fake, tmp_path, SHORT).run()
    plan = events(tmp_path, "plan")[0]
    assert (plan["engine"], plan["window"], plan["effort"], plan["format"]) == (
        "mlx-llm",
        8192,
        "xhigh",
        "qwen4",
    )
    segments = events(tmp_path, "segment")
    assert len(segments) == result.rounds
    for segment in segments:
        assert segment["finish"] in ("stop", "length")
        assert segment["completion_tokens"] > 0
        assert 0 < segment["context_used"] <= 1
    done = events(tmp_path, "done")[0]
    assert done["totals"]["completion"] == sum(s["completion_tokens"] for s in segments)
    assert done["totals"] == result.totals


# ---------------------------------------------------------------------- counts, answer passes, loops

CHAT_ONLY = continuation.Limits(first_token_timeout=5, idle_timeout=IDLE_TIMEOUT, raw=False)
CODE = "The train arrives at 19:49.\n\n```python\nprint('19:49')\n```\n"
NO_CODE = "The train arrives at 19:49, as worked out above.\n"
ROW = "    { stop = 0, platform = 0, minutes = 0, delayed = false },\n"


def timetable(rows: int) -> str:
    return "The timetable:\n\n```lua\nTimetable = {\n" + ROW * rows + "}\n```\n"


def test_the_compaction_is_counted_before_the_prompt(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """Sized from an estimate that fell short, a compaction would run past the window on the MLX engine
    and condense a cut input; counted after the prompt, it would push the prompt out of the server's cache."""
    make_runner(fake, tmp_path, FAST).run()

    first, second = fake.requests[:2]
    assert (first.kind, first.payload["max_tokens"], first.payload["stream"]) == ("count", 1, False)
    assert first.payload["messages"][0]["content"] == compaction.SYSTEM
    assert second.kind == "count"
    (plan,) = events(tmp_path, "plan")
    assert plan["compaction_base"] == first.prompt_tokens


def test_a_server_that_counts_nothing_has_the_compaction_estimated(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """A server that reports no usage must still leave a run its compactions, sized from an estimate."""
    fake.count_usage = False

    result = make_runner(fake, tmp_path, FAST).run()

    assert result.validated
    (estimated,) = events(tmp_path, "compaction-estimated")
    assert estimated["tokens"] == 601
    (plan,) = events(tmp_path, "plan")
    assert plan["compaction_base"] == 601


def test_a_compaction_names_the_files_the_model_keeps(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """Notes that take the task's files for missing send the model looking for them instead of answering."""
    fake.model = Model(steps=30)

    result = make_runner(fake, tmp_path, small_window(2048), files=("rules.yaml",)).run()

    assert result.validated
    note = compaction.FILES_NOTE.format(files="rules.yaml")
    (first, *_) = fake.streamed("compaction")
    assert note in str(first.payload["messages"][1]["content"])
    base_count = fake.requests[0]
    assert base_count.payload["messages"][0]["content"] == compaction.SYSTEM
    assert note in str(base_count.payload["messages"][1]["content"])
    check_clean(fake, tmp_path)


def test_an_answer_pass_that_fails_is_sent_again_as_the_same_pass(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """A request the server failed is no answer the model wrote: counted, it would use up an answer pass
    and send the next one hotter for nothing."""
    fake.model = Model(answer=NO_CODE)
    fake.answers = [CODE]
    fake.faults = {3: Fault("http500")}

    result = make_runner(fake, tmp_path, CHAT_ONLY, expect_code_blocks=1).run()

    assert result.validated
    assert result.answer_attempts == 1
    passes = events(tmp_path, "answer-pass")
    assert [(row["attempt"], row["temperature"]) for row in passes] == [(1, 0.2), (1, 0.2)]
    assert len(fake.streamed("answer-pass-chat")) == 2


def test_answer_pass_temperatures_are_rounded(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """Each pass is 0.2 hotter than the last, and 0.2 + 2 x 0.2 is 0.6000000000000001 in binary floating
    point: the third pass must be sent and logged at 0.6."""
    fake.model = Model(answer=NO_CODE)
    fake.answers = [NO_CODE, NO_CODE, CODE]

    result = make_runner(fake, tmp_path, CHAT_ONLY, expect_code_blocks=1).run()

    assert result.validated
    assert result.answer_attempts == 3
    sent = [request.payload["temperature"] for request in fake.streamed("answer-pass-chat")]
    logged = [row["temperature"] for row in events(tmp_path, "answer-pass")]
    assert sent == logged == [0.2, 0.4, 0.6]


def test_the_retry_note_goes_with_each_continuation_of_the_answer(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """An answer pass cut at its token limit goes on from a raw prompt: without the note there, the rest of
    the answer is written without knowing what the last one failed."""
    fake.model = Model(answer=NO_CODE)
    fake.answers = ["Here it is.\n\n" + numbered_code(30)]

    result = make_runner(fake, tmp_path, SHORT, expect_code_blocks=1).run()

    assert result.validated
    passes, continuations = fake.streamed("answer-pass"), fake.streamed("raw-answer")
    assert (len(passes), len(continuations)) == (1, 3)
    note = compaction.RETRY_NOTE.split("{")[0]
    assert all(note in str(request.payload["prompt"]) for request in passes + continuations)


def test_an_answer_may_repeat_a_row_sixteen_times(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """Code and data repeat rows legitimately: a table of 16 identical rows was once cut after its fifth."""
    fake.model = Model(answer=timetable(16))

    result = make_runner(fake, tmp_path, FAST).run()

    assert result.validated
    assert result.answer_attempts == 0
    assert result.answer == timetable(16).strip()


def test_an_answer_may_end_in_a_row_repeated_sixteen_times(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """Rows at the very end of an answer, with no closing fence after them, once passed the stream's loop
    check and then failed validation's stricter one, until the answer passes ran out."""
    answer = "The timetable rows, as asked:\n" + ROW * 16
    fake.model = Model(answer=answer)

    result = make_runner(fake, tmp_path, FAST).run()

    assert result.validated
    assert result.answer_attempts == 0
    assert result.answer == answer.strip()


def test_an_answer_repeating_itself_is_asked_for_again(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """An answer caught in a loop would run to the window's end: it is cut and asked for again."""
    fake.model = Model(answer=timetable(100))
    fake.answers = [CODE]

    result = make_runner(fake, tmp_path, FAST).run()

    assert result.validated
    (forced,) = events(tmp_path, "force-answer")
    assert forced["reason"] == "the answer looped"
    assert (result.answer, result.answer_attempts) == (CODE.strip(), 1)


def test_the_limits_a_run_goes_on_from_are_the_runners() -> None:
    """A rerun looks up the limit its checkpoint names: a limit renamed in `Limits` alone would let no run
    that reached it go on, without a word."""
    names = {field.name for field in dataclasses.fields(continuation.Limits)}
    assert set(typing.get_args(recovery.LimitName)) <= names


def test_a_last_answer_that_failed_its_check_is_checked_again_once_the_passes_are_raised(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """A run can reach --answer-attempts where the last pass's answer fails its check. Rerun with the limit
    raised, it checks that answer again before it asks the server for anything, then makes the next pass."""
    fake.model = Model(answer="```python\nprint(0)\n")
    fake.answers = ["```python\nprint(1)\n"]
    limits = dataclasses.replace(FAST, answer_attempts=1)
    stopped = make_runner(fake, tmp_path, limits).run()
    assert (stopped.failure, stopped.answer_attempts) == ("exhausted", 1)
    seen = len(events(tmp_path))

    fake.answers = [CODE]
    sent = len(fake.requests)
    raised = make_runner(fake, tmp_path, dataclasses.replace(limits, answer_attempts=2)).run()

    assert raised.validated
    assert (raised.answer, raised.answer_attempts) == (CODE.strip(), 2)
    assert [r.kind for r in fake.requests[sent:]] == ["parity", "answer-pass"]
    rerun = [(row["event"], row.get("ok")) for row in events(tmp_path)[seen:]]
    assert rerun[:3] == [("reopen", None), ("validation", False), ("force-answer", None)]
    assert ("resume", None) in rerun[3:]
    assert rerun[-2:] == [("validation", True), ("done", None)]


def test_an_answer_pass_that_ends_without_an_answer_counts(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """A pass whose reply ended, with or without an answer, is one of --answer-attempts: else a model that
    never answers would be asked for ever."""
    fake.model = Model(answer=NO_CODE)
    fake.answers = [""]
    limits = continuation.Limits(first_token_timeout=5, idle_timeout=IDLE_TIMEOUT, answer_attempts=1)

    result = make_runner(fake, tmp_path, limits, expect_code_blocks=1).run()

    assert result.failure == "exhausted"
    assert result.diagnostic.startswith(
        "No valid answer after 1 answer passes (--answer-attempts). A rerun with the limit raised goes on "
        "from here; one without starts over."
    )

    fake.answers = [CODE]
    raised = dataclasses.replace(limits, answer_attempts=2)
    result = make_runner(fake, tmp_path, raised, expect_code_blocks=1).run()
    assert result.validated
    assert (result.answer, result.answer_attempts) == (CODE.strip(), 2)
    assert [r.kind for r in fake.streamed()].count("chat") == 1
