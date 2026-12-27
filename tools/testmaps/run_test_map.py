#!/usr/bin/env python3
"""Run one of the yr mod's self-checking test maps in the game and report its verdicts.

The map lives under ``mods/yr/maps/test/<map>/`` and its Lua script plays it while printing one
line per case to the game's ``lua.log``, which OpenRA truncates once per game process, when the
first map with a script loads::

    TEST <map> started
    TEST <map> <case>: PASS (<detail>)
    TEST <map> <case>: FAIL (<detail>)
    TEST <map> done

``done`` appears once every case has a verdict; a Lua error shows up as a line starting with
``Fatal Lua Error: ``, and a crash writes an ``exception-<time>.log`` next to ``lua.log`` without
ever printing ``done``. Every run's ``lua.log``, any exception log written by it and the launcher's
own output are copied to ``build/logs/`` so that a report can point at them, and ``--runs N`` plays
the map N times in a row to check that a test is not flaky. Every run must pass, unless ``--min-passed K``
sets a quorum: a balance test between two bots wins most runs, not each, as the seed draws each run's luck.

Each run plays in a fresh support folder of its own, ``build/testmaps/support/``, which links to the
content installed in the player's OpenRA folder and starts from a copy of the player's settings, so
prompts they answered stay answered. Everything the game writes, its settings, logs and replays
included, stays there: a run never changes the player's own settings.

``--headless`` plays the same game without a window, a picture or a sound, as fast as its ticks can be
worked out: see ``headless.py``. Nothing is drawn, so a mistake in the code that draws stays hidden.

``--touch-window WxH`` plays in a window of W by H points with the UI laid out for a touch screen, as
the iOS app has it (``docs/design/ios-layouts.md``): a phone's safe area in a window draws that phone's
touch HUD on the Mac.

``--app`` plays the map in a packaged app (``platform/macos/package-app.sh``) as a new account of the Mac
would have it: from a home folder of its own under ``build/testmaps/app-home``, which holds the content and
the map in the app's folder for the player's maps and nothing else, in an environment that names none of
this account's tools, and from the root folder rather than this checkout. The pictures that a map's
``InterfaceSteps`` take are kept with the logs.

The launcher needs ``dotnet`` on ``PATH``, as ``make`` does; an app holds its own runtime.

Exit codes: 0 when every run passed, 1 otherwise, and 2 without running anything when the launcher,
``dotnet`` or the headless platform is missing, the mod's manifest isn't one that ``headless.py`` can
shorten the ticks in, an app lacks a launcher that runs or a folder for the player's maps, the map isn't one
of the test maps (``--app``), no game content is installed, or a yr game was already running.
"""

from __future__ import annotations

import argparse
import contextlib
import os
import pathlib
import re
import shutil
import signal
import subprocess
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from typing import BinaryIO, Protocol

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import headless

