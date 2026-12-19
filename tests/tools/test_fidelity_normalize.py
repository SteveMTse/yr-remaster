"""Tests for tools/fidelity/normalize.py: rule values in one canonical form."""

from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "fidelity"))

from normalize import canonical, same_members, same_value


@pytest.mark.parametrize(
    "text, expected",
    [
        pytest.param("1c512", 1536, id="length"),
        pytest.param("-0c512", -512, id="negative-length"),
        pytest.param("-1c512", -1536, id="negative-length-past-a-cell"),
        pytest.param("2C1", 2049, id="length-upper-case"),
        pytest.param("0c0", 0, id="zero-length"),
        pytest.param("  42 ", 42, id="integer-trimmed"),
        pytest.param("+7", 7, id="plus-sign"),
        pytest.param("TRUE", True, id="true-any-case"),
        pytest.param("false", False, id="false"),
        pytest.param("a, 1c0 ,true", ("a", 1024, True), id="list"),
        pytest.param("a,,b", ("a", "", "b"), id="empty-item"),
        pytest.param("Heavy", "Heavy", id="text"),
        pytest.param("1.5", "1.5", id="decimal-stays-text"),
    ],
)
def test_canonical(text: str, expected: object) -> None:
    result = canonical(text)
    assert result == expected
    if isinstance(expected, bool):
        assert type(result) is bool


def test_a_negative_length_is_not_its_positive_part() -> None:
    assert not same_value("-1c512", "0c512")
    assert same_value("-1c512", "-1536")


def test_same_value() -> None:
    assert same_value("1024", "1c0")
    assert same_value("a,b", "a, b")
    assert not same_value("1", "true")
    assert not same_value("a,1", "a,true")


def test_the_blank_items_of_a_list_name_no_member() -> None:
    assert same_members(frozenset({"a", "b"}), "b, ,a,")
    assert not same_members(frozenset({"a"}), "b")
