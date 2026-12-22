"""Tests for tools/import/csf.py, on tables built here from the documented format."""

from __future__ import annotations

import pathlib
import struct
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))

import csf

Entry = tuple[str, list[tuple[str, str | None]]]


def _u32(value: int) -> bytes:
    return struct.pack("<I", value)


def _string(value: str, extra: str | None) -> bytes:
    raw = value.encode("utf-16-le")
    body = (b"WRTS" if extra is not None else b" RTS") + _u32(len(raw) // 2) + bytes(b ^ 0xFF for b in raw)
    if extra is not None:
        body += _u32(len(extra)) + extra.encode("ascii")
    return body


def _label(name: str, strings: list[tuple[str, str | None]]) -> bytes:
    body = b" LBL" + _u32(len(strings)) + _u32(len(name)) + name.encode("ascii")
    return body + b"".join(_string(value, extra) for value, extra in strings)


def _table(
    entries: list[Entry], *, version: int = 3, language: int = 0, string_count: int | None = None
) -> bytes:
    count = sum(len(strings) for _, strings in entries) if string_count is None else string_count
    header = b" FSC" + _u32(version) + _u32(len(entries)) + _u32(count) + _u32(0) + _u32(language)
    return header + b"".join(_label(name, strings) for name, strings in entries)


def test_reads_header_labels_and_both_string_kinds() -> None:
    data = _table([("GUI:Ok", [("Fine", None)]), ("Name:X", [("Unit", "voice01")])], language=2)

    table = csf.parse_csf(data)

    assert table == csf.CsfTable(
        version=3,
        language=2,
        labels=(
            csf.CsfLabel("GUI:Ok", (csf.CsfString("Fine", None),)),
            csf.CsfLabel("Name:X", (csf.CsfString("Unit", "voice01"),)),
        ),
    )


def test_label_with_no_strings_and_label_with_several() -> None:
    data = _table([("Empty", []), ("Many", [("a", None), ("b", "x")])])

    labels = csf.parse_csf(data).labels

    assert labels[0].strings == ()
    assert [s.value for s in labels[1].strings] == ["a", "b"]


@pytest.mark.parametrize("value", ["", "Line one\nLine two", "café — ü", "  spaced  ", "\U0001f600"])
def test_values_decode_exactly(value: str) -> None:
    (label,) = csf.parse_csf(_table([("L", [(value, None)])])).labels
    assert label.strings[0].value == value


def test_empty_table() -> None:
    assert csf.parse_csf(_table([])) == csf.CsfTable(3, 0, ())


def test_wrong_file_tag() -> None:
    data = b"XFSC" + _table([])[4:]
    with pytest.raises(csf.CsfError, match=r"at byte 0"):
        csf.parse_csf(data)


def test_wrong_label_tag_names_its_offset() -> None:
    data = bytearray(_table([("A", [("x", None)])]))
    data[24:28] = b"XXXX"
    with pytest.raises(csf.CsfError, match=r"at byte 24"):
        csf.parse_csf(bytes(data))


def test_wrong_string_tag_names_its_offset() -> None:
    data = bytearray(_table([("A", [("x", None)])]))
    string_at = 24 + 12 + 1
    data[string_at : string_at + 4] = b"RTS "
    with pytest.raises(csf.CsfError, match=rf"at byte {string_at}"):
        csf.parse_csf(bytes(data))


@pytest.mark.parametrize("cut", [3, 10, 23, 30, 37, 42, 45])
def test_truncation_anywhere_is_an_error(cut: int) -> None:
    data = _table([("A", [("xy", "e")])])
    assert len(data) > cut
    with pytest.raises(csf.CsfError):
        csf.parse_csf(data[:cut])


def test_bytes_after_the_last_label_are_an_error() -> None:
    data = _table([("A", [("x", None)])]) + b"\x00\x00\x00"
    with pytest.raises(csf.CsfError, match=r"3 bytes left after the last label"):
        csf.parse_csf(data)


def test_more_labels_than_the_header_says_is_an_error() -> None:
    data = bytearray(_table([("A", [("x", None)]), ("B", [("y", None)])], string_count=2))
    data[8:12] = _u32(1)
    with pytest.raises(csf.CsfError, match=r"left after the last label"):
        csf.parse_csf(bytes(data))


def test_string_count_must_match_the_header() -> None:
    data = _table([("A", [("x", None)])], string_count=2)
    with pytest.raises(csf.CsfError, match=r"header says 2 strings, the table has 1"):
        csf.parse_csf(data)


def test_unpaired_surrogate_is_an_error() -> None:
    raw = b"\x00\xd8"  # a lone high surrogate, little-endian
    body = b" RTS" + _u32(1) + bytes(b ^ 0xFF for b in raw)
    label = b" LBL" + _u32(1) + _u32(1) + b"A" + body
    data = b" FSC" + _u32(3) + _u32(1) + _u32(1) + _u32(0) + _u32(0) + label
    with pytest.raises(csf.CsfError, match=r"not valid UTF-16"):
        csf.parse_csf(data)


def test_non_ascii_label_name_is_an_error() -> None:
    label = b" LBL" + _u32(0) + _u32(2) + "é".encode("latin-1") + b"x"
    data = b" FSC" + _u32(3) + _u32(1) + _u32(0) + _u32(0) + _u32(0) + label
    with pytest.raises(csf.CsfError, match=r"not ASCII"):
        csf.parse_csf(data)


def test_a_text_is_known_by_its_label_in_lower_case_and_is_the_labels_first() -> None:
    strings = (csf.CsfString("Field", None), csf.CsfString("Meadow", None))
    labels = (csf.CsfLabel("Name:Field", strings), csf.CsfLabel("Name:Empty", ()))
    assert csf.texts_by_label(csf.CsfTable(3, 0, labels)) == {"name:field": "Field"}