REPO = pathlib.Path(__file__).resolve().parents[2]
LAUNCHER = REPO / "launch-game.sh"
MOD = REPO / "mods" / "yr"
HEADLESS_MOD = REPO / "build" / "testmaps" / "headless" / MOD.name
HEADLESS_PLATFORM = REPO / "engine" / "bin" / "OpenRA.Platforms.Null.dll"
# Where a home folder keeps the game's support folder.
HOME_SUPPORT = pathlib.PurePosixPath("Library/Application Support/OpenRA")
# The player's own OpenRA folder: the tools read its content and settings, and never write to it.
USER_SUPPORT = pathlib.Path.home() / HOME_SUPPORT
SUPPORT = REPO / "build" / "testmaps" / "support"
APP_HOME = REPO / "build" / "testmaps" / "app-home"
# The content that the app's own installer leaves for a new account (mods/yr-content/installer), and the HD
# art, which the art tools make (tools/art) and no installer does.
INSTALLED_CONTENT = (MOD.name,)
HD_ART_CONTENT = f"{MOD.name}-hd"
TEST_MAPS = MOD / "maps" / "test"
# Where a packaged app keeps its parts.
APP_LAUNCHER = pathlib.PurePosixPath("Contents/MacOS/Launcher")
APP_MANIFEST = pathlib.PurePosixPath("Contents/Resources/mods") / MOD.name / "mod.yaml"
# The system's own tools, as a new account's programs find them.
SYSTEM_PATH = "/usr/bin:/bin:/usr/sbin:/sbin"
# Where the Finder starts an app. Only the launcher starts there: it starts the game in the app's own folder.
FILESYSTEM_ROOT = pathlib.Path("/")
# Where InterfaceSteps saves its pictures, under the support folder, which the next run removes.
PICTURES = pathlib.PurePosixPath("Captures/Interface")
CONTENT_NAME = "Content"
SETTINGS_NAME = "settings.yaml"
LOGS_NAME = "Logs"
DEFAULT_KEEP = REPO / "build" / "logs"
DEFAULT_TIMEOUT = 600.0  # A loaded map plays every case well inside this, even on a slow machine.
POLL_SECONDS = 1.0
STOP_GRACE_SECONDS = 10.0
EXIT_PASSED = 0
EXIT_FAILED = 1
EXIT_ERROR = 2  # argparse's own usage errors report the same code.
LUA_LOG_NAME = "lua.log"
LUA_LOG_SUFFIX = ".lua.log"
OUTPUT_LOG_SUFFIX = ".out.log"
EXCEPTION_GLOB = "exception-*.log"
PICTURE_GLOB = "*.png"
# A game of this checkout's launcher, or of a packaged app; pgrep reads it as an extended regular expression.
RUNNING_GAME_PATTERN = "OpenRA.dll Game.Mod=yr|Contents/MacOS/game-host"
# Game prints this when the platform it was asked for fails to start, before it tries the next one.
FALLBACK_LINE = "Renderer initialization failed"
LUA_ERROR_PREFIX = "Fatal Lua Error: "
STOP_POLL_SECONDS = 0.2
MIN_RUNS = 1
PARAGRAPH_BREAK = "\n\n"

# The entry of a mod's MapFolders for the maps that the player keeps in the support folder.
USER_MAPS_PATTERN = re.compile(r"^\s*~?\^SupportDir\|(\S+):\s*User\s*$", re.MULTILINE)

# A verdict line is the only place where a case name, its outcome and the script's own detail
# message meet; group 1 tells which map wrote it.
VERDICT_PATTERN = re.compile(r"^TEST (\S+) (\S+): (PASS|FAIL) \((.*)\)$")


class Polled(Protocol):
    """What waiting needs of the game's process: whether it exited, and with which code."""

    def poll(self) -> int | None:
        """The exit code once the process exited, else None."""
        ...


@dataclass(frozen=True)
class Verdict:
    """One case, as the script reported it."""

    case: str
    passed: bool
    detail: str


@dataclass(frozen=True)
class RunResult:
    """Everything one run of a map said in its lua.log."""

    started: bool
    verdicts: tuple[Verdict, ...]  # In log order.
    done: bool
    lua_errors: tuple[str, ...]  # The whole lines, prefix included.
    drawn: bool = False  # In a window, though it was to be a headless run.

    @property
    def passed(self) -> bool:
        """True when the script started, finished every case and none of them failed, in the run asked for."""
        return (
            self.started
            and self.done
            and not self.drawn
            and not self.lua_errors
            and len(self.verdicts) > 0
            and all(verdict.passed for verdict in self.verdicts)
        )

    def reason(self) -> str:
        """Why the run passed or failed, as the one-line verdict of a run."""
        if self.passed:
            return f"every case passed ({len(self.verdicts)})"

        if self.drawn:
            return "the headless platform didn't start, so the game opened a window; its output says why"

        if not self.started:
            return "the script never started"

        if self.lua_errors:
            first = self.lua_errors[0].removeprefix(LUA_ERROR_PREFIX)
            return f"Lua error: {first}"

        failed = [verdict.case for verdict in self.verdicts if not verdict.passed]
        if failed:
            return f"{len(failed)} of {len(self.verdicts)} cases failed: {', '.join(failed)}"

        return "no verdict for every case (crash or timeout)"


def game_args(support: pathlib.Path) -> list[str]:
    """The launcher arguments that every game a tool starts shares, `support` being its support folder."""
    return [
        "Game.Mod=yr",
        f"Engine.SupportDir={support}",
        "Graphics.VSync=False",
        "Graphics.Mode=Windowed",
        # Edge scrolling would drag the view as soon as the window opens under the mouse.
        "Game.ViewportEdgeScroll=False",
        # The perf text, which a support folder's settings may turn on, would cover the foot of every picture.
        "Debug.PerfText=False",
    ]


