"""Parser for Westwood INI files as read by Red Alert 2.

The rules implemented here follow EA's GPL Red Alert reader (REDALERT/INI.CPP,
READLINE.CPP): only LF ends a line, every CR is dropped wherever it appears, and a
final line that no LF terminates is never seen; lines before the first section
header are ignored; ``;`` starts a comment; whole lines and their keys and values
are trimmed of C whitespace; a header is recognised before comments are stripped;
lines without an ``=``, with an empty key or with an empty value are ignored; a
section without entries is not stored; and a key seen twice keeps its first value,
or becomes ambiguous when the two texts differ, so reading it raises
:class:`IniError`.

Red Alert 2's own files need three deliberate differences from the original: lines
are not cut at its 128-character limit; a repeated section is merged into the
first (the original indexes both copies and leaves which one a lookup finds
undefined, so a key whose copies disagree is ambiguous); and names are looked up by
their exact spelling first and then by a unique case-insensitive match.  EA's Red
Alert source looks names up by a CRC of their exact bytes, but Red Alert 2's data
refers to some sections in a different letter case than their headers (projectile
names for example) and the game still finds them, while other sections differ only
in case from each other and stay separate.

See docs/design/importers.md for the importer design notes.
"""

from __future__ import annotations

import pathlib
from collections.abc import Mapping
from dataclasses import dataclass

_WHITESPACE = " \t\n\v\f\r"


class IniError(ValueError):
    """An INI value is missing, ambiguous or malformed."""


@dataclass(frozen=True)
class IniValue:
    """One INI value together with its 1-based line number."""

    text: str
    line: int


def _spelling(
    exact: Mapping[str, object], by_fold: dict[str, list[str]], name: str
) -> str | list[str] | None:
    """The stored spelling of *name*, the ambiguous spellings, or None.

    The exact spelling wins; otherwise the single casefold match is returned, and
    two or more matches are returned as a list in first-seen order.
    """
    if name in exact:
        return name
    matches = by_fold.get(name.casefold())
    if not matches:
        return None
    if len(matches) == 1:
        return matches[0]
    return matches


class _Entry:
    """A key's first spelling and every (value, line) pair seen for it."""

    def __init__(self, key: str) -> None:
        self.key = key
        self.values: list[IniValue] = []


class IniSection:
    """One section's entries, stored under their exact key names."""

    def __init__(self, name: str, source: str) -> None:
        self.name = name
        self._source = source
        self._entries: dict[str, _Entry] = {}
        self._by_fold: dict[str, list[str]] = {}

    def keys(self) -> list[str]:
        """The key spellings of their first occurrence, in first-seen order."""
        return [entry.key for entry in self._entries.values()]

    def __contains__(self, key: object) -> bool:
        if not isinstance(key, str):
            return False
        return self._resolve(key) is not None

    def get(self, key: str) -> IniValue | None:
        """The value stored for *key*, or None when the section has none."""
        name = self._resolve(key)
        if name is None:
            return None
        values = self._entries[name].values
        if len(values) > 1:
            raise IniError(
                f"{self._source}: [{self.name}] {name} has different "
                f"values on lines {values[0].line} and {values[1].line}"
            )
        return values[0]

    def require(self, key: str) -> IniValue:
        """The value stored for *key*, raising when absent or ambiguous."""
        value = self.get(key)
        if value is None:
            raise IniError(f"{self._source}: [{self.name}] has no {key}")
        return value

    def _resolve(self, name: str) -> str | None:
        """The stored spelling of *name*, or None when the section lacks it."""
        found = _spelling(self._entries, self._by_fold, name)
        if isinstance(found, list):
            first, second = found[0], found[1]
            raise IniError(
                f"{self._source}: [{self.name}] {name} matches {first!r} and {second!r} only by letter case"
            )
        return found

    def _add(self, key: str, value: IniValue) -> None:
        entry = self._entries.get(key)
        if entry is None:
            entry = _Entry(key)
            self._entries[key] = entry
            self._by_fold.setdefault(key.casefold(), []).append(key)
        for seen in entry.values:
            if seen.text == value.text:
                return
        entry.values.append(value)


class IniFile:
    """A parsed INI file, its sections stored under their exact names."""

    def __init__(self, source: str) -> None:
        self._source = source
        self._sections: dict[str, IniSection] = {}
        self._by_fold: dict[str, list[str]] = {}

    def section(self, name: str) -> IniSection | None:
        """The named section, or None when the file has none."""
        resolved = self._resolve(name)
        if resolved is None:
            return None
        return self._sections[resolved]

    def __contains__(self, name: object) -> bool:
        if not isinstance(name, str):
            return False
        return self._resolve(name) is not None

    def sections(self) -> list[IniSection]:
        """Every stored section, in first-seen order."""
        return list(self._sections.values())

    def type_list(self, name: str) -> list[str]:
        """The values of a numbered list section, duplicates removed."""
        section = self.section(name)
        if section is None:
            return []
        result: list[str] = []
        seen: set[str] = set()
        for value in map(section.require, section.keys()):
            folded = value.text.casefold()
            if folded not in seen:
                seen.add(folded)
                result.append(value.text)
        return result

    def _resolve(self, name: str) -> str | None:
        """The stored spelling of *name*, or None when the file lacks it."""
        found = _spelling(self._sections, self._by_fold, name)
        if isinstance(found, list):
            first, second = found[0], found[1]
            raise IniError(f"{self._source}: [{name}] matches {first!r} and {second!r} only by letter case")
        return found

    def _add_section(self, name: str) -> IniSection:
        existing = self._sections.get(name)
        if existing is not None:
            return existing
        section = IniSection(name, self._source)
        self._sections[name] = section
        self._by_fold.setdefault(name.casefold(), []).append(name)
        return section


def parse_ini(text: str, source: str = "<ini>") -> IniFile:
    """Parse *text* into an :class:`IniFile`, naming it *source* in messages."""
    result = IniFile(source)
    pending: str | None = None
    # EA's Read_Line clears its buffer at end of file, so a final line that no LF
    # terminates is never seen; dropping the tail keeps every other line number.
    for number, raw in enumerate(text.split("\n")[:-1], start=1):
        line = raw.replace("\r", "").strip(_WHITESPACE)
        if line.startswith("["):
            end = line.find("]")
            if end >= 0:
                pending = line[1:end].strip(_WHITESPACE)
                continue
        body = line.split(";", 1)[0]
        split = body.find("=")
        if split < 0 or pending is None:
            continue
        key = body[:split].strip(_WHITESPACE)
        value = body[split + 1 :].strip(_WHITESPACE)
        if not key or not value:
            continue
        result._add_section(pending)._add(key, IniValue(value, number))
    return result


def decode_ini(data: bytes) -> str:
    """Decode raw INI bytes as cp1252, replacing undecodable bytes."""
    return data.decode("cp1252", errors="replace")


def read_ini(path: pathlib.Path) -> IniFile:
    """Read one of the game's INI files as the game does, naming it by its file name in messages."""
    return parse_ini(decode_ini(path.read_bytes()), path.name)
