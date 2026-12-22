"""What a game needs to play without a window, a picture or a sound, as fast as its ticks can be worked out.

The simulation counts ticks, so it is the same game however long they last; docs/design/headless-tests.md
names the few places where the engine looks at the clock. Two things keep a game's usual pace: a tick
waits until its forty milliseconds are over, and the game draws at least one frame a tick. So a headless
game runs on the platform OpenRA.Platforms.Null, which draws nothing, and its ticks last a millisecond.

A map started from the command line gets the speed called ``default``, unless its rules lock the choice.
That speed is the one with the short ticks here, in a copy of the mod's manifest; the copy lies in a folder
whose other entries are links to the mod's own. Lua turns seconds into ticks by the speed that the
manifest names as ``DefaultSpeed``. The copy names one with the usual length there, so a script waits as
many ticks as ever.
"""

from __future__ import annotations

import pathlib
import re
import shutil

MANIFEST = "mod.yaml"
PLATFORM_LINE = "Using the Null platform"  # NullPlatform.cs prints it when the game asks for its window.
TICK_MILLISECONDS = 1
USUAL_SPEED = "usual"  # The copy's name for the mod's own default speed.
DEFAULT_SPEED_LINE = re.compile(r"^(\tDefaultSpeed: )default$", re.MULTILINE)
DEFAULT_SPEED = re.compile(r"^\t\tdefault:\n((?:\t\t\t.*\n)+)", re.MULTILINE)
TIMESTEP = re.compile(r"^(\t\t\tTimestep: )\d+$", re.MULTILINE)


def with_short_ticks(manifest: str) -> str:
    """The mod's manifest with short ticks at the speed a map starts with, and Lua's seconds as they were."""
    speeds = DEFAULT_SPEED.findall(manifest)
    has_usual = f"\n\t\t{USUAL_SPEED}:\n" in manifest
    if len(speeds) != 1 or has_usual or not DEFAULT_SPEED_LINE.search(manifest):
        raise ValueError(
            "the mod's manifest should have one speed `default`, name it as DefaultSpeed, "
            f"and have none that is called `{USUAL_SPEED}`"
        )

    short, changed = TIMESTEP.subn(rf"\g<1>{TICK_MILLISECONDS}", speeds[0])
    if changed != 1:
        raise ValueError("the mod's speed `default` should have one Timestep")

    named = DEFAULT_SPEED_LINE.sub(rf"\g<1>{USUAL_SPEED}", manifest)
    return DEFAULT_SPEED.sub(lambda _: f"\t\t{USUAL_SPEED}:\n{speeds[0]}\t\tdefault:\n{short}", named)


def prepare_mod(mod: pathlib.Path, copy: pathlib.Path) -> None:
    """Make the folder ``copy`` that a headless game takes ``mod`` from."""
    if copy.name != mod.name:
        raise ValueError(f"the game takes the mod's id from its folder: {copy} should be called {mod.name}")

    manifest = with_short_ticks((mod / MANIFEST).read_text(encoding="utf-8"))
    if copy.exists():
        shutil.rmtree(copy)  # It removes the links, not what they lead to.

    copy.mkdir(parents=True)
    for entry in mod.iterdir():
        if entry.name != MANIFEST:
            (copy / entry.name).symlink_to(entry, target_is_directory=entry.is_dir())

    (copy / MANIFEST).write_text(manifest, encoding="utf-8")


def game_args(copy: pathlib.Path) -> list[str]:
    """The launcher arguments of a headless game of the mod in ``copy``; they go after the usual ones."""
    return [
        "Game.Platform=Null",
        f"Game.Mod={copy}",
        # Else a limit on the frames a second, which the player may have set, holds up the ticks as well.
        "Graphics.CapFramerateToGameFps=True",
    ]


def draws_nothing(output: str) -> bool:
    """Whether the game that wrote ``output`` runs on the headless platform."""
    return PLATFORM_LINE in output
