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


def test_names_match_exactly_first_then_ignoring_case() -> None:
    parsed = _parse("[Unit]\nCost=1\n[Unit]\nSPEED=4\n")
    section = parsed.section("unit")
    assert section is not None
    assert section.name == "Unit"
    assert section.keys() == ["Cost", "SPEED"]
    assert "cost" in section
    assert section.get("speed") == ini.IniValue("4", 4)
    assert "unit" in parsed
    assert "Other" not in parsed
    assert "other" not in section


def test_sections_that_differ_only_in_case_stay_apart() -> None:
    parsed = _parse("[Mist]\nStrength=5\n[MIST]\nVerses=1%\n")
    assert [s.name for s in parsed.sections()] == ["Mist", "MIST"]
    mist = parsed.section("Mist")
    upper = parsed.section("MIST")
    assert mist is not None and upper is not None
    assert mist.keys() == ["Strength"]
    assert upper.keys() == ["Verses"]
    with pytest.raises(ini.IniError, match=r"\[mist\] matches 'Mist' and 'MIST' only by letter case"):
        parsed.section("mist")
    with pytest.raises(ini.IniError, match="only by letter case"):
        _ = "mist" in parsed


def test_keys_that_differ_only_in_case_stay_apart() -> None:
    section = _parse("[A]\nMaxDebris=1\nMaxdebris=2\n").section("A")
    assert section is not None
    assert section.keys() == ["MaxDebris", "Maxdebris"]
    assert section.require("Maxdebris") == ini.IniValue("2", 3)
    with pytest.raises(
        ini.IniError, match=r"\[A\] MAXDEBRIS matches 'MaxDebris' and 'Maxdebris' only by letter case"
    ):
        section.get("MAXDEBRIS")


def test_equal_duplicates_are_one_entry() -> None:
    section = _parse("[A]\nX=1\nX = 1\n").section("A")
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


def test_a_key_lists_names_between_commas() -> None:
    section = _parse("[A]\nX= one,Two ,, three,\nY=\n").section("A")
    assert section is not None
    assert section.names("x") == ["one", "Two", "three"]
    assert section.names("Y") == []
    assert section.names("Z") == []


def test_type_lists_keep_order_and_drop_repeats() -> None:
    parsed = _parse("[InfantryTypes]\n1=TINFANTRY\n2=TSCOUT\n3=tinfantry\n0=TPET\n")
    assert parsed.type_list("InfantryTypes") == ["TINFANTRY", "TSCOUT", "TPET"]
    assert parsed.type_list("VehicleTypes") == []


def test_an_ambiguous_type_list_entry_is_an_error() -> None:
    parsed = _parse("[VehicleTypes]\n1=TROLLER\n1=TCRAWLER\n")
    with pytest.raises(ini.IniError, match=r"different values"):
        parsed.type_list("VehicleTypes")


def test_only_line_feeds_end_lines_and_carriage_returns_are_dropped() -> None:
    section = _parse("[A]\r\nX=1\r\nY=2\rZ=3\x0bW=4\x85\nLast=5").section("A")
    assert section is not None
    assert section.require("X") == ini.IniValue("1", 2)
    assert section.require("Y") == ini.IniValue("2Z=3\x0bW=4\x85", 3)
    assert "Last" not in section, "the original never sees a final line without a line feed"


def test_an_unterminated_last_line_is_dropped_even_as_a_header() -> None:
    parsed = _parse("[A]\nX=1\n[B]")
    assert [s.name for s in parsed.sections()] == ["A"]
    assert _parse("[A]\nX=1").sections() == []
    assert _parse("").sections() == []


def test_decode_uses_windows_1252() -> None:
    assert ini.decode_ini(b"[A]\nName=caf\xe9 \x93q\x94\n") == "[A]\nName=café “q”\n"
    assert ini.decode_ini(b"\x81") == "�"


def test_read_ini_reads_a_file_as_the_game_does(tmp_path: pathlib.Path) -> None:
    """Every importer reads the game's files one way: as cp1252, and named in messages by the file's name."""
    path = tmp_path / "artmd.ini"
    path.write_bytes(b"[A]\nName=caf\xe9\n")
    section = ini.read_ini(path).section("A")
    assert section is not None
    assert section.require("Name").text == "caf\u00e9"
    with pytest.raises(ini.IniError, match=r"^artmd\.ini: \[A\] has no X$"):
        section.require("X")


def test_only_strings_can_be_names() -> None:
    parsed = _parse("[1]\n1=1\n")
    section = parsed.section("1")
    assert section is not None
    assert 1 not in parsed
    assert 1 not in section


# --- a map's changes over the game's rules -----------------------------------

LISTS = frozenset({"Units"})


def test_changes_go_over_the_entries_of_the_sections_that_are_named() -> None:
    plain = _parse("[A]\nCost=1\nSpeed=2\n[B]\nCost=3\n")
    change = ini.parse_ini("[a]\ncost=7\nArmor=x\n[B]\nCost=9\n", "map.ini")

    changed = plain.changed_by(change, ["a"], LISTS)

    section = changed.section("A")
    assert section is not None
    assert section.keys() == ["Cost", "Speed", "Armor"], "in the first file's order and spelling"
    assert [section.require(key).text for key in ("Cost", "Speed", "Armor")] == ["7", "2", "x"]
    assert changed.section("B").require("Cost").text == "3", "a section that isn't named stays"  # type: ignore[union-attr]
    assert changed.source == "map.ini over t.ini"


def test_changes_leave_the_file_they_start_from_alone() -> None:
    plain = _parse("[A]\nCost=1\n[Units]\n1=A\n")

    plain.changed_by(_parse("[A]\nCost=7\n[Units]\n1=B\n"), ["A", "Units"], LISTS)

    assert plain.section("A").require("Cost").text == "1"  # type: ignore[union-attr]
    assert plain.type_list("Units") == ["A"]


def test_a_list_grows_by_the_changes_values_whatever_their_numbers() -> None:
    plain = _parse("[Units]\n1=A\n2=B\n")

    for name in ("Units", "UNITS"):
        changed = plain.changed_by(_parse(f"[{name}]\n1=C\n7=D\n"), [name], LISTS)
        assert changed.type_list("Units") == ["A", "B", "C", "D"]


def test_a_section_only_the_changes_have_is_added_and_a_missing_one_ignored() -> None:
    changed = _parse("[A]\nCost=1\n").changed_by(_parse("[New]\nCost=4\n"), ["New", "Nowhere"], LISTS)

    assert [section.name for section in changed.sections()] == ["A", "New"]


def test_a_doubled_key_of_the_first_file_gives_way_and_one_of_the_changes_is_refused() -> None:
    doubled, single = _parse("[A]\nCost=1\nCost=2\n"), _parse("[A]\nCost=4\n")

    assert doubled.changed_by(single, ["A"], LISTS).section("A").require("Cost").text == "4"  # type: ignore[union-attr]
    with pytest.raises(ini.IniError, match="Cost has different values"):
        single.changed_by(doubled, ["A"], LISTS)
