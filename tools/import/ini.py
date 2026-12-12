"""Parser for Westwood INI files as read by Red Alert 2.

The rules implemented here follow EA's GPL Red Alert reader (REDALERT/INI.CPP,
READLINE.CPP): only LF ends a line and every CR is dropped wherever it appears,
lines before the first section header are ignored, ``;`` starts a comment, whole
lines and their keys and values are trimmed of C whitespace, and section and key
names match case-insensitively while keeping their first spelling.  A repeated
section adds its entries to the first one, a section without entries is not
stored, and a key seen twice with differing values becomes ambiguous: reading it
raises :class:`IniError`.

Red Alert 2's own files need two deliberate differences from the original: lines
are not cut at its 128-character limit, and a repeated section is merged into the
first (the original indexes both copies and leaves which one a lookup finds
undefined, so a key whose copies disagree is ambiguous).

See docs/design/importers.md for the importer design notes.
"""

from __future__ import annotations

from dataclasses import dataclass

_WHITESPACE = " \t\n\v\f\r"


class IniError(ValueError):
    """An INI value is missing, ambiguous or malformed."""


@dataclass(frozen=True)
class IniValue:
    """One INI value together with its 1-based line number."""

    text: str
    line: int


class _Entry:
    """A key's first spelling and every (value, line) pair seen for it."""

    def __init__(self, key: str) -> None:
        self.key = key
        self.values: list[IniValue] = []


class IniSection:
    """One section's entries, looked up case-insensitively."""

    def __init__(self, name: str, source: str) -> None:
        self.name = name
        self._source = source
        self._entries: dict[str, _Entry] = {}

    def keys(self) -> list[str]:
        """The key spellings of their first occurrence, in first-seen order."""
        return [entry.key for entry in self._entries.values()]

    def __contains__(self, key: object) -> bool:
        if not isinstance(key, str):
            return False
        return key.casefold() in self._entries

    def get(self, key: str) -> IniValue | None:
        """The value stored for *key*, or None when the section has none."""
        entry = self._entries.get(key.casefold())
        if entry is None:
            return None
        values = entry.values
        if len(values) > 1:
            raise IniError(
                f"{self._source}: [{self.name}] {entry.key} has different "
                f"values on lines {values[0].line} and {values[1].line}"
            )
        return values[0]

    def require(self, key: str) -> IniValue:
        """The value stored for *key*, raising when absent or ambiguous."""
        value = self.get(key)
        if value is None:
            raise IniError(f"{self._source}: [{self.name}] has no {key}")
        return value

    def _add(self, key: str, value: IniValue) -> None:
        folded = key.casefold()
        entry = self._entries.get(folded)
        if entry is None:
            entry = _Entry(key)
            self._entries[folded] = entry
        for seen in entry.values:
            if seen.text == value.text:
                return
        entry.values.append(value)


class IniFile:
    """A parsed INI file, its sections looked up case-insensitively."""

    def __init__(self, source: str) -> None:
        self._source = source
        self._sections: dict[str, IniSection] = {}

    def section(self, name: str) -> IniSection | None:
        """The named section, or None when the file has none."""
        return self._sections.get(name.casefold())

    def __contains__(self, name: object) -> bool:
        if not isinstance(name, str):
            return False
        return name.casefold() in self._sections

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

    def _add_section(self, name: str) -> IniSection:
        folded = name.casefold()
        existing = self._sections.get(folded)
        if existing is not None:
            return existing
        section = IniSection(name, self._source)
        self._sections[folded] = section
        return section


def parse_ini(text: str, source: str = "<ini>") -> IniFile:
    """Parse *text* into an :class:`IniFile`, naming it *source* in messages."""
    result = IniFile(source)
    pending: str | None = None
    for number, raw in enumerate(text.split("\n"), start=1):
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
