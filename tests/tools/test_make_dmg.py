"""Tests of platform/macos/make-dmg.sh and of the installer that its disk image carries.

Both run with stand-ins for the macOS tools they call, ditto, codesign, hdiutil, mv, pgrep and sleep, so that
they run on CI's Linux as well, through /bin/bash, as macOS runs them. The stand-in for hdiutil keeps an image
as a tar of the folder that it is made from, and fails, or stops the script, as its environment says.
"""

from __future__ import annotations

import os
import pathlib
import re
import shutil
import subprocess
import sys
import tarfile

import pytest

REPO = pathlib.Path(__file__).resolve().parents[2]
MAKE_DMG = REPO / "platform" / "macos" / "make-dmg.sh"
INSTALLER = REPO / "platform" / "macos" / "dmg" / "install-game-files.command"
READ_ME = REPO / "platform" / "macos" / "dmg" / "read-me.txt"
BASH = "/bin/bash"
APP_NAME = "YR Remaster.app"
INSTALLER_NAME = "Install Game Files.command"
LOCK_NAME = ".install-game-files.lock"

STAND_INS = {
    # Fails as a full disk does, after a part of the copy, where DITTO_FAILS is set; where DITTO_SIGNALS is,
    # the copy is cut off by a signal to the script, as closing its Terminal window cuts it off.
    "ditto": (
        'echo "ditto $*" >> "$TOOL_LOG"\n'
        'if [ -n "${DITTO_FAILS:-}${DITTO_SIGNALS:-}" ]; then\n'
        '  mkdir -p "$2"\n'
        '  echo part > "$2/part.dat"\n'
        "fi\n"
        'if [ -n "${DITTO_SIGNALS:-}" ]; then kill -HUP "$PPID"; exit 1; fi\n'
        'if [ -n "${DITTO_FAILS:-}" ]; then\n'
        '  echo "ditto: No space left on device" >&2\n'
        "  exit 1\n"
        "fi\n"
        'exec cp -R -p "$1" "$2"\n'
    ),
    # Refuses a path that holds CODESIGN_REFUSES, as codesign refuses an app that isn't signed whole.
    "codesign": (
        'echo "codesign $*" >> "$TOOL_LOG"\n'
        'for arg; do case "$arg" in *"${CODESIGN_REFUSES:-//none//}"*) exit 1 ;; esac; done\n'
    ),
    # Closes its messages under -quiet, as the real one closes stdout and stderr.
    "hdiutil": (
        'echo "hdiutil $*" >> "$TOOL_LOG"\n'
        'args="$*"\n'
        "verb=$1\n"
        "shift\n"
        "folder= mountpoint= last=\n"
        'while [ "$#" -gt 0 ]; do\n'
        "  case $1 in\n"
        "    -quiet) exec 2>/dev/null ;;\n"
        "    -srcfolder) folder=$2; shift ;;\n"
        "    -mountpoint) mountpoint=$2; shift ;;\n"
        "    *) last=$1 ;;\n"
        "  esac\n"
        "  shift\n"
        "done\n"
        "case $verb in\n"
        "  create)\n"
        "    case ${HDIUTIL_CREATE:-} in\n"
        "      fails)\n"
        '        echo part > "$last"\n'
        '        echo "hdiutil: create failed - No space left on device" >&2\n'
        "        exit 1 ;;\n"
        '      another-run) echo "another run\'s image" > "$ANOTHER_IMAGE" ;;\n'
        '      term) kill -TERM "$PPID" ;;\n'
        '      kill) kill -KILL "$PPID" ;;\n'
        "    esac\n"
        '    tar -cf "$last" -C "$folder" . ;;\n'
        "  attach)\n"
        '    if [ "${HDIUTIL_ATTACH:-}" = fails ]; then echo "hdiutil: attach failed" >&2; exit 1; fi\n'
        '    tar -xf "$last" -C "$mountpoint"\n'
        '    if [ "${HDIUTIL_ATTACH:-}" = drops-modes ]; then\n'
        '      chmod a-x "$mountpoint/Install Game Files.command"\n'
        "    fi ;;\n"
        "  detach)\n"
        '    count=$(( $(cat "$TOOL_LOG.detaches" 2>/dev/null || echo 0) + 1 ))\n'
        '    echo "$count" > "$TOOL_LOG.detaches"\n'
        "    case ${HDIUTIL_DETACH:-} in\n"
        '      busy-once) if [ "$count" -eq 1 ]; then echo "hdiutil: Resource busy" >&2; exit 16; fi ;;\n'
        '      busy) echo "hdiutil: Resource busy" >&2; exit 16 ;;\n'
        "      busy-until-force)\n"
        '        case "$args" in *-force*) ;; *) echo "hdiutil: Resource busy" >&2; exit 16 ;; esac ;;\n'
        "    esac\n"
        '    find "$last" -mindepth 1 -delete ;;\n'
        "esac\n"
    ),
    "pgrep": 'echo "pgrep $*" >> "$TOOL_LOG"\nexit "${PGREP_EXIT:-1}"\n',
    # Renames as mv does. Where MV_SIGNALS is set, a signal reaches the script right after it moves a copy
    # aside; where MV_RACES or MV_VANISHES is, another run takes the stale lock, or lets go of it, just before
    # the installer renames it.
    "mv": (
        'echo "mv $*" >> "$TOOL_LOG"\n'
        'case "$2" in\n'
        "  *.lock.[0-9]*)\n"
        '    if [ -n "${MV_RACES:-}" ]; then rm -f "$1"; ln -s "$MV_RACES" "$1"; fi\n'
        '    if [ -n "${MV_VANISHES:-}" ]; then rm -f "$1"; fi ;;\n'
        "esac\n"
        '/bin/mv "$@" || exit\n'
        'case "$2" in *.before-*) if [ -n "${MV_SIGNALS:-}" ]; then kill -HUP "$PPID"; fi ;; esac\n'
    ),
    "sleep": 'echo "sleep $*" >> "$TOOL_LOG"\n',
}


