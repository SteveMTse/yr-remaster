#!/usr/bin/env python3
"""Copy the original game archives a mod needs into its OpenRA content folder.

The source is Wenbo's own installed copy of the game ($YR_ORIGINAL_DIR); it is
only ever read. The file list comes from the mod's content definitions, and a
manifest of names, sizes and SHA-256 hashes goes to generated/ (git-ignored).
See docs/design/install-content.md.

Examples
--------
  tools/import/install_content.py --source ~/Games/RA2           # install for ra2
  tools/import/install_content.py --source ~/Games/RA2 --dry-run # show what would happen
  tools/import/install_content.py --verify                       # check the content folder

Exit codes: 0 ok, 1 a required file is missing or doesn't match, 2 usage or
configuration error.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import shutil
import sys
import tempfile
from dataclasses import dataclass
from typing import Any

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from content_spec import ContentFile, ContentSpecError, read_content_spec

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
DEFAULT_MODS_DIR = REPO_ROOT / "mods"
DEFAULT_MANIFEST = REPO_ROOT / "generated" / "content-manifest.json"
DEFAULT_CONTENT_ROOT = pathlib.Path.home() / "Library" / "Application Support" / "OpenRA" / "Content"
MANIFEST_VERSION = 1
_CHUNK_SIZE = 1024 * 1024

EXIT_OK = 0
EXIT_MISMATCH = 1
EXIT_USAGE = 2


class InstallError(RuntimeError):
    """A configuration problem that stops the run (exit code 2)."""


@dataclass(frozen=True)
class FileResult:
    """What happened to one content file.

    status is one of: "copied", "up-to-date", "would copy", "missing",
    "missing (optional)", "ok", "mismatch", "absent (optional)".
    """

    file: ContentFile
    status: str
    source: pathlib.Path | None = None
    size: int | None = None
    sha256: str | None = None


def find_source(source_dir: pathlib.Path, name: str) -> pathlib.Path | None:
    """Return the regular file in source_dir whose name equals basename(name), ignoring case.

    Raises InstallError if more than one file matches.
    """
    wanted = pathlib.PurePosixPath(name).name.casefold()
    matches: list[pathlib.Path] = []
    for path in source_dir.iterdir():
        # Symlinks and directories are not archives; a case-insensitive match is the point.
        if not path.is_symlink() and path.is_file() and path.name.casefold() == wanted:
            matches.append(path)

    if len(matches) > 1:
        names = ", ".join(sorted(path.name for path in matches))
        raise InstallError(f"More than one file named {name!r} in {source_dir}: {names}")
    return matches[0] if matches else None


def sha256_file(path: pathlib.Path) -> str:
    """Return the hex SHA-256 of a file, read in chunks."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(_CHUNK_SIZE):
            digest.update(chunk)
    return digest.hexdigest()


def install(
    spec: list[ContentFile],
    source_dir: pathlib.Path,
    content_dir: pathlib.Path,
    *,
    dry_run: bool = False,
) -> list[FileResult]:
    """Copy the spec's files from source_dir into content_dir; return one result per spec file.

    Raises InstallError for unsafe folder layouts. Returns without copying anything
    when a required file is missing (those results have status "missing").
    """
    source = source_dir.resolve()
    content = content_dir.resolve()
    _check_folders(source, content)

    located = [(file, find_source(source, file.name)) for file in spec]
    if any(match is None and file.required for file, match in located):
        # Nothing is copied until every required archive is known to be there.
        return [
            FileResult(file=file, status="missing" if file.required else "missing (optional)")
            for file, _ in located
        ]

    results: list[FileResult] = []
    for file, match in located:
        if match is None:
            results.append(FileResult(file=file, status="missing (optional)"))
            continue
        size = match.stat().st_size
        digest = sha256_file(match)
        destination = content / file.name
        if _is_up_to_date(destination, size, digest):
            status = "up-to-date"
        elif dry_run:
            status = "would copy"
        else:
            _copy_verified(match, destination, digest)
            status = "copied"
        results.append(FileResult(file=file, status=status, source=match, size=size, sha256=digest))
    return results


