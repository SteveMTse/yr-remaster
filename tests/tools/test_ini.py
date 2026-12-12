"""Tests for tools/import/ini.py: the original loader's rules, on our own small inputs."""

from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))

import ini


def _parse(text: str) -> ini.IniFile:
    return ini.parse_ini(text, "t.ini")


def test_entries_and_line_numbers() -> None:
    section = _parse("[Unit]\nCost=200\nName = Soldier \n").section("Unit")
    assert section is not None
    assert section.get("Cost") == ini.IniValue("200", 2)
    assert section.require("Name") == ini.IniValue("Soldier", 3)


def test_lines_before_the_first_section_are_ignored() -> None:
    parsed = _parse("Cost=1\n; header\n[A]\nCost=2\n")
    assert [s.name for s in parsed.sections()] == ["A"]
    assert parsed.section("A").require("Cost").text == "2"  # type: ignore[union-attr]


def test_header_text_after_the_bracket_is_ignored_and_the_name_trimmed() -> None:
    parsed = _parse("[ Unit ] trailing words\nA=1\n")
    assert [s.name for s in parsed.sections()] == ["Unit"]


def test_a_bracket_line_without_a_closing_bracket_is_not_a_header() -> None:
    parsed = _parse("[A]\nX=1\n[B\nY=2\n")
    section = parsed.section("A")
    assert section is not None
    assert section.keys() == ["X", "Y"], "the original keeps reading entries into [A]"
    assert "B" not in parsed


def test_whole_lines_are_trimmed_before_the_header_test() -> None:
    parsed = _parse(" \t[A]\n\vX=1\f\n")
    section = parsed.section("A")
    assert section is not None
    assert section.require("X") == ini.IniValue("1", 2)


@pytest.mark.parametrize(
    "line",
    ["no equals sign", "=value", "key=", "  =  ", "; Cost=5", "// note; Cost=5", "\t"],
)
def test_ignored_lines(line: str) -> None:
    parsed = _parse(f"[A]\nKeep=1\n{line}\n")
    section = parsed.section("A")
    assert section is not None
    assert section.keys() == ["Keep"]


def test_comments_end_values_and_only_ascii_whitespace_is_trimmed() -> None:
    nbsp = chr(0xA0)
    section = _parse(f"[A]\n\tSpeed =\t4 ; fast\nName= a{nbsp} \n").section("A")
    assert section is not None
    assert section.require("Speed").text == "4"
    assert section.require("Name").text == f"a{nbsp}"


def test_value_keeps_later_equals_signs() -> None:
    section = _parse("[A]\nExpr=a=b\n").section("A")
    assert section is not None
    assert section.require("Expr").text == "a=b"


def test_names_match_ignoring_case_but_keep_their_first_spelling() -> None:
    parsed = _parse("[Unit]\nCost=1\n[UNIT]\nSPEED=4\n")
    section = parsed.section("unit")
    assert section is not None
    assert section.name == "Unit"
    assert section.keys() == ["Cost", "SPEED"]
    assert "cost" in section
    assert section.get("speed") == ini.IniValue("4", 4)
    assert [s.name for s in parsed.sections()] == ["Unit"]


def test_empty_sections_are_not_stored_until_they_get_entries() -> None:
    parsed = _parse("[Empty]\n; nothing\n[A]\nX=1\n[Empty]\nY=2\n")
    assert [s.name for s in parsed.sections()] == ["A", "Empty"]
    assert parsed.section("Empty").keys() == ["Y"]  # type: ignore[union-attr]
    assert _parse("[Empty]\n").section("Empty") is None


def test_equal_duplicates_are_one_entry() -> None:
    section = _parse("[A]\nX=1\nx = 1\n").section("A")
    assert section is not None
    assert section.keys() == ["X"]
    assert section.require("X") == ini.IniValue("1", 2)


def test_different_duplicates_are_ambiguous_only_when_read() -> None:
    section = _parse("[A]\nOk=1\nX=1\nY=2\n[A]\nX=2\n").section("A")
    assert section is not None
    assert section.require("Ok").text == "1"
    assert section.keys() == ["Ok", "X", "Y"]
    assert "X" in section
    with pytest.raises(ini.IniError, match=r"^t\.ini: \[A\] X has different values on lines 3 and 6$"):
        section.get("X")
    with pytest.raises(ini.IniError):
        section.require("x")


def test_missing_keys() -> None:
    section = _parse("[A]\nX=1\n").section("A")
    assert section is not None
    assert section.get("Y") is None
    with pytest.raises(ini.IniError, match=r"^t\.ini: \[A\] has no Y$"):
        section.require("Y")
    assert _parse("[A]\nX=1\n").section("B") is None


def test_type_lists_keep_order_and_drop_repeats() -> None:
    parsed = _parse("[InfantryTypes]\n1=E1\n2=E2\n3=e1\n0=DOG\n")
    assert parsed.type_list("InfantryTypes") == ["E1", "E2", "DOG"]
    assert parsed.type_list("VehicleTypes") == []


def test_an_ambiguous_type_list_entry_is_an_error() -> None:
    parsed = _parse("[VehicleTypes]\n1=MTNK\n1=HTNK\n")
    with pytest.raises(ini.IniError, match=r"different values"):
        parsed.type_list("VehicleTypes")


def test_only_line_feeds_end_lines_and_carriage_returns_are_dropped() -> None:
    section = _parse("[A]\r\nX=1\r\nY=2\rZ=3\x0bW=4\x85\nLast=5").section("A")
    assert section is not None
    assert section.require("X") == ini.IniValue("1", 2)
    assert section.require("Y") == ini.IniValue("2Z=3\x0bW=4\x85", 3)
    assert section.require("Last") == ini.IniValue("5", 4), "a final line without a line feed counts"


def test_decode_uses_windows_1252() -> None:
    assert ini.decode_ini(b"[A]\nName=caf\xe9 \x93q\x94\n") == "[A]\nName=café “q”\n"
    assert ini.decode_ini(b"\x81") == "�"


def test_only_strings_can_be_names() -> None:
    parsed = _parse("[1]\n1=1\n")
    section = parsed.section("1")
    assert section is not None
    assert 1 not in parsed
    assert 1 not in section
