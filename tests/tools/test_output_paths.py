"""Tests of how importers write their files."""

from __future__ import annotations

import os
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))

from output_paths import write_atomically, write_bytes_atomically


def test_a_file_is_written_into_a_new_folder(tmp_path: pathlib.Path) -> None:
    """Text goes out as UTF-8 with its own line ends, and no temporary file stays."""
    write_atomically(tmp_path / "new" / "file.txt", "\u00fc\r\n")
    assert [path.name for path in (tmp_path / "new").iterdir()] == ["file.txt"]
    assert (tmp_path / "new" / "file.txt").read_bytes() == b"\xc3\xbc\r\n"


def test_the_data_is_on_the_disk_before_the_file_takes_its_name(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """After a power cut the old file is there or the new one whole, never an empty one."""
    target = tmp_path / "file"
    target.write_bytes(b"old")
    seen: list[tuple[bytes, int]] = []
    monkeypatch.setattr(os, "fsync", lambda fd: seen.append((target.read_bytes(), os.fstat(fd).st_size)))
    write_bytes_atomically(target, b"longer")
    assert seen == [(b"old", 6)]
    assert target.read_bytes() == b"longer"


def test_a_write_that_fails_leaves_the_old_file(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """As on a full disk. The temporary file goes."""

    def full(_descriptor: int) -> None:
        raise OSError("No space left on device")

    target = tmp_path / "file"
    target.write_bytes(b"old")
    monkeypatch.setattr(os, "fsync", full)
    with pytest.raises(OSError, match="No space left"):
        write_bytes_atomically(target, b"new")
    assert target.read_bytes() == b"old"
    assert list(tmp_path.iterdir()) == [target]
