"""LM Studio's HTTP API, as delegation uses it (docs/design/llm-continuation.md).

JSON requests, streamed replies (server-sent events) with a first-token and an idle timeout, and the facts of
the loaded models: engine, window, parallel slots and reasoning options. Standard library only.
"""

from __future__ import annotations

import http
import http.client
import json
import os
import socket
import urllib.parse
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

DEFAULT_BASE_URL = "http://localhost:1234"


class DelegationError(RuntimeError):
    """LM Studio is unreachable, returned an error, or the request is invalid."""


class ServerUnreachable(DelegationError):
    """The server did not answer at all: down, restarting, or its name does not resolve."""


class HttpStatusError(DelegationError):
    """LM Studio answered with an HTTP error status."""

    def __init__(self, message: str, *, status: int, body: str = "") -> None:
        super().__init__(message)
        self.status = status
        self.body = body


class ReplyCut(DelegationError):
    """A reply ended before it was whole: the connection broke, or nothing came within the timeout."""

    def __init__(self, message: str, *, stalled: bool) -> None:
        super().__init__(message)
        self.stalled = stalled


class StreamFailed(DelegationError):
    """The server reported an error in the middle of a streamed reply: the engine failed while generating."""


def base_url() -> str:
    """The server to use: LMSTUDIO_BASE_URL, else this Mac's. A trailing /v1 is tolerated."""
    url = os.environ.get("LMSTUDIO_BASE_URL", DEFAULT_BASE_URL).rstrip("/")
    return url.removesuffix("/v1")


