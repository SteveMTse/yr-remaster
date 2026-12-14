"""Tests for the playbacks and comparisons of tools/testmaps/render_parity.py."""

from __future__ import annotations

import pathlib
import sys
from dataclasses import dataclass

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "testmaps"))

import render_parity as rp


def screenshot(path: pathlib.Path, *pixels: tuple[int, int, int, int]) -> pathlib.Path:
    """Write a one-row screenshot of `pixels` to `path`, creating its folder."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(rp.write_png(rp.Image(len(pixels), 1, b"".join(bytes(pixel) for pixel in pixels))))
    return path


class Playback:
    """Stands in for rp.run_game: saves screenshots of `ticks` under Captures/`saved_as`."""

    def __init__(
        self, support: pathlib.Path, saved_as: str | None, ticks: tuple[int, ...] = (50, 200)
    ) -> None:
        self.support = support
        self.saved_as = saved_as
        self.ticks = ticks
        self.calls: list[tuple[list[str], pathlib.Path, float]] = []
        self.captures_existed = False

    def __call__(self, arguments: list[str], log: pathlib.Path, timeout: float) -> None:
        self.calls.append((arguments, log, timeout))
        self.captures_existed = (self.support / "Captures").exists()
        if self.saved_as is not None:
            for tick in self.ticks:
                screenshot(self.support / "Captures" / self.saved_as / f"tick-{tick}.png", (tick, 0, 0, 255))


@dataclass(frozen=True)
class Scene:
    """The paths of one playback of the Metal renderer."""

    support: pathlib.Path
    replay: pathlib.Path
    keep: pathlib.Path
    log: pathlib.Path

    def play(self) -> dict[int, pathlib.Path]:
        return rp.play(self.replay, self.support, "Metal", keep=self.keep, log=self.log, timeout=9.0)

    def run(self, monkeypatch: pytest.MonkeyPatch, saved_as: str | None = "Metal") -> Playback:
        """Make rp.run_game a playback that saves its screenshots under Captures/`saved_as`."""
        fake = Playback(self.support, saved_as)
        monkeypatch.setattr(rp, "run_game", fake)
        return fake


@pytest.fixture
def scene(tmp_path: pathlib.Path) -> Scene:
    out = tmp_path / "out"
    return Scene(tmp_path / "support", tmp_path / "x.orarep", out / "captures" / "Metal", out / "Metal.log")


def shots(
    folder: pathlib.Path, *ticks: int, pixel: tuple[int, int, int, int] = (1, 2, 3, 255)
) -> dict[int, pathlib.Path]:
    """One-pixel screenshots of `ticks` in `folder`, by tick."""
    return {tick: screenshot(folder / f"tick-{tick}.png", pixel) for tick in ticks}


def test_play_runs_the_replay_with_the_renderer(scene: Scene, monkeypatch: pytest.MonkeyPatch) -> None:
    fake = scene.run(monkeypatch)
    scene.play()
    assert fake.calls == [
        ([*rp.game_args(scene.support, "Metal"), f"Launch.Replay={scene.replay}"], scene.log, 9.0)
    ]


def test_play_removes_old_screenshots_first(scene: Scene, monkeypatch: pytest.MonkeyPatch) -> None:
    fake = scene.run(monkeypatch)
    screenshot(scene.support / "Captures" / "Metal" / "tick-999.png", (0, 0, 0, 255))
    assert sorted(scene.play()) == [50, 200]
    assert fake.captures_existed is False


def test_play_copies_the_screenshots_into_keep(scene: Scene, monkeypatch: pytest.MonkeyPatch) -> None:
    scene.run(monkeypatch)
    assert scene.play() == {50: scene.keep / "tick-50.png", 200: scene.keep / "tick-200.png"}
    for name in ("tick-50.png", "tick-200.png"):
        saved = scene.support / "Captures" / "Metal" / name
        assert (scene.keep / name).read_bytes() == saved.read_bytes()


def test_play_replaces_keep(scene: Scene, monkeypatch: pytest.MonkeyPatch) -> None:
    scene.run(monkeypatch)
    scene.keep.mkdir(parents=True)
    (scene.keep / "old.png").write_bytes(b"stale")
    scene.play()
    assert not (scene.keep / "old.png").exists()


def test_play_reports_a_fallback_renderer(scene: Scene, monkeypatch: pytest.MonkeyPatch) -> None:
    scene.run(monkeypatch, saved_as="Default")
    with pytest.raises(rp.ParityError) as caught:
        scene.play()
    message = str(caught.value)
    assert "Metal" in message
    assert "Default" in message
    assert str(scene.support / "Logs" / "graphics.log") in message


def test_play_reports_no_screenshots(scene: Scene, monkeypatch: pytest.MonkeyPatch) -> None:
    scene.run(monkeypatch, saved_as=None)
    with pytest.raises(rp.ParityError) as caught:
        scene.play()
    assert str(scene.log) in str(caught.value)


def test_compare_all_compares_every_tick_in_order(tmp_path: pathlib.Path) -> None:
    pixels = ((1, 2, 3, 255), (4, 5, 6, 255))
    reference = {tick: screenshot(tmp_path / "a" / f"tick-{tick}.png", *pixels) for tick in (200, 50)}
    candidate = {tick: screenshot(tmp_path / "b" / f"tick-{tick}.png", *pixels) for tick in (200, 50)}
    result = rp.compare_all(reference, candidate, 0, tmp_path / "diff")
    assert list(result) == [50, 200]
    assert set(result.values()) == {rp.Comparison(0, 2, 0)}
    diff = rp.read_png((tmp_path / "diff" / "tick-50.png").read_bytes())
    assert (diff.width, diff.height) == (2, 1)


@pytest.mark.parametrize(("tolerance", "differing"), [(2, 1), (3, 0)])
def test_compare_all_applies_the_tolerance(tmp_path: pathlib.Path, tolerance: int, differing: int) -> None:
    reference = shots(tmp_path / "a", 50, pixel=(100, 100, 100, 255))
    candidate = shots(tmp_path / "b", 50, pixel=(103, 100, 100, 255))
    result = rp.compare_all(reference, candidate, tolerance, tmp_path / "diff")
    assert result == {50: rp.Comparison(differing, 1, 3)}


def test_compare_all_replaces_the_diff_folder(tmp_path: pathlib.Path) -> None:
    stale = tmp_path / "diff" / "old.png"
    stale.parent.mkdir()
    stale.write_bytes(b"stale")
    rp.compare_all(shots(tmp_path / "a", 50), shots(tmp_path / "b", 50), 0, tmp_path / "diff")
    assert not stale.exists()


def test_compare_all_rejects_different_ticks(tmp_path: pathlib.Path) -> None:
    with pytest.raises(rp.ParityError):
        rp.compare_all(shots(tmp_path / "a", 50), shots(tmp_path / "b", 50, 200), 0, tmp_path / "diff")


def test_compare_all_names_a_missing_file(tmp_path: pathlib.Path) -> None:
    missing = tmp_path / "b" / "tick-50.png"
    with pytest.raises(rp.ParityError) as caught:
        rp.compare_all(shots(tmp_path / "a", 50), {50: missing}, 0, tmp_path / "diff")
    assert str(missing) in str(caught.value)


def test_compare_all_names_a_file_that_is_not_a_png(tmp_path: pathlib.Path) -> None:
    garbage = tmp_path / "b" / "tick-50.png"
    garbage.parent.mkdir()
    garbage.write_bytes(b"garbage")
    with pytest.raises(rp.ParityError) as caught:
        rp.compare_all(shots(tmp_path / "a", 50), {50: garbage}, 0, tmp_path / "diff")
    assert str(garbage) in str(caught.value)


def test_edit_opens_the_map_in_the_editor(scene: Scene, monkeypatch: pytest.MonkeyPatch) -> None:
    """The editor is reached only through its launch argument, with the same settings as a playback."""
    playback = scene.run(monkeypatch, saved_as="Metal/Editor")
    result = rp.edit(scene.support, "Metal", keep=scene.keep, log=scene.log, timeout=9.0)
    assert playback.calls == [
        ([*rp.game_args(scene.support, "Metal"), "Launch.Editor=render-parity"], scene.log, 9.0)
    ]
    assert result == {50: scene.keep / "tick-50.png", 200: scene.keep / "tick-200.png"}
    assert all(path.is_file() for path in result.values())


def test_edit_removes_old_screenshots_first(scene: Scene, monkeypatch: pytest.MonkeyPatch) -> None:
    """A screenshot left by an earlier run would otherwise be compared as this run's."""
    screenshot(scene.support / "Captures" / "Metal" / "Editor" / "tick-999.png", (0, 0, 0, 255))
    playback = scene.run(monkeypatch, saved_as="Metal/Editor")
    result = rp.edit(scene.support, "Metal", keep=scene.keep, log=scene.log, timeout=9.0)
    assert not playback.captures_existed
    assert set(result) == {50, 200}


def test_edit_ignores_a_replays_screenshots(scene: Scene, monkeypatch: pytest.MonkeyPatch) -> None:
    """A replay's screenshots must never pass for the editor's."""
    scene.run(monkeypatch, saved_as="Metal")
    with pytest.raises(rp.ParityError, match="no screenshot was saved by the map editor"):
        rp.edit(scene.support, "Metal", keep=scene.keep, log=scene.log, timeout=9.0)


def test_edit_reports_a_fallback_renderer(scene: Scene, monkeypatch: pytest.MonkeyPatch) -> None:
    """An editor that fell back to OpenGL must say so, not report that it saved nothing."""
    scene.run(monkeypatch, saved_as="Default/Editor")
    with pytest.raises(rp.ParityError, match="under Default"):
        rp.edit(scene.support, "Metal", keep=scene.keep, log=scene.log, timeout=9.0)
