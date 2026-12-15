"""Tests for tools/llm/lmstudio.py, against an in-process fake LM Studio server."""

from __future__ import annotations

import http.server
import json
import pathlib
import socket
import sys
import threading
import time
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any, ClassVar

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "llm"))

import lmstudio as lm


@dataclass
class _Route:
    """What the fake answers on one path."""

    status: int = 200
    body: bytes = b""
    events: list[dict[str, Any]] | None = None
    done: bool = True
    pause_before_done: float = 0.0
    raw_lines: tuple[str, ...] = ()


class _Handler(http.server.BaseHTTPRequestHandler):
    """Answers from `routes` by path and records every request it saw."""

    routes: ClassVar[dict[str, _Route]] = {}
    requests: ClassVar[list[tuple[str, str, bytes]]] = []

    def log_message(self, format: str, *args: object) -> None:
        del format, args  # pytest reports the failures; the handler stays quiet.

    def do_GET(self) -> None:
        self._answer()

    def do_POST(self) -> None:
        self._answer()

    def _answer(self) -> None:
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else b""
        type(self).requests.append((self.command, self.path, body))
        route = type(self).routes.get(self.path.split("?", 1)[0])
        if route is None:
            self._send_json(404, b'{"error": "no such path"}')
            return
        events = route.events
        if events is not None:
            self._send_stream(events, route)
            return
        self._send_json(route.status, route.body)

    def _send_json(self, status: int, body: bytes) -> None:
        try:
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _send_stream(self, events: list[dict[str, Any]], route: _Route) -> None:
        try:
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            for line in route.raw_lines:
                self.wfile.write(line.encode() + b"\n\n")
                self.wfile.flush()
            for event in events:
                self.wfile.write(b"data: " + json.dumps(event).encode() + b"\n\n")
                self.wfile.flush()
            if route.pause_before_done > 0.0:
                time.sleep(route.pause_before_done)
            if route.done:
                self.wfile.write(b"data: [DONE]\n\n")
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            pass


class _Fake:
    """The running fake server: its base URL, its routes and what it saw."""

    def __init__(self, url: str, routes: dict[str, _Route], requests: list[tuple[str, str, bytes]]) -> None:
        self.url = url
        self.routes = routes
        self.requests = requests

    def request_body(self, index: int = 0) -> dict[str, Any]:
        """The JSON body of the request at `index`."""
        body: dict[str, Any] = json.loads(self.requests[index][2])
        return body


def _model_list_reply(entries: list[dict[str, Any]]) -> dict[str, Any]:
    """A /v1/models or /api/v0/models reply."""
    return {"data": entries}


def _keep_going(_event: dict[str, Any]) -> bool:
    return True


def _loaded_reply() -> dict[str, Any]:
    """A /api/v1/models reply holding one loaded instance."""
    return {
        "models": [
            {
                "key": "k",
                "architecture": "Llama",
                "capabilities": None,
                "loaded_instances": [{"id": "i0", "engine": "e", "config": {"context_length": 1024}}],
            }
        ]
    }


