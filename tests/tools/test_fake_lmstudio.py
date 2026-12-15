"""Tests for the rules of the fake LM Studio that the runner's tests rely on."""

from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "llm"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import formats
from fake_lmstudio import cut_between_tokens

CLOSE = formats.QWEN4.reasoning_close


@pytest.mark.parametrize(
    ("budget", "kept"),
    [
        (0, ""),
        (3, "abc"),
        (4, "abc"),
        (3 + len(CLOSE) - 1, "abc"),
        (3 + len(CLOSE), "abc" + CLOSE),
        (99, "abc" + CLOSE + "def"),
    ],
)
def test_a_reply_is_never_cut_inside_a_control_token(budget: int, kept: str) -> None:
    """A server cuts between tokens, and each marker is one: a runner never gets half of one to handle."""
    assert cut_between_tokens("abc" + CLOSE + "def", budget, formats.QWEN4.control_token) == kept