# A test map's own settings, such as the interface's language, which a game takes only when it starts.
MAP_SETTINGS_NAME = "launch.settings"
MAP_SETTING_PATTERN = re.compile(r"[A-Z][A-Za-z]*\.[A-Z][A-Za-z]*=[A-Za-z0-9_.,-]*")


def map_settings(map_name: str, maps: pathlib.Path = TEST_MAPS) -> list[str]:
    """The settings that map_name's folder names in its launch.settings, one `Section.Field=value` a line.

    A map without the file has none. A line of another form is refused, so the file can never pass the game a
    launcher argument other than a setting.
    """
    path = maps / map_name / MAP_SETTINGS_NAME
    if not path.is_file():
        return []

    settings = [line.strip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    for setting in settings:
        if MAP_SETTING_PATTERN.fullmatch(setting) is None:
            raise ValueError(f"{path} has {setting!r}, which is no Section.Field=value setting")

    return settings


def launch_args(map_name: str, support: pathlib.Path, extra: Sequence[str] = ()) -> list[str]:
    """The launcher arguments of one run of map_name; the `extra` ones override the usual, and the map's own
    settings override both."""
    return [*game_args(support), *extra, *map_settings(map_name), f"Launch.Map={map_name}"]


def app_args(map_name: str) -> list[str]:
    """The launcher arguments of a packaged app's run of map_name.

    The app names its own mod and finds its support folder in the home folder, as for a new account. The
    window keeps the game off the rest of the screen, and the perf text off its pictures, as in game_args.
    """
    return [
        "Graphics.Mode=Windowed",
        "Game.ViewportEdgeScroll=False",
        "Debug.PerfText=False",
        *map_settings(map_name),
        f"Launch.Map={map_name}",
    ]


# The input settings that the iOS host gives at every launch (platform/ios/YRHost/Program.cs), which the
# touch screen's gestures stand for: the classic mouse style's clicks, a drag of the right button that moves
# the view as far as the fingers go, and a wheel that zooms without a key. Every run turns edge scrolling off.
# A touch window doesn't copy what the host sets otherwise: lists that scroll as a finger drags their items,
# which it sets in code (D-275), and an iPad's first UI scale.
IOS_HOST_INPUT = (
    "Game.UseClassicMouseStyle=True",
    "Game.UseAlternateScrollButton=False",
    "Game.MouseScroll=Standard",
    "Game.ZoomModifier=None",
)


def extra_args(*, headless_run: bool, touch_window: tuple[int, int] | None = None) -> list[str]:
    """The launcher arguments that a run has beyond the usual ones."""
    if headless_run:
        return headless.game_args(HEADLESS_MOD)

    if touch_window is not None:
        width, height = touch_window
        return ["Graphics.TouchLayout=True", f"Graphics.WindowedSize={width},{height}", *IOS_HOST_INPUT]

    return []


def window_size(text: str) -> tuple[int, int]:
    """The width and height of `text`, such as ``832x419``, for argparse."""
    match = re.fullmatch(r"([1-9][0-9]{2,3})x([1-9][0-9]{2,3})", text)
    if match is None:
        raise argparse.ArgumentTypeError(f"expected a size such as 832x419, 100 to 9999 points, got {text!r}")

    return int(match.group(1)), int(match.group(2))


@dataclass(frozen=True)
class AppRun:
    """A packaged app, and the home folder and content mods of the new account that it plays a map for."""

    bundle: pathlib.Path
    home: pathlib.Path
    content: Sequence[str]


def prepare_support_dir(support: pathlib.Path, user_support: pathlib.Path) -> None:
    """Make `support` a fresh support folder that reads the content and settings of `user_support`."""
    content = user_support / CONTENT_NAME
    if not content.is_dir():
        raise FileNotFoundError(f"no game content at {content}")

    # Removing a folder removes the links in it, and never what they lead to.
    if support.exists():
        shutil.rmtree(support)

    support.mkdir(parents=True)
    (support / CONTENT_NAME).symlink_to(content, target_is_directory=True)
    settings = user_support / SETTINGS_NAME
    if settings.is_file():
        shutil.copyfile(settings, support / SETTINGS_NAME)


def user_map_folder(manifest: str) -> pathlib.PurePosixPath:
    """Where, under the support folder, the mod with the manifest `manifest` finds the player's maps."""
    match = USER_MAPS_PATTERN.search(manifest)
    if match is None:
        raise ValueError("the mod's manifest names no folder for the player's maps")

    return pathlib.PurePosixPath(match.group(1))


def prepare_app_home(
    home: pathlib.Path,
    user_support: pathlib.Path,
    map_folder: pathlib.Path,
    user_maps: pathlib.PurePosixPath,
    content_mods: Sequence[str],
) -> pathlib.Path:
    """Make `home` a fresh home folder, and return its support folder.

    The support folder holds a link to the content of each of `content_mods` in `user_support`, and a copy of
    `map_folder` among the player's maps. It starts from the engine's defaults: a new account has no settings,
    and nobody answers its first questions, as a test map's game starts straight away.
    """
    sources = [user_support / CONTENT_NAME / mod for mod in content_mods]
    if lack := next((source for source in sources if not source.is_dir()), None):
        raise FileNotFoundError(f"no game content at {lack}")

    # As in prepare_support_dir, removing the folder leaves the content its links lead to.
    if home.exists():
        shutil.rmtree(home)

    support = home / HOME_SUPPORT
    (support / CONTENT_NAME).mkdir(parents=True)
    for source in sources:
        (support / CONTENT_NAME / source.name).symlink_to(source, target_is_directory=True)

    shutil.copytree(map_folder, support / user_maps / map_folder.name)
    return support


def app_environment(home: pathlib.Path) -> dict[str, str]:
    """All of a packaged app's environment: a new account's home, and none of this account's tools.

    Like the Finder, it names no language, which macOS's frameworks take from the account's settings.
    """
    return {
        "HOME": str(home),
        "PATH": SYSTEM_PATH,
        "TMPDIR": os.environ.get("TMPDIR", "/tmp"),  # noqa: S108 - the system's own default
    }


def parse_lua_log(text: str, map_name: str) -> RunResult:
    """The verdicts of one run from a lua.log; TEST lines of other maps are ignored."""
    started_line = f"TEST {map_name} started"
    done_line = f"TEST {map_name} done"
    started = False
    done = False
    errors: list[str] = []
    verdicts: dict[str, Verdict] = {}

    for line in text.splitlines():
        if line.startswith(LUA_ERROR_PREFIX):
            # A Lua error is not scoped to a map, so it counts whatever the log says.
            errors.append(line)

        if line == started_line:
            started = True
        elif line == done_line:
            done = True

        match = VERDICT_PATTERN.match(line)
        if match is None or match.group(1) != map_name:
            continue

        case = match.group(2)
        # A case can report twice; the script's first verdict is the one that counts.
        verdicts.setdefault(case, Verdict(case=case, passed=match.group(3) == "PASS", detail=match.group(4)))

    return RunResult(started=started, verdicts=tuple(verdicts.values()), done=done, lua_errors=tuple(errors))


def test_lines(text: str, map_name: str) -> list[str]:
    """The lines of one run worth printing: this map's TEST lines and every Lua error."""
    prefix = f"TEST {map_name} "
    return [line for line in text.splitlines() if line.startswith((prefix, LUA_ERROR_PREFIX))]


def written_since(folder: pathlib.Path, pattern: str, since: float) -> list[pathlib.Path]:
    """The files in `folder` that match `pattern` and were written at or after `since`, by name."""
    found: list[pathlib.Path] = []
    for path in folder.glob(pattern):
        try:
            mtime = path.stat().st_mtime
        except OSError:
            continue  # The game removed it between the glob and the stat.

        if mtime >= since:
            found.append(path)

    return sorted(found, key=lambda path: path.name)


def run_prefix(map_name: str, stamp: str, run: int) -> str:
    """The start of the name of every log kept from one run."""
    return f"{map_name}-{stamp}-run{run}"


def keep_logs(
    lua_log: pathlib.Path | None,
    others: list[pathlib.Path],
    keep_dir: pathlib.Path,
    *,
    map_name: str,
    stamp: str,
    run: int,
) -> list[pathlib.Path]:
    """Copy this run's logs and `others`, its exception logs and pictures, into keep_dir under names that say
    which run they came from.

    lua_log is None when the run never wrote one, so that an earlier run's log isn't kept as this
    run's.
    """
    keep_dir.mkdir(parents=True, exist_ok=True)
    prefix = run_prefix(map_name, stamp, run)
    copies: list[pathlib.Path] = []

    if lua_log is not None and lua_log.exists():
        target = keep_dir / f"{prefix}{LUA_LOG_SUFFIX}"
        shutil.copy2(lua_log, target)
        copies.append(target)

    for path in others:
        target = keep_dir / f"{prefix}-{path.name}"
        shutil.copy2(path, target)
        copies.append(target)

    return copies


def dotnet_on_path() -> bool:
    """True when the launcher will find dotnet."""
    return shutil.which("dotnet") is not None


def fell_back(output: str) -> bool:
    """True when the game that wrote `output` gave up on the renderer it was asked for and used another."""
    return FALLBACK_LINE in output


def game_is_running() -> bool:
    """True when a yr game is already up, perhaps the player's own: it isn't ours to stop or play beside."""
    pgrep = shutil.which("pgrep")
    if pgrep is None:
        raise RuntimeError("run_test_map needs pgrep to tell whether a game is running")

    # Fixed arguments and no shell: nothing here comes from the command line.
    result = subprocess.run([pgrep, "-f", RUNNING_GAME_PATTERN], capture_output=True, check=False)  # noqa: S603
    return result.returncode == 0


def start_game(
    arguments: Sequence[str], output: BinaryIO, env: Mapping[str, str] | None = None
) -> subprocess.Popen[bytes]:
    """Start the game with `arguments`, its output going to `output`, and return the launcher process.

    `env` adds variables to the game's environment, which is otherwise this process's own.
    """
    return _start(
        [str(LAUNCHER), *arguments], output, cwd=REPO, env=None if env is None else {**os.environ, **env}
    )


def start_app(app: AppRun, arguments: Sequence[str], output: BinaryIO) -> subprocess.Popen[bytes]:
    """Start the packaged app's game with `arguments` and return the launcher process.

    The game plays for the new account whose home folder is `app.home`, and its output goes to `output`.
    """
    launcher = app.bundle / APP_LAUNCHER
    return _start([str(launcher), *arguments], output, cwd=FILESYSTEM_ROOT, env=app_environment(app.home))


def _start(
    command: Sequence[str], output: BinaryIO, *, cwd: pathlib.Path, env: Mapping[str, str] | None
) -> subprocess.Popen[bytes]:
    """Start `command` in a session and process group of its own, by which stop() finds the game it starts."""
    # The arguments are launcher arguments, never shell words, so none of them can run anything.
    return subprocess.Popen(  # noqa: S603
        command,
        cwd=cwd,
        env=env,
        stdout=output,
        stderr=subprocess.STDOUT,
        start_new_session=True,
    )


def launch(
    map_name: str, output: BinaryIO, support: pathlib.Path, extra: Sequence[str]
) -> subprocess.Popen[bytes]:
    """Start the game on map_name in the support folder `support`; see launch_args and start_game."""
    return start_game(launch_args(map_name, support, extra), output)


def stop(process: subprocess.Popen[bytes]) -> None:
    """Terminate the game's process groups, killing what ignores SIGTERM; see game_groups."""
    # The launcher's first, which then starts nothing that the listing below would miss. Its pid stays the
    # session's id while anything in the session lives, so the listing finds only what the launcher started.
    _signal_groups([process.pid], signal.SIGTERM)
    groups = game_groups(process.pid)
    _signal_groups(groups[1:], signal.SIGTERM)

    deadline = time.monotonic() + STOP_GRACE_SECONDS
    while _still_running(process, groups) and time.monotonic() < deadline:
        time.sleep(STOP_POLL_SECONDS)

    _signal_groups([group for group in groups if _group_alive(group)], signal.SIGKILL)

    # Reap the launcher whatever happened above so that no zombie is left behind.
    process.wait()


def game_groups(launcher: int) -> list[int]:
    """The process groups to stop a game in: the launcher's own first, then the others in its session.

    The launcher leads a session of its own (see _start), which holds what it starts even once it has exited.
    An app's launcher starts the game as a task, in a group of its own, and shows a crash prompt when the game
    ends before it does.
    """
    groups = [launcher]
    for pid, group in process_groups():
        # A process may have ended since the listing, and another account's may not be asked.
        with contextlib.suppress(ProcessLookupError, PermissionError):
            if group not in groups and os.getsid(pid) == launcher:
                groups.append(group)
    return groups


def process_groups() -> list[tuple[int, int]]:
    """Each running process's pid and process group."""
    ps = shutil.which("ps")
    if ps is None:
        raise RuntimeError("run_test_map needs ps to find the game a launcher started")

    # Fixed arguments and no shell: nothing here comes from the command line.
    listing = subprocess.run(  # noqa: S603
        [ps, "-A", "-o", "pid=,pgid="], capture_output=True, text=True, check=True
    ).stdout
    return [(int(pid), int(group)) for pid, group in (line.split() for line in listing.splitlines())]


def wait_for_result(
    process: Polled,
    lua_log: pathlib.Path,
    map_name: str,
    *,
    launched_at: float,
    timeout: float,
    headless_output: pathlib.Path | None = None,
    now: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], None] = time.sleep,
) -> RunResult:
    """Poll the game until its script is done or hits a Lua error, the game exits or crashes, or time is up.

    A crash shows in its exception log: an app's launcher holds a prompt after its game crashes, and runs on.

    `headless_output` is what a headless game prints. The engine replaces a platform that fails by one with a
    window, so a game that hasn't named the headless one by the time its script starts is given up.
    """
    started_at = now()

    while True:
        # Look for the exit before reading, so that the last read sees everything the game wrote.
        exited = process.poll() is not None
        result = parse_lua_log(_read_log(lua_log, launched_at), map_name)
        if result.started and headless_output is not None:
            said = headless_output.read_text(encoding="utf-8", errors="replace")
            result = replace(result, drawn=fell_back(said) or not headless.draws_nothing(said))

        # A Lua error pauses the world but leaves the game running, so a run that already failed
        # would otherwise sit here until its whole timeout ran out. So would a crash in an app, whose
        # launcher holds a crash prompt rather than exit.
        crashed = bool(written_since(lua_log.parent, EXCEPTION_GLOB, launched_at))
        if (
            result.done
            or result.drawn
            or result.lua_errors
            or exited
            or crashed
            or now() - started_at > timeout
        ):
            return result

        sleep(POLL_SECONDS)


