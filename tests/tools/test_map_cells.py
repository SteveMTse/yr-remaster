"""Tests for tools/testmaps/map_cells.py, on headers of our own."""

from __future__ import annotations

import pathlib
import re
import struct
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "testmaps"))

import map_cells as m


def _header(fmt: int = 2, width: int = 4, height: int = 6, tiles: int = 17, resources: int = 0) -> bytes:
    """The 17 bytes of a map.bin header with the given fields and no heights layer."""
    return struct.pack("<BHHIII", fmt, width, height, tiles, 0, resources)


def _exactly(message: str) -> str:
    """A pattern that matches the whole of the message and nothing else."""
    return r"\A" + re.escape(message) + r"\Z"


def test_read_header_reads_the_size_and_the_resources_offset() -> None:
    """A whole map.bin follows its header, so the header is read from the start of longer data."""
    assert m.read_header(_header(width=4, height=6, resources=10) + b"the layers") == m.MapHeader(4, 6, 10)


@pytest.mark.parametrize("length", [0, 16])
def test_read_header_refuses_data_shorter_than_a_header(length: int) -> None:
    """Short data must be refused with its length rather than fail inside struct."""
    with pytest.raises(
        m.MapBinError, match=_exactly(f"map data too short for its header: {length} bytes, need 17")
    ):
        m.read_header(_header()[:length])


@pytest.mark.parametrize(
    ("data", "message"),
    [
        pytest.param(_header(fmt=1), "map format is 1, expected 2", id="format"),
        pytest.param(_header(tiles=18), "tiles offset is 18, expected 17", id="tiles-offset"),
        pytest.param(
            _header(fmt=1)[:16], "map data too short for its header: 16 bytes, need 17", id="length-first"
        ),
    ],
)
def test_read_header_refuses_a_header_it_cannot_read(data: bytes, message: str) -> None:
    """The tools know one format and one layout; anything else must stop them, the length checked first."""
    with pytest.raises(m.MapBinError, match=_exactly(message)):
        m.read_header(data)


@pytest.mark.parametrize(
    ("x", "y", "expected"),
    [
        (0, 0, (0, 0)),
        (3, 1, (1, 4)),
        (4, 1, (1, 5)),
        (0, 1, (0, 1)),
        (1, 4, (-1, 5)),
        (2, 5, (-1, 7)),
        (2, 7, (-2, 9)),
        (10, 2, (4, 12)),
    ],
)
def test_cell_to_map(x: int, y: int, expected: tuple[int, int]) -> None:
    """u is the halved difference rounded toward zero, as the engine's C# divides, and v is x + y."""
    assert m.cell_to_map(x, y) == expected


def test_rectangle_is_ordered_by_y_then_x() -> None:
    """The cells come row by row, so a tool's output doesn't depend on how it walks them."""
    assert m.rectangle(1, 2, 3, 4) == [(1, 2), (2, 2), (1, 3), (2, 3)]


@pytest.mark.parametrize(
    ("x0", "y0", "x1", "y1", "message"),
    [
        (1, 1, 1, 2, "the rectangle is empty: x1 (1) must be greater than x0 (1)"),
        (2, 1, 1, 2, "the rectangle is empty: x1 (1) must be greater than x0 (2)"),
        (1, 1, 2, 1, "the rectangle is empty: y1 (1) must be greater than y0 (1)"),
        (1, 2, 2, 1, "the rectangle is empty: y1 (1) must be greater than y0 (2)"),
    ],
)
def test_rectangle_refuses_an_empty_span(x0: int, y0: int, x1: int, y1: int, message: str) -> None:
    """A rectangle with no cells is a mistake on the command line, so it is refused rather than ignored."""
    with pytest.raises(m.MapBinError, match=_exactly(message)):
        m.rectangle(x0, y0, x1, y1)


@pytest.mark.parametrize(
    ("count", "words"), [(0, "0 cells"), (1, "1 cell"), (2, "2 cells"), (21, "21 cells")]
)
def test_cells_count_says_cell_for_one_alone(count: int, words: str) -> None:
    """The tools report each change in a sentence, so one cell isn't "1 cells"."""
    assert m.cells_count(count) == words


def test_map_index_counts_each_column_in_turn() -> None:
    """The layers store each map column u in turn, so cell (3, 1), at (1, 4), follows a whole column of 6."""
    header = m.MapHeader(4, 6, 17)
    assert m.map_index(header, 0, 0) == 0
    assert m.map_index(header, 3, 1) == 1 * 6 + 4


@pytest.mark.parametrize(
    ("x", "y", "position"),
    [
        pytest.param(0, 2, "(-1, 2)", id="u-below-0"),
        pytest.param(3, 3, "(0, 6)", id="v-at-height"),
        pytest.param(4, -4, "(4, 0)", id="u-at-width"),
    ],
)
def test_map_index_refuses_a_cell_off_the_map(x: int, y: int, position: str) -> None:
    """A cell off the map would land in another column or past the layer, so it is refused, named."""
    message = f"cell ({x}, {y}) is map position {position}, outside the 4x6 map"
    with pytest.raises(m.MapBinError, match=_exactly(message)):
        m.map_index(m.MapHeader(4, 6, 17), x, y)


def test_a_map_bin_error_is_a_value_error() -> None:
    """The command lines report a ValueError as bad input rather than crash."""
    assert issubclass(m.MapBinError, ValueError)