def environment(tmp_path: pathlib.Path, **extra: str) -> dict[str, str]:
    """Write the stand-ins, and return an environment that finds them first, with a home and a temporary
    folder of the test's own."""
    tools = tmp_path / "bin"
    tools.mkdir(exist_ok=True)
    for name, body in STAND_INS.items():
        tool = tools / name
        tool.write_text("#!/bin/sh\n" + body)
        tool.chmod(0o755)
    (tmp_path / "temp").mkdir(exist_ok=True)
    return {
        "PATH": f"{tools}{os.pathsep}{os.environ['PATH']}",
        "HOME": str(tmp_path / "home"),
        "TMPDIR": str(tmp_path / "temp"),
        "TOOL_LOG": str(tmp_path / "tools.log"),
        **extra,
    }


def tool_log(tmp_path: pathlib.Path) -> str:
    log = tmp_path / "tools.log"
    return log.read_text() if log.exists() else ""


def make_app(folder: pathlib.Path, name: str = APP_NAME) -> pathlib.Path:
    app = folder / name
    (app / "Contents" / "MacOS").mkdir(parents=True)
    (app / "Contents" / "MacOS" / "Launcher").write_text("the launcher")
    (app / "Contents" / "Info.plist").write_text("the manifest")
    return app


def make_content(folder: pathlib.Path, *mods: str) -> pathlib.Path:
    content = folder / "Content"
    content.mkdir()
    for mod in mods:
        (content / mod).mkdir()
        (content / mod / "files.dat").write_text(f"{mod}'s files")
    return content


def make_dmg(env: dict[str, str], *args: str | pathlib.Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [BASH, str(MAKE_DMG), *map(str, args)], env=env, capture_output=True, text=True, check=False
    )


def image_members(dmg: pathlib.Path) -> dict[str, tarfile.TarInfo]:
    with tarfile.open(dmg) as image:
        return {member.name.removeprefix("./"): member for member in image.getmembers()}


def image_text(dmg: pathlib.Path, name: str) -> str:
    with tarfile.open(dmg) as image:
        member = image.extractfile(f"./{name}")
        assert member is not None
        return member.read().decode()


def leftovers(dmg: pathlib.Path, tmp_path: pathlib.Path) -> list[str]:
    """What a run left beside the image, its work folder, and in the temporary folder, which it never uses."""
    beside = [path.name for path in dmg.parent.glob(".make-dmg.*")]
    return sorted(beside + [path.name for path in (tmp_path / "temp").iterdir()])