def run_once(
    map_name: str,
    run: int,
    *,
    support: pathlib.Path,
    keep: pathlib.Path,
    timeout: float,
    stamp: str,
    headless_run: bool = False,
    touch_window: tuple[int, int] | None = None,
    app: AppRun | None = None,
) -> RunResult:
    """Play map_name once, and print its TEST lines and verdict.

    The game runs in the support folder `support`, by the packaged app `app` if one is given.
    """
    logs = support / LOGS_NAME
    lua_log = logs / LUA_LOG_NAME
    keep.mkdir(parents=True, exist_ok=True)
    output_log = keep / f"{run_prefix(map_name, stamp, run)}{OUTPUT_LOG_SUFFIX}"
    launched_at = time.time()

    with output_log.open("wb") as output:
        if app is None:
            process = launch(
                map_name, output, support, extra_args(headless_run=headless_run, touch_window=touch_window)
            )
        else:
            process = start_app(app, app_args(map_name), output)
        try:
            result = wait_for_result(
                process,
                lua_log,
                map_name,
                launched_at=launched_at,
                timeout=timeout,
                headless_output=output_log if headless_run else None,
            )
            # Asked before stop(), whose signals would otherwise set the exit code.
            exit_code = process.poll()
        finally:
            stop(process)

    text = _read_log(lua_log, launched_at)
    others = [
        *written_since(logs, EXCEPTION_GLOB, launched_at),
        *written_since(support / PICTURES, PICTURE_GLOB, launched_at),
    ]
    copies = keep_logs(lua_log if text else None, others, keep, map_name=map_name, stamp=stamp, run=run)

    for line in test_lines(text, map_name):
        print(line)

    if exit_code is not None and not result.done:
        print(f"run {run}: the game exited by itself with code {exit_code}")

    outcome = "PASS" if result.passed else "FAIL"
    print(f"run {run}: {outcome} - {result.reason()}")
    for copy in [output_log, *copies]:
        print(f"kept {copy}")

    return result


