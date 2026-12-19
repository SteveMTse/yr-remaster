"""Rule values in one canonical form, so that the importer's text and the engine's compare.

The importer writes `5c0` where the engine formats `5c0`, but it may write `True` where the engine writes
`true`, `1024` where the engine writes `1c0`, or `a,b` where the engine writes `a, b`.
"""

from __future__ import annotations

import re
from typing import TypeAlias

Canonical: TypeAlias = "int | bool | str | tuple[Canonical, ...]"

_LENGTH = re.compile(r"(-?)([0-9]+)[cC]([0-9]+)")
_INTEGER = re.compile(r"[+-]?[0-9]+")


def canonical(text: str) -> Canonical:
    """`text` in canonical form.

    - Surrounding whitespace is ignored.
    - A length `XcY` (`-` allowed before X; X and Y decimal digits; `c` in either case, as the engine
      reads it) is the int X * 1024 + Y, negated when it starts with `-`: the sign covers the whole
      length, so `-1c512` is -1536.
    - A decimal integer, with an optional `-` or `+`, is an int.
    - `true` and `false`, in any case, are bools.
    - Text with a comma is a tuple of each comma-separated item in canonical form, in order, empty
      items included (as "").
    - Anything else is the trimmed text itself.
    """
    s = text.strip()
    if "," in s:
        return tuple(canonical(item) for item in s.split(","))
    length = _LENGTH.fullmatch(s)
    if length is not None:
        sign, whole, part = length.groups()
        value = int(whole) * 1024 + int(part)
        return -value if sign else value
    if _INTEGER.fullmatch(s) is not None:
        return int(s)
    folded = s.casefold()
    if folded == "true":
        return True
    if folded == "false":
        return False
    return s


def same_value(ours: str, original: str) -> bool:
    """Whether two rule values are the same once canonical."""
    return _typed(canonical(ours)) == _typed(canonical(original))


def same_members(ours: frozenset[str], original: str) -> bool:
    """Whether a set's members and a comma-separated list name the same values once canonical, in any order;
    an empty list names no member."""
    listed = [item for item in original.split(",") if item.strip()]
    return {_typed(canonical(item)) for item in listed} == {_typed(canonical(item)) for item in ours}


def _typed(value: Canonical) -> object:
    # Python's True equals 1, but a rule's `true` is not its `1`.
    if isinstance(value, tuple):
        return tuple(_typed(item) for item in value)
    return (type(value).__name__, value)