def test_the_image_holds_the_app_the_game_files_their_installer_and_a_read_me(tmp_path: pathlib.Path) -> None:
    env = environment(tmp_path)
    dmg = tmp_path / "dist" / "YR Remaster.dmg"

    result = make_dmg(env, make_app(tmp_path), make_content(tmp_path, "yr", "yr-hd"), dmg)

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == str(dmg)
    members = image_members(dmg)
    assert members[f"{APP_NAME}/Contents/MacOS/Launcher"].isfile()
    assert members["Applications"].issym()
    assert members["Applications"].linkname == "/Applications"
    assert image_text(dmg, "Game Files/yr/files.dat") == "yr's files"
    assert image_text(dmg, "Game Files/yr-hd/files.dat") == "yr-hd's files"
    assert members[INSTALLER_NAME].mode & 0o111 == 0o111
    assert image_text(dmg, INSTALLER_NAME) == INSTALLER.read_text()
    assert image_text(dmg, "Read Me.txt") == READ_ME.read_text()
    assert [path.name for path in dmg.parent.iterdir()] == ["YR Remaster.dmg"]
    assert leftovers(dmg, tmp_path) == []
    assert re.search(r"^make-dmg: making the image in \S+/\.make-dmg\.\w+$", result.stderr, re.MULTILINE)


def test_the_image_is_made_compressed_and_checked_as_the_next_mac_gets_it(tmp_path: pathlib.Path) -> None:
    env = environment(tmp_path)
    dmg = tmp_path / "YR Remaster.dmg"

    result = make_dmg(env, make_app(tmp_path), make_content(tmp_path, "yr"), dmg)

    assert result.returncode == 0, result.stderr
    log = tool_log(tmp_path)
    assert "-volname YR Remaster -srcfolder" in log
    assert "-fs HFS+ -format ULFO" in log
    assert "hdiutil attach -readonly -nobrowse -noautoopen -mountpoint" in log
    assert re.search(
        r"^codesign --verify --deep --strict \S*/\.make-dmg\.\w+/mount/YR Remaster\.app$", log, re.MULTILINE
    )
    assert "hdiutil detach" in log


def test_the_app_is_copied_with_ditto_which_keeps_its_signatures(tmp_path: pathlib.Path) -> None:
    env = environment(tmp_path)
    app = make_app(tmp_path)

    result = make_dmg(env, app, make_content(tmp_path, "yr"), tmp_path / "YR Remaster.dmg")

    assert result.returncode == 0, result.stderr
    beside = re.escape(str(tmp_path))
    assert re.search(
        rf"^ditto {re.escape(str(app))} {beside}/\.make-dmg\.\w+/stage/YR Remaster\.app$",
        tool_log(tmp_path),
        re.MULTILINE,
    )


def test_the_volume_is_named_after_the_app(tmp_path: pathlib.Path) -> None:
    env = environment(tmp_path)
    dmg = tmp_path / "any name.dmg"

    result = make_dmg(env, make_app(tmp_path, "Other Game.app"), make_content(tmp_path, "yr"), dmg)

    assert result.returncode == 0, result.stderr
    assert "-volname Other Game -srcfolder" in tool_log(tmp_path)
    assert "Other Game.app/Contents/MacOS/Launcher" in image_members(dmg)


def test_an_account_without_the_hd_art_makes_an_image_without_it(tmp_path: pathlib.Path) -> None:
    env = environment(tmp_path)
    dmg = tmp_path / "YR Remaster.dmg"

    result = make_dmg(env, make_app(tmp_path), make_content(tmp_path, "yr"), dmg)

    assert result.returncode == 0, result.stderr
    members = image_members(dmg)
    assert "Game Files/yr/files.dat" in members
    assert not [name for name in members if name.startswith("Game Files/yr-hd")]


