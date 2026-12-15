"""Tests for what tools/llm/lmstudio.py raises when a request meets a fault at the socket level."""

from __future__ import annotations

import pathlib
import sys
from collections.abc import Iterator

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "llm"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import lmstudio as lm
from raw_server import RawServer, head

# Short, so that a scripted stall costs the suite a fifth of a second.
TIMEOUT = 0.2


@pytest.fixture
def server() -> Iterator[RawServer]:
    """A scripted server on 127.0.0.1, stopped after each test."""
    srv = RawServer()
    srv.start()
    try:
        yield srv
    finally:
        srv.stop()


def test_a_reply_that_never_starts_raises_a_stalled_reply_cut(server: RawServer) -> None:
    """A model busy with a long prompt sends nothing: a stall to wait out, not a server to give up on."""
    server.reply(1.0)
    client = lm.Server(server.url)
    with pytest.raises(lm.ReplyCut, match=r"sent nothing for 0\.2 s") as caught:
        client.request_json("GET", "/v1/models", timeout=TIMEOUT)
    assert caught.value.stalled is True


def test_a_connection_reset_before_any_reply_raises_server_unreachable(server: RawServer) -> None:
    """A server restarting after a power cut resets connections: the runner must wait for it to come back."""
    server.reply("reset")
    client = lm.Server(server.url)
    with pytest.raises(lm.ServerUnreachable):
        client.request_json("GET", "/v1/models", timeout=TIMEOUT)


def test_a_status_500_with_a_body_cut_by_a_reset_raises_an_http_status_error(server: RawServer) -> None:
    """An error status whose body can't be read is still that error, so its recovery still applies."""
    server.reply(head(500, length=100), b"partial", "reset")
    client = lm.Server(server.url)
    with pytest.raises(lm.HttpStatusError) as caught:
        client.request_json("GET", "/v1/models", timeout=TIMEOUT)
    assert caught.value.status == 500
    assert caught.value.body == ""


def test_a_status_500_with_a_whole_body_raises_an_http_status_error(server: RawServer) -> None:
    """The body names the failure (an overflow, a model not loaded), and the recovery depends on it."""
    server.reply(head(500, length=2), b"{}")
    client = lm.Server(server.url)
    with pytest.raises(lm.HttpStatusError) as caught:
        client.request_json("GET", "/v1/models", timeout=TIMEOUT)
    assert caught.value.status == 500
    assert caught.value.body == "{}"


def test_a_body_that_stops_coming_mid_reply_raises_a_stalled_reply_cut(server: RawServer) -> None:
    """A reply that stalls halfway must not hang the run: it ends at the timeout as a stall."""
    server.reply(head(200, length=100), b'{"data": [', 1.0)
    client = lm.Server(server.url)
    with pytest.raises(lm.ReplyCut, match="stopped answering /v1/models") as caught:
        client.request_json("GET", "/v1/models", timeout=TIMEOUT)
    assert caught.value.stalled is True


def test_a_body_cut_by_a_reset_during_a_reply_raises_a_reply_cut(server: RawServer) -> None:
    """A reply cut after the server answered is a cut reply, not a server out of reach."""
    server.reply(head(200, length=100), b'{"data": [', "reset")
    client = lm.Server(server.url)
    with pytest.raises(lm.ReplyCut, match="broke on /v1/models") as caught:
        client.request_json("GET", "/v1/models", timeout=TIMEOUT)
    assert caught.value.stalled is False


def test_a_body_shorter_than_its_declared_length_raises_a_reply_cut(server: RawServer) -> None:
    """A reply shorter than it said it would be is cut, and must not be parsed as whole."""
    server.reply(head(200, length=100), b'{"data": [', "close")
    client = lm.Server(server.url)
    with pytest.raises(lm.ReplyCut) as caught:
        client.request_json("GET", "/v1/models", timeout=TIMEOUT)
    assert caught.value.stalled is False


def test_list_models_skips_entries_without_an_id(server: RawServer) -> None:
    """Entries without a usable id can't be asked for by name, so they are not offered as models."""
    body = b'{"data": [{"id": "a"}, {"x": 1}, "s", {"id": ""}, {"id": "b"}]}'
    server.reply(head(200, length=len(body)), body)
    client = lm.Server(server.url)
    assert client.list_models() == ["a", "b"]


def test_loaded_models_passes_on_a_server_error(server: RawServer) -> None:
    """Only a 404 means an LM Studio without the API; a failing server must not look like an old one."""
    server.reply(head(500, length=2), b"{}")
    client = lm.Server(server.url)
    with pytest.raises(lm.HttpStatusError) as caught:
        client.loaded_models()
    assert caught.value.status == 500


def test_reachable_is_false_when_the_connection_is_reset(server: RawServer) -> None:
    """The runner polls reachable() while it waits for a server, so it must answer, not raise."""
    server.reply("reset")
    client = lm.Server(server.url)
    assert client.reachable() is False


def test_request_json_posts_the_body_and_returns_the_parsed_reply(server: RawServer) -> None:
    """Every request the runner makes is a JSON body sent whole, and a JSON object read back."""
    server.reply(head(200, length=2), b"{}")
    client = lm.Server(server.url)
    assert client.request_json("POST", "/x", {"k": 1}, timeout=TIMEOUT) == {}
    sent = server.requests[0]
    assert sent.startswith(b"POST /x HTTP/1.1")
    assert sent.endswith(b'{"k": 1}')
