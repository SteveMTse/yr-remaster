"""Tests for what tools/llm/lmstudio.py raises when a streamed reply meets a fault at the socket level."""

from __future__ import annotations

import pathlib
import sys
import time
from collections.abc import Callable, Iterator
from typing import Any

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "llm"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import lmstudio as lm
from raw_server import RawServer, event, head

STREAM_HEAD = head(200, content_type="text/event-stream")
# Short, so that a scripted stall costs the suite a fraction of a second; the first wait is the longer, as in
# a real run, where prompt processing comes before the first token.
FIRST_TOKEN_TIMEOUT = 0.3
IDLE_TIMEOUT = 0.1


@pytest.fixture
def server() -> Iterator[RawServer]:
    srv = RawServer()
    srv.start()
    try:
        yield srv
    finally:
        srv.stop()


def recorder(seen: list[dict[str, Any]], *, keep_going: bool = True) -> Callable[[dict[str, Any]], bool]:
    """An on_event that records each event in `seen` and returns `keep_going`."""

    def record(data: dict[str, Any]) -> bool:
        seen.append(data)
        return keep_going

    return record


def stream(server: RawServer, seen: list[dict[str, Any]], *, keep_going: bool = True) -> bool:
    """Stream a chat reply from `server` as the runner does, recording its events in `seen`."""
    return lm.Server(server.url).stream(
        "/v1/chat/completions",
        {"model": "m"},
        on_event=recorder(seen, keep_going=keep_going),
        first_token_timeout=FIRST_TOKEN_TIMEOUT,
        idle_timeout=IDLE_TIMEOUT,
    )


def test_no_first_token_in_time_is_a_stall(server: RawServer) -> None:
    """A model still reading a long prompt is waited for as a stall, measured by the first-token timeout."""
    server.reply(STREAM_HEAD, 1.0)
    with pytest.raises(lm.ReplyCut, match=r"sent no token for 0\.3 s") as caught:
        stream(server, [])
    assert caught.value.stalled is True


def test_no_next_token_in_time_is_a_stall(server: RawServer) -> None:
    """Once tokens flow, a pause past the idle timeout is a hang, and what came before it is kept."""
    server.reply(
        STREAM_HEAD,
        event({"n": 1}),
        1.0,
    )
    seen: list[dict[str, Any]] = []
    with pytest.raises(lm.ReplyCut, match=r"sent no token for 0\.1 s") as caught:
        stream(server, seen)
    assert caught.value.stalled is True
    assert seen == [{"n": 1}]


def test_a_reset_stream_is_a_cut_reply(server: RawServer) -> None:
    """A stream that breaks is continued from the text it had, not waited out as a stall."""
    server.reply(STREAM_HEAD, event({"n": 1}), "reset")
    with pytest.raises(lm.ReplyCut, match=r"broke on /v1/chat/completions") as caught:
        stream(server, [])
    assert caught.value.stalled is False


def test_an_event_that_is_not_json_fails_the_stream(server: RawServer) -> None:
    """Text that isn't an event can't be part of the reply: the engine failed, and the request is retried."""
    server.reply(STREAM_HEAD, b"data: {not json\n\n")
    with pytest.raises(lm.StreamFailed, match="not JSON"):
        stream(server, [])


def test_an_event_that_is_not_an_object_fails_the_stream(server: RawServer) -> None:
    """Only an object carries a reply's text; anything else means the engine failed."""
    server.reply(STREAM_HEAD, event([1, 2]))
    with pytest.raises(lm.StreamFailed, match="not an object"):
        stream(server, [])


def test_an_error_event_names_its_message(server: RawServer) -> None:
    """The engine's message (out of memory, an overflow) decides how the run recovers."""
    server.reply(STREAM_HEAD, event({"error": {"message": "out of memory"}}))
    with pytest.raises(lm.StreamFailed, match="out of memory"):
        stream(server, [])


def test_an_error_event_may_be_a_plain_string(server: RawServer) -> None:
    """Some engines send the error as a bare string; its text must still reach the recovery."""
    server.reply(STREAM_HEAD, event({"error": "boom"}))
    with pytest.raises(lm.StreamFailed, match="boom"):
        stream(server, [])


def test_lines_that_are_not_events_are_skipped(server: RawServer) -> None:
    """Keep-alive comments arrive while a model reasons; they are no part of the reply."""
    server.reply(
        STREAM_HEAD,
        b": keep-alive\n\n",
        event({"n": 1}),
        b"data: [DONE]\n\n",
    )
    seen: list[dict[str, Any]] = []
    result = stream(server, seen)
    assert result is True
    assert seen == [{"n": 1}]


def test_an_on_event_that_stops_ends_the_stream_at_once(server: RawServer) -> None:
    """The runner stops a looping reply by closing its stream, which frees the model's slot."""
    server.reply(STREAM_HEAD, event({"n": 1}), event({"n": 2}), 1.0)
    seen: list[dict[str, Any]] = []
    start = time.monotonic()
    result = stream(server, seen, keep_going=False)
    end = time.monotonic()
    assert result is False
    assert seen == [{"n": 1}]
    assert end - start < 0.5


def test_an_error_status_ends_the_stream_before_it_starts(server: RawServer) -> None:
    """A Mac behind LM Link that is asleep answers 503: the runner must see the status to wait for it."""
    server.reply(head(503, length=2), b"{}")
    with pytest.raises(lm.HttpStatusError) as caught:
        stream(server, [])
    assert caught.value.status == 503