@pytest.mark.parametrize(
    ("case", "message"),
    [
        ("not an app", "is not an app"),
        ("an app not signed whole", "is not signed whole"),
        ("content without yr", "has no yr"),
        ("an image that is there", "exists already"),
        ("a link to nothing at the image's name", "exists already"),
    ],
)
def test_it_makes_no_image_of_what_it_refuses(tmp_path: pathlib.Path, case: str, message: str) -> None:
    env = (
        environment(tmp_path, CODESIGN_REFUSES=APP_NAME)
        if case == "an app not signed whole"
        else environment(tmp_path)
    )
    app = make_app(tmp_path)
    content = make_content(tmp_path, "yr-hd" if case == "content without yr" else "yr")
    dmg = tmp_path / "YR Remaster.dmg"
    if case == "an image that is there":
        dmg.write_text("an earlier image")
    if case == "a link to nothing at the image's name":
        dmg.symlink_to(tmp_path / "gone")

    result = make_dmg(env, content if case == "not an app" else app, content, dmg)

    assert result.returncode == 1
    assert message in result.stderr
    assert "hdiutil create" not in tool_log(tmp_path)
    if case == "an image that is there":
        assert dmg.read_text() == "an earlier image"
    elif case == "a link to nothing at the image's name":
        assert dmg.is_symlink()
    else:
        assert not dmg.exists()
    assert leftovers(dmg, tmp_path) == []


@pytest.mark.parametrize(
    ("switch", "message"),
    [
        ({"CODESIGN_REFUSES": "/mount/"}, "the image's app is not signed whole"),
        ({"HDIUTIL_ATTACH": "drops-modes"}, "the image's installer can't run"),
        ({"HDIUTIL_CREATE": "fails"}, "hdiutil couldn't make the image"),
        ({"HDIUTIL_ATTACH": "fails"}, "hdiutil couldn't attach the image to check it"),
    ],
    ids=["app not signed whole", "installer can't run", "create fails", "attach fails"],
)
def test_an_image_that_fails_is_not_kept(
    tmp_path: pathlib.Path, switch: dict[str, str], message: str
) -> None:
    env = environment(tmp_path, **switch)
    dmg = tmp_path / "YR Remaster.dmg"

    result = make_dmg(env, make_app(tmp_path), make_content(tmp_path, "yr"), dmg)

    assert result.returncode == 1
    assert message in result.stderr
    assert not dmg.exists()
    assert leftovers(dmg, tmp_path) == []


def test_hdiutils_own_message_comes_through(tmp_path: pathlib.Path) -> None:
    env = environment(tmp_path, HDIUTIL_CREATE="fails")

    result = make_dmg(env, make_app(tmp_path), make_content(tmp_path, "yr"), tmp_path / "YR Remaster.dmg")

    assert "No space left on device" in result.stderr


def test_a_volume_busy_for_a_moment_is_detached_again(tmp_path: pathlib.Path) -> None:
    env = environment(tmp_path, HDIUTIL_DETACH="busy-once")
    dmg = tmp_path / "YR Remaster.dmg"

    result = make_dmg(env, make_app(tmp_path), make_content(tmp_path, "yr"), dmg)

    assert result.returncode == 0, result.stderr
    assert dmg.exists()
    assert tool_log(tmp_path).count("hdiutil detach") == 2
    assert "sleep 1" in tool_log(tmp_path)
    assert "-force" not in tool_log(tmp_path)
    assert leftovers(dmg, tmp_path) == []


def test_a_volume_that_stays_busy_is_left_attached_and_named(tmp_path: pathlib.Path) -> None:
    env = environment(tmp_path, HDIUTIL_DETACH="busy")
    dmg = tmp_path / "YR Remaster.dmg"

    result = make_dmg(env, make_app(tmp_path), make_content(tmp_path, "yr"), dmg)

    assert result.returncode == 1
    assert "hdiutil couldn't detach the image after its check" in result.stderr
    assert re.search(r"\.make-dmg\.\w+/mount is still attached: detach it, then remove ", result.stderr)
    assert "hdiutil detach -force" in tool_log(tmp_path)
    assert not dmg.exists()
    [work] = tmp_path.glob(".make-dmg.*")
    assert (work / "image.dmg").exists()
    assert list((tmp_path / "temp").iterdir()) == []


def test_an_image_that_another_run_put_there_meanwhile_is_left_alone(tmp_path: pathlib.Path) -> None:
    dmg = tmp_path / "YR Remaster.dmg"
    env = environment(tmp_path, HDIUTIL_CREATE="another-run", ANOTHER_IMAGE=str(dmg))

    result = make_dmg(env, make_app(tmp_path), make_content(tmp_path, "yr"), dmg)

    assert result.returncode == 1
    assert "which another run may have made meanwhile" in result.stderr
    assert dmg.read_text() == "another run's image\n"
    assert leftovers(dmg, tmp_path) == []


