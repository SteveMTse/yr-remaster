"""Where importers may write values taken from the original game files.

Importers write data lifted verbatim from the original game files. Inside the
repository those values may only go where git ignores them and the pre-commit hook
blocks them: under `generated/`, or under a folder named `imported` inside
`mods/yr/`. Anything else is tracked source, so it has to be written by hand.
"""

from __future__ import annotations

import os
import pathlib
import tempfile


class OutputPathError(ValueError):
    """An importer was asked to write game data where git could track it."""


def check_output_path(path: pathlib.Path, repo_root: pathlib.Path) -> None:
    """Raise OutputPathError unless `path` is outside the repository or in a place importers may write."""
    resolved = path.resolve()
    root = repo_root.resolve()
    if not resolved.is_relative_to(root):
        return

    lowered = tuple(part.lower() for part in resolved.relative_to(root).parts)
    if len(lowered) > 1 and lowered[0] == "generated":
        return
    if lowered[:2] == ("mods", "yr") and any(part == "imported" for part in lowered[2:-1]):
        return

    raise OutputPathError(f"{path}: importers write only under generated/ or a mods/yr/**/imported/ folder")


def write_atomically(path: pathlib.Path, text: str) -> None:
    """Write `text` as UTF-8, its newlines as they are, as `write_bytes_atomically` writes bytes."""
    write_bytes_atomically(path, text.encode("utf-8"))


def write_bytes_atomically(path: pathlib.Path, data: bytes) -> None:
    """Write `data` by filling a temporary file next to `path` and renaming it into place once the system has
    handed it to the disk, so a failed or interrupted import never leaves a half-written file the mod would
    load."""
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.stem}.", suffix=".tmp")
    temporary = pathlib.Path(name)
    try:
        with os.fdopen(descriptor, "wb") as file:
            file.write(data)
            file.flush()
            os.fsync(file.fileno())
        temporary.replace(path)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise
