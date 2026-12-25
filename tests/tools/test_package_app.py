"""Tests for platform/macos/package-app.sh: the app it builds, and when it refuses to.

The app is built from a small checkout whose engine, `dotnet` and renderer are stand-ins. The Makefile, the
engine's packaging functions, its launcher and Apple's tools are the real ones.
"""

from __future__ import annotations

import os
import pathlib
import plistlib
import re
import shutil
import signal
import subprocess
import sys
from collections.abc import Callable

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))

from output_paths import write_atomically

REPO = pathlib.Path(__file__).resolve().parents[2]
SCRIPT = "platform/macos/package-app.sh"
START_SCRIPT = "platform/macos/start-game.sh"
GAME_DATA = "platform/apple/game-data.sh"
ENGINE_SOURCES = "engine/packaging"
# Not where mod.config has it, so that a path which the script doesn't take from there leads nowhere.
ENGINE = "another-engine"
RENDERER_BUILD = "platform/apple/metal/build.sh"
APP = pathlib.Path("build/YR Remaster.app")
STAGING = pathlib.Path("build/package-app")
STAGED = STAGING / "new.app"
FAQ_URL = "https://example.invalid/faq?a=1&b=2"
NEEDS_MAC = pytest.mark.skipif(
    sys.platform != "darwin" or not (REPO / ENGINE_SOURCES).is_dir(),
    reason="builds a macOS app from the engine's sources",
)
METAL_PACKAGE = REPO / "platform" / "apple" / "metal" / "Package.swift"

# Both stand-ins put a real library beside the game's, since the app is checked and signed like any other.
BUILD_LIBRARY = (
    'echo "int answer(void) { return 42; }" | /usr/bin/clang -x c -dynamiclib -target arm64-apple-macos15.0'
)
DOTNET = f"""#!/bin/bash
set -e
# The Makefile also asks dotnet for this machine's name of its platform.
[ "$1" != --info ] || exit 0
echo "$PWD: $*" >>"$(dirname "$0")/dotnet.log"
[ "$1" = publish ] || exit 0
for argument in "$@"; do
	case "$argument" in -p:PublishDir=*) folder="${{argument#*=}}" ;; esac
done
mkdir -p "$folder"
if [ -f game.sln ]; then
	assemblies="OpenRA.Mods.RA2 OpenRA.Mods.YR OpenRA.Platforms.Metal"
else
	assemblies="OpenRA OpenRA.Game OpenRA.Mods.Cnc OpenRA.Mods.Common"
	for library in SDL2 freetype6 libhostfxr lua51 soft_oal; do
		{BUILD_LIBRARY} -install_name "@rpath/$library.dylib" -o "$folder/$library.dylib" -
	done
fi
for assembly in $assemblies; do
	echo x >"$folder/$assembly.dll"
done
"""
RENDERER = f"""#!/bin/bash
set -e
[ "${{1:-release}}" = release ]
folder="${{ENGINE_BIN:-engine/bin}}"
mkdir -p "$folder/yrmetal"
echo x >"$folder/yrmetal/common.metal"
{BUILD_LIBRARY} -install_name @rpath/libyrmetal.dylib -o "$folder/libyrmetal.dylib" -
"""

# make draws the panels' flat chrome into a folder that git ignores (D-298). The stand-in draws one sheet
# there, which the app must carry beside the files that were imported.
SHEETS_SCRIPT = "tools/art/flat_chrome.py"
DRAWN_SHEET = "mods/yr/uibits/generated/flat.png"
SHEETS = f"""import pathlib

sheet = pathlib.Path("{DRAWN_SHEET}")
sheet.parent.mkdir(parents=True, exist_ok=True)
sheet.write_text("drawn by the build\\n", encoding="utf-8")
"""


def write(path: pathlib.Path, text: str = "x\n", executable: bool = False) -> None:
    """Write a file, and the folders it lies in."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    if executable:
        path.chmod(0o755)


def imported_files() -> list[str]:
    """The files of the game's that `make check-imports` asks for."""
    makefile = (REPO / "Makefile").read_text(encoding="utf-8")
    names = re.search(r"^IMPORTED_FILES = ((?:.*\\\n)*.*)$", makefile, re.MULTILINE)
    assert names is not None
    return names[1].replace("\\\n", " ").split()