def missing(*, headless_run: bool, app: AppRun | None = None) -> str | None:
    """What this Mac lacks for a run to start, or None when everything is there.

    The run is the launcher's, or the packaged app `app`'s if one is given.
    """
    if app is not None:
        launcher = app.bundle / APP_LAUNCHER
        if not launcher.is_file() or not os.access(launcher, os.X_OK):
            return f"no launcher that runs in {app.bundle}"
    elif not LAUNCHER.exists():
        return f"no launcher at {LAUNCHER}"
    elif not dotnet_on_path():
        return "dotnet is not on PATH, and the launcher needs it"

    if headless_run and not HEADLESS_PLATFORM.exists():
        # The game would start all the same, in a window and at a speed that nobody can watch.
        return f"no headless platform at {HEADLESS_PLATFORM}; run make"

    content_mods = () if app is None else app.content
    for content in [
        USER_SUPPORT / CONTENT_NAME,
        *(USER_SUPPORT / CONTENT_NAME / mod for mod in content_mods),
    ]:
        if not content.is_dir():
            return f"no game content at {content}"

    return None


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point. Returns 0 when every run passed, 1 otherwise, 2 on a bad setup."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").split(PARAGRAPH_BREAK)[0])
    parser.add_argument("map", help="the map folder name under mods/yr/maps/test/")
    parser.add_argument(
        "--runs",
        type=int,
        default=MIN_RUNS,
        metavar="N",
        help="play the map N times in a row (default: %(default)s)",
    )
    parser.add_argument(
        "--min-passed",
        type=int,
        metavar="K",
        help="pass when at least K of the runs pass, for a balance test whose runs each draw their luck "
        "(default: every run)",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=DEFAULT_TIMEOUT,
        metavar="SECONDS",
        help="seconds to wait for one run's 'done' line (default: %(default)s)",
    )
    parser.add_argument(
        "--keep",
        type=pathlib.Path,
        default=DEFAULT_KEEP,
        metavar="DIR",
        help="where the logs of every run are copied to (default: %(default)s)",
    )
    parser.add_argument(
        "--headless",
        action="store_true",
        help="play without a window, a picture or a sound, as fast as the game can be worked out",
    )
    parser.add_argument(
        "--app",
        type=pathlib.Path,
        metavar="APP",
        help="play in this packaged app, such as '/Applications/YR Remaster.app', as a new account would",
    )
    parser.add_argument(
        "--hd-art",
        action="store_true",
        help="with --app: give the new account the HD art too, which no installer gives it",
    )
    parser.add_argument(
        "--touch-window",
        type=window_size,
        metavar="WxH",
        help="play in a window of W by H points with the UI laid out for touch, such as a phone's safe area",
    )
    parser.add_argument("--dry-run", action="store_true", help="print what would run and exit")

    args = parser.parse_args(argv)

    if args.runs < MIN_RUNS:
        parser.error(f"--runs must be at least {MIN_RUNS}, got {args.runs}")
    min_passed = args.runs if args.min_passed is None else args.min_passed
    if not 1 <= min_passed <= args.runs:
        parser.error(f"--min-passed must be from 1 to --runs ({args.runs}), got {min_passed}")

    if args.app is not None and args.headless:
        parser.error("--app plays in a window: a packaged app has no headless platform")

    if args.touch_window is not None and (args.headless or args.app is not None):
        parser.error("--touch-window draws in the checkout's own window: not with --headless or --app")

    if args.hd_art and args.app is None:
        parser.error("--hd-art gives HD art to a packaged app's new account: it needs --app")

    if args.app is not None:
        content = (*INSTALLED_CONTENT, HD_ART_CONTENT) if args.hd_art else INSTALLED_CONTENT
        # Absolute, as the app starts from the root folder rather than from here.
        app = AppRun(args.app.resolve(), APP_HOME, content)
        return run_in_app(
            args.map,
            app,
            runs=args.runs,
            min_passed=min_passed,
            keep=args.keep,
            timeout=args.timeout,
            dry_run=args.dry_run,
        )

    if args.dry_run:
        extra = extra_args(headless_run=args.headless, touch_window=args.touch_window)
        print(" ".join([str(LAUNCHER), *launch_args(args.map, SUPPORT, extra)]))
        print(f"support folder: {SUPPORT}")
        print(f"keep: {args.keep}")
        return EXIT_PASSED

    if refused(headless_run=args.headless):
        return EXIT_ERROR

    if args.headless:
        try:
            headless.prepare_mod(MOD, HEADLESS_MOD)
        except ValueError as error:
            print(f"run_test_map: {error}", file=sys.stderr)
            return EXIT_ERROR

    def one(run: int, stamp: str) -> RunResult:
        prepare_support_dir(SUPPORT, USER_SUPPORT)
        return run_once(
            args.map,
            run,
            support=SUPPORT,
            keep=args.keep,
            timeout=args.timeout,
            stamp=stamp,
            headless_run=args.headless,
            touch_window=args.touch_window,
        )

    return play(args.runs, min_passed, one)


