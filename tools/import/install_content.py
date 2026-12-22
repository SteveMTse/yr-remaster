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

Exit codes: 0 ok; 1 the source is not a known copying release, a required file
is missing, or a verified file doesn't match; 2 usage or configuration error.
"""

from __future__ import annotations

import argparse
import functools
import hashlib
import json
import os
import pathlib
import shutil
import sys
import tempfile
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Literal

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from content_spec import (
    COPY_ACTIONS,
    ContentFile,
    ContentSpecError,
    IdFile,
    Release,
    is_plain_name,
    read_content_spec,
    read_releases,
)

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
DEFAULT_MODS_DIR = REPO_ROOT / "mods"
DEFAULT_MANIFEST = REPO_ROOT / "generated" / "content-manifest.json"
DEFAULT_CONTENT_ROOT = pathlib.Path.home() / "Library" / "Application Support" / "OpenRA" / "Content"
MANIFEST_VERSION = 1
_CHUNK_SIZE = 1024 * 1024

# Folders inside the repository that git ignores, so content copied there stays out of commits.
_REPO_IGNORED_FOLDERS = ("build", "generated")

Status = Literal[
    "copied",
    "up-to-date",
    "would copy",
    "found",
    "missing",
    "missing (optional)",
    "ok",
    "mismatch",
    "absent (optional)",
]

EXIT_OK = 0
EXIT_MISMATCH = 1
EXIT_USAGE = 2


class InstallError(RuntimeError):
    """A configuration problem that stops the run (exit code 2)."""


@dataclass(frozen=True)
class FileResult:
    """What happened to one content file."""

    file: ContentFile
    status: Status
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
    copies: Mapping[str, str] | None = None,
) -> list[FileResult]:
    """Copy the spec's files from source_dir into content_dir; return one result per spec file.

    Each file is found by its basename in source_dir unless `copies` maps its name to a path
    inside the release folder (a release's Copy entries), which is then resolved as the engine
    does. Raises InstallError for unsafe folder layouts, or when a copy entry resolves outside
    source_dir. Returns without copying anything when a required file is missing (those results
    have status "missing"; the files that are there have status "found").
    """
    source = source_dir.resolve()
    content = content_dir.resolve()
    _check_folders(source, content)

    located = [(file, _locate(source, file.name, copies)) for file in spec]
    if any(match is None and file.required for file, match in located):
        # Nothing is copied until every required archive is known to be there.
        return [FileResult(file=file, status=_found_status(file, match)) for file, match in located]

    results: list[FileResult] = []
    for file, match in located:
        if match is None:
            results.append(FileResult(file=file, status="missing (optional)"))
            continue
        size = match.stat().st_size
        digest = sha256_file(match)
        destination = _destination(content, file.name)
        status: Status
        if _is_up_to_date(destination, size, digest):
            status = "up-to-date"
        elif dry_run:
            status = "would copy"
        else:
            _copy_verified(match, destination, digest)
            status = "copied"
        results.append(FileResult(file=file, status=status, source=match, size=size, sha256=digest))
    return results


def _locate(source: pathlib.Path, name: str, copies: Mapping[str, str] | None) -> pathlib.Path | None:
    """One spec file's source: its release's Copy entry when given, else a top-level name match."""
    return find_source(source, name) if copies is None else _locate_copy(source, copies, name)


def _locate_copy(source: pathlib.Path, copies: Mapping[str, str], name: str) -> pathlib.Path | None:
    """The regular file in source that a release's Copy entry for `name` names; None if it has none."""
    relative = copies.get(name)
    if relative is None:
        return None  # this release installs nothing under this name
    match = _resolve_case_insensitive(source, relative)
    # Symlinks and directories are not archives, as find_source skips them.
    if match is None or match.is_symlink() or not match.is_file():
        return None
    if not _is_inside(match.resolve(), source):
        raise InstallError(f"{name}: {relative!r} resolves outside the source folder {source}")
    return match


def verify(spec: list[ContentFile], content_dir: pathlib.Path, entry: dict[str, Any]) -> list[FileResult]:
    """Check content_dir against one mod's manifest entry; return one result per spec file."""
    recorded = _recorded_files(entry)
    results: list[FileResult] = []
    for file in spec:
        path = content_dir / file.name
        known = recorded.get(file.name)
        if not path.is_file():
            # A recorded optional file that vanished is a real loss, not an "absent" one.
            status: Status = "missing" if (file.required or known is not None) else "absent (optional)"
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
    version = loaded.get("version")
    # `type(...) is int` because True == 1 and "1" are not version 1 either.
    if type(version) is not int or version != MANIFEST_VERSION:
        raise InstallError(f"Manifest {path} has version {version!r}; this tool reads {MANIFEST_VERSION}")
    for mod_id, entry in loaded["mods"].items():
        _check_entry(path, mod_id, entry)
    return loaded


def identify_release(releases: list[Release], source_dir: pathlib.Path) -> Release | None:
    """The first release whose IDFiles all match files in source_dir; None if none does.

    Releases without IDFiles are skipped: they would match any folder, so they identify nothing.
    """
    for release in releases:
        if not release.id_files:
            continue  # IsValidSourcePath returns true for them whatever the folder holds
        if all(_id_file_matches(source_dir, entry) for entry in release.id_files):
            return release
    return None


def _id_file_matches(root: pathlib.Path, entry: IdFile) -> bool:
    """Whether root holds a file at entry.path whose (part of it) hashes to entry.sha1."""
    resolved = _resolve_case_insensitive(root, entry.path)
    # Symlinks are skipped as find_source skips them, or a release could be named but not copied.
    if resolved is None or resolved.is_symlink() or not resolved.is_file():
        return False
    digest = _sha1_of(resolved, entry.offset, entry.length)
    return digest is not None and digest == entry.sha1


def _resolve_case_insensitive(root: pathlib.Path, relative: str) -> pathlib.Path | None:
    """Port of FileSystem.ResolveCaseInsensitivePath below root.

    Each segment of relative is matched against its folder's entries ignoring case;
    None when a segment has no match. Unlike the engine on macOS, a backslash
    separates folders too, so paths from Windows installers resolve.
    """
    current = root
    for segment in relative.replace("\\", "/").split("/"):
        if segment == ".":
            continue  # the engine filters these out; an empty segment matches nothing, as there
        try:
            entries = sorted(current.iterdir())
        except OSError:
            return None
        match = next((entry for entry in entries if entry.name.casefold() == segment.casefold()), None)
        if match is None:
            return None
        current = match
    return current


def _sha1_of(path: pathlib.Path, offset: int | None, length: int | None) -> str | None:
    """Hex SHA-1 of the whole file, or of `length` bytes from `offset`; None if it is too short."""
    start = offset or 0
    size = path.stat().st_size
    # The engine defaults Length to fileStream.Length - Offset, so a too-long Offset leaves nothing.
    wanted = length if length is not None else size - start
    if wanted < 0:
        return None

    # SHA-1 only identifies a release here; it guards nothing.
    digest = hashlib.sha1(usedforsecurity=False)
    read_bytes = 0
    with path.open("rb") as handle:
        handle.seek(start)
        while chunk := handle.read(_CHUNK_SIZE):
            take = min(len(chunk), wanted - read_bytes)
            digest.update(chunk[:take])
            read_bytes += take
            if read_bytes == wanted:
                break

    # A file shorter than offset + length makes the engine's ReadBytes throw, so it never matches.
    return None if read_bytes < wanted else digest.hexdigest()


def write_manifest(
    path: pathlib.Path,
    mod_id: str,
    source_dir: pathlib.Path,
    content_dir: pathlib.Path,
    results: list[FileResult],
    *,
    release: str | None,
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
        "release": release,
        "files": files,
    }

    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(data, indent=2, sort_keys=True) + "\n"
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False, prefix=".", suffix=".part") as temp:
        partial = pathlib.Path(temp.name)
    try:
        partial.write_text(text, encoding="utf-8")
        partial.chmod(_default_file_mode())
        partial.replace(path)
    except BaseException:
        partial.unlink(missing_ok=True)
        raise


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point. Returns the process exit code."""
    args = _build_parser().parse_args(argv)
    mod_id = str(args.mod)
    mods_dir = _default_path(args.mods_dir, DEFAULT_MODS_DIR)
    manifest_path = _default_path(args.manifest, DEFAULT_MANIFEST).resolve()

    source_arg = args.source or os.environ.get("YR_ORIGINAL_DIR")
    source_dir = pathlib.Path(source_arg).expanduser().resolve() if source_arg else None

    try:
        if not is_plain_name(mod_id):
            # The id becomes a folder name under the content root and the mods folder.
            raise InstallError(f"--mod must be a plain mod id, not {mod_id!r}")
        content_dir = _content_dir(args.content_dir, mod_id, manifest_path, verify=bool(args.verify))
        spec = read_content_spec(mods_dir, mod_id)
        if not spec:
            raise InstallError(
                f"{mods_dir / mod_id} lists no content files; its ModContent is empty or unread"
            )
        if args.verify:
            return _verify_run(spec, mod_id, content_dir, manifest_path)
        return _install_run(
            spec,
            mod_id,
            mods_dir=mods_dir,
            source_dir=source_dir,
            content_dir=content_dir,
            manifest_path=manifest_path,
            dry_run=bool(args.dry_run),
        )
    except (ContentSpecError, InstallError, OSError) as error:
        print(f"install_content: {error}", file=sys.stderr)
        return EXIT_USAGE


def _content_dir(
    given: str | None, mod_id: str, manifest_path: pathlib.Path, *, verify: bool
) -> pathlib.Path:
    """--content-dir; without it, verify checks the folder the manifest recorded, install the default."""
    if given is not None:
        return pathlib.Path(given).expanduser().resolve()
    if verify:
        entry = load_manifest(manifest_path)["mods"].get(mod_id)
        recorded = entry.get("content_dir") if isinstance(entry, dict) else None
        if isinstance(recorded, str):
            return pathlib.Path(recorded)
    return (DEFAULT_CONTENT_ROOT / mod_id).resolve()


def _check_folders(source: pathlib.Path, content: pathlib.Path) -> None:
    """Refuse layouts where the copy could write into its source or into the repository."""
    if _is_inside(content, source):
        raise InstallError(f"The content folder {content} is or lies inside the source folder {source}")
    if _is_inside(source, content):
        raise InstallError(f"The source folder {source} lies inside the content folder {content}")

    repo = REPO_ROOT.resolve()
    if _is_inside(source, repo):
        # The game folder must never live in the repository.
        raise InstallError(f"The source folder {source} lies inside the repository at {repo}")
    # The allowance compares resolved paths as strings on purpose: a mismatch (letter case,
    # say) only refuses a layout, it can never let one through.
    ignored = any(content.is_relative_to(repo / name) for name in _REPO_IGNORED_FOLDERS)
    if _is_inside(content, repo) and not ignored:
        # Copied archives anywhere else in the checkout are one `git add` away from a commit.
        raise InstallError(
            f"The content folder {content} lies inside the repository; use a folder outside it "
            f"or under {'/ or '.join(_REPO_IGNORED_FOLDERS)}/"
        )


def _is_inside(inner: pathlib.Path, outer: pathlib.Path) -> bool:
    """Whether inner is outer or lies below it, comparing folders by identity.

    Paths can't be compared as strings: APFS ignores letter case by default and
    symlinks give one folder many names. The parts of inner that don't exist yet
    are skipped; outer must exist to contain anything.
    """
    if not outer.exists():
        return False
    return any(folder.exists() and folder.samefile(outer) for folder in (inner, *inner.parents))


def _found_status(file: ContentFile, match: pathlib.Path | None) -> Status:
    """The status of a located file when nothing is copied because a required one is absent."""
    if match is not None:
        return "found"
    return "missing" if file.required else "missing (optional)"


def _destination(content: pathlib.Path, name: str) -> pathlib.Path:
    """content/name, refusing a name whose folders lead out of content (e.g. through a symlink)."""
    destination = content / name
    if not destination.parent.resolve().is_relative_to(content):
        raise InstallError(f"The destination of {name} lies outside the content folder {content}")
    return destination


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


@functools.cache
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
    parser.add_argument(
        "--content-dir",
        help="OpenRA content folder for this mod (--verify defaults to the folder the manifest recorded)",
    )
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
    *,
    mods_dir: pathlib.Path,
    source_dir: pathlib.Path | None,
    content_dir: pathlib.Path,
    manifest_path: pathlib.Path,
    dry_run: bool,
) -> int:
    """Install mode: copy what is missing and record the manifest."""
    if source_dir is None:
        raise InstallError("No source folder; pass --source or set YR_ORIGINAL_DIR")
    if not source_dir.is_dir():
        raise InstallError(f"The source folder {source_dir} does not exist")

    if _is_inside(manifest_path.parent, source_dir):
        raise InstallError(f"The manifest {manifest_path} lies inside the source folder {source_dir}")
    load_manifest(manifest_path)  # a bad manifest must stop the run before anything is copied
    releases = read_releases(mods_dir, mod_id)
    release: Release | None = None
    if any(entry.id_files for entry in releases):
        release = identify_release(releases, source_dir)
        if release is None:
            keys = ", ".join(entry.key for entry in releases if entry.id_files)
            print(
                f"install_content: {source_dir} is not a release this mod knows (tried {keys})",
                file=sys.stderr,
            )
            return EXIT_MISMATCH
        if not release.actions or not COPY_ACTIONS.issuperset(release.actions):
            how = ", ".join(sorted(set(release.actions))) or "no actions this engine runs"
            print(
                f"install_content: {source_dir} is release {release.key} ({release.title}), which "
                f"installs with {how}; this tool only copies files",
                file=sys.stderr,
            )
            return EXIT_MISMATCH
        print(f"release: {release.key}")

    # A package that does not list this release is one the engine never offers it, so its Copy
    # entries count for nothing; a destination no spec file names has no sources to check.
    sources_of = {file.name: file.sources for file in spec}
    copies: Mapping[str, str] | None = None
    if release is not None:
        copies = {
            entry.destination: entry.source
            for entry in release.copies
            if release.key in sources_of.get(entry.destination, ())
        }

    results = install(spec, source_dir, content_dir, dry_run=dry_run, copies=copies)
    _report(results)
    if any(result.status == "missing" for result in results):
        print(
            "install_content: required files are missing from the source folder; nothing was copied",
            file=sys.stderr,
        )
        return EXIT_MISMATCH

    if not dry_run:
        write_manifest(
            manifest_path,
            mod_id,
            source_dir,
            content_dir,
            results,
            release=None if release is None else release.key,
        )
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