def make_checkout(root: pathlib.Path) -> pathlib.Path:
    """A checkout with everything the script reads, small stand-ins for the game and its build among it."""
    checkout = root / "a checkout"
    for name in [SCRIPT, START_SCRIPT, GAME_DATA, "tools/macos/check_app.py", "Makefile", "mod.config"]:
        (checkout / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO / name, checkout / name)
    shutil.copytree(REPO / "packaging" / "artwork", checkout / "packaging" / "artwork")
    settings = f'ENGINE_DIRECTORY="./{ENGINE}"\nPACKAGING_FAQ_URL="{FAQ_URL}"\n'
    write(checkout / "user.config", settings)
    write(checkout / "game.sln")
    # The Makefile wants all of them to be there. The engine is, so the first has nothing to fetch.
    for name in ["fetch-engine.sh", "launch-game.sh", "launch-dedicated.sh", "utility.sh"]:
        write(checkout / name, "#!/bin/sh\n", executable=True)
    write(checkout / RENDERER_BUILD, RENDERER, executable=True)
    write(checkout / SHEETS_SCRIPT, SHEETS)
    write(root / "bin" / "dotnet", DOTNET, executable=True)

    engine = checkout / ENGINE
    shutil.copytree(REPO / ENGINE_SOURCES, engine / "packaging")
    write(engine / "Makefile", "all:\n\tdotnet build\n")
    write(engine / "fetch-geoip.sh", "#!/bin/sh\n", executable=True)
    for name in [
        "VERSION",
        "AUTHORS",
        "COPYING",
        "IP2LOCATION-LITE-DB1.IPV6.BIN.ZIP",
        "global mix database.dat",
    ]:
        write(engine / name)
    write(engine / "glsl" / "combined.vert")
    for mod in ["common", "common-content", "ts", "ts-content"]:
        write(engine / "mods" / mod / "mod.yaml", "Metadata:\n\tVersion: release-1\n")

    mods = checkout / "mods"
    for mod in ["ra2", "yr", "yr-content"]:
        write(mods / mod / "mod.yaml", "Metadata:\n\tVersion: {DEV_VERSION}\n")
    with (mods / "yr" / "mod.yaml").open("a", encoding="utf-8") as manifest:
        manifest.write("MapFolders:\n\t~yr|maps/test: System\n\t~^SupportDir|maps/yr/{DEV_VERSION}: User\n")
    write(mods / "yr" / "maps" / "test" / "a-test" / "map.yaml")
    mission = mods / "yr" / "maps" / "campaign" / "a-mission" / "map.yaml"
    write(mission)
    # Finder can give a file such a second part, and codesign refuses an app that holds one.
    (mission / "..namedfork" / "rsrc").write_bytes(b"x")
    for name in imported_files():
        write_atomically(checkout / name, "from the game\n")
    write(root / "shared.yaml", "shared\n")
    (mods / "yr" / "linked.yaml").symlink_to(root / "shared.yaml")
    return checkout


def package(
    checkout: pathlib.Path, *, umask: int = 0o077, **settings: str
) -> subprocess.CompletedProcess[str]:
    """Run the script in a checkout, with the stand-in for dotnet first on PATH. The account keeps what it
    writes to itself, as some do, unless the caller gives it another umask."""
    path = f"{checkout.parent / 'bin'}:{os.environ['PATH']}"
    return subprocess.run(
        [str(checkout / SCRIPT), "1.2"],
        cwd=checkout.parent,
        env={**os.environ, "PATH": path, **settings},
        umask=umask,
        check=False,
        capture_output=True,
        text=True,
    )


@pytest.fixture(scope="module")
def checkout(tmp_path_factory: pytest.TempPathFactory) -> pathlib.Path:
    """A checkout in which the app was built, over files of an earlier one and of a build that was cut off."""
    checkout = make_checkout(tmp_path_factory.mktemp("package-app"))
    write(checkout / APP / "Contents" / "earlier")
    write(checkout / STAGED / "Contents" / "Resources" / "cut-off")
    # The earlier app gives up its place by its name alone: a run cut off while it deletes one breaks it.
    stand_in(checkout, "rm", f"*'{APP}'*", "exit 1", otherwise='exec /bin/rm "$@"\n')
    result = package(checkout)
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout.endswith(f"built: {checkout / APP}\n")
    return checkout


