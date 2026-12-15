"""Tests for the choice of reasoning effort: the value a request sends for the option meant."""

from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "llm"))

import effort


@pytest.mark.parametrize(
    ("requested", "options", "default", "expected"),
    [
        ("max", ("off", "low", "high", "xhigh", "on"), "high", ("xhigh", "xhigh")),
        ("max", ("off", "on"), "on", (None, "on")),
        ("max", (), None, (None, None)),
        ("high", ("off", "on"), "on", (None, "on")),
        ("xhigh", ("off", "on"), "on", (None, "on")),
        ("off", ("off", "on"), "on", ("none", "off")),
        ("none", ("off", "low", "high"), "high", ("none", "off")),
        ("low", ("off", "low", "high", "xhigh"), "high", ("low", "low")),
        ("medium", ("off", "low", "high", "xhigh"), "high", (None, "high")),
        ("medium", ("off", "low", "xhigh"), "high", ("low", "low")),
        ("high", ("off", "low", "xhigh"), "low", ("xhigh", "xhigh")),
        ("low", ("off", "high", "xhigh"), "xhigh", ("high", "high")),
        ("xhigh", ("off", "low", "high"), "low", ("high", "high")),
        ("off", (), None, ("none", "off")),
        ("on", (), None, ("high", "on")),
        ("high", (), None, ("high", "high")),
    ],
)
def test_choose_effort(
    requested: str,
    options: tuple[str, ...],
    default: str | None,
    expected: tuple[str | None, str | None],
) -> None:
    """The API takes only none..xhigh: "off" and "on" must be translated, and missing options mapped."""
    assert effort.choose_effort(requested, options, default) == expected
