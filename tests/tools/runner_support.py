"""What the tests of the local-model runner share: the task, the limits, the runner and its event log."""

from __future__ import annotations

import json
import pathlib
import re
import sys
import time
from collections.abc import Callable
from typing import Any

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "llm"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import continuation
import lmstudio
import runstate
from fake_lmstudio import FakeLMStudio

SYSTEM = "You write code for a game. Explain briefly, then give the code in one fenced block."
USER = "# TASK\nWork out when the train arrives, step by step, and print the time.\n"
# Long enough that a busy machine never trips it, short enough to end a test that hangs. Only the stall test
# needs a shorter one, below its stall.
IDLE_TIMEOUT = 30.0
FAST = continuation.Limits(first_token_timeout=5, idle_timeout=IDLE_TIMEOUT)
SHORT = continuation.Limits(first_token_timeout=5, idle_timeout=IDLE_TIMEOUT, max_segment=100)


class Killed(BaseException):
    """Stands in for the process being killed: nothing in the runner catches it."""


def make_runner(
    fake: FakeLMStudio,
    tmp_path: pathlib.Path,
    limits: continuation.Limits = FAST,
    *,
    url: str | None = None,
    model: str = "coder",
    user: str = USER,
    effort: str = "max",
    expect_regex: tuple[re.Pattern[str], ...] = (),
    expect_code_blocks: int = 0,
    files: tuple[str, ...] = (),
    fresh: bool = False,
    sleep: Callable[[float], None] | None = None,
    clock: Callable[[], float] = time.monotonic,
) -> continuation.Runner:
    task = continuation.Task(
        system=SYSTEM,
        user=user,
        task=user,
        model=model,
        effort=effort,
        expect_regex=expect_regex,
        expect_code_blocks=expect_code_blocks,
        files=files,
    )
    return continuation.Runner(
        lmstudio.Server(url or fake.url),
        task,
        limits,
        task_id="t",
        state_path=tmp_path / "state.json",
        events=runstate.EventLog(tmp_path / "events.jsonl", "t"),
        fresh=fresh,
        sleep=sleep or (lambda _seconds: None),
        clock=clock,
    )


def events(tmp_path: pathlib.Path, name: str | None = None) -> list[dict[str, Any]]:
    path = tmp_path / "events.jsonl"
    if not path.exists():
        return []
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    return [row for row in rows if name in (None, row["event"])]


def check_clean(fake: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    assert fake.violations == []
    assert events(tmp_path, "prompt-undercounted") == []


def numbered_code(lines: int) -> str:
    """A code answer of `lines` distinct lines of about 45 characters."""
    body = "".join(f"stops.append({n})  # stop number {n} of the line\n" for n in range(lines))
    return f"```python\n{body}```\n"


def small_window(tokens: int) -> continuation.Limits:
    return continuation.Limits(first_token_timeout=5, idle_timeout=IDLE_TIMEOUT, context_limit=tokens)


def kill_after(calls: int) -> Callable[[], float]:
    """A clock moving 11 s a call, so every streamed event is checkpointed; it kills the run at `calls`."""
    count = 0

    def clock() -> float:
        nonlocal count
        count += 1
        if count >= calls:
            raise Killed
        return count * 11.0

    return clock