@NEEDS_MAC
def test_the_app_takes_the_place_of_the_earlier_one(checkout: pathlib.Path) -> None:
    """Nothing is left of the earlier app, of a build that was cut off, or of this one's own work."""
    assert [path.name for path in (checkout / "build").iterdir()] == [APP.name]
    contents = checkout / APP / "Contents"
    assert {path.name for path in contents.iterdir()} == {
        "Info.plist",
        "MacOS",
        "Resources",
        "_CodeSignature",
    }
    assert not (contents / "Resources" / "cut-off").exists()


@NEEDS_MAC
def test_the_info_plist_describes_the_game(checkout: pathlib.Path) -> None:
    """What the engine's own template doesn't say, and that nothing of the template is left to fill in."""
    text = (checkout / APP / "Contents" / "Info.plist").read_bytes()
    info = plistlib.loads(text)
    renderer = re.search(r"\.macOS\(\.v(\d+)\)", METAL_PACKAGE.read_text(encoding="utf-8"))
    assert renderer is not None
    expected = {
        "CFBundleDisplayName": "YR Remaster",
        "CFBundleExecutable": "Launcher",
        "CFBundleIconFile": "yr.icns",
        "CFBundleIdentifier": "local.yr-remaster",
        "CFBundleName": "YR Remaster",
        "CFBundleShortVersionString": "1.2",
        "CFBundleVersion": "1.2",
        "FaqUrl": FAQ_URL,
        "GCSupportsGameMode": True,
        "LSApplicationCategoryType": "public.app-category.strategy-games",
        "LSMinimumSystemVersion": f"{renderer[1]}.0",
        "ModId": "yr",
        "NSHighResolutionCapable": True,
    }
    assert {key: info.get(key) for key in expected} == expected
    assert b"{" not in text
    assert "JoinServerUrlScheme" not in info
    assert "CFBundleURLTypes" not in info


@NEEDS_MAC
def test_the_app_holds_the_launcher_the_runtime_and_the_renderer(checkout: pathlib.Path) -> None:
    """The launcher starts our script by the name of its host, and the script the host itself."""
    programs = checkout / APP / "Contents" / "MacOS"
    assert {path.name for path in programs.iterdir()} == {"Launcher", "apphost-arm64", "game-host", "arm64"}
    assert b"apphost-arm64" in (programs / "Launcher").read_bytes()
    assert (programs / "apphost-arm64").read_bytes() == (REPO / START_SCRIPT).read_bytes()
    assert os.access(programs / "apphost-arm64", os.X_OK)
    assert b"hostfxr_run_app" in (programs / "game-host").read_bytes()
    assert {path.name for path in (programs / "arm64").iterdir()} == {
        "OpenRA.dll",
        "OpenRA.Game.dll",
        "OpenRA.Mods.Cnc.dll",
        "OpenRA.Mods.Common.dll",
        "OpenRA.Mods.RA2.dll",
        "OpenRA.Mods.YR.dll",
        "OpenRA.Platforms.Metal.dll",
        "SDL2.dylib",
        "freetype6.dylib",
        "libhostfxr.dylib",
        "libyrmetal.dylib",
        "lua51.dylib",
        "soft_oal.dylib",
        "yrmetal",
    }


def assert_open_to_read_only(app: pathlib.Path) -> None:
    """Every account can run the app, and only its owner can change it."""
    programs = app / "Contents" / "MacOS"
    for path in [app, *app.rglob("*")]:
        needed = 0o555 if path.is_dir() or path.parent == programs else 0o444
        mode = path.stat().st_mode
        assert mode & needed == needed, path
        assert not mode & 0o022, path


@NEEDS_MAC
def test_every_account_can_run_the_app_but_not_change_it(checkout: pathlib.Path) -> None:
    """The importers close their files to other accounts, and this account's umask closes what it builds."""
    assert_open_to_read_only(checkout / APP)


@NEEDS_MAC
def test_an_account_that_lets_others_write_keeps_them_from_changing_the_app(tmp_path: pathlib.Path) -> None:
    checkout = make_checkout(tmp_path)
    result = package(checkout, umask=0)
    assert result.returncode == 0, result.stdout + result.stderr
    assert_open_to_read_only(checkout / APP)


