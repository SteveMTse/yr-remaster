"""Tests for tools/llm/delegate.py against an in-process fake LM Studio server."""

from __future__ import annotations

import http.client
import json
import pathlib
import sys
import threading
import urllib.error
import urllib.request
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any, ClassVar, NoReturn

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "llm"))

import delegate


class _FakeLMStudio(BaseHTTPRequestHandler):
    reply: ClassVar[str] = "```yaml\nTSOLDIER:\n\tInherits: ^Soldier\n```\n"
    finish_reason: ClassVar[str] = "stop"
    reasoning: ClassVar[str] = ""
    last_request: ClassVar[dict[str, Any]] = {}
    # LM Studio's own model list (/api/v0/models); None for a server without that API. Entries
    # are Any so that a test can serve malformed ones.
    models: ClassVar[list[Any] | None] = None
    chat_status: ClassVar[int] = 200

    def log_message(self, *args: Any) -> None:
        pass

    def _send(self, obj: dict[str, Any], code: int = 200) -> None:
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path == "/v1/models":
            self._send({"data": [{"id": "coder-a"}, {"id": "coder-b"}]})
        elif self.path == "/api/v0/models" and self.models is not None:
            self._send({"object": "list", "data": self.models})
        else:
            self._send({"error": "not found"}, 404)

    def do_POST(self) -> None:
        length = int(self.headers["Content-Length"])
        type(self).last_request = json.loads(self.rfile.read(length))
        if self.chat_status != 200:
            self._send({"error": "the model crashed"}, self.chat_status)
            return
        self._send(
            {
                "choices": [
                    {
                        "message": {"content": self.reply, "reasoning_content": self.reasoning},
                        "finish_reason": self.finish_reason,
                    }
                ],
                "usage": {"prompt_tokens": 10, "completion_tokens": 5},
            }
        )


