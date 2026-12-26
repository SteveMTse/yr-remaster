"""Tests for the yes-or-no conversion of tools/import/conversions.py."""

from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))

import conversions as c


@pytest.mark.parametrize(
    ("text", "expected"), [("yes", "true"), ("Yes", "true"), ("true", "true"), ("1", "true")]
)
def test_a_yes_is_true(text: str, expected: str) -> None:
    assert c.boolean(text) == expected


@pytest.mark.parametrize("text", ["no", "No", "false", "0", " no"])
def test_a_no_is_false(text: str) -> None:
    assert c.boolean(text) == "false"


@pytest.mark.parametrize("text", ["", "maybe", "-1"])
def test_text_that_is_neither_is_refused(text: str) -> None:
    with pytest.raises(c.ConversionError):
        c.boolean(text)


def test_the_table_names_it() -> None:
    assert c.CONVERSIONS["boolean"] is c.boolean
