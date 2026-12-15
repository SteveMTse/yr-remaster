"""The runner's limits and recoveries: what a delegation does when its model cuts off, refuses or vanishes."""

from __future__ import annotations

import dataclasses
import pathlib
import re
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "llm"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import compaction
import continuation
import host
import lmstudio
import runstate
from fake_lmstudio import LOOP_PARAGRAPH, FakeLMStudio, Fault, Model, Request
from runner_support import (
    FAST,
    IDLE_TIMEOUT,
    SHORT,
    SYSTEM,
    USER,
    Killed,
    check_clean,
    events,
    make_runner,
    numbered_code,
    small_window,
)

pytestmark = pytest.mark.usefixtures("this_mac")


def interrupt(_seconds: float) -> None:
    raise KeyboardInterrupt


def interrupt_mid_wait(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """Run to the wait after an engine error on the second request, and stop there as Ctrl-C does."""
    fake.faults = {2: Fault("http500")}
    with pytest.raises(KeyboardInterrupt):
        make_runner(fake, tmp_path, SHORT, sleep=interrupt).run()


def test_an_interrupt_during_a_wait_saves_the_checkpoint_and_passes_on(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """A run stopped while it waits must leave its reasoning behind, so the next one carries on."""
    interrupt_mid_wait(fake, tmp_path)
    state = runstate.load_state(tmp_path / "state.json")
    assert state is not None
    assert state.phase == "reasoning"
    assert state.recoveries == 1
    assert state.reasoning
    assert fake.model.reasoning_from(1).startswith(state.reasoning)


def test_a_resumed_run_waits_for_its_model_instead_of_refusing_it(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """A delegation resumed after an interruption must not fail on a model that is still loading."""
    interrupt_mid_wait(fake, tmp_path)
    fake.faults = {}
    fake.model.loaded = False

    def load_model(_seconds: float) -> None:
        fake.model.loaded = True

    result = make_runner(fake, tmp_path, SHORT, sleep=load_model).run()
    assert result.validated
    assert result.reasoning == fake.model.reasoning_from(1)
    wanted = ("resume", "model-gone", "wait-model", "model-back")
    names = [row["event"] for row in events(tmp_path)]
    assert [name for name in names if name in wanted] == list(wanted)
    check_clean(fake, tmp_path)


def test_an_effort_the_model_does_not_offer_is_mapped_and_logged(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """An effort the model has no option for must be mapped to one it has, and said so in the log."""
    fake.model = Model(options=("off", "on"), default="on")

    result = make_runner(fake, tmp_path, effort="low").run()

    assert result.validated
    mapped = events(tmp_path, "effort-mapped")
    assert len(mapped) == 1
    row = mapped[0]
    assert row["requested"] == "low"
    assert row["used"] == "on"
    assert row["options"] == ["off", "on"]


def test_reaching_the_compaction_limit_moves_the_run_to_its_answer(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """A model that never stops thinking must still be pushed to an answer once compactions run out: after it
    has reasoned in the room the last one freed, and with what it reasoned since condensed for the answer."""
    fake.model = Model(steps=40)
    limits = continuation.Limits(
        first_token_timeout=5, idle_timeout=IDLE_TIMEOUT, context_limit=2048, max_compactions=1
    )

    result = make_runner(fake, tmp_path, limits).run()

    assert result.validated
    kinds = [row["kind"] for row in events(tmp_path, "segment-start")]
    assert kinds == ["chat", "compaction", "reasoning", "compaction", "answer-pass"]
    reasons = [row["reason"] for row in events(tmp_path, "force-answer")]
    assert reasons == ["the compaction limit is reached"]
    check_clean(fake, tmp_path)


def test_without_compactions_the_model_reasons_before_its_answer(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """--max-compactions 0 forbids compacting to reason on, not reasoning: applied before the first request,
    it sent the model straight to an answer pass with nothing reasoned."""
    fake.model = Model(steps=40)
    limits = continuation.Limits(
        first_token_timeout=5, idle_timeout=IDLE_TIMEOUT, context_limit=2048, max_compactions=0
    )

    result = make_runner(fake, tmp_path, limits).run()

    assert result.validated
    kinds = [row["kind"] for row in events(tmp_path, "segment-start")]
    assert kinds == ["chat", "compaction", "answer-pass"]
    assert [row["reason"] for row in events(tmp_path, "force-answer")] == ["the compaction limit is reached"]
    (chat,) = events(tmp_path, "segment")[:1]
    assert chat["reasoning_tokens"] > 0
    check_clean(fake, tmp_path)


def test_a_chat_answer_cut_by_its_token_limit_is_asked_for_again(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """Without a raw prompt there is nothing to continue from, so the answer pass must ask again."""
    fake.model = Model(
        answer="Here it is.\n\n```python\n" + "".join(f"stops.append({i})\n" for i in range(24)) + "```\n"
    )
    fake.answers = [Model().answer]
    limits = continuation.Limits(first_token_timeout=5, idle_timeout=IDLE_TIMEOUT, max_segment=100, raw=False)

    result = make_runner(fake, tmp_path, limits).run()

    assert result.validated
    reasons = [row["reason"] for row in events(tmp_path, "force-answer")]
    assert reasons == ["an answer can only be continued from a raw prompt"]
    assert result.answer == Model().answer.strip()
    assert result.answer_attempts == 1
    check_clean(fake, tmp_path)


def test_recoveries_are_limited(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """A server that fails every request must end the run instead of retrying for ever."""
    fake.faults = {n: Fault("http500") for n in range(1, 40)}
    limits = continuation.Limits(first_token_timeout=5, idle_timeout=IDLE_TIMEOUT, max_recoveries=2)

    result = make_runner(fake, tmp_path, limits).run()

    assert not result.validated
    assert result.failure == "unstable"
    assert result.diagnostic.startswith(
        "Gave up after 2 recoveries (--max-recoveries); the same command resumes the run."
    )
    assert result.recoveries == 3


def test_a_request_the_server_rejects_as_invalid_ends_the_run_at_once(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """A request the server calls invalid is a bug in our own prompt, not something to retry."""
    fake.faults = {2: Fault("bad400")}

    result = make_runner(fake, tmp_path, SHORT).run()

    assert not result.validated
    assert result.failure == "refused"
    assert "HTTP 400" in result.diagnostic
    assert [row["failure"] for row in events(tmp_path, "recovery")] == ["refused"]
    assert len(fake.streamed()) == 2


def test_a_server_that_stays_away_is_waited_for_and_then_the_run_ends(
    tmp_path: pathlib.Path,
) -> None:
    """A Mac that is asleep or off must be waited for up to --max-wait and then reported."""
    server = FakeLMStudio()
    server.start()
    url = server.url
    waited: list[float] = []

    def wait(seconds: float) -> None:
        waited.append(seconds)
        server.stop()

    try:
        server.model = Model(steps=40)
        server.faults = {2: Fault("drop", after_chars=50)}
        limits = continuation.Limits(
            first_token_timeout=5, idle_timeout=IDLE_TIMEOUT, max_segment=100, max_wait=100
        )

        result = make_runner(server, tmp_path, limits, url=url, sleep=wait).run()

        assert not result.validated
        assert result.failure == "unreachable"
        assert waited == [10.0, 20.0, 40.0]
        assert "didn't come back within 70 s (--retries, --max-wait)" in result.diagnostic
    finally:
        server.stop()


def test_a_run_without_a_checkpoint_file_writes_none(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """A caller that asks for no checkpoint must get a working run and leave nothing behind."""
    calls = 0

    def clock() -> float:
        nonlocal calls
        calls += 1
        return calls * 11.0

    runner = continuation.Runner(
        lmstudio.Server(fake.url),
        continuation.Task(system=SYSTEM, user=USER, task=USER, model="coder"),
        SHORT,
        task_id="t",
        state_path=None,
        events=runstate.EventLog(tmp_path / "events.jsonl", "t"),
        clock=clock,
    )

    result = runner.run()

    assert result.validated
    assert [path.name for path in tmp_path.iterdir()] == ["events.jsonl"]


def test_a_model_without_an_off_option_compacts_at_the_runs_effort(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """A compaction of a model with no "off" option must still run at the effort the delegation asked for."""
    fake.model = Model(steps=40, options=("low", "high"), default="high")

    result = make_runner(fake, tmp_path, small_window(2048), effort="low").run()

    assert result.validated
    assert result.compactions >= 1
    compactions = fake.streamed("compaction")
    assert compactions != []
    assert all(row.payload["reasoning_effort"] == "low" for row in compactions)


def test_a_compaction_that_reasons_counts_only_its_notes(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """A compaction's notes size the segments after it, so they are counted without the reasoning its reply
    may hold, even on a server that reports no count of that reasoning."""
    thought = "".join(
        f"Note {n}: step {n} goes under the hour it reached, with its arrival time.\n\n" for n in (1, 2)
    )
    fake.model = Model(
        steps=30,
        options=("low", "high"),
        default="high",
        compaction_reasoning=thought,
        reports_reasoning=False,
    )

    result = make_runner(fake, tmp_path, small_window(2048)).run()

    assert result.validated
    replies = [row for row in events(tmp_path, "segment") if row["kind"] == "compaction"]
    assert [row["reasoning_tokens"] for row in replies] == [36]
    # What the same notes count with no reasoning before them.
    assert [row["notes_tokens"] for row in events(tmp_path, "compaction")] == [336]


# ---------------------------------------------------------------------- budgets after compute errors


def test_a_halved_budget_comes_back_after_four_requests_that_succeed(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """A budget halved for a passing fault would leave every later segment half as long, and the run with
    twice the requests and compactions."""
    fake.faults = {2: Fault("http500"), 3: Fault("http500")}

    runner = make_runner(fake, tmp_path, SHORT)
    result = runner.run()

    assert result.validated
    assert [r.payload["max_tokens"] for r in fake.streamed()] == [100] * 3 + [50] * 4 + [100] * 4
    restored = [(row["budget_scale"], row["halvings"]) for row in events(tmp_path, "budget-restored")]
    assert restored == [(1.0, 1)]
    assert runner.state.budget_scale == 1.0
    check_clean(fake, tmp_path)


def test_each_halving_doubles_the_requests_before_the_budget_comes_back(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """A server that fails again soon after its budget came back is still struggling: it keeps the smaller
    budget twice as long each time, rather than failing every few requests."""
    fake.model = Model(steps=30)
    fake.faults = {n: Fault("http500") for n in (2, 3, 8, 9)}

    result = make_runner(fake, tmp_path, SHORT).run()

    assert result.validated
    sent = [r.payload["max_tokens"] for r in fake.streamed()]
    assert sent == [100] * 3 + [50] * 4 + [100] * 2 + [50] * 8 + [100] * 9
    restored = [(row["budget_scale"], row["halvings"]) for row in events(tmp_path, "budget-restored")]
    assert restored == [(1.0, 1), (1.0, 2)]
    check_clean(fake, tmp_path)


def test_any_failed_request_starts_the_count_of_successes_again(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """The budget comes back after requests that succeed in a row: a cut stream between them shows a server
    still struggling as much as another compute error would."""
    fake.faults = {2: Fault("http500"), 3: Fault("http500"), 6: Fault("drop")}

    result = make_runner(fake, tmp_path, SHORT).run()

    assert result.validated
    # Two halved requests succeed, the third is cut, and four more must succeed before the budget is whole.
    assert [r.payload["max_tokens"] for r in fake.streamed()][:11] == [100] * 3 + [50] * 7 + [100]
    check_clean(fake, tmp_path)


def test_errors_at_the_smallest_budget_halve_nothing(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """Errors at the smallest budget can't halve it again: counted as halvings, each would double the
    requests the budget needs to come back, and a long outage would keep it small for good."""
    fake.model = Model(steps=60)
    fake.faults = {n: Fault("http500") for n in range(2, 8)}
    limits = continuation.Limits(
        first_token_timeout=5, idle_timeout=IDLE_TIMEOUT, max_segment=100, max_rounds=80
    )

    runner = make_runner(fake, tmp_path, limits)
    result = runner.run()

    assert result.validated
    assert runner.state.budget_halvings == 3
    restored = [(row["budget_scale"], row["halvings"]) for row in events(tmp_path, "budget-restored")]
    assert restored == [(0.25, 3), (0.5, 3), (1.0, 3)]
    check_clean(fake, tmp_path)


def test_a_run_out_of_recoveries_resumes_with_its_budget_whole(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """Recoveries run out on a server that keeps failing, not on the task: the same command takes the run
    up where it stopped, its failures forgotten and its budget whole again."""
    fake.faults = {n: Fault("http500") for n in (1, 2, 3)}
    limits = continuation.Limits(first_token_timeout=5, idle_timeout=IDLE_TIMEOUT, max_recoveries=2)

    stopped = make_runner(fake, tmp_path, limits).run()
    resumed = make_runner(fake, tmp_path, limits).run()

    assert stopped.failure == "unstable"
    assert resumed.validated
    # The failed requests count as recoveries, not as requests: the reopened run has all of its rounds.
    assert (stopped.rounds, resumed.recoveries, resumed.rounds) == (0, 0, 1)
    first, *_, last = fake.streamed()
    assert last.payload["max_tokens"] == first.payload["max_tokens"]
    check_clean(fake, tmp_path)


def test_compactions_that_fail_apart_end_nothing(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """Only failures in a row show that the model can't write the notes: two with a good compaction between
    them are passing faults, and the run goes on."""
    fake.model = Model(steps=40)
    fake.empty_compactions = {1, 3}

    result = make_runner(fake, tmp_path, small_window(2048)).run()

    assert result.validated
    assert result.compactions == 2
    assert [row["count"] for row in events(tmp_path, "compaction-failed")] == [1, 1]
    check_clean(fake, tmp_path)


def test_a_compaction_past_the_window_is_written_again_with_a_wider_margin(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """On the MLX engine a request past the window goes on, dropping the start of its input: notes written
    so have lost what the reasoning began with, so they are thrown away and written again in pieces."""
    fake.model = Model(steps=40)
    fake.faults = {2: Fault("overcount")}

    runner = make_runner(fake, tmp_path, small_window(2048))
    result = runner.run()

    assert result.validated
    (overflow,) = events(tmp_path, "overflow")
    assert (overflow["kind"], overflow["tokens"]) == ("compaction", 336)
    (failed,) = events(tmp_path, "compaction-failed")
    assert failed["reason"] == "the request ran past the window, so the notes lost the start of their input"
    assert runner.state.margin_extra == 256
    assert [r.kind for r in fake.streamed()[1:4]] == ["compaction", "compaction", "compaction"]
    assert events(tmp_path, "compaction")[0]["pieces"] == 2
    assert fake.violations == []


# ---------------------------------------------------------------------- compactions in pieces


def first_step(text: str) -> int:
    """The number N of the first "Step N:" in `text`, or 0 when it holds no numbered step."""
    found = re.search(r"Step (\d+):", text)
    return int(found.group(1)) if found else 0


def new_reasoning(request: Request) -> str:
    """The reasoning a compaction request was sent to condense, as the fake received it."""
    message: str = request.payload["messages"][-1]["content"]
    return message.partition("# NEW REASONING")[2]


def test_a_model_back_with_a_smaller_window_has_its_reasoning_compacted_in_pieces(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """A model LM Studio loads again with a smaller window may hold more reasoning than one compaction can
    take; without pieces the run could never condense it, and never finish."""
    fake.model = Model(steps=1200, window=65536)
    fake.faults = {1: Fault("unload-after")}

    def sleep(_seconds: float) -> None:
        fake.model.loaded, fake.model.window = True, 8192

    result = make_runner(fake, tmp_path, FAST, sleep=sleep).run()
    assert result.validated
    assert [r.kind for r in fake.streamed()] == ["chat"] + ["compaction"] * 13 + ["raw-reasoning"]
    assert events(tmp_path, "compaction")[0]["pieces"] == 13


@pytest.mark.parametrize("remedy", ["window", "requests"])
def test_pieces_that_need_more_requests_than_are_left_keep_the_run(
    fake: FakeLMStudio, tmp_path: pathlib.Path, remedy: str
) -> None:
    """Pieces that use up the requests left would end the run at --max-rounds with no answer and no word of
    why; said up front, the run stops and keeps its reasoning, which the same command takes up once the
    model has its window back, and a rerun with more requests takes up in the window it has now."""
    fake.model = Model(steps=1200, window=65536)
    fake.faults = {1: Fault("unload-after")}

    def sleep(_seconds: float) -> None:
        fake.model.loaded, fake.model.window = True, 2048

    stopped = make_runner(fake, tmp_path, FAST, sleep=sleep).run()
    assert stopped.failure == "outgrown"
    assert stopped.diagnostic == (
        "The reasoning takes 86 compaction requests in the 2048-token window and the answer one more, but "
        "--max-rounds leaves 39. The same command goes on with the run once the model is loaded with a "
        "larger window, and a rerun with --max-rounds raised goes on in this one; or split the task."
    )
    assert [r.kind for r in fake.streamed()] == ["chat"]
    if remedy == "window":
        fake.model.window = 65536
        resumed = make_runner(fake, tmp_path, FAST).run()
    else:
        resumed = make_runner(fake, tmp_path, dataclasses.replace(FAST, max_rounds=200)).run()
    assert resumed.validated
    assert [r.kind for r in fake.streamed()].count("chat") == 1
    check_clean(fake, tmp_path)


@pytest.mark.parametrize(("max_rounds", "stopped"), [(10, True), (11, False)])
def test_pieces_that_leave_no_request_for_the_answer_wait_for_more_requests(
    fake: FakeLMStudio, tmp_path: pathlib.Path, max_rounds: int, stopped: bool
) -> None:
    """In the window the run has always had, only more requests let it go on: said to need a larger window,
    it would fail the same way each time the same command ran it. One request left besides the pieces
    is enough."""
    task = continuation.Task(system=SYSTEM, user=USER, task=USER, model="coder")
    reasoning = fake.model.reasoning_from(1)
    saved = runstate.RunState(
        task_id="t",
        prompt_hash=task.digest(),
        model="coder",
        phase="answer",
        reasoning=reasoning,
        reasoning_tokens=len(reasoning) // 4,
        answer="The train arrives",
        answer_tokens=1200,
        rounds=9,
    )
    runstate.save_state(tmp_path / "state.json", saved)
    limits = dataclasses.replace(small_window(2048), max_rounds=max_rounds)

    result = make_runner(fake, tmp_path, limits).run()

    assert result.validated is not stopped
    if stopped:
        assert result.failure == "exhausted"
        assert result.diagnostic == (
            "The reasoning takes 1 compaction request in the 2048-token window and the answer one more, but "
            "--max-rounds leaves 1. A rerun with the limit raised goes on from here; one without starts over."
        )
        assert fake.streamed() == []
        result = make_runner(fake, tmp_path, dataclasses.replace(limits, max_rounds=11)).run()
        assert result.validated
        assert len(events(tmp_path, "reopen")) == 1
    assert [r.kind for r in fake.streamed()] == ["compaction", "raw-answer"]
    assert result.rounds == 11
    check_clean(fake, tmp_path)


def test_notes_too_large_for_a_smaller_window_keep_the_run_for_a_larger_one(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """Notes written for the larger window may leave no room for any reasoning beside them in the smaller
    one: no piece could ever be condensed, so the run stops and says so, but keeps its work for the model
    to come back with its window."""
    fake.model = Model(steps=2400, window=65536, notes_code_chars=40000)
    fake.faults = {3: Fault("unload-after")}

    def sleep(_seconds: float) -> None:
        fake.model.loaded, fake.model.window = True, 8192

    result = make_runner(fake, tmp_path, FAST, sleep=sleep).run()
    assert result.failure == "outgrown"
    assert result.diagnostic == (
        "The notes can't be compacted in the 8192-token window: at 8192 tokens, over the 1638 it allows "
        "them, they leave no room for the reasoning beside the task. "
        + continuation.RESUME_IN_A_LARGER_WINDOW
    )
    assert [r.kind for r in fake.streamed()] == ["chat", "compaction", "raw-reasoning"]
    sent = len(fake.streamed())
    fake.model.window = 65536
    result = make_runner(fake, tmp_path, FAST, sleep=sleep).run()
    assert result.validated
    assert [r.kind for r in fake.streamed()[sent:]] == ["compaction", "raw-reasoning"]
    check_clean(fake, tmp_path)


def test_a_prompt_too_large_for_a_new_window_keeps_the_run_for_a_larger_one(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """A model back with a window too small for the prompt itself can serve no request of the run, but the
    run has work worth keeping: it stops and says so, and goes on where it stopped once the window is back."""
    fake.model = Model(steps=60, window=8192)
    fake.faults = {2: Fault("unload-after")}

    def sleep(_seconds: float) -> None:
        fake.model.loaded, fake.model.window = True, 4096

    result = make_runner(fake, tmp_path, FAST, user="x" * 18000, sleep=sleep).run()
    assert result.failure == "outgrown"
    assert result.diagnostic == (
        "The prompt (4559 tokens) leaves too little for the answer (1024 tokens), notes (256 at least) and a "
        "segment of reasoning (512 at least) between compactions in the 4096-token window that coder is "
        "loaded with now. " + continuation.RESUME_IN_A_LARGER_WINDOW
    )
    assert [r.kind for r in fake.streamed()] == ["chat", "compaction"]
    sent = len(fake.streamed())
    fake.model.window = 8192
    result = make_runner(fake, tmp_path, FAST, user="x" * 18000, sleep=sleep).run()
    assert result.validated
    assert [r.kind for r in fake.streamed()[sent:]] == ["raw-reasoning"]
    check_clean(fake, tmp_path)


def test_a_chat_run_its_notes_leave_no_room_to_reason_goes_to_its_answer(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """A model reached only through chats, back with a window its notes fill, has no room to reason in: a
    new chat would carry the notes past the window every time, so the run goes to its answer, for which the
    notes give up their code."""
    fake.model = Model(steps=1200, window=65536, notes_code_chars=40000)
    fake.faults = {2: Fault("unload-after")}

    def sleep(_seconds: float) -> None:
        fake.model.loaded, fake.model.window = True, 8192

    result = make_runner(fake, tmp_path, dataclasses.replace(FAST, raw=False), sleep=sleep).run()
    assert result.validated
    assert [r.kind for r in fake.streamed()] == ["chat", "compaction", "answer-pass-chat"]
    (forced,) = events(tmp_path, "force-answer")
    assert forced["reason"] == "no room is left to reason in"
    assert len(events(tmp_path, "notes-trimmed")) == 1
    check_clean(fake, tmp_path)


def test_notes_set_aside_for_an_answer_stay_aside_in_a_window_too_small_for_them(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """Notes that gave up their code for an answer get it back for the next answer pass only if the pass
    keeps its reserve beside them: in a window that has halved since, they would crowd the answer out."""
    fake.model = Model(steps=20, window=4096, notes_code_chars=3000, answer=numbered_code(250))
    fake.answers = [numbered_code(20) + "\n" + numbered_code(10)]
    fake.faults = {4: Fault("unload-after")}

    def sleep(_seconds: float) -> None:
        fake.model.loaded, fake.model.window = True, 2048

    result = make_runner(fake, tmp_path, FAST, expect_code_blocks=2, sleep=sleep).run()
    assert result.validated
    kinds = [r.kind for r in fake.streamed()]
    assert kinds == ["chat", "raw-answer", "compaction", "raw-answer", "answer-pass"]
    assert events(tmp_path, "notes-restored") == []
    prompt = str(fake.streamed("answer-pass")[0].payload["prompt"])
    assert compaction.NOTES_OPEN in prompt
    assert compaction.CODE_HEADING not in prompt
    check_clean(fake, tmp_path)


def test_a_compaction_takes_back_the_notes_set_aside_whole(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """Condensed from what an answer left of the notes, new notes would lose their code, and the notes set
    aside, given back later, would replace them. So a compaction takes those back whole, and where they no
    longer fit a smaller window, the run is kept for a larger one."""
    fake.model = Model(steps=128, window=8192, notes_code_chars=12000, answer=numbered_code(500))
    fake.answers = [numbered_code(20) + "\n" + numbered_code(10)]
    fake.faults = {5: Fault("unload-after")}

    def sleep(_seconds: float) -> None:
        fake.model.loaded, fake.model.window = True, 2048

    result = make_runner(fake, tmp_path, FAST, expect_code_blocks=2, sleep=sleep).run()
    assert result.failure == "outgrown"
    assert result.diagnostic == (
        "The notes can't be compacted in the 2048-token window: at 1638 tokens, over the 409 it allows "
        "them, they leave no room for the reasoning beside the task. "
        + continuation.RESUME_IN_A_LARGER_WINDOW
    )
    (compacted,) = events(tmp_path, "compaction")
    (restored,) = events(tmp_path, "notes-restored")
    assert restored["notes_tokens"] == compacted["notes_tokens"]
    sent = len(fake.streamed())
    fake.model.window = 8192
    result = make_runner(fake, tmp_path, FAST, expect_code_blocks=2, sleep=sleep).run()
    assert result.validated
    assert [r.kind for r in fake.streamed()[sent:]] == ["answer-pass"]
    assert compaction.CODE_HEADING in str(fake.streamed("answer-pass")[0].payload["prompt"])
    check_clean(fake, tmp_path)


def test_notes_from_a_larger_window_go_with_the_first_piece_only(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """Later pieces are merged with the notes the piece before wrote, at most the cap. Sized for the large
    notes instead, every piece would be so small that the pieces would need more requests than are left."""
    fake.model = Model(steps=2400, window=65536, notes_code_chars=20000)
    fake.faults = {3: Fault("unload-after")}

    def sleep(_seconds: float) -> None:
        fake.model.loaded, fake.model.window = True, 8192

    result = make_runner(fake, tmp_path, FAST, sleep=sleep).run()
    assert result.validated
    assert [event["pieces"] for event in events(tmp_path, "compaction")][:2] == [1, 13]


def test_a_new_window_between_pieces_has_the_pieces_left_planned_again(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """The model may come back with a smaller window between two pieces, and the pieces left were sized for
    the old one: they must be planned again, or the next would be sent past the new window."""
    fake.model = Model(steps=1200, window=65536)
    fake.faults = {1: Fault("unload-after"), 3: Fault("unload-after")}
    windows = [8192, 4096]

    def sleep(_seconds: float) -> None:
        if not fake.model.loaded:
            fake.model.loaded, fake.model.window = True, windows.pop(0)

    result = make_runner(fake, tmp_path, FAST, sleep=sleep).run()
    assert result.validated
    replanned = [
        {key: row[key] for key in ("condensed", "left", "window")}
        for row in events(tmp_path, "compaction-replanned")
    ]
    assert replanned == [{"condensed": 2, "left": 11, "window": 4096}]
    # Recorded whole: the two pieces before the new window and the 25 planned for it.
    assert events(tmp_path, "compaction")[0]["pieces"] == 27
    assert events(tmp_path, "compaction-failed") == []
    assert [first_step(new_reasoning(r)) for r in fake.streamed("compaction")[:3]] == [1, 118, 202]


def test_a_wider_margin_between_pieces_has_the_pieces_left_planned_again(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """A piece's request can count more prompt tokens than estimated, which widens the margin, and the pieces
    left were sized for the old one: sent as planned, each would come that much closer to the window's end."""
    fake.model = Model(steps=1200, window=65536)
    fake.faults = {1: Fault("unload-after"), 3: Fault("heavy-prompt", extra_tokens=300)}

    def sleep(_seconds: float) -> None:
        if not fake.model.loaded:
            fake.model.loaded, fake.model.window = True, 8192

    result = make_runner(fake, tmp_path, FAST, sleep=sleep).run()
    assert result.validated
    (undercounted,) = events(tmp_path, "prompt-undercounted")
    replanned = [
        {key: row[key] for key in ("condensed", "left", "window", "margin_extra")}
        for row in events(tmp_path, "compaction-replanned")
    ]
    assert replanned == [
        {"condensed": 2, "left": 11, "window": 8192, "margin_extra": undercounted["margin_extra"]}
    ]
    assert fake.violations == []


@pytest.mark.parametrize(("extra", "widened"), [(198, []), (199, [156])])
def test_the_margin_widens_only_for_a_count_past_the_requests_own_margin(
    fake: FakeLMStudio, tmp_path: pathlib.Path, extra: int, widened: list[int]
) -> None:
    """A server's count of the text sent back a little above ours is what that text's margin is there for:
    widened for it, the margin would take room from every later request for nothing."""
    fake.model = Model(steps=1200, window=65536)
    # The fake counts this piece's request 43 tokens below our count, and the margin of the 4540 tokens it
    # sends back is 155: 198 more tokens put the count at the edge of that margin, and 199 one past it.
    fake.faults = {1: Fault("unload-after"), 3: Fault("heavy-prompt", extra_tokens=extra)}

    def sleep(_seconds: float) -> None:
        if not fake.model.loaded:
            fake.model.loaded, fake.model.window = True, 8192

    result = make_runner(fake, tmp_path, FAST, sleep=sleep).run()
    assert result.validated
    assert [row["margin_extra"] for row in events(tmp_path, "prompt-undercounted")] == widened
    assert fake.violations == []


@pytest.mark.parametrize(("extra", "widened"), [(97, []), (98, [73])])
def test_the_margin_of_a_request_on_the_task_covers_only_what_it_sends_back(
    fake: FakeLMStudio, tmp_path: pathlib.Path, extra: int, widened: list[int]
) -> None:
    """The server counted the task's prompt itself: a margin that took it in too would let a count past what
    the text sent back allows go by, and later requests, sized with as small a margin, would overrun."""
    fake.model = Model(steps=300, window=8192)
    # The fake counts this request, which sends back the 400 tokens of the notes, 25 tokens below our count,
    # and their margin is 72: 97 more tokens put the count at the edge of that margin, and 98 one past it.
    fake.faults = {3: Fault("heavy-prompt", extra_tokens=extra)}
    result = make_runner(fake, tmp_path, user="x" * 8000).run()
    assert result.validated
    assert fake.streamed()[2].kind == "raw-reasoning"
    assert [row["margin_extra"] for row in events(tmp_path, "prompt-undercounted")] == widened
    assert fake.violations == []


def test_memory_pressure_between_pieces_holds_the_next_one(
    fake: FakeLMStudio, tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Each piece is a request like any other: memory pressure on this Mac after one must hold back the next,
    where a check made only before the compaction would let every piece go."""
    fake.model = Model(steps=1200, window=65536)
    fake.faults = {1: Fault("unload-after")}
    monkeypatch.setattr(host, "models_on_this_mac", lambda: {"coder"})
    checked: list[int] = []

    def pressure() -> int:
        landed = len(fake.streamed("compaction"))
        checked.append(landed)
        return host.PRESSURE_CRITICAL if landed == 1 and checked.count(1) == 1 else 1

    monkeypatch.setattr(host, "memory_pressure", pressure)

    def sleep(_seconds: float) -> None:
        if not fake.model.loaded:
            fake.model.loaded, fake.model.window = True, 8192

    result = make_runner(fake, tmp_path, FAST, sleep=sleep).run()
    assert result.validated
    assert [(row["seconds"], row["waited"]) for row in events(tmp_path, "pressure-wait")] == [(30, 0)]
    check_clean(fake, tmp_path)


def test_a_failed_piece_keeps_the_pieces_before_it(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """A piece that fails must leave the pieces before it condensed, or they would be sent again, spending
    their requests twice."""
    fake.model = Model(steps=1200, window=65536)
    fake.faults = {1: Fault("unload-after"), 4: Fault("overcount")}

    def sleep(_seconds: float) -> None:
        if not fake.model.loaded:
            fake.model.loaded, fake.model.window = True, 8192

    result = make_runner(fake, tmp_path, FAST, sleep=sleep).run()
    assert result.validated
    assert [row["reason"] for row in events(tmp_path, "compaction-failed")] == [
        "the request ran past the window, so the notes lost the start of their input"
    ]
    assert [first_step(new_reasoning(r)) for r in fake.streamed("compaction")[:5]] == [1, 118, 202, 202, 292]


def test_a_run_stopped_between_pieces_resumes_with_the_pieces_left(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """A run stopped between pieces keeps the pieces that landed: the checkpoint holds their notes and counts
    their requests, so the resumed run sends only the pieces left."""
    fake.model = Model(steps=1200, window=65536)
    fake.faults = {1: Fault("unload-after"), 4: Fault("http500")}

    def sleep(_seconds: float) -> None:
        if not fake.model.loaded:
            fake.model.loaded, fake.model.window = True, 8192
        else:
            raise Killed()

    with pytest.raises(Killed):
        make_runner(fake, tmp_path, FAST, sleep=sleep).run()
    state = runstate.load_state(tmp_path / "state.json")
    assert state is not None
    assert state.rounds == 3
    assert (state.compaction_pieces, len(state.archive)) == (2, 1)
    assert first_step(state.reasoning) == 202
    sent = len(fake.streamed("compaction"))
    fake.faults = {}
    result = make_runner(fake, tmp_path, FAST, sleep=sleep).run()
    assert result.validated
    steps = [first_step(new_reasoning(r)) for r in fake.streamed("compaction")[sent:]]
    assert steps[0] == 202
    assert len(steps) == 11


def test_a_compaction_replanned_midway_is_judged_against_the_notes_it_began_with(
    fake: FakeLMStudio, tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A compaction replanned midway judges its progress against the notes it began with: taken again at each
    step, they would credit it with only what its last step added."""
    fake.model = Model(steps=1200, window=65536)
    fake.faults = {1: Fault("unload-after"), 3: Fault("unload-after")}
    windows = [8192, 4096]

    def sleep(_seconds: float) -> None:
        if not fake.model.loaded:
            fake.model.loaded, fake.model.window = True, windows.pop(0)

    judged: list[str] = []
    made_progress = compaction.made_progress

    def judge(old: str, new: str) -> bool:
        judged.append(old)
        return made_progress(old, new)

    monkeypatch.setattr(compaction, "made_progress", judge)

    result = make_runner(fake, tmp_path, FAST, sleep=sleep).run()
    assert result.validated
    assert [row["condensed"] for row in events(tmp_path, "compaction-replanned")] == [2]
    # The run's first compaction began with no notes.
    assert judged[0] == ""


def test_a_compaction_replanned_midway_is_kept_in_the_checkpoint(
    fake: FakeLMStudio, tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A run that stops after a compaction was replanned finds it in the checkpoint as it was: the notes it
    began with, and the pieces that landed."""
    fake.model = Model(steps=1200, window=65536)
    fake.faults = {1: Fault("unload-after"), 3: Fault("unload-after")}
    windows = [8192, 4096]

    def sleep(_seconds: float) -> None:
        if not fake.model.loaded:
            fake.model.loaded, fake.model.window = True, windows.pop(0)

    save_state = runstate.save_state

    def save_then_stop(path: pathlib.Path, state: runstate.RunState) -> None:
        save_state(path, state)
        if state.compaction_pieces == 3:
            raise Killed()

    monkeypatch.setattr(continuation, "save_state", save_then_stop)

    with pytest.raises(Killed):
        make_runner(fake, tmp_path, FAST, sleep=sleep).run()

    replanned = [row["condensed"] for row in events(tmp_path, "compaction-replanned")]
    assert replanned == [2]

    state = runstate.load_state(tmp_path / "state.json")
    assert state is not None
    # The run's first compaction began with no notes; the notes moved on while that stayed.
    assert state.notes_before_compaction == ""
    assert state.compaction_pieces == 3
    assert state.compactions == 0
    assert state.notes != ""


def test_a_compaction_stopped_by_a_larger_window_goes_on_before_anything_else(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """A compaction that a new window stops between pieces goes on first, even where the new window has room
    to reason on: taken up only at the next compaction, it would leave the reasoning half condensed
    meanwhile, and that compaction would be judged against the notes this one began with and count its
    pieces."""
    fake.model = Model(steps=1200, window=65536)
    fake.faults = {1: Fault("unload-after"), 3: Fault("unload-after")}
    windows = [8192, 65536]

    def sleep(_seconds: float) -> None:
        if not fake.model.loaded:
            fake.model.loaded, fake.model.window = True, windows.pop(0)

    result = make_runner(fake, tmp_path, FAST, sleep=sleep).run()
    assert result.validated
    assert [row["condensed"] for row in events(tmp_path, "compaction-replanned")] == [2]
    # Two pieces in the small window, then the rest in one piece in the large one, before any more reasoning.
    kinds = [r.kind for r in fake.streamed()][:5]
    assert kinds == ["chat", "compaction", "compaction", "compaction", "raw-reasoning"]
    assert events(tmp_path, "compaction")[0]["pieces"] == 3
    check_clean(fake, tmp_path)


def test_a_run_stopped_one_piece_short_resumes_with_that_piece(
    fake: FakeLMStudio, tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A run stopped one piece short of a compaction's end resumes with that piece, though the reasoning left
    would fit beside the notes: a raw prompt sent first would continue reasoning only half condensed."""
    fake.model = Model(steps=1200, window=65536)
    fake.faults = {1: Fault("unload-after")}

    def sleep(_seconds: float) -> None:
        if not fake.model.loaded:
            fake.model.loaded, fake.model.window = True, 8192

    save_state = runstate.save_state

    def save_then_stop(path: pathlib.Path, state: runstate.RunState) -> None:
        save_state(path, state)
        if state.compaction_pieces == 12:
            raise Killed()

    monkeypatch.setattr(continuation, "save_state", save_then_stop)
    with pytest.raises(Killed):
        make_runner(fake, tmp_path, FAST, sleep=sleep).run()
    monkeypatch.setattr(continuation, "save_state", save_state)
    sent = len(fake.streamed())

    result = make_runner(fake, tmp_path, FAST, sleep=sleep).run()
    assert result.validated
    assert [r.kind for r in fake.streamed()[sent : sent + 2]] == ["compaction", "raw-reasoning"]
    assert events(tmp_path, "compaction")[0]["pieces"] == 13
    check_clean(fake, tmp_path)


def test_a_last_piece_that_comes_back_empty_is_asked_for_again(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """A last piece that comes back empty is asked for again before anything else: the reasoning it holds is
    in neither the notes nor the prompt a raw request would continue."""
    fake.model = Model(steps=1200, window=65536)
    fake.faults = {1: Fault("unload-after")}
    fake.empty_compactions = {13}

    def sleep(_seconds: float) -> None:
        if not fake.model.loaded:
            fake.model.loaded, fake.model.window = True, 8192

    result = make_runner(fake, tmp_path, FAST, sleep=sleep).run()
    assert result.validated
    assert [r.kind for r in fake.streamed()][:16] == ["chat"] + ["compaction"] * 14 + ["raw-reasoning"]
    assert events(tmp_path, "compaction")[0]["pieces"] == 13
    assert [row["reason"] for row in events(tmp_path, "compaction-failed")] == ["the notes came back empty"]
    check_clean(fake, tmp_path)


def test_only_the_last_piece_of_looped_reasoning_is_told_of_the_loop(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """A loop is cut off the end of the reasoning, so only the last piece holds it: told of a loop, the
    earlier pieces' notes would name a problem their reasoning was never stuck on."""
    fake.model = Model(steps=300, window=65536, loop_rounds=12)
    fake.faults = {1: Fault("unload-after")}

    def sleep(_seconds: float) -> None:
        fake.model.loaded, fake.model.window = True, 8192

    result = make_runner(fake, tmp_path, FAST, sleep=sleep).run()
    assert result.validated
    assert [r.kind for r in fake.streamed()] == ["chat"] + ["compaction"] * 5 + [
        "raw-reasoning",
        "answer-pass",
    ]
    told = [compaction.LOOP_NOTE in r.payload["messages"][-1]["content"] for r in fake.streamed("compaction")]
    assert told == [False, False, False, False, True]


def test_notes_that_fall_into_a_loop_are_kept_up_to_it_and_marked_where_they_repeated(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """Notes that fall into a loop are kept up to it and marked, as notes cut at their limit are: kept as if
    whole, they would give no request that reads them a sign that their end is missing."""
    fake.model = Model(steps=60, notes_loop=30)
    result = make_runner(fake, tmp_path, small_window(4096)).run()
    assert result.validated
    assert [row["reason"] for row in events(tmp_path, "notes-cut")] == ["loop"]
    assert result.notes.endswith(compaction.LOOP_CUT_NOTE)
    check_clean(fake, tmp_path)


def test_a_compaction_whose_reasoning_loops_before_any_notes_fails_and_says_so(
    fake: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """A compaction whose reasoning falls into a loop before any notes fails as that, not as notes that came
    back empty, so that the diagnostic says what went wrong."""
    fake.model = Model(
        steps=30, options=("low", "high"), default="high", compaction_reasoning=LOOP_PARAGRAPH * 12
    )
    result = make_runner(fake, tmp_path, small_window(2048)).run()
    assert not result.validated
    reason = "the reply fell into a loop before any notes"
    assert [row["reason"] for row in events(tmp_path, "compaction-failed")] == [reason, reason]
    assert result.diagnostic == f"Compaction failed 2 times, the last because {reason}."


def test_a_run_stopped_after_the_last_piece_resumes_with_the_compaction_recorded(
    fake: FakeLMStudio, tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The compaction is recorded in the checkpoint of its last piece: a run stopped right after that save
    must resume past it, not with every piece landed and the compaction still pending."""
    fake.model = Model(steps=300, window=65536, loop_rounds=12)
    fake.faults = {1: Fault("unload-after")}

    def sleep(_seconds: float) -> None:
        fake.model.loaded, fake.model.window = True, 8192

    save_state = runstate.save_state

    def save_then_stop(path: pathlib.Path, state: runstate.RunState) -> None:
        save_state(path, state)
        # At the first save after the last of the five pieces lands: the checkpoint that must record the
        # compaction, before the run loop saves again.
        if state.archive and not state.reasoning:
            raise Killed()

    monkeypatch.setattr(continuation, "save_state", save_then_stop)

    with pytest.raises(Killed):
        make_runner(fake, tmp_path, FAST, sleep=sleep).run()

    state = runstate.load_state(tmp_path / "state.json")
    assert state is not None
    assert state.compactions == 1
    assert state.must_compact is False
    assert state.looped is False
    assert state.notes_before_compaction is None
    assert state.compaction_pieces == 0

    monkeypatch.setattr(continuation, "save_state", save_state)
    sent = len(fake.streamed())
    result = make_runner(fake, tmp_path, FAST, sleep=sleep).run()
    assert result.validated
    assert result.compactions == 1
    assert [r.kind for r in fake.streamed()[sent:]] == ["raw-reasoning", "answer-pass"]


def test_an_answer_with_no_room_left_ends_the_run(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """The note on a failed answer quotes the failed check, here a long pattern, and may leave another answer
    no room: the run must end with a diagnostic rather than ask for an answer that can't fit."""
    runner = make_runner(fake, tmp_path, small_window(2048), expect_regex=(re.compile("x" * 4500),))
    result = runner.run()
    assert result.failure == "exhausted"
    assert result.diagnostic == (
        "No room is left for the answer: the prompt and what the last answer failed leave less "
        "than 512 tokens. Split the task, or send it to a model with a larger window."
    )
    assert [r.kind for r in fake.streamed()] == ["chat", "compaction"]
