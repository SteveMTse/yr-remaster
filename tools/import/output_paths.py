"""Where importers may write values taken from the original game files.

Importers write data lifted verbatim from the original game files. Inside the
repository, or another checkout of it, those values may only go where git ignores
them and the pre-commit hook blocks them: under `generated/`, under a folder named
`imported` inside `mods/yr/`, or under `mods/yr/maps/campaign/`, where the missions are
assembled. Anything else is tracked source, so it has to be written by hand. The folder
of the original game is only ever read.
"""

from __future__ import annotations

import os
import pathlib
import sys
import tempfile

if sys.platform == "darwin":
    import fcntl

CAMPAIGN = ("mods", "yr", "maps", "campaign")


class OutputPathError(ValueError):
    """An importer was asked to write where git could track the game's data, or into the original game."""


def check_output_path(path: pathlib.Path, repo_root: pathlib.Path) -> None:
    """Raise OutputPathError unless importers may write `path`: it lies outside the original game's folder,
    and in no git checkout, the repository's or another, or there in a place for imported values."""
    resolved = path.resolve()
    original = pathlib.Path(os.environ.get("YR_ORIGINAL_DIR") or "~/Games/RA2").expanduser().resolve()
    places = (resolved, *resolved.parents)
    if any(_is_same(place, original) for place in places):
        raise OutputPathError(f"{path}: the original game's folder is only read")
    repository = repo_root.resolve()
    root = next((place for place in places if (place / ".git").exists() or _is_same(place, repository)), None)
    if root is None:
        return

    lowered = tuple(part.lower() for part in resolved.relative_to(root).parts)
    if len(lowered) > 1 and lowered[0] == "generated":
        return
    if lowered[:2] == ("mods", "yr") and any(part == "imported" for part in lowered[2:-1]):
        return
    if len(lowered) > len(CAMPAIGN) and lowered[: len(CAMPAIGN)] == CAMPAIGN:
        return

    raise OutputPathError(
        f"{path}: importers write only under generated/, a mods/yr/**/imported/ folder or "
        f"{'/'.join(CAMPAIGN)}/"
    )


def _is_same(path: pathlib.Path, folder: pathlib.Path) -> bool:
    """Whether the two are one folder, also when they are spelled differently: a Mac's disk takes `games` for
    `Games`."""
    return path == folder or (path.exists() and folder.exists() and path.samefile(folder))


def write_atomically(path: pathlib.Path, text: str) -> None:
    """Write `text` as UTF-8, its newlines as they are, as `write_bytes_atomically` writes bytes."""
    write_bytes_atomically(path, text.encode("utf-8"))


def write_bytes_atomically(path: pathlib.Path, data: bytes) -> None:
    """Write `data` by filling a temporary file next to `path` and renaming it into place once it is on the
    disk, so a failed or interrupted import never leaves a half-written file the mod would load."""
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.stem}.", suffix=".tmp")
    temporary = pathlib.Path(name)
    try:
        with os.fdopen(descriptor, "wb") as file:
            file.write(data)
            file.flush()
            _wait_for_the_disk(file.fileno())
        temporary.replace(path)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise


def _wait_for_the_disk(descriptor: int) -> None:
    """Return once the file's data would outlast a power cut."""
    if sys.platform == "darwin":
        # There `fsync` ends when the disk has the data in its cache, which a power cut empties.
        fcntl.fcntl(descriptor, fcntl.F_FULLFSYNC)
    else:
        os.fsync(descriptor)
