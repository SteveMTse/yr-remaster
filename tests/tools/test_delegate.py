"""Tests for tools/llm/delegate.py against an in-process fake LM Studio server."""

from __future__ import annotations

import json
import pathlib
import sys
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any, ClassVar

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "llm"))

import delegate


class _FakeLMStudio(BaseHTTPRequestHandler):
    reply: ClassVar[str] = "```yaml\nTSOLDIER:\n\tInherits: ^Soldier\n```\n"
    finish_reason: ClassVar[str] = "stop"
    reasoning: ClassVar[str] = ""
    last_request: ClassVar[dict[str, Any]] = {}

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
        else:
            self._send({"error": "not found"}, 404)

    def do_POST(self) -> None:
        length = int(self.headers["Content-Length"])
        type(self).last_request = json.loads(self.rfile.read(length))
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
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    monkeypatch.setenv("LMSTUDIO_BASE_URL", f"http://127.0.0.1:{httpd.server_port}/v1")
    monkeypatch.delenv("LMSTUDIO_MODEL", raising=False)
    monkeypatch.setattr(delegate, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(delegate, "DELEGATION_DIR", tmp_path / ".delegation")
    _FakeLMStudio.reply = "```yaml\nTSOLDIER:\n\tInherits: ^Soldier\n```\n"
    _FakeLMStudio.finish_reason = "stop"
    _FakeLMStudio.reasoning = ""
    yield _FakeLMStudio
    httpd.shutdown()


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