def test_a_run_stopped_by_a_signal_ends_as_a_failure_and_cleans_up(tmp_path: pathlib.Path) -> None:
    env = environment(tmp_path, HDIUTIL_CREATE="term")
    dmg = tmp_path / "YR Remaster.dmg"

    result = make_dmg(env, make_app(tmp_path), make_content(tmp_path, "yr"), dmg)

    assert result.returncode == 1
    assert not dmg.exists()
    assert leftovers(dmg, tmp_path) == []


def test_a_volume_busy_until_forced_is_forced_after_three_tries(tmp_path: pathlib.Path) -> None:
    env = environment(tmp_path, HDIUTIL_DETACH="busy-until-force")
    dmg = tmp_path / "YR Remaster.dmg"

    result = make_dmg(env, make_app(tmp_path), make_content(tmp_path, "yr"), dmg)

    assert result.returncode == 0, result.stderr
    assert dmg.exists()
    detaches = [line for line in tool_log(tmp_path).splitlines() if line.startswith("hdiutil detach")]
    assert ["-force" in line for line in detaches] == [False, False, False, True]
    assert leftovers(dmg, tmp_path) == []


def test_a_run_that_is_killed_leaves_no_image_under_its_name_and_the_game_files_beside_it(
    tmp_path: pathlib.Path,
) -> None:
    env = environment(tmp_path, HDIUTIL_CREATE="kill")
    dmg = tmp_path / "YR Remaster.dmg"

    result = make_dmg(env, make_app(tmp_path), make_content(tmp_path, "yr"), dmg)

    assert result.returncode == -9
    assert not dmg.exists()
    [work] = tmp_path.glob(".make-dmg.*")
    assert (work / "image.dmg").exists()
    assert (work / "stage" / "Game Files" / "yr").is_dir()
    assert list((tmp_path / "temp").iterdir()) == []


def test_it_says_how_it_is_used(tmp_path: pathlib.Path) -> None:
    env = environment(tmp_path)

    wrong = make_dmg(env, "only one argument")
    asked = make_dmg(env, "--help")

    assert wrong.returncode == 2
    assert "Usage: platform/macos/make-dmg.sh APP CONTENT DMG" in wrong.stderr
    assert asked.returncode == 0
    assert "Usage: platform/macos/make-dmg.sh APP CONTENT DMG" in asked.stdout


def make_image(tmp_path: pathlib.Path, *mods: str) -> pathlib.Path:
    image = tmp_path / "image"
    image.mkdir()
    for mod in mods:
        (image / "Game Files" / mod).mkdir(parents=True)
        (image / "Game Files" / mod / "files.dat").write_text(f"{mod} from the image")
    shutil.copy(INSTALLER, image / INSTALLER_NAME)
    return image


def install(image: pathlib.Path, env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [BASH, str(image / INSTALLER_NAME)], env=env, capture_output=True, text=True, check=False
    )


def content_folder(env: dict[str, str]) -> pathlib.Path:
    return pathlib.Path(env["HOME"]) / "Library" / "Application Support" / "OpenRA" / "Content"


def test_a_fresh_account_gets_both_folders(tmp_path: pathlib.Path) -> None:
    env = environment(tmp_path)

    result = install(make_image(tmp_path, "yr", "yr-hd"), env)

    assert result.returncode == 0, result.stderr
    content = content_folder(env)
    assert (content / "yr" / "files.dat").read_text() == "yr from the image"
    assert (content / "yr-hd" / "files.dat").read_text() == "yr-hd from the image"
    assert sorted(path.name for path in content.iterdir()) == ["yr", "yr-hd"]
    assert "yr: installed" in result.stdout
    assert result.stdout.endswith("Done. Open YR Remaster from Applications.\n")


def test_an_account_that_has_them_already_is_left_as_it_is(tmp_path: pathlib.Path) -> None:
    env = environment(tmp_path)
    image = make_image(tmp_path, "yr")
    shutil.copytree(image / "Game Files", content_folder(env))

    result = install(image, env)

    assert result.returncode == 0, result.stderr
    assert "yr: already installed" in result.stdout
    assert "ditto" not in tool_log(tmp_path)
    assert sorted(path.name for path in content_folder(env).iterdir()) == ["yr"]