def _closed_port_url() -> str:
    """A URL on this Mac whose port nothing listens on."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return f"http://127.0.0.1:{sock.getsockname()[1]}"


@pytest.fixture
def fake() -> Iterator[_Fake]:
    """A fake LM Studio on a free port, shut down once the test is done."""
    routes: dict[str, _Route] = {}
    requests: list[tuple[str, str, bytes]] = []
    _Handler.routes = routes
    _Handler.requests = requests
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    server.daemon_threads = True
    thread = threading.Thread(target=server.serve_forever, args=(0.02,), daemon=True)
    thread.start()
    try:
        yield _Fake(f"http://127.0.0.1:{server.server_address[1]}", routes, requests)
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5.0)


def test_parse_loaded_models_maps_every_instance() -> None:
    """Each loaded instance becomes one LoadedModel, with the facts delegation needs."""
    data: dict[str, Any] = {
        "models": [
            {
                "key": "llama-3-8b",
                "architecture": "Llama",
                "capabilities": {"reasoning": {"allowed_options": ["off", 7, "high"], "default": "low"}},
                "loaded_instances": [
                    {"id": "i0", "engine": "llama.cpp", "config": {"context_length": 8192, "parallel": 2}},
                    {"id": "i1", "engine": "mlx", "config": {"context_length": 4096}},
                ],
            }
        ]
    }
    models = lm.parse_loaded_models(data)
    assert [model.id for model in models] == ["i0", "i1"]
    first, second = models[0], models[1]
    assert (first.key, first.engine, first.window, first.parallel) == ("llama-3-8b", "llama.cpp", 8192, 2)
    assert (second.key, second.engine, second.window, second.parallel) == ("llama-3-8b", "mlx", 4096, 1)
    assert first.architecture == "Llama"
    assert second.architecture == "Llama"
    assert first.reasoning_options == ("off", "high")
    assert first.reasoning_default == "low"
    assert second.reasoning_options == ("off", "high")
    assert second.reasoning_default == "low"


def _instance(instance_id: str, key: str, window: int) -> lm.LoadedModel:
    return lm.LoadedModel(instance_id, key, "mlx", window, 1, "", (), None)


def test_instance_for_prefers_the_instance_named() -> None:
    """A name that is an instance's id finds that instance, though it is also another instance's key."""
    named = _instance("m", "other", 8192)
    models = [_instance("m:2", "m", 4096), named]
    assert lm.instance_for(models, "m") is named


def test_instance_for_finds_a_model_by_its_key() -> None:
    """With no instance of that id, an instance of the model it names; of several, the smallest window."""
    small = _instance("m:3", "m", 4096)
    models = [_instance("m:2", "m", 8192), small, _instance("n", "n", 2048)]
    assert lm.instance_for(models, "m") is small


def test_instance_for_is_none_for_a_model_not_loaded() -> None:
    """Neither an instance nor a model of that name: not loaded."""
    assert lm.instance_for([_instance("m:2", "m", 8192)], "n") is None
    assert lm.instance_for([], "m") is None


def test_parse_loaded_models_skips_incomplete_entries() -> None:
    """A keyless model, an idless instance and a non-int window are not loaded."""
    data: dict[str, Any] = {
        "models": [
            {
                "architecture": "Llama",
                "loaded_instances": [{"id": "a", "engine": "e", "config": {"context_length": 1024}}],
            },
            {
                "key": "m",
                "architecture": "Llama",
                "loaded_instances": [
                    {"engine": "e", "config": {"context_length": 1024}},
                    {"id": "b", "engine": "e", "config": {"context_length": True}},
                    {"id": "c", "engine": "e", "config": {}},
                ],
            },
            {"key": "idle", "architecture": "Llama", "loaded_instances": []},
            {
                "key": "good",
                "architecture": "Llama",
                "loaded_instances": [
                    {"id": "g", "engine": "e", "config": {"context_length": 2048, "parallel": 3}}
                ],
            },
        ]
    }
    assert [model.id for model in lm.parse_loaded_models(data)] == ["g"]


def test_parse_loaded_models_tolerates_capabilities_that_is_not_an_object() -> None:
    """A server without reasoning facts still loads the instance, with no options."""
    data: dict[str, Any] = {
        "models": [
            {
                "key": "m",
                "architecture": "Llama",
                "capabilities": None,
                "loaded_instances": [{"id": "i0", "engine": "e", "config": {"context_length": 1024}}],
            }
        ]
    }
    (model,) = lm.parse_loaded_models(data)
    assert model.id == "i0"
    assert model.reasoning_options == ()
    assert model.reasoning_default is None


def test_base_url_strips_a_trailing_v1(monkeypatch: pytest.MonkeyPatch) -> None:
    """A trailing /v1 in LMSTUDIO_BASE_URL is tolerated, so paths are not doubled."""
    monkeypatch.setenv("LMSTUDIO_BASE_URL", "http://h:1/v1/")
    assert lm.base_url() == "http://h:1"


def test_base_url_defaults_when_unset(monkeypatch: pytest.MonkeyPatch) -> None:
    """With no environment, this Mac's LM Studio port is used."""
    monkeypatch.delenv("LMSTUDIO_BASE_URL", raising=False)
    assert lm.base_url() == lm.DEFAULT_BASE_URL


