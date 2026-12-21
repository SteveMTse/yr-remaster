"""Strict parser for Westwood CSF string tables as used by Red Alert 2 and Yuri's Revenge.

`parse_csf` turns the raw bytes of a CSF table into an immutable `CsfTable` tree, raising
`CsfError` at the first malformed byte rather than guessing or repairing anything; it is a
pure function of its argument and never touches the file system, so callers own all I/O.
The binary layout it implements is documented in docs/design/importers.md.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass

_TAG_FSC = b" FSC"
_TAG_LBL = b" LBL"
_TAG_RTS = b" RTS"
_TAG_WRTS = b"WRTS"

_INVERSION = bytes(b ^ 0xFF for b in range(256))


class CsfError(ValueError):
    """The bytes are not a well-formed CSF table."""


@dataclass(frozen=True)
class CsfString:
    """One string of a label; extra is the WRTS extra field, an audio file name."""

    value: str
    extra: str | None


@dataclass(frozen=True)
class CsfLabel:
    """A named group of strings sharing one key."""

    name: str
    strings: tuple[CsfString, ...]


@dataclass(frozen=True)
class CsfTable:
    """The whole table: its header fields plus every label in file order."""

    version: int
    language: int
    labels: tuple[CsfLabel, ...]


def _decode_ascii(raw: bytes, what: str, offset: int) -> str:
    try:
        return raw.decode("ascii")
    except UnicodeDecodeError as error:
        raise CsfError(f"{what} at byte {offset} is not ASCII") from error


class _Reader:
    def __init__(self, data: bytes) -> None:
        self._data = data
        self.offset = 0

    @property
    def remaining(self) -> int:
        return len(self._data) - self.offset

    def u32(self) -> int:
        raw = self.take(4, "u32")
        value: int = struct.unpack("<I", raw)[0]
        return value

    def take(self, count: int, what: str) -> bytes:
        if self.remaining < count:
            raise CsfError(f"truncated {what} ({self.remaining} bytes) at byte {self.offset}")
        chunk = self._data[self.offset : self.offset + count]
        self.offset += count
        return chunk

    def tag(self, *expected: bytes) -> bytes:
        start = self.offset
        found = self.take(4, "tag")
        if found not in expected:
            raise CsfError(
                f"expected tag {' or '.join(repr(t) for t in expected)} at byte {start}, found {found!r}"
            )
        return found


def _read_string(reader: _Reader) -> CsfString:
    start = reader.offset
    tag = reader.tag(_TAG_RTS, _TAG_WRTS)
    units = reader.u32()
    raw = reader.take(units * 2, f"{units}-unit string")
    try:
        value = raw.translate(_INVERSION).decode("utf-16-le")
    except UnicodeDecodeError as error:
        raise CsfError(f"string at byte {start} is not valid UTF-16") from error

    if tag != _TAG_WRTS:
        return CsfString(value=value, extra=None)

    length = reader.u32()
    at = reader.offset
    raw_extra = reader.take(length, "extra")
    return CsfString(value=value, extra=_decode_ascii(raw_extra, "extra", at))


def _read_label(reader: _Reader) -> CsfLabel:
    reader.tag(_TAG_LBL)
    count = reader.u32()
    name_length = reader.u32()
    at = reader.offset
    raw_name = reader.take(name_length, "name")
    name = _decode_ascii(raw_name, "name", at)

    strings: list[CsfString] = []
    for _ in range(count):
        strings.append(_read_string(reader))
    return CsfLabel(name=name, strings=tuple(strings))


def parse_csf(data: bytes) -> CsfTable:
    """Parse a whole CSF table from raw bytes."""

    reader = _Reader(data)
    reader.tag(_TAG_FSC)
    version = reader.u32()
    label_count = reader.u32()
    string_count = reader.u32()
    reader.u32()  # unused
    language = reader.u32()

    labels: list[CsfLabel] = []
    total = 0
    for _ in range(label_count):
        label = _read_label(reader)
        total += len(label.strings)
        labels.append(label)

    if reader.remaining:
        raise CsfError(f"{reader.remaining} bytes left after the last label at byte {reader.offset}")
    if total != string_count:
        raise CsfError(f"header says {string_count} strings, the table has {total}")

    return CsfTable(version=version, language=language, labels=tuple(labels))


def texts_by_label(table: CsfTable) -> dict[str, str]:
    """The table's texts by their labels in lower case, as the game looks them up."""
    return {label.name.casefold(): label.strings[0].value for label in table.labels if label.strings}
