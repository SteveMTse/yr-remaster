"""Tests of how importers write their files."""

from __future__ import annotations

import fcntl
import os
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))

import output_paths
from output_paths import OutputPathError, check_output_path, write_atomically, write_bytes_atomically


@pytest.mark.parametrize("git", ["folder", "file"])
def test_the_same_places_are_open_in_every_checkout(tmp_path: pathlib.Path, git: str) -> None:
    """Whichever one the tool runs from. A clone has a folder `.git`, a worktree a file."""
    other = tmp_path / "other"
    (other / "mods" / "yr" / "rules").mkdir(parents=True)
    if git == "folder":
        (other / ".git").mkdir()
    else:
        (other / ".git").write_text("gitdir: elsewhere\n", encoding="utf-8")
    repository = tmp_path / "repository"
    check_output_path(other / "generated" / "hd" / "gi@2x.shp", repository)
    check_output_path(other / "mods" / "yr" / "rules" / "imported" / "values.yaml", repository)
    for tracked in ("docs/values.yaml", "mods/yr/rules/values.yaml", "values.yaml", "generated", "."):
        with pytest.raises(OutputPathError, match="importers write only under generated/"):
            check_output_path(other / tracked, repository)


def test_a_checkout_within_the_repository_has_places_of_its_own(tmp_path: pathlib.Path) -> None:
    """As its worktrees under build/ have. The nearest checkout counts."""
    worktree = tmp_path / "build" / "worktrees" / "m1"
    for checkout in (worktree, tmp_path):
        (checkout / ".git").mkdir(parents=True)
    check_output_path(worktree / "generated" / "values.yaml", tmp_path)
    with pytest.raises(OutputPathError):
        check_output_path(tmp_path / "build" / "worktrees" / "values.yaml", tmp_path)


def test_the_original_game_is_only_read(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Wherever it is, by the variable that names its folder or where it lies without one."""
    monkeypatch.setenv("YR_ORIGINAL_DIR", str(tmp_path / "game"))
    with pytest.raises(OutputPathError, match="the original game's folder is only read"):
        check_output_path(tmp_path / "game" / "hd" / "gi.shp", tmp_path / "repository")
    check_output_path(tmp_path / "games" / "gi.shp", tmp_path / "repository")

    monkeypatch.setenv("HOME", str(tmp_path))
    for unset in ("", None):
        if unset is None:
            monkeypatch.delenv("YR_ORIGINAL_DIR")
        else:
            monkeypatch.setenv("YR_ORIGINAL_DIR", unset)
        with pytest.raises(OutputPathError, match="only read"):
            check_output_path(tmp_path / "Games" / "RA2" / "gi.shp", tmp_path / "repository")


def test_a_folder_is_the_same_whatever_the_case_of_its_letters(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Where the disk takes both spellings for one folder, as a Mac's does; elsewhere they are two."""
    (tmp_path / "game").mkdir()
    (tmp_path / "repository").mkdir()
    monkeypatch.setenv("YR_ORIGINAL_DIR", str(tmp_path / "game"))
    in_the_game, tracked = tmp_path / "GAME" / "hd" / "gi.shp", tmp_path / "Repository" / "docs" / "gi.shp"
    if (tmp_path / "GAME").exists():
        with pytest.raises(OutputPathError, match="only read"):
            check_output_path(in_the_game, tmp_path / "repository")
        with pytest.raises(OutputPathError, match="importers write only under"):
            check_output_path(tracked, tmp_path / "repository")
    else:
        check_output_path(in_the_game, tmp_path / "repository")
        check_output_path(tracked, tmp_path / "repository")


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

    def wait(descriptor: int) -> None:
        seen.append((target.read_bytes(), os.fstat(descriptor).st_size))

    monkeypatch.setattr(output_paths, "_wait_for_the_disk", wait)
    write_bytes_atomically(target, b"longer")
    assert seen == [(b"old", 6)]
    assert target.read_bytes() == b"longer"


def test_the_disk_itself_has_the_data(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """On a Mac `fsync` only hands it to the disk, whose cache a power cut empties."""
    calls: list[object] = []
    monkeypatch.setattr(os, "fsync", lambda _descriptor: calls.append("fsync"))
    monkeypatch.setattr(fcntl, "fcntl", lambda _descriptor, command: calls.append(command))
    write_bytes_atomically(tmp_path / "file", b"new")
    if sys.platform == "darwin":
        assert calls == [fcntl.F_FULLFSYNC]
    else:
        assert calls == ["fsync"]


def test_a_write_that_fails_leaves_the_old_file(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """As on a full disk. The temporary file goes."""

    def full(_descriptor: int) -> None:
        raise OSError("No space left on device")

    target = tmp_path / "file"
    target.write_bytes(b"old")
    monkeypatch.setattr(output_paths, "_wait_for_the_disk", full)
    with pytest.raises(OSError, match="No space left"):
        write_bytes_atomically(target, b"new")
    assert target.read_bytes() == b"old"
    assert list(tmp_path.iterdir()) == [target]


def test_the_folder_of_the_missions_is_no_file_to_write(tmp_path: pathlib.Path) -> None:
    campaign = tmp_path / "mods" / "yr" / "maps" / "campaign"
    check_output_path(campaign / "one", tmp_path)
    with pytest.raises(OutputPathError, match="importers write only"):
        check_output_path(campaign, tmp_path)