def test_request_headers_has_content_type_and_no_token(monkeypatch: pytest.MonkeyPatch) -> None:
    """Without a token only the JSON content type is sent."""
    monkeypatch.delenv("LMSTUDIO_API_TOKEN", raising=False)
    headers = lm.request_headers()
    assert headers["Content-Type"] == "application/json"
    assert not any(name.lower() == "authorization" for name in headers)


def test_request_headers_adds_the_bearer_token(monkeypatch: pytest.MonkeyPatch) -> None:
    """With Require Authentication on, every request carries the token."""
    monkeypatch.setenv("LMSTUDIO_API_TOKEN", "t0k")
    assert lm.request_headers()["Authorization"] == "Bearer t0k"


def test_request_json_returns_the_object(fake: _Fake) -> None:
    """A JSON object reply comes back as a dict, sent to the path asked for."""
    fake.routes["/x"] = _Route(body=b'{"ok": true}')
    assert lm.Server(fake.url).request_json("GET", "/x") == {"ok": True}
    method, path, body = fake.requests[0]
    assert (method, path) == ("GET", "/x")
    assert body == b""


def test_request_json_raises_with_status_and_body(fake: _Fake) -> None:
    """An HTTP error carries its status and the reply text for the report."""
    fake.routes["/x"] = _Route(status=400, body=b'{"error": "bad request"}')
    with pytest.raises(lm.HttpStatusError) as caught:
        lm.Server(fake.url).request_json("GET", "/x")
    assert caught.value.status == 400
    assert caught.value.body == '{"error": "bad request"}'


def test_request_json_rejects_a_body_that_is_not_json(fake: _Fake) -> None:
    """A proxy's HTML error page is a broken reply, not an HTTP status."""
    fake.routes["/x"] = _Route(body=b"<html>not json</html>")
    with pytest.raises(lm.DelegationError) as caught:
        lm.Server(fake.url).request_json("GET", "/x")
    assert not isinstance(caught.value, lm.HttpStatusError)


def test_request_json_rejects_a_json_list(fake: _Fake) -> None:
    """A reply must be an object; a list means the wrong endpoint answered."""
    fake.routes["/x"] = _Route(body=b"[1, 2]")
    with pytest.raises(lm.DelegationError) as caught:
        lm.Server(fake.url).request_json("GET", "/x")
    assert not isinstance(caught.value, lm.HttpStatusError)


def test_request_json_raises_server_unreachable_on_a_closed_port() -> None:
    """A server that did not answer at all is ServerUnreachable, not a plain error."""
    with pytest.raises(lm.ServerUnreachable):
        lm.Server(_closed_port_url()).request_json("GET", "/x")


def test_reachable_is_false_on_a_closed_port() -> None:
    """Delegation probes reachability before it blames the server for a failure."""
    assert lm.Server(_closed_port_url()).reachable() is False


def test_reachable_is_true_against_the_fake(fake: _Fake) -> None:
    """A server that answers its model list counts as reachable."""
    entries: list[dict[str, Any]] = [{"id": "alpha"}, {"id": "beta"}]
    listed = json.dumps(_model_list_reply(entries)).encode()
    fake.routes["/api/v0/models"] = _Route(body=listed)
    fake.routes["/v1/models"] = _Route(body=listed)
    fake.routes["/api/v1/models"] = _Route(body=json.dumps(_loaded_reply()).encode())
    assert lm.Server(fake.url).reachable() is True