def test_a_finders_ds_store_is_no_difference(tmp_path: pathlib.Path) -> None:
    env = environment(tmp_path)
    image = make_image(tmp_path, "yr")
    shutil.copytree(image / "Game Files", content_folder(env))
    (content_folder(env) / "yr" / ".DS_Store").write_text("the Finder's")

    result = install(image, env)

    assert result.returncode == 0, result.stderr
    assert "yr: already installed" in result.stdout


def test_a_copy_that_differs_is_kept_under_a_dated_name(tmp_path: pathlib.Path) -> None:
    env = environment(tmp_path)
    earlier = content_folder(env) / "yr"
    earlier.mkdir(parents=True)
    (earlier / "files.dat").write_text("an earlier copy")

    result = install(make_image(tmp_path, "yr"), env)

    assert result.returncode == 0, result.stderr
    assert (earlier / "files.dat").read_text() == "yr from the image"
    [kept] = content_folder(env).glob("yr.before-*")
    assert re.fullmatch(r"yr\.before-\d{8}-\d{6}", kept.name)
    assert (kept / "files.dat").read_text() == "an earlier copy"
    assert f"kept as {kept}; delete it once the game runs well" in result.stdout


def test_a_link_to_nothing_where_the_files_go_is_kept_aside(tmp_path: pathlib.Path) -> None:
    env = environment(tmp_path)
    content = content_folder(env)
    content.mkdir(parents=True)
    (content / "yr").symlink_to(tmp_path / "gone")

    result = install(make_image(tmp_path, "yr"), env)

    assert result.returncode == 0, result.stderr
    assert not (content / "yr").is_symlink()
    assert (content / "yr" / "files.dat").read_text() == "yr from the image"
    [kept] = content.glob("yr.before-*")
    assert kept.is_symlink()


def test_a_copy_left_half_done_is_started_afresh(tmp_path: pathlib.Path) -> None:
    env = environment(tmp_path)
    half_done = content_folder(env) / "yr.installing"
    half_done.mkdir(parents=True)
    (half_done / "part.dat").write_text("half a copy")

    result = install(make_image(tmp_path, "yr"), env)

    assert result.returncode == 0, result.stderr
    assert not half_done.exists()
    assert sorted(path.name for path in (content_folder(env) / "yr").iterdir()) == ["files.dat"]


def test_a_failed_copy_leaves_the_earlier_one_and_nothing_half_done(tmp_path: pathlib.Path) -> None:
    env = environment(tmp_path, DITTO_FAILS="1")
    earlier = content_folder(env) / "yr"
    earlier.mkdir(parents=True)
    (earlier / "files.dat").write_text("an earlier copy")

    result = install(make_image(tmp_path, "yr"), env)

    assert result.returncode != 0
    assert (earlier / "files.dat").read_text() == "an earlier copy"
    assert sorted(path.name for path in content_folder(env).iterdir()) == ["yr"]


def test_a_copy_cut_off_by_a_signal_leaves_the_earlier_one_and_no_lock(tmp_path: pathlib.Path) -> None:
    env = environment(tmp_path, DITTO_SIGNALS="1")
    earlier = content_folder(env) / "yr"
    earlier.mkdir(parents=True)
    (earlier / "files.dat").write_text("an earlier copy")

    result = install(make_image(tmp_path, "yr"), env)

    assert result.returncode == 1
    assert (earlier / "files.dat").read_text() == "an earlier copy"
    assert sorted(path.name for path in content_folder(env).iterdir()) == ["yr"]


def test_nothing_is_touched_while_the_game_runs(tmp_path: pathlib.Path) -> None:
    env = environment(tmp_path, PGREP_EXIT="0")

    result = install(make_image(tmp_path, "yr"), env)

    assert result.returncode == 1
    assert "Quit it, then open this again." in result.stdout
    assert not content_folder(env).exists()


def hold_lock(env: dict[str, str], holder: int) -> pathlib.Path:
    lock = content_folder(env) / LOCK_NAME
    lock.parent.mkdir(parents=True)
    lock.symlink_to(str(holder))
    return lock


