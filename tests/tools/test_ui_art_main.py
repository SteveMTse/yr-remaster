"""Tests ui_art's command line, with the engine utility replaced by fakes that write small PCX and PNG
files of their own."""

from __future__ import annotations

import pathlib
import struct
import sys
from collections.abc import Callable, Sequence

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))

import extract_game_files
import ui_art
from extract_game_files import ExtractError


@pytest.fixture(autouse=True)
def staging(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> pathlib.Path:
    """Stage under the test's own folder rather than the repository's generated/."""
    staging = tmp_path / "generated"
    monkeypatch.setattr(ui_art, "STAGING", staging)
    return staging


def _pcx() -> bytes:
    """A PCX file of 47 by 23 pixels whose centre-cropped 45 by 21 is all index 1, opaque."""
    header = bytearray(128)
    header[0] = 10
    header[1] = 5
    header[2] = 1
    header[3] = 8
    struct.pack_into("<HHHH", header, 4, 0, 0, 46, 22)
    header[65] = 1
    struct.pack_into("<H", header, 66, 48)

    rows = bytearray()
    for _ in range(23):
        rows += bytes((0xC1, 0))
        rows += bytes((0xED, 1))
        rows += bytes((0xC2, 0))

    palette = bytearray(768)
    palette[0:3] = bytes((255, 0, 255))
    palette[3:6] = bytes((10, 20, 30))

    return bytes(header) + bytes(rows) + b"\x0c" + bytes(palette)


def _list(tmp_path: pathlib.Path, frame: int = 1) -> pathlib.Path:
    """Write and return a list of one flag and one insignia asking for `frame`."""
    path = tmp_path / "ui_art.toml"
    path.write_text(
        f"""[[flag]]
faction = "f1"
file = "f1.pcx"

[[insignia]]
suffix = "s1"
sprite = "s1.sprite"
palette = "s1.palette"
frame = {frame}
""",
        encoding="utf-8",
    )
    return path


def _fake_utility(monkeypatch: pytest.MonkeyPatch) -> list[list[str]]:
    """Replace the engine utility with fakes that write small files and record each call's arguments."""
    calls: list[list[str]] = []

    def fake_extract(*args: object, **_kwargs: object) -> None:
        names = args[2]
        folder = pathlib.Path(str(args[3]))
        assert isinstance(names, Sequence)
        calls.append([str(name) for name in names])
        for name in names:
            text = str(name)
            if text.endswith(".pcx"):
                (folder / text).write_bytes(_pcx())
            else:
                (folder / text).write_bytes(b"x")

    def fake_run_utility(*args: object, **_kwargs: object) -> None:
        arguments = args[2]
        folder = pathlib.Path(str(args[3]))
        assert isinstance(arguments, Sequence)
        calls.append([str(argument) for argument in arguments])
        frame = ui_art.Image(4, 3, bytes([200, 100, 50, 255]) * 12)
        for number in (0, 1):
            (folder / f"s1-{number:04d}.png").write_bytes(ui_art.write_png(frame))

    monkeypatch.setattr(extract_game_files, "extract", fake_extract)
    monkeypatch.setattr(extract_game_files, "run_utility", fake_run_utility)
    return calls


def _size(path: pathlib.Path) -> tuple[int, int]:
    """A PNG file's width and height from its IHDR header."""
    data = path.read_bytes()
    return struct.unpack(">II", data[16:24])


def _power_of_two(side: int) -> int:
    """The least power of two at or above `side`."""
    power = 1
    while power < side:
        power *= 2
    return power


def test_main_writes_the_flags_below_upstreams_and_the_insignia(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The fakes write a flag PCX and two sprite frames, so both images can be made from them."""
    calls = _fake_utility(monkeypatch)

    argv = ["--list", str(_list(tmp_path)), "--output", str(tmp_path / "out")]
    assert ui_art.main(argv) == 0

    buttons = ui_art.read_png(ui_art.UPSTREAM_BUTTONS.read_bytes())
    flags = ui_art.read_png((tmp_path / "out" / "flags.png").read_bytes())
    # Each image is padded to sides that are powers of two, as the engine's OpenGL and our Metal both need.
    assert (flags.width, flags.height) == (_power_of_two(buttons.width), _power_of_two(buttons.height + 21))
    row = buttons.height * flags.width * 4
    assert flags.pixels[row : row + 4] == bytes((10, 20, 30, 255))
    assert flags.pixels[row + 45 * 4 : row + 46 * 4] == bytes(4)

    assert _size(tmp_path / "out" / "radar-s1.png") == (256, 256)

    assert calls == [["f1.pcx", "s1.sprite", "s1.palette"], ["--png", "s1.sprite", "s1.palette"]]
    out = capsys.readouterr().out
    assert f"ui_art: flag f1 at 0,{buttons.height}" in out


def test_a_dry_run_makes_the_images_but_writes_nothing(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A dry run still extracts and makes both images but skips writing them."""
    _fake_utility(monkeypatch)

    argv = ["--list", str(_list(tmp_path)), "--output", str(tmp_path / "out"), "--dry-run"]
    assert ui_art.main(argv) == 0

    assert not (tmp_path / "out").exists()
    assert "ui_art: would write" in capsys.readouterr().out


def test_a_frame_the_sprite_lacks_is_reported(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The fake writes only frames 0 and 1, so the listed frame 5 has no file to read."""
    _fake_utility(monkeypatch)

    argv = ["--list", str(_list(tmp_path, frame=5)), "--output", str(tmp_path / "out")]
    assert ui_art.main(argv) == 1
    assert "s1.sprite has no frame 5" in capsys.readouterr().err


def test_a_failed_conversion_names_its_sprite(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The sprite's name goes in front of the ExtractError's text so the failing insignia is known."""
    _fake_utility(monkeypatch)

    def fake_run_utility(*_args: object, **_kwargs: object) -> None:
        raise ExtractError("boom")

    monkeypatch.setattr(extract_game_files, "run_utility", fake_run_utility)

    argv = ["--list", str(_list(tmp_path)), "--output", str(tmp_path / "out")]
    assert ui_art.main(argv) == 1
    assert "s1.sprite: boom" in capsys.readouterr().err


def test_a_failed_extraction_is_reported(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The first call fails before any image is made, so its error reaches stderr as it is."""

    def fake_extract(*_args: object, **_kwargs: object) -> None:
        raise ExtractError("no archive")

    monkeypatch.setattr(extract_game_files, "extract", fake_extract)

    argv = ["--list", str(_list(tmp_path)), "--output", str(tmp_path / "out")]
    assert ui_art.main(argv) == 1
    assert "no archive" in capsys.readouterr().err


def test_a_list_in_another_encoding_is_named(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The list and upstream's chrome are UTF-8 files: one that isn't is a message with its name, not a
    traceback."""
    broken = tmp_path / "broken"
    broken.write_bytes(b"# \xfc\n")
    assert ui_art.main(["--list", str(broken), "--output", str(tmp_path / "out")]) == 1
    monkeypatch.setattr(ui_art, "UPSTREAM_CHROME", broken)
    assert ui_art.main(["--list", str(_list(tmp_path)), "--output", str(tmp_path / "out")]) == 1
    assert capsys.readouterr().err == f"ui_art: {broken}: not UTF-8 text, at byte 2\n" * 2


def test_an_output_where_git_tracks_files_is_refused(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """An output folder under the repository that is neither imported nor generated would be committed."""
    _fake_utility(monkeypatch)

    target = ui_art.REPO_ROOT / "mods" / "yr" / "uibits"
    argv = ["--list", str(_list(tmp_path)), "--output", str(target)]
    assert ui_art.main(argv) == 1
    assert "importers write only under" in capsys.readouterr().err
    assert not (target / "flags.png").exists()


def test_the_games_files_are_staged_under_generated_and_removed(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch, staging: pathlib.Path
) -> None:
    """The game's files are extracted into a folder under generated/ that is gone once the images are made."""
    _fake_utility(monkeypatch)

    folders: list[pathlib.Path] = []
    extract: Callable[..., None] = extract_game_files.extract

    def fake_extract(*args: object, **kwargs: object) -> None:
        folders.append(pathlib.Path(str(args[3])))
        extract(*args, **kwargs)

    monkeypatch.setattr(extract_game_files, "extract", fake_extract)

    argv = ["--list", str(_list(tmp_path)), "--output", str(tmp_path / "out")]
    assert ui_art.main(argv) == 0

    assert len(folders) == 1
    assert folders[0].parent == staging
    assert folders[0].name.startswith(".ui-art-")
    assert not folders[0].exists()


def test_a_failed_extraction_leaves_nothing_staged(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch, staging: pathlib.Path
) -> None:
    """An extraction that fails after writing a file into the staging folder leaves nothing there."""
    folders: list[pathlib.Path] = []

    def fake_extract(*args: object, **_kwargs: object) -> None:
        folder = pathlib.Path(str(args[3]))
        folders.append(folder)
        (folder / "f1.pcx").write_bytes(b"x")
        raise ExtractError("no archive")

    monkeypatch.setattr(extract_game_files, "extract", fake_extract)

    argv = ["--list", str(_list(tmp_path)), "--output", str(tmp_path / "out")]
    assert ui_art.main(argv) == 1
    assert [folder.parent for folder in folders] == [staging]
    assert list(staging.iterdir()) == []