@pytest.fixture
def server(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path) -> Iterator[type[_FakeLMStudio]]:
    httpd = HTTPServer(("127.0.0.1", 0), _FakeLMStudio)
    thread = threading.Thread(target=httpd.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
    thread.start()
    monkeypatch.setenv("LMSTUDIO_BASE_URL", f"http://127.0.0.1:{httpd.server_port}/v1")
    monkeypatch.delenv("LMSTUDIO_MODEL", raising=False)
    monkeypatch.setattr(delegate, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(delegate, "DELEGATION_DIR", tmp_path / ".delegation")
    _FakeLMStudio.reply = "```yaml\nTSOLDIER:\n\tInherits: ^Soldier\n```\n"
    _FakeLMStudio.finish_reason = "stop"
    _FakeLMStudio.reasoning = ""
    _FakeLMStudio.last_request = {}
    _FakeLMStudio.models = None
    _FakeLMStudio.chat_status = 200
    yield _FakeLMStudio
    httpd.shutdown()
    httpd.server_close()


@pytest.fixture
def sleeps(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """Record the retry delays instead of waiting them out."""
    delays: list[float] = []
    monkeypatch.setattr("time.sleep", delays.append)
    return delays


def refuse_connections(monkeypatch: pytest.MonkeyPatch, times: int | None) -> None:
    """Make the next `times` requests (all of them when None) fail as if the server were down."""
    real = urllib.request.urlopen
    left = [times]

    def urlopen(*args: Any, **kwargs: Any) -> Any:
        if left[0] is None or left[0] > 0:
            if left[0] is not None:
                left[0] -= 1
            raise urllib.error.URLError(ConnectionRefusedError(61, "Connection refused"))
        return real(*args, **kwargs)

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)


@pytest.mark.usefixtures("server")
def test_list_models() -> None:
    assert delegate.list_models() == ["coder-a", "coder-b"]


def test_delegate_extracts_code_and_logs(server: type[_FakeLMStudio], tmp_path: pathlib.Path) -> None:
    ctx = tmp_path / "rules.yaml"
    ctx.write_text("^Soldier:\n\tHealth:\n", encoding="utf-8")
    result = delegate.delegate("Write the test soldier", context_paths=[str(ctx)], task_id="t1")

    out = tmp_path / ".delegation" / "out" / "t1.txt"
    assert out.read_text(encoding="utf-8") == "TSOLDIER:\n\tInherits: ^Soldier\n"
    assert result["model"] == "coder-a"
    assert result["code_blocks"] == 1
    assert result["warnings"] == []
    sent = server.last_request["messages"][1]["content"]
    assert "===== FILE: rules.yaml =====" in sent
    log_lines = (tmp_path / ".delegation" / "log.jsonl").read_text(encoding="utf-8").splitlines()
    assert json.loads(log_lines[0])["task_id"] == "t1"


def test_delegate_warns_on_truncation_and_todo(server: type[_FakeLMStudio]) -> None:
    server.reply = "```lua\n-- TODO(delegate): missing API\n```"
    server.finish_reason = "length"
    result = delegate.delegate("x", task_id="t2", model="coder-b")
    warnings = " ".join(result["warnings"])
    assert "max_tokens" in warnings
    assert "TODO(delegate)" in warnings
    assert result["model"] == "coder-b"


def test_delegate_warns_when_only_reasoning_comes_back(
    server: type[_FakeLMStudio], tmp_path: pathlib.Path
) -> None:
    server.reply = ""
    server.reasoning = "Let me think about the manifest format first."
    result = delegate.delegate("x", task_id="t3")

    assert any("no answer, only reasoning" in warning for warning in result["warnings"])
    raw = (tmp_path / ".delegation" / "raw" / "t3.md").read_text(encoding="utf-8")
    assert "## Reasoning\n\nLet me think about the manifest format first." in raw


def test_delegate_warns_when_nothing_comes_back(server: type[_FakeLMStudio]) -> None:
    server.reply = ""
    server.reasoning = ""
    result = delegate.delegate("x", task_id="t4")

    assert any("no answer, nothing at all" in warning for warning in result["warnings"])


def test_delegate_sends_the_reasoning_effort_only_when_asked(server: type[_FakeLMStudio]) -> None:
    delegate.delegate("x", task_id="t5")
    assert "reasoning_effort" not in server.last_request

    result = delegate.delegate("x", task_id="t6", reasoning_effort="none")
    assert server.last_request["reasoning_effort"] == "none"
    assert result["reasoning_effort"] == "none"


@pytest.mark.usefixtures("server")
def test_cli_passes_the_reasoning_effort_on(capsys: pytest.CaptureFixture[str]) -> None:
    assert delegate.main(["--task", "x", "--task-id", "t7", "--reasoning-effort", "low"]) == 0
    assert _FakeLMStudio.last_request["reasoning_effort"] == "low"
    assert json.loads(capsys.readouterr().out)["reasoning_effort"] == "low"


@pytest.mark.usefixtures("server")
def test_cli_refuses_an_unknown_reasoning_effort() -> None:
    with pytest.raises(SystemExit):
        delegate.main(["--task", "x", "--reasoning-effort", "max"])


@pytest.mark.parametrize("name", ["ra2.mix", ".env", "LANGMD.CSF", "id_ed25519"])
@pytest.mark.usefixtures("server")
def test_refuses_game_data_and_secrets(tmp_path: pathlib.Path, name: str) -> None:
    blocked = tmp_path / name
    blocked.write_text("x", encoding="utf-8")
    with pytest.raises(delegate.DelegationError, match="never context"):
        delegate.delegate("x", context_paths=[str(blocked)])


@pytest.mark.usefixtures("server")
def test_refuses_binary_context(tmp_path: pathlib.Path) -> None:
    binary = tmp_path / "blob.dat"
    binary.write_bytes(b"\x00\x01\x02")
    with pytest.raises(delegate.DelegationError, match="binary"):
        delegate.delegate("x", context_paths=[str(binary)])


def test_context_budget_truncates(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(delegate, "REPO_ROOT", tmp_path)
    big = tmp_path / "big.txt"
    big.write_text("a" * 50, encoding="utf-8")
    text, manifest = delegate.build_context([str(big)], max_chars=10)
    assert "(TRUNCATED)" in text
    assert manifest == [{"path": "big.txt", "chars": 10, "truncated": True}]


def test_strip_thinking_and_extract_multiple_blocks() -> None:
    raw = "<think>plan</think>```a\nX\n```\ntext\n```b\nY\n```"
    code, n = delegate.extract_code(delegate.strip_thinking(raw))
    assert (code, n) == ("X\nY\n", 2)


def test_unreachable_server_gives_clear_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LMSTUDIO_BASE_URL", "http://127.0.0.1:1")
    with pytest.raises(delegate.DelegationError, match="Cannot reach LM Studio"):
        delegate.list_models()


@pytest.mark.usefixtures("server")
def test_cli_exit_codes(capsys: pytest.CaptureFixture[str]) -> None:
    assert delegate.main(["--list-models"]) == 0
    assert "coder-a" in capsys.readouterr().out
    assert delegate.main(["--task", "x", "--task-id", "t3"]) == 0


def test_retry_delay_doubles_up_to_five_minutes() -> None:
    assert [delegate.retry_delay(i) for i in range(7)] == [
        10,
        20,
        40,
        80,
        160,
        300,
        300,
    ]


def test_an_unreachable_server_is_retried(
    server: type[_FakeLMStudio],
    monkeypatch: pytest.MonkeyPatch,
    sleeps: list[float],
    capsys: pytest.CaptureFixture[str],
) -> None:
    refuse_connections(monkeypatch, 2)
    result: dict[str, Any] = delegate.delegate("x", model="coder-a", task_id="t1")
    assert result["retries_used"] == 2
    assert server.last_request["model"] == "coder-a"
    assert sleeps == [10, 20]
    assert "Retrying in 10 s (retry 1 of 6)." in capsys.readouterr().err


@pytest.mark.usefixtures("server")
def test_retries_run_out(
    monkeypatch: pytest.MonkeyPatch,
    sleeps: list[float],
) -> None:
    refuse_connections(monkeypatch, None)
    with pytest.raises(delegate.ServerUnreachable, match="Cannot reach LM Studio"):
        delegate.delegate("x", model="coder-a", retries=2)
    assert sleeps == [10, 20]


@pytest.mark.usefixtures("server")
def test_no_retries_when_asked_for_none(
    monkeypatch: pytest.MonkeyPatch,
    sleeps: list[float],
) -> None:
    refuse_connections(monkeypatch, None)
    with pytest.raises(delegate.ServerUnreachable, match="Cannot reach LM Studio"):
        delegate.delegate("x", model="coder-a", retries=0)
    assert sleeps == []


def test_an_http_error_is_not_retried(
    server: type[_FakeLMStudio],
    sleeps: list[float],
) -> None:
    server.chat_status = 500
    with pytest.raises(delegate.HttpStatusError) as exc:
        delegate.delegate("x", model="coder-a")
    assert exc.value.status == 500
    assert sleeps == []


@pytest.mark.usefixtures("server")
def test_a_timeout_is_not_retried(monkeypatch: pytest.MonkeyPatch, sleeps: list[float]) -> None:
    def urlopen(*_: object, **__: object) -> NoReturn:
        raise TimeoutError

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    with pytest.raises(delegate.DelegationError, match="took longer than") as exc:
        delegate.delegate("x", model="coder-a")
    assert not isinstance(exc.value, delegate.ServerUnreachable)
    assert sleeps == []


def test_an_answer_cut_off_by_the_server_going_away_is_retried(
    server: type[_FakeLMStudio], monkeypatch: pytest.MonkeyPatch, sleeps: list[float]
) -> None:
    real = urllib.request.urlopen
    calls: list[int] = []

    def urlopen(*args: Any, **kwargs: Any) -> Any:
        calls.append(1)
        if len(calls) == 1:
            raise http.client.IncompleteRead(b'{"choi')
        return real(*args, **kwargs)

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    result = delegate.delegate("x", model="coder-a")
    assert result["retries_used"] == 1
    assert sleeps == [10]
    assert server.last_request["model"] == "coder-a"


def test_a_model_that_is_not_loaded_is_refused(
    server: type[_FakeLMStudio],
) -> None:
    server.models = [{"id": "coder-a", "state": "not-loaded", "max_context_length": 8192}]
    with pytest.raises(delegate.DelegationError, match="is not loaded"):
        delegate.delegate("x", model="coder-a")
    assert server.last_request == {}


def test_an_unknown_model_is_refused(
    server: type[_FakeLMStudio],
) -> None:
    server.models = [{"id": "other", "state": "loaded", "max_context_length": 8192}]
    with pytest.raises(delegate.DelegationError, match="has no model"):
        delegate.delegate("x", model="coder-a")


def test_a_prompt_that_does_not_fit_is_refused(
    server: type[_FakeLMStudio],
) -> None:
    server.models = [
        {
            "id": "coder-a",
            "state": "loaded",
            "loaded_context_length": 2000,
            "max_context_length": 8192,
        }
    ]
    with pytest.raises(delegate.DelegationError, match="do not fit") as exc:
        delegate.delegate("x" * 1000, model="coder-a", max_tokens=1500)
    assert "Lower --max-tokens to" in str(exc.value)
    assert server.last_request == {}


def test_a_prompt_that_alone_does_not_fit_is_refused(
    server: type[_FakeLMStudio],
) -> None:
    server.models = [
        {
            "id": "coder-a",
            "state": "loaded",
            "loaded_context_length": 1000,
            "max_context_length": 8192,
        }
    ]
    with pytest.raises(delegate.DelegationError, match="The prompt alone"):
        delegate.delegate("x" * 5000, model="coder-a")


def test_a_prompt_that_fits_is_sent(
    server: type[_FakeLMStudio],
) -> None:
    server.models = [
        {
            "id": "coder-a",
            "state": "loaded",
            "loaded_context_length": 100000,
            "max_context_length": 262144,
        }
    ]
    result: dict[str, Any] = delegate.delegate("x", model="coder-a", max_tokens=500)
    assert result["retries_used"] == 0
    assert server.last_request["max_tokens"] == 500


def test_list_models_shows_state_and_context(
    server: type[_FakeLMStudio],
    capsys: pytest.CaptureFixture[str],
) -> None:
    server.models = [
        {
            "id": "a",
            "state": "loaded",
            "loaded_context_length": 8192,
            "max_context_length": 262144,
        },
        {
            "id": "b",
            "state": "not-loaded",
            "max_context_length": 4096,
        },
    ]
    delegate.main(["--list-models"])
    lines: list[str] = capsys.readouterr().out.strip().splitlines()
    assert lines == [
        "a  loaded  8192 of 262144 tokens",
        "b  not-loaded",
    ]


def test_list_models_without_the_rest_api_lists_ids(
    server: type[_FakeLMStudio],
    capsys: pytest.CaptureFixture[str],
) -> None:
    server.models = None
    delegate.main(["--list-models"])
    lines: list[str] = capsys.readouterr().out.strip().splitlines()
    assert lines == ["coder-a", "coder-b"]


@pytest.mark.usefixtures("server")
def test_the_answer_is_saved_whole_and_no_partial_file_is_left() -> None:
    result = delegate.delegate("x", task_id="t2")
    assert (delegate.REPO_ROOT / result["out"]).read_text() == "TSOLDIER:\n\tInherits: ^Soldier\n"
    assert (delegate.REPO_ROOT / result["raw"]).is_file()
    assert list(delegate.DELEGATION_DIR.rglob("*.partial")) == []


def test_negative_retries_are_a_usage_error() -> None:
    with pytest.raises(SystemExit) as exc:
        delegate.main(["--task", "x", "--retries", "-1"])
    assert exc.value.code == 2


def test_list_models_without_a_maximum_shows_the_loaded_context(
    server: type[_FakeLMStudio], capsys: pytest.CaptureFixture[str]
) -> None:
    server.models = [{"id": "a", "state": "loaded", "loaded_context_length": 8192}]
    delegate.main(["--list-models"])
    assert capsys.readouterr().out.splitlines() == ["a  loaded  8192 tokens"]


def test_strip_thinking_keeps_tags_the_answer_quotes() -> None:
    answer = 'pattern = r"<think>.*?</think>"'
    assert delegate.strip_thinking(f"<think>\nplan\n</think>\n\n{answer}") == answer
    assert delegate.strip_thinking(answer) == answer


def test_build_context_refuses_a_missing_file_and_a_directory(tmp_path: pathlib.Path) -> None:
    """A task sent without the context it names would be drafted blind."""
    with pytest.raises(delegate.DelegationError, match="Context file not found"):
        delegate.build_context([str(tmp_path / "missing.py")], 1000)

    with pytest.raises(delegate.DelegationError, match="is a directory"):
        delegate.build_context([str(tmp_path)], 1000)


def test_main_without_a_task_prints_usage_and_fails(capsys: pytest.CaptureFixture[str]) -> None:
    """A run with nothing to do must fail loudly, not print an empty result."""
    assert delegate.main([]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith("usage:")
    assert "[delegate] give --task, --task-file or --list-models" in captured.err


def test_headers_carry_the_api_token_only_when_one_is_set(monkeypatch: pytest.MonkeyPatch) -> None:
    """A server that needs a token gets it, and no other gets an empty one."""
    monkeypatch.delenv("LMSTUDIO_API_TOKEN", raising=False)
    assert delegate._headers() == {"Content-Type": "application/json"}

    monkeypatch.setenv("LMSTUDIO_API_TOKEN", "")
    assert delegate._headers() == {"Content-Type": "application/json"}

    monkeypatch.setenv("LMSTUDIO_API_TOKEN", "abc")
    assert delegate._headers() == {
        "Content-Type": "application/json",
        "Authorization": "Bearer abc",
    }


def test_an_empty_task_is_refused_before_anything_is_sent() -> None:
    """A blank task would only buy a guess."""
    with pytest.raises(delegate.DelegationError, match="Task text is empty"):
        delegate.delegate(" \n\t ")


def test_main_reports_a_missing_context_file_as_an_error(
    tmp_path: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A task must not go out without the context it names."""
    missing = tmp_path / "missing.py"

    code = delegate.main(["--task", "x", "--model", "m", "--context", str(missing)])

    assert code == 2

    captured = capsys.readouterr()
    assert captured.out == ""
    assert f"[delegate] ERROR: Context file not found: {missing}" in captured.err


def test_warnings_say_when_context_was_cut_to_fit() -> None:
    """A draft written from cut context may miss what the cut part said."""
    completion = delegate.Completion(
        text="```python\nx = 1\n```",
        finish_reason="stop",
        usage={},
        seconds=1.0,
    )
    assert delegate._warnings("x = 1", completion, 1, [{"truncated": False}, {"truncated": True}]) == [
        "Some context was truncated to fit the budget."
    ]
    assert delegate._warnings("x = 1", completion, 1, [{"truncated": False}]) == []


def test_resolve_model_refuses_when_nothing_is_loaded(monkeypatch: pytest.MonkeyPatch) -> None:
    """Sending a task to no model at all must fail before it is sent."""
    monkeypatch.delenv("LMSTUDIO_MODEL", raising=False)
    monkeypatch.setattr(delegate, "list_models", lambda: [])
    with pytest.raises(delegate.DelegationError, match="LM Studio lists none"):
        delegate._resolve_model(None)


def test_build_context_reads_a_relative_path_from_the_repository() -> None:
    """A task names its context from the repository's root, wherever it was started."""
    text, manifest = delegate.build_context(["tools/llm/delegate.py"], 20)
    assert manifest == [{"path": "tools/llm/delegate.py", "chars": 20, "truncated": True}]
    assert "===== FILE: tools/llm/delegate.py (TRUNCATED) =====" in text


def test_display_path_is_relative_inside_the_repository_only(tmp_path: pathlib.Path) -> None:
    """Paths inside the repository stay short; others stay whole, not mangled."""
    assert (
        delegate._display_path(delegate.REPO_ROOT / "tools" / "llm" / "delegate.py")
        == "tools/llm/delegate.py"
    )
    assert delegate._display_path(tmp_path / "notes.md") == (tmp_path / "notes.md").as_posix()


def test_model_states_skips_entries_without_an_id(server: type[_FakeLMStudio]) -> None:
    """An entry the tool can't name is skipped, and a context length that isn't a number is unknown."""
    server.models = [
        "not an object",
        {"state": "loaded"},
        {"id": "", "state": "loaded"},
        {"id": "kept", "state": "loaded", "loaded_context_length": 8192, "max_context_length": "large"},
    ]
    assert delegate.model_states() == [
        delegate.ModelState(id="kept", state="loaded", loaded_context=8192, max_context=None),
    ]


def test_model_states_passes_on_an_error_other_than_not_found(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Only a 404 means the server has no such API; any other error reaches the caller."""

    def fail(*_: object, **__: object) -> dict[str, Any]:
        raise delegate.HttpStatusError("LM Studio returned HTTP 500 for /api/v0/models: boom", status=500)

    monkeypatch.setattr(delegate, "_http_json", fail)

    with pytest.raises(delegate.HttpStatusError) as caught:
        delegate.model_states()

    assert caught.value.status == 500


def test_a_reply_that_is_not_a_json_object_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    """A server that answers with a JSON array instead of an object must fail loudly, not crash on `.get`."""

    class Reply:
        def __enter__(self) -> Reply:
            return self

        def __exit__(self, *_: object, **__: object) -> None:
            return None

        def read(self) -> bytes:
            return b"[1, 2]"

    monkeypatch.setattr(urllib.request, "urlopen", lambda *_, **__: Reply())

    with pytest.raises(delegate.DelegationError, match="Unexpected non-object JSON"):
        delegate.list_models()


def test_a_reply_without_choices_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    """An answer with no choices fails with the reply in the message, not an IndexError."""
    monkeypatch.setattr(delegate, "_http_json", lambda *_, **__: {"choices": []})
    with pytest.raises(delegate.DelegationError, match="Unexpected response shape"):
        delegate._complete("coder-a", "task", temperature=0.2, max_tokens=10, timeout=5)


@pytest.mark.usefixtures("server")
def test_a_relative_out_path_is_taken_from_the_repository(tmp_path: pathlib.Path) -> None:
    """A relative --out must resolve against the repository, not the caller's working directory."""
    result = delegate.delegate("Write the test soldier", task_id="t3", out_path="drafts/soldier.yaml")

    out = tmp_path / "drafts" / "soldier.yaml"
    assert out.read_text(encoding="utf-8") == "TSOLDIER:\n\tInherits: ^Soldier\n"
    assert result["out"] == "drafts/soldier.yaml"


def test_cli_names_a_task_after_its_file(
    server: type[_FakeLMStudio], tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A task file's name is its id unless --task-id says otherwise, so its drafts are easy to find."""
    task = tmp_path / "0999-soldier.md"
    task.write_text("Write the test soldier", encoding="utf-8")
    assert delegate.main(["--task-file", str(task)]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["task_id"] == "0999-soldier"
    assert (tmp_path / ".delegation" / "out" / "0999-soldier.txt").is_file()
    assert "Write the test soldier" in server.last_request["messages"][1]["content"]
