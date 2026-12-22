"""Tests for tools/testmaps/ore_map.py, on small maps of our own."""

from __future__ import annotations

import pathlib
import re
import struct
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "testmaps"))

import map_cells
import ore_map as o

WIDTH, HEIGHT = 4, 8
# Where the resources of a WIDTH by HEIGHT map from _map start: after the header, the tiles and the heights.
RESOURCES = 17 + 4 * WIDTH * HEIGHT


def _map(resources: bool = True, trailer: bytes = b"") -> bytes:
    """A WIDTH by HEIGHT map whose every tile, height and resource is zero, plus an optional trailer.

    Without resources the header's resources offset is 0 and the layer is left out, as in a map that has none.
    """
    cells = WIDTH * HEIGHT
    heights = 17 + 3 * cells
    header = struct.pack("<BHHIII", 2, WIDTH, HEIGHT, 17, heights, heights + cells if resources else 0)
    return header + bytes(4 * cells + (2 * cells if resources else 0)) + trailer


def _resources(data: bytes) -> list[tuple[int, int]]:
    """Every cell's type and density in a map from _map, by its place in the layer."""
    return [struct.unpack_from("<BB", data, RESOURCES + 2 * i) for i in range(WIDTH * HEIGHT)]


def _exactly(message: str) -> str:
    """A pattern that matches the whole of the message and nothing else."""
    return r"\A" + re.escape(message) + r"\Z"


def test_lay_writes_the_type_and_density_at_each_cell() -> None:
    """Cells (3, 1) and (0, 0) are map positions (1, 4) and (0, 0): places 1 * HEIGHT + 4 and 0."""
    laid = o.lay(_map(trailer=b"trailer!"), [(3, 1), (0, 0)], 5, 10)
    expected = [(5, 10) if i in (1 * HEIGHT + 4, 0) else (0, 0) for i in range(WIDTH * HEIGHT)]
    assert _resources(laid) == expected
    assert laid.endswith(b"trailer!")


def test_lay_leaves_every_other_byte_as_it_was() -> None:
    """The tool only lays resources: the tiles, the heights and the other cells' resources must survive."""
    data = _map()[:17] + bytes(i % 251 for i in range(17, len(_map())))
    laid = o.lay(data, [(1, 0)], 5, 10)
    expected = bytearray(data)
    expected[RESOURCES + 2 : RESOURCES + 4] = bytes((5, 10))
    assert laid == bytes(expected)


def test_lay_copies_rather_than_changes_its_argument() -> None:
    """A test map is built from upstream's blank map, which must stay as it is."""
    data = _map()
    laid = o.lay(data, [(1, 0)], 5, 10)
    assert laid != data
    assert data == _map()


@pytest.mark.parametrize(
    ("resource_type", "density", "message"),
    [
        (-1, 12, "resource type -1 doesn't fit a cell, which holds 0 to 255"),
        (256, 12, "resource type 256 doesn't fit a cell, which holds 0 to 255"),
        (1, -1, "density -1 doesn't fit a cell, which holds 0 to 255"),
        (1, 256, "density 256 doesn't fit a cell, which holds 0 to 255"),
        (256, 256, "resource type 256 doesn't fit a cell, which holds 0 to 255"),
    ],
)
def test_lay_refuses_a_value_a_cell_cannot_hold(resource_type: int, density: int, message: str) -> None:
    """A cell holds its type and its density in a byte each; the values are checked before the map is read."""
    with pytest.raises(map_cells.MapBinError, match=_exactly(message)):
        o.lay(b"", [(0, 0)], resource_type, density)


