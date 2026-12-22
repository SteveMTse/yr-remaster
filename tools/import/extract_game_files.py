#!/usr/bin/env python3
"""Extract the game's INI and CSF files out of the ``yr`` mod's MIX archives.

The original Red Alert 2 / Yuri's Revenge data is never unpacked by hand: the
engine utility (``engine/bin/OpenRA.Utility.dll``) resolves every file name
through the same package order the game itself uses, so what comes out matches
what the game would read. Each requested file lands in a scratch folder beside
the output directory and is only moved into place once every file is present,
which leaves ``generated/extract/`` untouched when the engine fails part way
through.

The output directory defaults to ``generated/extract/``, which is git-ignored;
docs/design/importers.md describes how the importer consumes these files.

Examples::

    python tools/import/extract_game_files.py
    python tools/import/extract_game_files.py --mod yr rulesmd.ini ra2md.csf

Exit codes: 0 ok; 1 the engine could not extract a file; 2 usage error (engine
not built, output path refused).
"""

from __future__ import annotations

import argparse
import os
import pathlib
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable, Sequence

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from output_paths import OutputPathError, check_output_path

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
GAME_FILES = (
    *("rulesmd.ini", "artmd.ini", "aimd.ini", "soundmd.ini", "evamd.ini", "thememd.ini", "ra2md.csf"),
    *("rules.ini", "art.ini", "ai.ini"),
)


class ExtractError(RuntimeError):
    """The engine could not extract the files."""


Runner = Callable[..., subprocess.CompletedProcess[str]]  # subprocess.run's shape
# What .NET prints before the exception that ended a program, on the same line.
_UNHANDLED = "Unhandled exception. "


def utility_command(repo_root: pathlib.Path, mod: str, arguments: Sequence[str], dotnet: str) -> list[str]:
    """The engine utility command line that runs `arguments` (a utility command) on `mod`."""
    return [dotnet, str(repo_root / "engine" / "bin" / "OpenRA.Utility.dll"), mod, *arguments]


def utility_environment(repo_root: pathlib.Path) -> dict[str, str]:
    """os.environ plus the two variables the utility needs: MOD_SEARCH_PATHS (where it
    finds mods) and ENGINE_DIR (the engine folder)."""
    return {
        **os.environ,
        "MOD_SEARCH_PATHS": f"{repo_root / 'mods'},{repo_root / 'engine' / 'mods'}",
        "ENGINE_DIR": str(repo_root / "engine"),
    }


class UtilityError(RuntimeError):
    """The engine utility could not be run, or failed."""


def utility_stdout(
    repo_root: pathlib.Path,
    mod: str,
    arguments: Sequence[str],
    *,
    dotnet: str = "dotnet",
    cwd: pathlib.Path | None = None,
    run: Runner | None = None,
) -> str:
    """What the engine utility command `arguments` on `mod` prints; UtilityError, naming the last line it
    printed, if it fails."""
    runner = subprocess.run if run is None else run
    try:
        completed = runner(
            utility_command(repo_root, mod, arguments, dotnet),
            cwd=cwd,
            env=utility_environment(repo_root),
            capture_output=True,
            text=True,
            check=False,
        )
    except FileNotFoundError as error:
        raise UtilityError(f"{dotnet} not found") from error
    if completed.returncode != 0:
        raise UtilityError(
            f"the engine utility failed (exit {completed.returncode}): "
            f"{_reason(completed.stderr, completed.stdout)}"
        )
    return completed.stdout


def run_utility(
    repo_root: pathlib.Path,
    mod: str,
    arguments: Sequence[str],
    cwd: pathlib.Path,
    *,
    dotnet: str = "dotnet",
    run: Runner | None = None,
) -> None:
    """Run the engine utility command `arguments` on `mod` in `cwd`; raise ExtractError if it fails."""
    try:
        utility_stdout(repo_root, mod, arguments, dotnet=dotnet, cwd=cwd, run=run)
    except UtilityError as error:
        raise ExtractError(str(error)) from error


def _reason(*streams: str) -> str:
    """Why a run failed, by the first stream that isn't blank: the exception that ended it, which a stack
    trace follows, else the stream's last line. "no output" if every stream is blank."""
    for stream in streams:
        lines = [line.strip() for line in stream.splitlines() if line.strip()]
        for line in lines:
            if line.startswith(_UNHANDLED):
                return line.removeprefix(_UNHANDLED)
        if lines:
            return lines[-1]
    return "no output"


def _check_names(names: Sequence[str]) -> list[str]:
    """The plain file names of `names`, duplicates dropped in first-seen order.

    The utility writes each name relative to its working folder, so a name with a
    path in it could land outside the scratch folder.
    """
    for name in names:
        if not name or name in (".", "..") or "/" in name or "\\" in name:
            raise ExtractError(f"{name!r} is not a plain file name")
    return list(dict.fromkeys(names))


def extract(
    repo_root: pathlib.Path,
    mod: str,
    names: Sequence[str],
    output_dir: pathlib.Path,
    *,
    dotnet: str = "dotnet",
    run: Runner | None = None,
) -> None:
    """Extract `names` into `output_dir`. They move there only once the utility has written them all, so a
    file that it can't write leaves the folder as it was."""
    names = _check_names(names)
    output_dir.parent.mkdir(parents=True, exist_ok=True)
    scratch = pathlib.Path(tempfile.mkdtemp(dir=output_dir.parent, prefix=".extract-"))
    try:
        run_utility(repo_root, mod, ["--extract", *names], scratch, dotnet=dotnet, run=run)
        for name in names:
            written = scratch / name
            if not written.is_file() or written.stat().st_size == 0:
                raise ExtractError(f"the engine utility did not write {name}")
        output_dir.mkdir(parents=True, exist_ok=True)
        for name in names:
            (scratch / name).replace(output_dir / name)
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--mod", default="yr", help="the mod whose packages are searched (default: yr)")
    parser.add_argument(
        "--output",
        type=pathlib.Path,
        default=REPO_ROOT / "generated" / "extract",
        help="directory the extracted files are moved into (default: generated/extract)",
    )
    parser.add_argument(
        "--dotnet",
        default=os.environ.get("DOTNET", "dotnet"),
        help="the dotnet host used to run the engine utility (default: $DOTNET or dotnet)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="print the command and the working folder instead of running it",
    )
    parser.add_argument(
        "names",
        nargs="*",
        help=f"file names to extract (default: {' '.join(GAME_FILES)})",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    output: pathlib.Path = args.output

    try:
        names: Sequence[str] = _check_names(args.names or GAME_FILES)
    except ExtractError as error:
        print(f"extract_game_files: {error}", file=sys.stderr)
        return 2

    try:
        check_output_path(output, REPO_ROOT)
    except OutputPathError as error:
        print(f"extract_game_files: {error}", file=sys.stderr)
        return 2

    if not (REPO_ROOT / "engine" / "bin" / "OpenRA.Utility.dll").exists():
        print("extract_game_files: the engine is not built; run make first", file=sys.stderr)
        return 2

    command = utility_command(REPO_ROOT, args.mod, ["--extract", *names], args.dotnet)
    if args.dry_run:
        print(f"would run: {shlex.join(command)} (files go to {output})")
        return 0

    started = time.monotonic()
    try:
        extract(REPO_ROOT, args.mod, names, output, dotnet=args.dotnet)
    except ExtractError as error:
        print(f"extract_game_files: {error}", file=sys.stderr)
        return 1
    elapsed = time.monotonic() - started
    print(f"extracted {len(names)} files -> {output} ({elapsed:.1f} s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
