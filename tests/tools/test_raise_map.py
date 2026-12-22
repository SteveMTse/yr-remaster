"""Tests for tools/testmaps/raise_map.py, on small maps of our own."""

from __future__ import annotations

import pathlib
import struct
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "testmaps"))

import map_cells
import raise_map as r

# The maps here are 4 columns of 8 rows: 17 bytes of header, 96 of tiles, then 32 of heights.
_HEIGHTS = 17 + 3 * 32


def _map(trailer: bytes = b"", heights_offset: int = _HEIGHTS) -> bytes:
    """A flat map of 4 by 8, whose every tile is (5, 6), plus an optional trailer."""
    header = struct.pack("<BHHIII", 2, 4, 8, 17, heights_offset, _HEIGHTS + 32)
    return header + b"\x05\x00\x06" * 32 + b"\x00" * 32 + trailer


def test_raise_cells_changes_the_heights_of_those_cells_alone() -> None:
    """Cell (3, 1) is the fifth of the second column and (0, 0) the first of the first; all else stays."""
    raised = r.raise_cells(_map(b"trailer!"), [(3, 1), (0, 0)], 4)
    changed = {index: byte for index, byte in enumerate(raised) if byte != _map(b"trailer!")[index]}
    assert changed == {113: 4, 125: 4}
    assert len(raised) == len(_map(b"trailer!"))


def test_raise_cells_copies_rather_than_mutates() -> None:
    """The map read stays as it was, so that a tool can try several heights on it."""
    data = _map()
    assert r.raise_cells(data, [(1, 0)], 2) is not data
    assert data == _map()


def test_raise_cells_gives_a_height_whatever_the_cell_had() -> None:
    """The height counts from the map's lowest ground, not from where the cell lay."""
    high = bytearray(_map())
    high[_HEIGHTS] = 3
    assert r.raise_cells(bytes(high), [(0, 0)], 4)[_HEIGHTS] == 4


@pytest.mark.parametrize("height", [0, 16])
def test_the_lowest_and_the_highest_height_are_known(height: int) -> None:
    """The maps' heights run from 0 to 16, both ends included."""
    assert r.raise_cells(_map(), [(0, 0)], height)[113] == height


@pytest.mark.parametrize("height", [-1, 17])
def test_a_height_that_the_maps_do_not_know_is_refused(height: int) -> None:
    """The engine would bring a height past the highest down to it without a word."""
    with pytest.raises(r.HeightError, match=f"height {height} is outside the maps' 0 to 16"):
        r.raise_cells(_map(), [(0, 0)], height)


def test_a_map_without_heights_is_refused() -> None:
    """A flat grid's map has no heights, and its header says so by an offset of 0."""
    with pytest.raises(r.HeightError, match="the map has no heights"):
        r.raise_cells(_map(heights_offset=0), [(0, 0)], 4)


def test_heights_cut_short_are_refused() -> None:
    """A file that ends among its heights isn't a whole map."""
    with pytest.raises(r.HeightError, match="too short for its 4x8 heights: 144 bytes, need 145"):
        r.raise_cells(_map()[:144], [(0, 0)], 4)


def test_a_cell_off_the_map_is_refused() -> None:
    """A cell off the map would land among another column's heights."""
    with pytest.raises(map_cells.MapBinError, match="outside the 4x8 map"):
        r.raise_cells(_map(), [(5, 3)], 4)


def test_a_height_error_is_a_map_bin_error() -> None:
    """The command line catches MapBinError, so raising's own refusals must be one."""
    assert issubclass(r.HeightError, map_cells.MapBinError)


def test_main_raises_a_file(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """main writes the raised map and prints what it did."""
    source = tmp_path / "src.map"
    output = tmp_path / "out.map"
    source.write_bytes(_map())
    assert r.main([str(source), str(output), "--rect", "1", "0", "3", "2", "--height", "4"]) == 0
    assert capsys.readouterr().out == f"raised 4 cells of {source} to 4 into {output}\n"
    # Cell (1, 0) is the second of the first column; cell (0, 0), outside the rectangle, stays as it was.
    raised = output.read_bytes()
    assert (raised[113], raised[114]) == (0, 4)


def test_main_dry_run_writes_nothing(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """--dry-run prints the 'would raise' line and leaves no output file behind."""
    source = tmp_path / "src.map"
    output = tmp_path / "out.map"
    source.write_bytes(_map())
    argv = [str(source), str(output), "--rect", "1", "0", "2", "1", "--height", "4", "--dry-run"]
    assert r.main(argv) == 0
    assert capsys.readouterr().out == f"would raise 1 cell of {source} to 4 into {output}\n"
    assert not output.exists()


@pytest.mark.parametrize(
    ("column", "height", "reason"),
    [
        pytest.param("0", "17", "height 17 is outside the maps' 0 to 16", id="height"),
        pytest.param("1", "4", "the rectangle is empty: x1 (1) must be greater than x0 (1)", id="rectangle"),
    ],
)
def test_main_reports_what_it_refuses(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], column: str, height: str, reason: str
) -> None:
    """What raising or the shared module refuses gives an 'error:' line, status 1 and no output file."""
    source = tmp_path / "src.map"
    output = tmp_path / "out.map"
    source.write_bytes(_map())
    assert r.main([str(source), str(output), "--rect", column, "0", "1", "1", "--height", height]) == 1
    assert capsys.readouterr().err == f"error: {reason}\n"
    assert not output.exists()


def test_main_reports_a_missing_source(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """A source that can't be read gives an 'error:' line on stderr and status 1."""
    output = tmp_path / "out.map"
    argv = [str(tmp_path / "gone.map"), str(output), "--rect", "0", "0", "1", "1", "--height", "4"]
    assert r.main(argv) == 1
    assert capsys.readouterr().err.startswith("error:")
    assert not output.exists()
