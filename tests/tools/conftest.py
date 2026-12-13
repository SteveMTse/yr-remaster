"""Fixtures for the tests of the local-model runner: a fake LM Studio, and this Mac kept out of reach."""

from __future__ import annotations

import pathlib
import sys
from collections.abc import Iterator

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "llm"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import host
from fake_lmstudio import FakeLMStudio


@pytest.fixture
def this_mac(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep a test away from the real lms command and sysctl; a module asks for it with `pytestmark`."""
    monkeypatch.setattr(host, "models_on_this_mac", set)
    monkeypatch.setattr(host, "memory_pressure", lambda: 1)

    def no_reload(*args: object) -> host.Outcome:
        raise AssertionError(f"reload_model called with {args}")

    monkeypatch.setattr(host, "reload_model", no_reload)


@pytest.fixture
def fake() -> Iterator[FakeLMStudio]:
    """A fake LM Studio serving on 127.0.0.1; a module's own `fake` fixture takes its place there.

    After a test that passed, it checks the runner sent nothing a real server would mishandle, such as a
    request past the window or to a model that isn't loaded, even where the test doesn't look.
    """
    server = FakeLMStudio()
    server.start()
    try:
        yield server
    finally:
        server.stop()
    assert server.violations == [], server.violations
