"""Reading the tables, lists and logs that the tools take, which are UTF-8 text."""

from __future__ import annotations

import pathlib


class TextFileError(ValueError):
    """A file that a tool reads as text isn't UTF-8."""


def read_utf8(path: pathlib.Path) -> str:
    """The text of `path`. Raises TextFileError, which names the file, when it isn't UTF-8, and OSError when
    it can't be read."""
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError as error:
        raise TextFileError(f"{path}: not UTF-8 text, at byte {error.start}") from error