@NEEDS_MAC
def test_the_icon_holds_every_size(checkout: pathlib.Path, tmp_path: pathlib.Path) -> None:
    """Converted back, since iconutil leaves out a picture whose name it doesn't know, and says nothing."""
    icon = checkout / APP / "Contents" / "Resources" / "yr.icns"
    iconset = tmp_path / "back.iconset"
    subprocess.run(["/usr/bin/iconutil", "--convert", "iconset", icon, "-o", iconset], check=True)
    # A PNG file holds its width in bytes 16 to 19.
    widths = {path.name: int.from_bytes(path.read_bytes()[16:20], "big") for path in iconset.iterdir()}
    sizes = [16, 32, 128, 256, 512]
    single = {f"icon_{size}x{size}.png": size for size in sizes}
    double = {f"icon_{size}x{size}@2x.png": 2 * size for size in sizes}
    assert widths == {**single, **double}


@NEEDS_MAC
def test_the_checkout_is_built_and_then_published_with_its_runtime(checkout: pathlib.Path) -> None:
    """The engine comes before our solution, and what is published goes into the app."""
    lines = (checkout.parent / "bin" / "dotnet.log").read_text(encoding="utf-8").splitlines()
    engine_built, built, *published = lines
    assert engine_built == f"{checkout / ENGINE}: build"
    assert built == f"{checkout}: build -c Release -p:TargetPlatform=osx-arm64 ./game.sln"

    folder = checkout / STAGED / "Contents" / "MacOS" / "arm64"
    assert [line.split(": ")[0] for line in published] == [str(checkout / ENGINE), str(checkout)]
    for line in published:
        assert "publish -c Release -p:TargetPlatform=osx-arm64 " in line
        assert f" -r osx-arm64 -p:PublishDir={folder} --self-contained true" in line
    # The host starts OpenRA.dll, and our mods load the engine's library for Tiberian Sun and Red Alert.
    assert " -p:CopyGenericLauncher=True -p:CopyCncDll=True -p:CopyD2kDll=False " in published[0]


@NEEDS_MAC
def test_the_app_holds_the_mods_and_what_was_imported(checkout: pathlib.Path) -> None:
    """Of the engine's content mods it has only the installer's screens: the others offer downloads. The
    panels' sheets that the build drew come with the mods."""
    mods = checkout / APP / "Contents" / "Resources" / "mods"
    assert {path.name for path in mods.iterdir()} == {
        "common",
        "common-content",
        "ra2",
        "ts",
        "yr",
        "yr-content",
    }
    for name in imported_files():
        assert (mods.parent / name).read_text(encoding="utf-8") == "from the game\n"
    assert (mods / "yr" / "maps" / "campaign" / "a-mission" / "map.yaml").is_file()
    assert (mods.parent / DRAWN_SHEET).read_text(encoding="utf-8") == "drawn by the build\n"


@NEEDS_MAC
def test_a_link_among_the_mods_becomes_the_file_itself(checkout: pathlib.Path) -> None:
    """The app must not need a file of the checkout's, or of the Mac that built it."""
    linked = checkout / APP / "Contents" / "Resources" / "mods" / "yr" / "linked.yaml"
    assert not linked.is_symlink()
    assert linked.read_text(encoding="utf-8") == "shared\n"


@NEEDS_MAC
def test_our_mods_have_the_apps_version(checkout: pathlib.Path) -> None:
    """The game tells an app from a development build, and one app from another, by the mod's version."""
    mods = checkout / APP / "Contents" / "Resources" / "mods"
    assert (mods / "yr" / "mod.yaml").read_text(encoding="utf-8") == (
        "Metadata:\n\tVersion: 1.2\nMapFolders:\n\t~yr|maps/test: System\n\t~^SupportDir|maps/yr/1.2: User\n"
    )
    assert "Version: 1.2\n" in (mods / "yr-content" / "mod.yaml").read_text(encoding="utf-8")
    assert "Version: release-1\n" in (mods / "ts" / "mod.yaml").read_text(encoding="utf-8")


@NEEDS_MAC
def test_the_test_maps_stay_behind(checkout: pathlib.Path) -> None:
    """The player would see them among the missions. The mod mounts their folder only where it is."""
    maps = checkout / APP / "Contents" / "Resources" / "mods" / "yr" / "maps"
    assert not (maps / "test").exists()
    assert (maps / "campaign").is_dir()