def test_stream_passes_every_event_and_reports_done(fake: _Fake) -> None:
    """Events reach on_event in order and [DONE] ends the reply."""
    fake.routes["/chat"] = _Route(events=[{"n": 1, "text": "a"}, {"n": 2, "text": "b"}])
    seen: list[dict[str, Any]] = []

    def on_event(event: dict[str, Any]) -> bool:
        seen.append(event)
        return True

    result = lm.Server(fake.url).stream(
        "/chat",
        {"model": "m", "messages": [{"role": "user", "content": "hi"}]},
        on_event=on_event,
        first_token_timeout=2.0,
        idle_timeout=1.0,
    )
    assert result is True
    assert seen == [{"n": 1, "text": "a"}, {"n": 2, "text": "b"}]
    method, path, _ = fake.requests[0]
    assert (method, path) == ("POST", "/chat")


def test_stream_sends_the_payload_with_stream_set(fake: _Fake) -> None:
    """The engine only streams when the request body asks it to."""
    fake.routes["/chat"] = _Route(events=[{"n": 1}])

    lm.Server(fake.url).stream(
        "/chat", {"model": "m"}, on_event=_keep_going, first_token_timeout=2.0, idle_timeout=1.0
    )
    body = fake.request_body()
    assert body["model"] == "m"
    assert body["stream"] is True


def test_stream_ignores_lines_that_are_not_data(fake: _Fake) -> None:
    """SSE keep-alive comments are not events and must not reach on_event."""
    fake.routes["/chat"] = _Route(events=[{"n": 1}], raw_lines=(": keep-alive",))
    seen: list[dict[str, Any]] = []

    def on_event(event: dict[str, Any]) -> bool:
        seen.append(event)
        return True

    result = lm.Server(fake.url).stream(
        "/chat", {"model": "m"}, on_event=on_event, first_token_timeout=2.0, idle_timeout=1.0
    )
    assert result is True
    assert seen == [{"n": 1}]


def test_stream_stops_when_on_event_returns_false(fake: _Fake) -> None:
    """Stopping closes the connection instead of draining the rest of the reply."""
    fake.routes["/chat"] = _Route(events=[{"n": 1}, {"n": 2}, {"n": 3}])
    seen: list[dict[str, Any]] = []

    def on_event(event: dict[str, Any]) -> bool:
        seen.append(event)
        return len(seen) < 2

    result = lm.Server(fake.url).stream(
        "/chat", {"model": "m"}, on_event=on_event, first_token_timeout=2.0, idle_timeout=1.0
    )
    assert result is False
    assert seen == [{"n": 1}, {"n": 2}]


def test_stream_raises_when_an_event_reports_an_error(fake: _Fake) -> None:
    """The engine failing mid-reply surfaces as StreamFailed, not a cut reply."""
    fake.routes["/chat"] = _Route(events=[{"n": 1}, {"error": {"message": "boom"}}])

    with pytest.raises(lm.StreamFailed) as caught:
        lm.Server(fake.url).stream(
            "/chat", {"model": "m"}, on_event=_keep_going, first_token_timeout=2.0, idle_timeout=1.0
        )
    assert "boom" in str(caught.value)


def test_stream_raises_reply_cut_when_done_is_missing(fake: _Fake) -> None:
    """A connection that ends before [DONE] is a cut reply, not a stall."""
    fake.routes["/chat"] = _Route(events=[{"n": 1}], done=False)

    with pytest.raises(lm.ReplyCut) as caught:
        lm.Server(fake.url).stream(
            "/chat", {"model": "m"}, on_event=_keep_going, first_token_timeout=2.0, idle_timeout=1.0
        )
    assert caught.value.stalled is False


def test_stream_raises_a_stalled_reply_cut_on_idle_timeout(fake: _Fake) -> None:
    """Nothing between events for longer than idle_timeout means the reply stalled."""
    fake.routes["/chat"] = _Route(events=[{"n": 1}], pause_before_done=1.5)

    with pytest.raises(lm.ReplyCut) as caught:
        lm.Server(fake.url).stream(
            "/chat", {"model": "m"}, on_event=_keep_going, first_token_timeout=2.0, idle_timeout=0.3
        )
    assert caught.value.stalled is True


