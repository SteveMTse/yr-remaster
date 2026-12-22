"""Tests for tools/testmaps/headless.py: the mod as a headless game sees it."""

from __future__ import annotations

import pathlib
import re
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "testmaps"))

import headless

REPO = pathlib.Path(__file__).resolve().parents[2]
MANIFEST = """\
Metadata:
\tTitle: a mod

GameSpeeds:
\tDefaultSpeed: default
\tSpeeds:
\t\tslow:
\t\t\tTimestep: 80
\t\t\tOrderLatency: 2
\t\tdefault:
\t\t\tName: normal
\t\t\tTimestep: 50
\t\t\tOrderLatency: 7
\t\tfast:
\t\t\tTimestep: 20
\t\t\tOrderLatency: 6

Rules:
\tmod|rules.yaml
"""


def speed(manifest: str, name: str) -> dict[str, str]:
    """The keys and values of one speed of a manifest."""
    [block] = re.findall(rf"^\t\t{name}:\n((?:\t\t\t.*\n)+)", manifest, re.MULTILINE)
    return dict(line.strip().split(": ") for line in block.splitlines())


def test_a_map_starts_with_short_ticks_and_nothing_else_of_its_speed_changes() -> None:
    changed = headless.with_short_ticks(MANIFEST)
    assert speed(changed, "default") == {"Name": "normal", "Timestep": "1", "OrderLatency": "7"}


def test_the_speed_that_seconds_are_counted_by_is_as_long_as_before() -> None:
    changed = headless.with_short_ticks(MANIFEST)
    [name] = re.findall(r"^\tDefaultSpeed: (.*)$", changed, re.MULTILINE)
    assert speed(changed, name) == speed(MANIFEST, "default")


def test_the_rest_of_the_manifest_stays() -> None:
    changed = headless.with_short_ticks(MANIFEST)
    assert speed(changed, "slow") == speed(MANIFEST, "slow")
    assert speed(changed, "fast") == speed(MANIFEST, "fast")
    assert changed.startswith("Metadata:\n\tTitle: a mod\n\nGameSpeeds:\n")
    assert changed.endswith("\t\t\tOrderLatency: 6\n\nRules:\n\tmod|rules.yaml\n")


@pytest.mark.parametrize(
    ("line", "other"),
    [
        ("\tDefaultSpeed: default\n", "\tDefaultSpeed: slow\n"),
        ("\tDefaultSpeed: default\n", ""),
        ("\t\tdefault:\n", "\t\tnormal:\n"),
        ("\t\tfast:\n", "\t\tdefault:\n"),
        ("\t\tfast:\n", "\t\tusual:\n"),
        ("\t\t\tTimestep: 50\n", ""),
        ("\t\t\tTimestep: 50\n", "\t\t\tTimestep: 50\n\t\t\tTimestep: 50\n"),
    ],
)
def test_a_manifest_it_does_not_know_is_refused(line: str, other: str) -> None:
    """A game at its usual pace, or one whose scripts wait too short, would only look like a headless one."""
    assert line in MANIFEST
    with pytest.raises(ValueError, match="should have one"):
        headless.with_short_ticks(MANIFEST.replace(line, other))


def test_the_mods_own_manifest_can_be_played_headless() -> None:
    changed = headless.with_short_ticks((REPO / "mods" / "yr" / "mod.yaml").read_text(encoding="utf-8"))
    assert speed(changed, "default")["Timestep"] == "1"


def test_the_platform_says_the_line_by_which_a_headless_game_is_known() -> None:
    platform = (REPO / "OpenRA.Platforms.Null" / "NullPlatform.cs").read_text(encoding="utf-8")
    [said] = re.findall(r'Console\.WriteLine\("(.*)"\);', platform)
    assert headless.draws_nothing(f"Loading mod: yr\n{said}\n")
    assert not headless.draws_nothing("Loading mod: yr\nUsing SDL 2 with OpenGL (Modern) renderer\n")


@pytest.fixture
def mod(tmp_path: pathlib.Path) -> pathlib.Path:
    """A small mod: its manifest, a folder and a file."""
    folder = tmp_path / "mods" / "yr"
    (folder / "rules").mkdir(parents=True)
    (folder / "mod.yaml").write_text(MANIFEST, encoding="utf-8")
    (folder / "rules" / "world.yaml").write_text("World:\n", encoding="utf-8")
    (folder / "chrome.yaml").write_text("chrome\n", encoding="utf-8")
    return folder


def test_the_copy_holds_a_changed_manifest_and_the_mods_own_files(
    tmp_path: pathlib.Path, mod: pathlib.Path
) -> None:
    copy = tmp_path / "scratch" / "yr"
    headless.prepare_mod(mod, copy)

    assert (copy / "mod.yaml").read_text(encoding="utf-8") == headless.with_short_ticks(MANIFEST)
    assert (mod / "mod.yaml").read_text(encoding="utf-8") == MANIFEST
    assert (copy / "rules").resolve() == (mod / "rules").resolve()
    assert (copy / "chrome.yaml").resolve() == (mod / "chrome.yaml").resolve()


def test_a_copy_is_made_anew_without_touching_what_its_links_lead_to(
    tmp_path: pathlib.Path, mod: pathlib.Path
) -> None:
    copy = tmp_path / "scratch" / "yr"
    headless.prepare_mod(mod, copy)
    (mod / "chrome.yaml").rename(mod / "chrome2.yaml")
    headless.prepare_mod(mod, copy)

    assert sorted(entry.name for entry in copy.iterdir()) == ["chrome2.yaml", "mod.yaml", "rules"]
    assert (mod / "rules" / "world.yaml").read_text(encoding="utf-8") == "World:\n"


def test_a_refused_manifest_leaves_the_last_copy_as_it_was(tmp_path: pathlib.Path, mod: pathlib.Path) -> None:
    copy = tmp_path / "scratch" / "yr"
    headless.prepare_mod(mod, copy)
    (mod / "mod.yaml").write_text("Metadata:\n", encoding="utf-8")

    with pytest.raises(ValueError, match="should have one"):
        headless.prepare_mod(mod, copy)
    assert (copy / "mod.yaml").read_text(encoding="utf-8") == headless.with_short_ticks(MANIFEST)


def test_a_copy_under_another_name_is_refused(tmp_path: pathlib.Path, mod: pathlib.Path) -> None:
    """The game would take it for another mod, and find neither the player's content nor the maps."""
    with pytest.raises(ValueError, match="should be called yr"):
        headless.prepare_mod(mod, tmp_path / "headless")
    assert not (tmp_path / "headless").exists()


def test_the_game_is_told_to_draw_nothing_and_to_take_the_copy(tmp_path: pathlib.Path) -> None:
    assert headless.game_args(tmp_path / "yr") == [
        "Game.Platform=Null",
        f"Game.Mod={tmp_path / 'yr'}",
        "Graphics.CapFramerateToGameFps=True",
    ]