def verify(spec: list[ContentFile], content_dir: pathlib.Path, entry: dict[str, Any]) -> list[FileResult]:
    """Check content_dir against one mod's manifest entry; return one result per spec file."""
    recorded = _recorded_files(entry)
    results: list[FileResult] = []
    for file in spec:
        path = content_dir / file.name
        known = recorded.get(file.name)
        if not path.is_file():
            # A recorded optional file that vanished is a real loss, not an "absent" one.
            status = "missing" if (file.required or known is not None) else "absent (optional)"
            results.append(FileResult(file=file, status=status))
            continue
        size = path.stat().st_size
        digest = sha256_file(path)
        matches = known is not None and known.get("size") == size and known.get("sha256") == digest
        results.append(
            FileResult(file=file, status="ok" if matches else "mismatch", size=size, sha256=digest)
        )
    return results


def load_manifest(path: pathlib.Path) -> dict[str, Any]:
    """Return the manifest, or an empty one ({"version": 1, "mods": {}}) if the file doesn't exist."""
    if not path.exists():
        return {"version": MANIFEST_VERSION, "mods": {}}

    try:
        loaded = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as error:
        raise InstallError(f"Malformed manifest {path}: {error}") from error
    if not isinstance(loaded, dict) or not isinstance(loaded.get("mods"), dict):
        raise InstallError(f"Malformed manifest {path}: expected an object with a 'mods' object")
    for mod_id, entry in loaded["mods"].items():
        _check_entry(path, mod_id, entry)
    return {str(key): value for key, value in loaded.items()}


def write_manifest(
    path: pathlib.Path,
    mod_id: str,
    source_dir: pathlib.Path,
    content_dir: pathlib.Path,
    results: list[FileResult],
) -> None:
    """Record the copied and up-to-date results as mod_id's entry, keeping other mods' entries."""
    data = load_manifest(path)
    files: list[dict[str, Any]] = []
    for result in results:
        if result.status not in ("copied", "up-to-date"):
            continue  # a file that was never installed is recorded only once it is
        source_name = result.source.name if result.source is not None else ""
        files.append(
            {
                "name": result.file.name,
                "source_name": source_name,
                "package": result.file.package,
                "required": result.file.required,
                "size": result.size,
                "sha256": result.sha256,
            }
        )

    data["mods"][mod_id] = {
        "source": str(source_dir),
        "content_dir": str(content_dir),
        "files": files,
    }

    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(data, indent=2, sort_keys=True) + "\n"
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False, prefix=".", suffix=".part") as temp:
        partial = pathlib.Path(temp.name)
    try:
        partial.write_text(text, encoding="utf-8")
        partial.replace(path)
    except BaseException:
        partial.unlink(missing_ok=True)
        raise


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point. Returns the process exit code."""
    args = _build_parser().parse_args(argv)
    mod_id = str(args.mod)
    content_dir = _default_path(args.content_dir, DEFAULT_CONTENT_ROOT / mod_id)
    mods_dir = _default_path(args.mods_dir, DEFAULT_MODS_DIR)
    manifest_path = _default_path(args.manifest, DEFAULT_MANIFEST)

    source_arg = args.source or os.environ.get("YR_ORIGINAL_DIR")
    source_dir = pathlib.Path(source_arg).expanduser().resolve() if source_arg else None

    try:
        spec = read_content_spec(mods_dir, mod_id)
        if args.verify:
            return _verify_run(spec, mod_id, content_dir, manifest_path)
        return _install_run(spec, mod_id, source_dir, content_dir, manifest_path, dry_run=bool(args.dry_run))
    except (ContentSpecError, InstallError, OSError) as error:
        print(f"install_content: {error}", file=sys.stderr)
        return EXIT_USAGE


def _check_folders(source: pathlib.Path, content: pathlib.Path) -> None:
    """Refuse layouts where the copy could eat its own source."""
    if source == content:
        raise InstallError(f"The source folder and the content folder are both {source}")
    if content.is_relative_to(source):
        raise InstallError(f"The content folder {content} lies inside the source folder {source}")
    if source.is_relative_to(content):
        raise InstallError(f"The source folder {source} lies inside the content folder {content}")

    repo = REPO_ROOT.resolve()
    if source.is_relative_to(repo):
        # The game folder must never live in the repository.
        raise InstallError(f"The source folder {source} lies inside the repository at {repo}")


def _is_up_to_date(destination: pathlib.Path, size: int, digest: str) -> bool:
    """True when the destination already holds exactly this file (size first; hashing is costly)."""
    if not destination.is_file():
        return False
    return destination.stat().st_size == size and sha256_file(destination) == digest


def _copy_verified(source: pathlib.Path, destination: pathlib.Path, digest: str) -> None:
    """Copy source over destination through a temporary file in the same folder."""
    content_dir = destination.parent
    content_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=content_dir, delete=False, prefix=".", suffix=".part") as temp:
        partial = pathlib.Path(temp.name)
    try:
        shutil.copyfile(source, partial)
        if sha256_file(partial) != digest:
            raise InstallError(f"The copy of {destination.name} does not match its source hash")
        # NamedTemporaryFile creates the file 0600; an installed archive gets the usual mode.
        partial.chmod(_default_file_mode())
        partial.replace(destination)
    except BaseException:
        # An interrupted or bad copy must never leave junk next to a good archive.
        partial.unlink(missing_ok=True)
        raise


def _check_entry(path: pathlib.Path, mod_id: str, entry: object) -> None:
    """Reject a mod entry whose shape verify() could not trust."""
    files = entry.get("files") if isinstance(entry, dict) else None
    if not isinstance(files, list) or not all(
        isinstance(item, dict) and isinstance(item.get("name"), str) for item in files
    ):
        raise InstallError(f"Malformed manifest {path}: the entry for {mod_id} needs a list of named files")


def _default_file_mode() -> int:
    """The mode a new file gets under the current umask (os.umask can only be read by setting it)."""
    umask = os.umask(0)
    os.umask(umask)
    return 0o666 & ~umask


def _recorded_files(entry: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Index the manifest's file records by destination name (shape checked by load_manifest)."""
    return {str(item["name"]): item for item in entry["files"]}