def request_headers() -> dict[str, str]:
    """JSON headers, with the API token when LM Studio's "Require Authentication" is on."""
    headers = {"Content-Type": "application/json"}
    token = os.environ.get("LMSTUDIO_API_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


@dataclass(frozen=True)
class ModelState:
    """One model as LM Studio's /api/v0/models reports it, with its load state and context lengths."""

    id: str
    state: str
    loaded_context: int | None
    max_context: int | None


@dataclass(frozen=True)
class LoadedModel:
    """One loaded instance as LM Studio's /api/v1/models reports it."""

    id: str
    key: str
    engine: str
    window: int
    parallel: int
    architecture: str
    reasoning_options: tuple[str, ...]
    reasoning_default: str | None


def _optional_int(value: Any) -> int | None:
    """Return `value` when LM Studio sent an integer, else None (missing or of another type)."""
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value


def parse_loaded_models(data: dict[str, Any]) -> list[LoadedModel]:
    """The loaded instances in a /api/v1/models reply; models with no instance are not loaded."""
    loaded: list[LoadedModel] = []
    for model in data.get("models") or []:
        if not isinstance(model, dict) or not model.get("key"):
            continue
        capabilities = model.get("capabilities")
        reasoning = capabilities.get("reasoning") if isinstance(capabilities, dict) else None
        if not isinstance(reasoning, dict):
            reasoning = {}
        options = tuple(o for o in reasoning.get("allowed_options") or [] if isinstance(o, str))
        default = reasoning.get("default")
        for instance in model.get("loaded_instances") or []:
            if not isinstance(instance, dict) or not instance.get("id"):
                continue
            raw_config = instance.get("config")
            config: dict[str, Any] = raw_config if isinstance(raw_config, dict) else {}
            window = _optional_int(config.get("context_length"))
            if window is None:
                continue
            loaded.append(
                LoadedModel(
                    id=str(instance["id"]),
                    key=str(model["key"]),
                    engine=str(instance.get("engine") or ""),
                    window=window,
                    parallel=_optional_int(config.get("parallel")) or 1,
                    architecture=str(model.get("architecture") or ""),
                    reasoning_options=options,
                    reasoning_default=str(default) if isinstance(default, str) else None,
                )
            )
    return loaded


def instance_for(models: list[LoadedModel], name: str) -> LoadedModel | None:
    """The instance a request naming `name` reaches: the one of that id, else one of the model of that key.

    LM Studio names a model loaded again beside an instance it hasn't freed `<key>:2`. Which of several
    instances a request naming the key reaches is the server's choice, so a prompt must fit the smallest.
    """
    named = next((m for m in models if m.id == name), None)
    if named is not None:
        return named
    return min((m for m in models if m.key == name), key=lambda m: m.window, default=None)


class Server:
    """One LM Studio server. Every request opens its own connection, so a closed stream frees its slot."""

    def __init__(self, url: str | None = None) -> None:
        self.url = url or base_url()
        parts = urllib.parse.urlsplit(self.url)
        self._https = parts.scheme == "https"
        self._host = parts.hostname or "localhost"
        self._port = parts.port or (443 if self._https else 80)
        self._prefix = parts.path.rstrip("/")

    def _connection(self, timeout: float) -> http.client.HTTPConnection:
        if self._https:
            return http.client.HTTPSConnection(self._host, self._port, timeout=timeout)
        return http.client.HTTPConnection(self._host, self._port, timeout=timeout)

    def _unreachable(self, path: str, error: BaseException) -> ServerUnreachable:
        return ServerUnreachable(
            f"Cannot reach LM Studio at {self.url} for {path} ({error}). Start it with `lms server start` "
            "or the Developer tab's server switch, and check LMSTUDIO_BASE_URL."
        )

    def _open(
        self, method: str, path: str, payload: dict[str, Any] | None, timeout: float
    ) -> tuple[http.client.HTTPConnection, http.client.HTTPResponse, socket.socket | None]:
        """Send a request; return the connection, the response, and the socket the response reads from.

        The socket is kept apart because http.client lets go of it for a reply of unknown length, a stream.
        """
        body = json.dumps(payload).encode("utf-8") if payload is not None else None
        conn = self._connection(timeout)
        try:
            conn.request(method, self._prefix + path, body=body, headers=request_headers())
            sock = conn.sock
            response = conn.getresponse()
        except TimeoutError as e:
            conn.close()
            raise ReplyCut(
                f"LM Studio at {self.url} sent nothing for {timeout:g} s on {path}.", stalled=True
            ) from e
        except (OSError, http.client.HTTPException) as e:
            conn.close()
            raise self._unreachable(path, e) from e
        if response.status != http.HTTPStatus.OK:
            try:
                text = response.read().decode("utf-8", errors="replace")[:2000]
            except (OSError, http.client.HTTPException):
                text = ""
            response.close()
            conn.close()
            raise HttpStatusError(
                f"LM Studio returned HTTP {response.status} for {path}: {text}",
                status=response.status,
                body=text,
            )
        return conn, response, sock

    def request_json(
        self, method: str, path: str, payload: dict[str, Any] | None = None, timeout: float = 30
    ) -> dict[str, Any]:
        """Send one request and return its JSON object."""
        conn, response, _ = self._open(method, path, payload, timeout)
        try:
            raw = response.read()
        except TimeoutError as e:
            raise ReplyCut(f"LM Studio at {self.url} stopped answering {path}.", stalled=True) from e
        except (OSError, http.client.HTTPException) as e:
            raise ReplyCut(f"The reply from {self.url} broke on {path} ({e}).", stalled=False) from e
        finally:
            response.close()
            conn.close()
        try:
            parsed: Any = json.loads(raw.decode("utf-8"))
        except ValueError as e:
            raise DelegationError(f"LM Studio sent something other than JSON for {path}.") from e
        if not isinstance(parsed, dict):
            raise DelegationError(f"Unexpected non-object JSON from LM Studio for {path}.")
        return parsed

    def stream(
        self,
        path: str,
        payload: dict[str, Any],
        *,
        on_event: Callable[[dict[str, Any]], bool],
        first_token_timeout: float,
        idle_timeout: float,
    ) -> bool:
        """POST `payload` as a stream and pass each event's JSON object to `on_event`.

        Returns True when the server ended the stream, False when `on_event` returned False to stop it: the
        connection is then closed, which ends the generation and frees the slot. Waits up to
        `first_token_timeout` for the first event (prompt processing comes first), then up to `idle_timeout`
        between events. Raises ReplyCut when the stream breaks or stalls, StreamFailed when the server reports
        an error in it.
        """
        conn, response, sock = self._open("POST", path, dict(payload, stream=True), first_token_timeout)
        started = False
        try:
            while True:
                try:
                    line = response.readline()
                except TimeoutError as e:
                    waited = idle_timeout if started else first_token_timeout
                    raise ReplyCut(
                        f"LM Studio at {self.url} sent no token for {waited:g} s on {path}.", stalled=True
                    ) from e
                except (OSError, http.client.HTTPException) as e:
                    raise ReplyCut(f"The stream from {self.url} broke on {path} ({e}).", stalled=False) from e
                if not line:
                    raise ReplyCut(
                        f"The stream from {self.url} ended before its last event on {path}.", stalled=False
                    )
                text = line.decode("utf-8", errors="replace").strip()
                if not text.startswith("data:"):
                    continue
                data = text[5:].strip()
                if data == "[DONE]":
                    return True
                event = _event(data)
                if not started:
                    started = True
                    if sock is not None:
                        sock.settimeout(idle_timeout)
                if not on_event(event):
                    return False
        finally:
            # Closing the response ends the generation, which frees the model's slot.
            response.close()
            conn.close()

    def model_states(self) -> list[ModelState] | None:
        """Every model the server knows about; None when it has no /api/v0/models API."""
        try:
            data = self.request_json("GET", "/api/v0/models", timeout=10)
        except HttpStatusError as e:
            if e.status == http.HTTPStatus.NOT_FOUND:
                return None
            raise
        states: list[ModelState] = []
        for entry in data.get("data") or []:
            if not isinstance(entry, dict) or not entry.get("id"):
                continue
            states.append(
                ModelState(
                    id=str(entry["id"]),
                    state=str(entry.get("state", "")),
                    loaded_context=_optional_int(entry.get("loaded_context_length")),
                    max_context=_optional_int(entry.get("max_context_length")),
                )
            )
        return states

    def loaded_models(self) -> list[LoadedModel] | None:
        """The loaded instances; None when the server has no /api/v1/models API (LM Studio before 0.4)."""
        try:
            data = self.request_json("GET", "/api/v1/models", timeout=10)
        except HttpStatusError as e:
            if e.status == http.HTTPStatus.NOT_FOUND:
                return None
            raise
        return parse_loaded_models(data)

    def list_models(self) -> list[str]:
        """The model ids the server can serve."""
        data = self.request_json("GET", "/v1/models")
        return [str(m["id"]) for m in data.get("data", []) if isinstance(m, dict) and m.get("id")]

    def reachable(self) -> bool:
        """True when the server answers its model list."""
        try:
            self.request_json("GET", "/v1/models", timeout=10)
        except DelegationError:
            return False
        return True


def _event(data: str) -> dict[str, Any]:
    """One event's JSON object; an error event becomes StreamFailed."""
    try:
        event: Any = json.loads(data)
    except ValueError as e:
        raise StreamFailed(f"LM Studio sent an event that is not JSON: {data[:200]}") from e
    if not isinstance(event, dict):
        raise StreamFailed(f"LM Studio sent an event that is not an object: {data[:200]}")
    if "error" in event:
        error = event["error"]
        message = error.get("message") if isinstance(error, dict) else error
        raise StreamFailed(f"LM Studio failed while generating: {message}")
    return event
