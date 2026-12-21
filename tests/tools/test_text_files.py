"""Tests for tools/import/text_files.py."""

from __future__ import annotations

import pathlib
import re
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))

from text_files import TextFileError, read_utf8


def test_a_text_is_read_as_utf8(tmp_path: pathlib.Path) -> None:
    path = tmp_path / "list.toml"
    path.write_bytes("name = 'Ü'\n".encode())
    assert read_utf8(path) == "name = 'Ü'\n"


def test_a_file_in_another_encoding_is_named_with_the_byte_at_fault(tmp_path: pathlib.Path) -> None:
    path = tmp_path / "list.toml"
    path.write_bytes(b"ab\xff")
    with pytest.raises(TextFileError, match=re.escape(f"{path}: not UTF-8 text, at byte 2")):
        read_utf8(path)


def test_a_missing_file_stays_the_systems_error(tmp_path: pathlib.Path) -> None:
    with pytest.raises(FileNotFoundError):
        read_utf8(tmp_path / "missing.toml")
