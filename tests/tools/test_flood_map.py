"""Tests for tools/testmaps/flood_map.py, on small maps of our own."""

from __future__ import annotations

import pathlib
import struct
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "testmaps"))

import flood_map as f
import map_cells

TEMPLATE = 322


def _map(width: int, height: int, trailer: bytes = b"") -> bytes:
    """A map of the given size whose every tile is (0, 0), plus an optional trailer."""
    header = struct.pack("<BHHIII", 2, width, height, 17, 0, 17 + 3 * width * height)
    return header + b"\x00\x00\x00" * (width * height) + trailer


def _patch(data: bytes, fmt: int | None = None, tiles_offset: int | None = None) -> bytes:
    """A copy of a map with the format byte and/or the tiles offset replaced."""
    out = bytearray(data)
    if fmt is not None:
        out[0] = fmt
    if tiles_offset is not None:
        struct.pack_into("<I", out, 5, tiles_offset)
    return bytes(out)


def test_flood_writes_the_template_at_the_cell_offsets() -> None:
    """Each cell's tile becomes (template, 0); the other tiles and trailer survive."""
    width, height = 4, 8
    # cells (3, 1) and (0, 0), i.e. map positions (1, 4) and (0, 0)
    touched = {17 + 3 * (u * height + v) for u, v in [(1, 4), (0, 0)]}
    flooded = f.flood(_map(width, height, b"trailer!"), [(3, 1), (0, 0)], TEMPLATE)
    for index in range(width * height):
        offset = 17 + 3 * index
        expected: tuple[int, int] = (TEMPLATE, 0) if offset in touched else (0, 0)
        assert struct.unpack_from("<HB", flooded, offset) == expected
    assert flooded[17 + 3 * width * height :] == b"trailer!"


def test_flood_copies_rather_than_mutates() -> None:
    """flood returns a different object and leaves every input tile at (0, 0)."""
    data = _map(4, 8)
    flooded = f.flood(data, [(1, 0), (2, 1)], TEMPLATE)
    assert flooded is not data
    assert flooded != data
    tiles = [struct.unpack_from("<HB", data, 17 + 3 * i) for i in range(4 * 8)]
    assert tiles == [(0, 0)] * (4 * 8)


@pytest.mark.parametrize(
    ("data", "cells", "error", "match"),
    [
        pytest.param(_map(2, 2)[:16], [(0, 0)], map_cells.MapBinError, "short", id="header-too-short"),
        pytest.param(_patch(_map(2, 2), fmt=3), [(0, 0)], map_cells.MapBinError, "format", id="bad-format"),
        pytest.param(
            _patch(_map(2, 2), tiles_offset=18), [(0, 0)], map_cells.MapBinError, "offset", id="bad-offset"
        ),
        pytest.param(_map(4, 8)[:100], [(0, 0)], f.FloodError, "short", id="tiles-truncated"),
        pytest.param(_map(4, 8), [(-1, 3)], map_cells.MapBinError, "outside", id="u-below-zero"),
        pytest.param(_map(4, 8), [(5, 3)], map_cells.MapBinError, "outside", id="v-past-height"),
    ],
)
def test_flood_refusals(
    data: bytes, cells: list[tuple[int, int]], error: type[map_cells.MapBinError], match: str
) -> None:
    """Bad headers and cells off the map raise the shared MapBinError, and tiles cut short a FloodError."""
    with pytest.raises(error, match=match):
        f.flood(data, cells, TEMPLATE)


def test_a_flood_error_is_a_map_bin_error() -> None:
    """The command line catches MapBinError, so flooding's own refusals must be one."""
    assert issubclass(f.FloodError, map_cells.MapBinError)


def test_main_floods_a_file(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """main writes the flooded map, with the template it is given, and prints what it did."""
    source = tmp_path / "src.map"
    output = tmp_path / "out.map"
    source.write_bytes(_map(4, 8))
    argv = [str(source), str(output), "--rect", "1", "0", "3", "2", "--template", "7"]
    assert f.main(argv) == 0
    line = capsys.readouterr().out.strip()
    assert line == f"flooded 4 cells of {source} into {output}"
    # Cell (1, 0) is map position (0, 1); cell (0, 0), outside the rectangle, stays as it was.
    flooded = output.read_bytes()
    assert struct.unpack_from("<HB", flooded, 17 + 3 * 1) == (7, 0)
    assert struct.unpack_from("<HB", flooded, 17) == (0, 0)


def test_main_dry_run_writes_nothing(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """--dry-run prints the 'would flood' line and leaves no output file behind."""
    source = tmp_path / "src.map"
    output = tmp_path / "out.map"
    source.write_bytes(_map(4, 8))
    argv = [str(source), str(output), "--rect", "1", "0", "3", "2", "--dry-run"]
    assert f.main(argv) == 0
    captured = capsys.readouterr()
    assert captured.out.strip() == f"would flood 4 cells of {source} into {output}"
    assert not output.exists()


@pytest.mark.parametrize("template", [-1, 0x10000])
def test_flood_refuses_a_template_a_tile_cannot_hold(template: int) -> None:
    """A tile stores its template in two bytes, so a template outside them is refused."""
    with pytest.raises(f.FloodError, match="template"):
        f.flood(_map(2, 2), [(0, 0)], template)


def test_main_reports_a_flood_error(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """An empty rectangle gives an 'error:' line on stderr, status 1 and no output file."""
    source = tmp_path / "src.map"
    output = tmp_path / "out.map"
    source.write_bytes(_map(4, 8))
    assert f.main([str(source), str(output), "--rect", "2", "0", "2", "2"]) == 1
    assert capsys.readouterr().err.startswith("error: the rectangle is empty")
    assert not output.exists()


def test_main_reports_a_missing_source(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """A source that cannot be read gives an 'error:' line on stderr and status 1."""
    output = tmp_path / "out.map"
    argv = [str(tmp_path / "gone.map"), str(output), "--rect", "0", "0", "1", "2"]
    assert f.main(argv) == 1
    captured = capsys.readouterr()
    assert captured.err.startswith("error:")
    assert not output.exists()