@pytest.mark.parametrize(
    ("data", "cell", "message"),
    [
        pytest.param(
            _map()[:16], (0, 0), "map data too short for its header: 16 bytes, need 17", id="header"
        ),
        pytest.param(_map(resources=False), (0, 0), "the map has no resources layer", id="no-resources"),
        pytest.param(
            _map()[:-1],
            (0, 0),
            f"map data too short for its 4x8 resources: {RESOURCES + 63} bytes, need {RESOURCES + 64}",
            id="resources-cut-short",
        ),
        pytest.param(
            _map(), (5, 3), "cell (5, 3) is map position (1, 8), outside the 4x8 map", id="v-past-height"
        ),
        pytest.param(
            _map(), (-1, 3), "cell (-1, 3) lies left of the map, where no x is less than its y", id="left"
        ),
    ],
)
def test_lay_refuses_a_map_it_cannot_lay_on(data: bytes, cell: tuple[int, int], message: str) -> None:
    """A wrong map or a cell off it must stop the tool with the reason, rather than write a broken map."""
    with pytest.raises(map_cells.MapBinError, match=_exactly(message)):
        o.lay(data, [cell], 1, 12)


def test_main_lays_every_rectangle(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Each --rect adds its cells; cells (0, 0), (1, 0) and (2, 0) are places 0, 1 and 1 * HEIGHT + 2."""
    source = tmp_path / "src.map"
    output = tmp_path / "out.map"
    source.write_bytes(_map())
    argv = [str(source), str(output), "--rect", "0", "0", "2", "1", "--rect", "2", "0", "3", "1"]
    assert o.main([*argv, "--type", "5", "--density", "10"]) == 0
    assert capsys.readouterr().out == f"laid 3 cells of {source} into {output}\n"
    expected = [(5, 10) if i in (0, 1, 1 * HEIGHT + 2) else (0, 0) for i in range(WIDTH * HEIGHT)]
    assert _resources(output.read_bytes()) == expected


def test_main_counts_a_cell_of_two_rectangles_once(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Overlapping rectangles lay their shared cell once, and the line says how many cells were laid."""
    source = tmp_path / "src.map"
    output = tmp_path / "out.map"
    source.write_bytes(_map())
    assert o.main([str(source), str(output), "--rect", "0", "0", "2", "1", "--rect", "1", "0", "3", "1"]) == 0
    assert capsys.readouterr().out == f"laid 3 cells of {source} into {output}\n"


def test_main_lays_ore_at_its_greatest_density_by_default(tmp_path: Path) -> None:
    """The RA2 world's ore is type 1, and 12 is its greatest density there."""
    source = tmp_path / "src.map"
    output = tmp_path / "out.map"
    source.write_bytes(_map())
    assert o.main([str(source), str(output), "--rect", "0", "0", "1", "1"]) == 0
    assert _resources(output.read_bytes())[0] == (1, 12)


def test_main_dry_run_writes_nothing(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """--dry-run says what it would lay and leaves no output file behind."""
    source = tmp_path / "src.map"
    output = tmp_path / "out.map"
    source.write_bytes(_map())
    assert o.main([str(source), str(output), "--rect", "1", "0", "2", "1", "--dry-run"]) == 0
    assert capsys.readouterr().out == f"would lay 1 cell of {source} into {output}\n"
    assert not output.exists()


def test_main_reports_a_map_bin_error(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """An empty rectangle gives its reason on stderr, status 1 and no output file."""
    source = tmp_path / "src.map"
    output = tmp_path / "out.map"
    source.write_bytes(_map())
    assert o.main([str(source), str(output), "--rect", "1", "1", "1", "2"]) == 1
    assert capsys.readouterr().err == "error: the rectangle is empty: x1 (1) must be greater than x0 (1)\n"
    assert not output.exists()


@pytest.mark.parametrize("missing", ["source", "output folder"])
def test_main_reports_a_file_it_cannot_use(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], missing: str
) -> None:
    """A source that can't be read or an output that can't be written gives an error line and status 1."""
    source = tmp_path / "src.map"
    output = tmp_path / "gone" / "out.map" if missing == "output folder" else tmp_path / "out.map"
    if missing != "source":
        source.write_bytes(_map())
    assert o.main([str(source), str(output), "--rect", "0", "0", "1", "1"]) == 1
    assert capsys.readouterr().err.startswith("error: ")
    assert not output.exists()