@NEEDS_MAC
def test_the_app_is_signed_as_a_whole(checkout: pathlib.Path) -> None:
    """With no identity, only the hashes, which is all that a Mac asks of an app built on it."""
    app = str(checkout / APP)
    subprocess.run(["/usr/bin/codesign", "--verify", "--deep", "--strict", app], check=True)
    shown = subprocess.run(["/usr/bin/codesign", "-dv", app], check=True, capture_output=True, text=True)
    assert "Signature=adhoc" in shown.stderr.splitlines()
    assert "Identifier=local.yr-remaster" in shown.stderr.splitlines()


def stand_in(checkout: pathlib.Path, tool: str, arguments: str, action: str, otherwise: str = "") -> None:
    """Put a script first on PATH that does something else when a tool's arguments match a shell pattern."""
    script = f'#!/bin/bash\ncase "$*" in {arguments}) {action} ;; esac\n{otherwise}'
    write(checkout.parent / "bin" / tool, script, executable=True)


def break_engine(checkout: pathlib.Path) -> None:
    """Have the engine lack a patch that can't be applied."""
    failing = "#!/bin/sh\necho 'a patch does not apply' >&2\nexit 1\n"
    write(checkout / "fetch-engine.sh", failing, executable=True)


def break_build(checkout: pathlib.Path) -> None:
    """Have our solution not compile."""
    stand_in(checkout, "dotnet", "build*.sln", "echo 'no build' >&2; exit 1")


def break_import(checkout: pathlib.Path) -> None:
    """Leave a placeholder where a file of the game's should be."""
    write(checkout / imported_files()[0], "# Placeholder written by tools/import/run_imports.py\n")


def break_publish(checkout: pathlib.Path, folder: pathlib.Path) -> None:
    """Have a solution's publish fail after it wrote its files, so that only its exit code tells."""
    failing = f'[ "$PWD" != "{folder}" ] || {{ echo "not published" >&2; exit 1; }}\n'
    write(checkout.parent / "bin" / "dotnet", DOTNET + failing, executable=True)


def break_engine_publish(checkout: pathlib.Path) -> None:
    """The engine's, which its own packaging function runs."""
    break_publish(checkout, checkout / ENGINE)


def break_mod_publish(checkout: pathlib.Path) -> None:
    """Ours, whose files are all there."""
    break_publish(checkout, checkout)


def break_renderer(checkout: pathlib.Path) -> None:
    """Have the renderer's build for the app leave its library out."""
    leaving_out = RENDERER.replace(BUILD_LIBRARY, '[ -z "${ENGINE_BIN:-}" ] || exit 0\n' + BUILD_LIBRARY)
    write(checkout / RENDERER_BUILD, leaving_out, executable=True)


def break_mods(checkout: pathlib.Path) -> None:
    """Have one of the game's own archives lie among the mods."""
    write(checkout / "mods" / "yr" / "bits" / "trial.mix")


def break_signing(checkout: pathlib.Path) -> None:
    """Have the app's signing fail."""
    stand_in(checkout, "codesign", "--force*", "echo 'not signed' >&2; exit 1")


def break_engine_data(checkout: pathlib.Path) -> None:
    """Have a link of the engine's lead out of the app. It is signed, and only the strict check refuses it."""
    (checkout / ENGINE / "mods" / "ts" / "outside").symlink_to("/etc/hosts")


def break_signed_library(checkout: pathlib.Path) -> None:
    """Have a library change once it is signed, which only the check of all that is inside the app finds."""
    library = STAGED / "Contents" / "MacOS" / "arm64" / "SDL2.dylib"
    change = f"printf x | dd bs=1 seek=8000 conv=notrunc of='{library}'"
    stand_in(
        checkout,
        "codesign",
        "--force*",
        f'/usr/bin/codesign "$@" && {change}; exit',
        otherwise='exec /usr/bin/codesign "$@"\n',
    )


def interfere_with_swap(checkout: pathlib.Path, action: str) -> None:
    """Have something happen when the new app should go where the earlier one was."""
    stand_in(checkout, "mv", f"'{STAGED} '*", action, otherwise='exec /bin/mv "$@"\n')