def _build_parser() -> argparse.ArgumentParser:
    """The command line from docs/design/install-content.md."""
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--mod", default="ra2", help="Mod id whose content definitions are read")
    parser.add_argument("--source", help="Folder holding the original game files (default: $YR_ORIGINAL_DIR)")
    parser.add_argument("--content-dir", help="OpenRA content folder for this mod")
    parser.add_argument("--mods-dir", help="Folder holding mods/<mod-id>/mod.yaml")
    parser.add_argument("--manifest", help="Manifest file to read and write")

    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--verify", action="store_true", help="Check the content folder instead of installing")
    mode.add_argument("--dry-run", action="store_true", help="Report what would be copied, writing nothing")
    return parser


def _default_path(value: str | None, fallback: pathlib.Path) -> pathlib.Path:
    """An option's path with `~` expanded, or the default."""
    return pathlib.Path(value).expanduser() if value else fallback


def _install_run(
    spec: list[ContentFile],
    mod_id: str,
    source_dir: pathlib.Path | None,
    content_dir: pathlib.Path,
    manifest_path: pathlib.Path,
    *,
    dry_run: bool,
) -> int:
    """Install mode: copy what is missing and record the manifest."""
    if source_dir is None:
        raise InstallError("No source folder; pass --source or set YR_ORIGINAL_DIR")
    if not source_dir.is_dir():
        raise InstallError(f"The source folder {source_dir} does not exist")

    results = install(spec, source_dir, content_dir, dry_run=dry_run)
    _report(results)
    if any(result.status == "missing" for result in results):
        print(
            "install_content: required files are missing from the source folder; nothing was copied",
            file=sys.stderr,
        )
        return EXIT_MISMATCH

    if not dry_run:
        write_manifest(manifest_path, mod_id, source_dir, content_dir, results)
    return EXIT_OK


def _verify_run(
    spec: list[ContentFile],
    mod_id: str,
    content_dir: pathlib.Path,
    manifest_path: pathlib.Path,
) -> int:
    """Verify mode: compare the content folder with the manifest; write nothing."""
    entry = load_manifest(manifest_path)["mods"].get(mod_id)
    if not isinstance(entry, dict):
        raise InstallError(f"The manifest has no entry for {mod_id}; run the installer first")

    results = verify(spec, content_dir, entry)
    _report(results)
    failed = any(result.status in ("mismatch", "missing") for result in results)
    return EXIT_MISMATCH if failed else EXIT_OK


def _report(results: list[FileResult]) -> None:
    """One line per file, then a one-line summary of the statuses."""
    for result in results:
        line = f"{result.status:<20} {result.file.name}"
        if result.size is not None:
            line += f"  ({result.size:,} bytes)"
        print(line)

    counts: dict[str, int] = {}
    for result in results:
        counts[result.status] = counts.get(result.status, 0) + 1
    summary = ", ".join(f"{count} {status}" for status, count in sorted(counts.items()))
    print(f"{len(results)} files: {summary}")


if __name__ == "__main__":
    sys.exit(main())
