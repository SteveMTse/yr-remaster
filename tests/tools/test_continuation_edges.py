"""The runner's limits and recoveries: what a delegation does when its model cuts off, refuses or vanishes."""

from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "llm"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import continuation
import lmstudio
import runstate
from fake_lmstudio import FakeLMStudio, Fault, Model
from runner_support import IDLE_TIMEOUT, SHORT, SYSTEM, USER, check_clean, events, make_runner, small_window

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
    """A model that never stops thinking must still be pushed to an answer once compactions run out."""
    fake.model = Model(steps=40)
    limits = continuation.Limits(
        first_token_timeout=5, idle_timeout=IDLE_TIMEOUT, context_limit=2048, max_compactions=1
    )

    result = make_runner(fake, tmp_path, limits).run()

    assert result.validated
    assert result.compactions == 1
    reasons = [row["reason"] for row in events(tmp_path, "force-answer")]
    assert "the compaction limit is reached" in reasons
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