def break_swap(checkout: pathlib.Path) -> None:
    """Have the new app not go there."""
    interfere_with_swap(checkout, "echo 'not moved' >&2; exit 1")


@NEEDS_MAC
@pytest.mark.parametrize(
    ("break_it", "reason"),
    [
        (break_engine, "a patch does not apply"),
        (break_build, "no build"),
        (break_import, "is a placeholder, not the game's values"),
        (break_engine_publish, "not published"),
        (break_mod_publish, "not published"),
        (break_renderer, "libyrmetal.dylib is missing"),
        (break_mods, "trial.mix is one of the original game's archives"),
        (break_signing, "not signed"),
        (break_engine_data, "invalid destination for symbolic link in bundle"),
        (break_signed_library, "invalid signature (code or signature have been modified)"),
        (break_swap, "not moved"),
    ],
)
def test_a_build_that_fails_leaves_the_earlier_app(
    tmp_path: pathlib.Path, break_it: Callable[[pathlib.Path], None], reason: str
) -> None:
    """Whatever goes wrong, the app that worked stays: itself and no copy, which could be cut off halfway."""
    checkout = make_checkout(tmp_path)
    write(checkout / APP / "Contents" / "earlier")
    inode = (checkout / APP).stat().st_ino
    break_it(checkout)
    result = package(checkout, ALLOW_IMPORT_PLACEHOLDERS="1")
    assert result.returncode != 0
    assert reason in result.stdout + result.stderr
    assert "built:" not in result.stdout
    assert (checkout / APP).stat().st_ino == inode
    assert [path.name for path in (checkout / APP / "Contents").iterdir()] == ["earlier"]


@NEEDS_MAC
@pytest.mark.parametrize(
    ("cut_off", "left"),
    [
        ("kill -KILL $PPID; exit 1", {"earlier"}),
        ('/bin/mv "$@"; kill -KILL $PPID; exit 1', {"Info.plist", "MacOS", "Resources", "_CodeSignature"}),
        (f"mkdir -p '{APP}/Contents/other'; kill -KILL $PPID; exit 1", {"other"}),
    ],
    ids=["before the new app is in its place", "after it is", "before it is, with one put there by hand"],
)
def test_a_run_that_was_cut_off_while_it_swaps_the_apps_is_made_good(
    tmp_path: pathlib.Path, cut_off: str, left: set[str]
) -> None:
    """The next one puts the earlier app back if it has to, before it does anything that could fail."""
    checkout = make_checkout(tmp_path)
    write(checkout / APP / "Contents" / "earlier")
    interfere_with_swap(checkout, cut_off)
    assert package(checkout).returncode == -signal.SIGKILL

    break_engine(checkout)
    assert package(checkout).returncode != 0
    assert [path.name for path in (checkout / APP).iterdir()] == ["Contents"]
    assert {path.name for path in (checkout / APP / "Contents").iterdir()} == left


@NEEDS_MAC
def test_a_first_build_that_failed_does_not_stop_the_next(tmp_path: pathlib.Path) -> None:
    """The new app is left as far as it came, and there is no earlier one to put back."""
    checkout = make_checkout(tmp_path)
    break_signing(checkout)
    assert package(checkout).returncode != 0
    (tmp_path / "bin" / "codesign").unlink()
    result = package(checkout)
    assert result.returncode == 0, result.stderr


@NEEDS_MAC
def test_an_earlier_app_that_cant_be_put_back_is_kept(tmp_path: pathlib.Path) -> None:
    """It is the only one that works, and the next run would clear the folder that it lies in."""
    checkout = make_checkout(tmp_path)
    write(checkout / APP / "Contents" / "earlier")
    stand_in(
        checkout, "mv", f"'{STAGING}/'*", "echo 'not moved' >&2; exit 1", otherwise='exec /bin/mv "$@"\n'
    )
    for _ in range(2):
        result = package(checkout)
        assert result.returncode != 0
        assert result.stderr.endswith("not moved\n")
    (tmp_path / "bin" / "mv").unlink()

    break_engine(checkout)
    assert package(checkout).returncode != 0
    assert [path.name for path in (checkout / APP / "Contents").iterdir()] == ["earlier"]