def refused(*, headless_run: bool, app: AppRun | None = None) -> bool:
    """Whether no run may start, as this Mac lacks something or a yr game is already running; prints why."""
    if lack := missing(headless_run=headless_run, app=app):
        print(f"run_test_map: {lack}", file=sys.stderr)
        return True

    if game_is_running():
        print("a yr game is already running; close it first", file=sys.stderr)
        return True

    return False


def play(runs: int, min_passed: int, one: Callable[[int, str], RunResult]) -> int:
    """Play `runs` runs, each by one(run, stamp), and print how many passed; returns main's exit code, a pass
    when at least `min_passed` runs passed."""
    stamp = time.strftime("%Y%m%dT%H%M%S")
    # Each run prepares its folder afresh, so that no run starts from what an earlier one wrote.
    passed = sum(1 for run in range(1, runs + 1) if one(run, stamp).passed)
    print(f"{passed}/{runs} runs passed")
    return EXIT_PASSED if passed >= min_passed else EXIT_FAILED


def run_in_app(
    map_name: str,
    app: AppRun,
    *,
    runs: int,
    min_passed: int,
    keep: pathlib.Path,
    timeout: float,
    dry_run: bool,
) -> int:
    """Play the test map map_name `runs` times in the packaged app of `app`, passing when at least
    `min_passed` runs pass; returns main's exit code."""
    map_folder = TEST_MAPS / map_name
    if dry_run:
        print(" ".join([str(app.bundle / APP_LAUNCHER), *app_args(map_name)]))
        print(f"home folder: {app.home}, with the content of {', '.join(app.content)}")
        print(f"keep: {keep}")
        return EXIT_PASSED

    if refused(headless_run=False, app=app):
        return EXIT_ERROR

    if not map_folder.is_dir():
        print(f"run_test_map: no test map {map_name} in {TEST_MAPS}", file=sys.stderr)
        return EXIT_ERROR

    try:
        user_maps = user_map_folder((app.bundle / APP_MANIFEST).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        print(f"run_test_map: {app.bundle}: {error}", file=sys.stderr)
        return EXIT_ERROR

    def one(run: int, stamp: str) -> RunResult:
        support = prepare_app_home(app.home, USER_SUPPORT, map_folder, user_maps, app.content)
        return run_once(map_name, run, support=support, keep=keep, timeout=timeout, stamp=stamp, app=app)

    return play(runs, min_passed, one)


def _signal_groups(groups: Sequence[int], sig: signal.Signals) -> None:
    """Send `sig` to each of the game's process groups, in their order."""
    for group in groups:
        # The group may have exited since it was last checked; see _group_alive for PermissionError.
        with contextlib.suppress(ProcessLookupError, PermissionError):
            os.killpg(group, sig)


def _still_running(process: subprocess.Popen[bytes], groups: Sequence[int]) -> bool:
    """True while the launcher, or anything in the game's process groups, still runs."""
    # Polling first reaps a launcher that has exited: until then, Linux still counts it in its group.
    return process.poll() is None or any(_group_alive(group) for group in groups)


def _group_alive(group: int) -> bool:
    """True while anything in process group `group` still runs."""
    try:
        os.killpg(group, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        # macOS answers EPERM, not ESRCH, while the group holds only processes that died and
        # haven't been reaped yet: nothing in it can run.
        return False

    return True


def _read_log(lua_log: pathlib.Path, launched_at: float) -> str:
    """This run's lua.log text; empty when the file is missing or still the previous run's."""
    try:
        # The game truncates lua.log only once it loads a map with a script, so a file whose mtime
        # predates the launch still holds the lines of an earlier run.
        if lua_log.stat().st_mtime < launched_at:
            return ""

        return lua_log.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


if __name__ == "__main__":
    sys.exit(main())