def ended_process_id() -> int:
    ended = subprocess.Popen([sys.executable, "-c", ""])
    ended.wait()
    return ended.pid


def test_a_second_run_at_once_is_refused(tmp_path: pathlib.Path) -> None:
    env = environment(tmp_path)
    other = tmp_path / "other"
    other.mkdir()
    (other / INSTALLER_NAME).write_text("sleep 30\n")
    first_run = subprocess.Popen([BASH, str(other / INSTALLER_NAME)])
    try:
        lock = hold_lock(env, first_run.pid)

        result = install(make_image(tmp_path, "yr"), env)
    finally:
        first_run.kill()
        first_run.wait()

    assert result.returncode == 1
    assert "already at work" in result.stdout
    assert not (content_folder(env) / "yr").exists()
    assert str(lock.readlink()) == str(first_run.pid)


@pytest.mark.parametrize("holder", ["killed", "another program"])
def test_a_lock_whose_run_is_gone_is_taken_over(tmp_path: pathlib.Path, holder: str) -> None:
    env = environment(tmp_path)
    lock = hold_lock(env, ended_process_id() if holder == "killed" else os.getpid())

    result = install(make_image(tmp_path, "yr"), env)

    assert result.returncode == 0, result.stderr
    assert (content_folder(env) / "yr" / "files.dat").read_text() == "yr from the image"
    assert not os.path.lexists(lock)


def test_a_stale_lock_that_another_run_takes_first_is_left_to_it(tmp_path: pathlib.Path) -> None:
    env = environment(tmp_path, MV_RACES="4242")
    lock = hold_lock(env, ended_process_id())

    result = install(make_image(tmp_path, "yr"), env)

    assert result.returncode == 1
    assert "already at work" in result.stdout
    assert str(lock.readlink()) == "4242"
    assert sorted(path.name for path in content_folder(env).iterdir()) == [LOCK_NAME]


def test_a_stale_lock_let_go_of_meanwhile_asks_for_another_try(tmp_path: pathlib.Path) -> None:
    env = environment(tmp_path, MV_VANISHES="1")
    hold_lock(env, ended_process_id())

    result = install(make_image(tmp_path, "yr"), env)

    assert result.returncode == 1
    assert "open this again" in result.stdout
    assert list(content_folder(env).iterdir()) == []


def test_a_signal_between_the_two_renames_puts_the_earlier_copy_back(tmp_path: pathlib.Path) -> None:
    env = environment(tmp_path, MV_SIGNALS="1")
    earlier = content_folder(env) / "yr"
    earlier.mkdir(parents=True)
    (earlier / "files.dat").write_text("an earlier copy")

    result = install(make_image(tmp_path, "yr"), env)

    assert result.returncode == 1
    assert (earlier / "files.dat").read_text() == "an earlier copy"
    assert sorted(path.name for path in content_folder(env).iterdir()) == ["yr"]


def test_without_the_game_files_beside_it_nothing_happens(tmp_path: pathlib.Path) -> None:
    env = environment(tmp_path)

    result = install(make_image(tmp_path), env)

    assert result.returncode == 1
    assert "Open it from the YR Remaster disk image." in result.stdout
    assert not content_folder(env).exists()


def test_an_image_without_the_hd_art_installs_the_classic_files_alone(tmp_path: pathlib.Path) -> None:
    env = environment(tmp_path)

    result = install(make_image(tmp_path, "yr"), env)

    assert result.returncode == 0, result.stderr
    assert [path.name for path in content_folder(env).iterdir()] == ["yr"]


def test_the_running_game_is_looked_for_among_this_accounts_processes() -> None:
    found = re.search(r'pgrep -U "\$\(id -u\)" -f "([^"]+)"', INSTALLER.read_text())
    assert found is not None
    running_game = re.compile(found.group(1))

    assert running_game.search("/Applications/YR Remaster.app/Contents/MacOS/Launcher")
    assert running_game.search("/Applications/YR Remaster.app/Contents/MacOS/game-host Game.Mod=yr")
    assert not running_game.search("/Volumes/YR Remaster/Install Game Files.command")
    assert not running_game.search("/Applications/YR Remaster.app/Contents/MacOS/arm64/createdump")