def test_stream_raises_status_error_before_the_stream(fake: _Fake) -> None:
    """A 500 answer is an HTTP error, not a failure inside the stream."""
    fake.routes["/chat"] = _Route(status=500, body=b'{"error": "no slots"}')

    with pytest.raises(lm.HttpStatusError) as caught:
        lm.Server(fake.url).stream(
            "/chat", {"model": "m"}, on_event=_keep_going, first_token_timeout=2.0, idle_timeout=1.0
        )
    assert caught.value.status == 500


def test_model_states_is_none_when_the_api_is_missing(fake: _Fake) -> None:
    """An older LM Studio answers 404 and delegation must not report no models."""
    fake.routes["/api/v0/models"] = _Route(status=404, body=b'{"error": "not found"}')
    assert lm.Server(fake.url).model_states() is None


def test_model_states_lists_the_entries_and_skips_idless_ones(fake: _Fake) -> None:
    """Entries carry their load state; an idless entry and a missing context are handled."""
    entries: list[dict[str, Any]] = [
        {"id": "m1", "state": "loaded", "loaded_context_length": 2048, "max_context_length": 4096},
        {"state": "loaded"},
        {"id": "m3", "state": "not-loaded", "max_context_length": 8192},
    ]
    fake.routes["/api/v0/models"] = _Route(body=json.dumps(_model_list_reply(entries)).encode())
    states = lm.Server(fake.url).model_states()
    assert states is not None
    assert [(s.id, s.state, s.loaded_context, s.max_context) for s in states] == [
        ("m1", "loaded", 2048, 4096),
        ("m3", "not-loaded", None, 8192),
    ]


def test_loaded_models_is_none_on_404(fake: _Fake) -> None:
    """LM Studio before 0.4 has no /api/v1/models; that is not an empty list."""
    fake.routes["/api/v1/models"] = _Route(status=404, body=b'{"error": "not found"}')
    assert lm.Server(fake.url).loaded_models() is None


def test_loaded_models_parses_the_reply(fake: _Fake) -> None:
    """The loaded instances come back parsed, ready to be offered for delegation."""
    fake.routes["/api/v1/models"] = _Route(body=json.dumps(_loaded_reply()).encode())
    models = lm.Server(fake.url).loaded_models()
    assert models is not None
    assert [(m.id, m.key, m.window) for m in models] == [("i0", "k", 1024)]


def test_list_models_returns_the_ids(fake: _Fake) -> None:
    """The ids delegation offers as the models it can ask for."""
    entries: list[dict[str, Any]] = [{"id": "alpha"}, {"id": "beta"}]
    fake.routes["/v1/models"] = _Route(body=json.dumps(_model_list_reply(entries)).encode())
    assert lm.Server(fake.url).list_models() == ["alpha", "beta"]


def test_an_empty_token_is_no_token(monkeypatch: pytest.MonkeyPatch) -> None:
    """A server without authentication must not get an empty Authorization header."""
    monkeypatch.setenv("LMSTUDIO_API_TOKEN", "")
    assert lm.request_headers() == {"Content-Type": "application/json"}


def test_model_states_skips_what_it_cant_name(fake: _Fake) -> None:
    """Entries that aren't objects or have no id are skipped, and a window that isn't a number is unknown."""
    entries: list[Any] = [
        "not an object",
        {"state": "loaded"},
        {"id": "", "state": "loaded"},
        {"id": "kept", "state": "loaded", "loaded_context_length": 8192, "max_context_length": "large"},
    ]
    fake.routes["/api/v0/models"] = _Route(body=json.dumps({"data": entries}).encode())
    assert lm.Server(fake.url).model_states() == [
        lm.ModelState(id="kept", state="loaded", loaded_context=8192, max_context=None)
    ]


def test_model_states_passes_on_an_error_other_than_not_found(fake: _Fake) -> None:
    """Only a 404 means the server has no such API; any other error reaches the caller."""
    fake.routes["/api/v0/models"] = _Route(status=500, body=b'{"error": "boom"}')
    with pytest.raises(lm.HttpStatusError) as caught:
        lm.Server(fake.url).model_states()
    assert caught.value.status == 500