@NEEDS_MAC
def test_what_is_left_of_an_earlier_app_is_not_put_back(tmp_path: pathlib.Path) -> None:
    """Its deletion was cut off, and the new app has been moved to the Applications folder since."""
    checkout = make_checkout(tmp_path)
    write(checkout / APP / "Contents" / "earlier")
    interfere_with_swap(checkout, '/bin/mv "$@"; kill -KILL $PPID; exit 1')
    assert package(checkout).returncode == -signal.SIGKILL
    shutil.move(checkout / APP, tmp_path)

    break_engine(checkout)
    assert package(checkout).returncode != 0
    assert list((checkout / "build").iterdir()) == []


@NEEDS_MAC
def test_an_earlier_app_that_cant_be_deleted_is_named(tmp_path: pathlib.Path) -> None:
    """The new app is in its place by then. Wherever it goes, each later run says so before it builds."""
    checkout = make_checkout(tmp_path)
    write(checkout / APP / "Contents" / "earlier")
    subprocess.run(["/usr/bin/chflags", "uchg", checkout / APP / "Contents" / "earlier"], check=True)
    try:
        runs = [package(checkout)]
        break_engine(checkout)
        runs.append(package(checkout))
        shutil.move(checkout / APP, tmp_path)
        runs.append(package(checkout))
    finally:
        subprocess.run(["/usr/bin/chflags", "-R", "nouchg", checkout], check=True)
    assert runs[0].stdout.endswith(f"built: {checkout / APP}\n")
    assert (tmp_path / APP.name / "Contents" / "Info.plist").is_file()
    assert not (checkout / APP).exists()
    for run in runs:
        assert run.returncode == 1
        assert "a patch does not apply" not in run.stderr
        assert f"package-app: couldn't delete {checkout / STAGING}." in run.stderr


def test_the_launcher_offers_a_page_with_answers() -> None:
    """After a crash its prompt has a button for the page, whatever its address is."""
    config = (REPO / "mod.config").read_text(encoding="utf-8")
    assert re.search(r'^PACKAGING_FAQ_URL="https://\S+"$', config, re.MULTILINE)


def test_the_app_gets_every_folder_of_the_engines_that_our_mods_mount() -> None:
    """The SDK copies common by itself, and mod.config names the others."""
    config = (REPO / "mod.config").read_text(encoding="utf-8")
    named = re.search(r'^PACKAGING_COPY_ENGINE_FILES="(.*)"$', config, re.MULTILINE)
    assert named is not None
    copied = {"./mods/common", *named[1].split()}
    copied |= {f"./mods/{mod.name}" for mod in (REPO / "mods").iterdir()}
    for mod in ["yr", "yr-content"]:
        manifest = (REPO / "mods" / mod / "mod.yaml").read_text(encoding="utf-8")
        packages = re.search(r"^\t(?:System)?Packages:\n((?:\t\t.*\n)+)", manifest, re.MULTILINE)
        assert packages is not None
        mounted = {f"./{path}" for path in re.findall(r"\^EngineDir\|(mods/[\w-]+)", packages[1])}
        mounted |= {f"./mods/{name}" for name in re.findall(r"\$([\w-]+)", packages[1])}
        assert mounted
        assert mounted <= copied


@pytest.mark.parametrize(
    "arguments", [[], ["1.2", "3"], ["v1.2"], ["1.2.3.4"], ["1..2"], [""], ["--version"]]
)
def test_anything_but_a_version_is_a_usage_error(arguments: list[str]) -> None:
    """The script ends before it reads or writes a file."""
    result = subprocess.run([str(REPO / SCRIPT), *arguments], check=False, capture_output=True, text=True)
    assert result.returncode == 2
    assert result.stdout == ""
    assert "Usage: platform/macos/package-app.sh VERSION" in result.stderr


@pytest.mark.parametrize("option", ["-h", "--help"])
def test_help_is_printed_on_standard_output(option: str) -> None:
    """The usage, with what a run downloads and the line that says how to start the app."""
    result = subprocess.run([str(REPO / SCRIPT), option], check=True, capture_output=True, text=True)
    assert "Usage: platform/macos/package-app.sh VERSION" in result.stdout
    assert "NuGet" in result.stdout
    assert "country database" in result.stdout
    assert result.stdout.splitlines()[-1].startswith("Then:")
    assert result.stderr == ""
