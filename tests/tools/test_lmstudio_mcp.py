"""Tests for tools/llm/lmstudio_mcp.py: its MCP tools call delegate.py as the command line does."""

from __future__ import annotations

import pathlib
import sys
from typing import Any

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "llm"))

import delegate
import lmstudio_mcp


def test_list_local_models_reports_an_error_as_its_one_item(monkeypatch: pytest.MonkeyPatch) -> None:
    """Ensures the MCP client receives a descriptive error message instead of a tool execution failure."""

    def down() -> list[str]:
        raise delegate.DelegationError("LM Studio is down")

    monkeypatch.setattr(delegate, "list_models", down)
    assert lmstudio_mcp.list_local_models() == ["ERROR: LM Studio is down"]


def test_delegate_task_passes_empty_fields_on_as_none(monkeypatch: pytest.MonkeyPatch) -> None:
    """An MCP client sends empty strings for the fields it leaves out; delegate.py must get None for them."""
    calls: list[tuple[str, dict[str, Any]]] = []

    def record(task: str, **options: Any) -> dict[str, Any]:
        calls.append((task, options))
        return {"task_id": "t"}

    monkeypatch.setattr(delegate, "delegate", record)

    result = lmstudio_mcp.delegate_task("Write the soldier")

    assert result == {"task_id": "t"}
    assert calls == [
        (
            "Write the soldier",
            {
                "context_paths": [],
                "model": None,
                "out_path": None,
                "task_id": None,
                "temperature": 0.2,
                "extract": True,
                "reasoning_effort": "max",
                "expect_code_blocks": 0,
                "expect_regex": [],
                "fresh": False,
            },
        )
    ]


def test_delegate_task_returns_an_error_instead_of_raising(monkeypatch: pytest.MonkeyPatch) -> None:
    """The MCP client reads why a task failed from the tool's result, not from a failed call."""

    def refuse(*_: object, **__: object) -> Any:
        raise delegate.DelegationError("model not loaded")

    monkeypatch.setattr(delegate, "delegate", refuse)

    result = lmstudio_mcp.delegate_task("Write the soldier", task_id="0001")
    assert result == {"error": "model not loaded"}
