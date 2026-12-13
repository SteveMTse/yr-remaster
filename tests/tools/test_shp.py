"""Tests for tools/import/shp.py, with SHP headers of our own making."""

from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))
import shp


def _shp(frames: int, *, first: int = 0, extra: int = 0) -> bytes:
    """A file's header, `frames` empty frame headers and `extra` bytes of pixels."""
    return shp.HEADER.pack(first, 60, 48, frames) + bytes(frames * shp.FRAME_HEADER_SIZE + extra)


@pytest.mark.parametrize(("frames", "extra"), [(1, 0), (2, 0), (80, 0), (3, 100)])
def test_counts_frames(frames: int, extra: int) -> None:
    assert shp.frame_count(_shp(frames, extra=extra)) == frames


@pytest.mark.parametrize("size", [0, 7])
def test_refuses_data_shorter_than_a_header(size: int) -> None:
    with pytest.raises(shp.ShpError, match="no SHP header"):
        shp.frame_count(bytes(size))


def test_refuses_a_nonzero_first_word() -> None:
    """Tiberian Dawn's and Red Alert's SHP files start with their frame count instead."""
    with pytest.raises(shp.ShpError, match="not an SHP in Tiberian Sun's format"):
        shp.frame_count(_shp(1, first=1))


def test_refuses_a_zero_frame_count() -> None:
    with pytest.raises(shp.ShpError, match="no frames"):
        shp.frame_count(_shp(0))


def test_refuses_a_file_short_of_its_last_frame_header() -> None:
    with pytest.raises(shp.ShpError, match="2 frame headers, but only"):
        shp.frame_count(_shp(2)[:-1])
