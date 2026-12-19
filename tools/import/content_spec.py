"""Read which original game files a mod needs from its own content definitions.

See docs/design/install-content.md ("Where the file list comes from" and
"MiniYAML"). Standard library only.
"""

from __future__ import annotations

import pathlib
import re
from collections.abc import Iterator
from dataclasses import dataclass, field

SUPPORT_CONTENT_PREFIX = "^SupportDir|Content/"
_SPACES_PER_LEVEL = 4
# .NET's Trim set (char.IsWhiteSpace). Python's str.strip also takes \x1c-\x1f, which .NET keeps.
_DOTNET_WHITESPACE = (
    "\t\n\v\f\r \x85\xa0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a"
    "\u2028\u2029\u202f\u205f\u3000"
)
# The installer actions InstallFromSourceLogic runs: the Actions of these Install children.
_ACTION_GROUPS = ("BeforeInstall", "ContentPackage", "AfterInstall")
# The actions that only copy files: the engine's, and ours that names a file once it is whole (D-241).
COPY_ACTIONS = frozenset({"Copy", "CopyWhole"})


class ContentSpecError(ValueError):
    """The mod's content definitions are missing, malformed or unsafe."""


@dataclass
class YamlNode:
    """One MiniYAML line: its key, optional value, child nodes and 1-based line number."""

    key: str
    value: str | None
    line: int
    children: list[YamlNode] = field(default_factory=list)


@dataclass(frozen=True)
class ContentFile:
    """A file the mod expects in its content folder."""

    name: str
    package: str | None
    required: bool
    sources: tuple[str, ...] = ()  # release keys of the package naming this file; () if none names it


@dataclass(frozen=True)
class IdFile:
    """One IDFiles entry: a file of the release and the SHA-1 of (part of) it."""

    path: str  # as written in the YAML, relative to the release folder
    sha1: str  # lower-case hex
    offset: int | None  # from an `Offset` child, else None
    length: int | None  # from a `Length` child, else None


@dataclass(frozen=True)
class CopyEntry:
    """One file that a release installs by copying it."""

    destination: str  # name under ^SupportDir|Content/<mod>/
    source: str  # path inside the release folder: the action's folder joined with the entry's value


@dataclass(frozen=True)
class Release:
    """One install source from the installer files ModContent/Sources lists."""

    key: str  # the top-level key, e.g. "origin"
    title: str | None  # its value
    id_files: tuple[IdFile, ...]  # empty when it has no IDFiles
    actions: tuple[str, ...] = ()  # the install actions the engine would run, e.g. ("Copy", "Copy")
    copies: tuple[CopyEntry, ...] = ()  # what its COPY_ACTIONS install under Content/<mod>/


@dataclass(frozen=True)
class _Package:
    """One child of the content mod's ModContent/Packages (the engine's ModPackage)."""

    identifier: str | None
    test_files: tuple[str, ...]
    required: bool
    sources: tuple[str, ...]  # the release keys that can install this package


def parse_miniyaml(text: str, filename: str = "<text>") -> list[YamlNode]:
    """Parse MiniYAML text into its top-level nodes.

    A literal port of the engine's `MiniYaml.FromLines` called with
    `discardCommentsAndWhitespace = true`, so comments and whitespace-only lines
    carry no node, and bad indentation raises ContentSpecError naming file:line.
    Whitespace-only and comment-only lines still close deeper levels, as in the engine.
    """
    levels: list[list[YamlNode]] = [[]]
    for line_no, line in enumerate(_engine_lines(text), start=1):
        if not line:
            continue  # the engine skips empty lines before it looks at indentation
        level, key_start = _indentation(line)
        if len(levels) <= level:
            raise ContentSpecError(f"Bad indent in miniyaml at {filename}:{line_no}")
        del levels[level + 1 :]

        key, value = _key_and_value(line, key_start)
        if key:
            children: list[YamlNode] = []
            levels[level].append(YamlNode(key=key, value=value, line=line_no, children=children))
            levels.append(children)
    return levels[0]


def _engine_lines(text: str) -> list[str]:
    """Split text like the engine's ReadAllLinesAsMemory: a \r is dropped only before a \n."""
    lines = text.split("\n")
    return [line.removesuffix("\r") for line in lines[:-1]] + lines[-1:]


def _indentation(line: str) -> tuple[int, int]:
    """Return (level, index of the first non-indent character) for a non-empty line."""
    level = 0
    spaces = 0
    key_start = 0
    # The engine's loop also stops at a \r or \n; neither can be inside a line here except a
    # lone \r, which it treats as text, as does this loop.
    while key_start < len(line):
        char = line[key_start]
        if char == " ":
            spaces += 1
            if spaces >= _SPACES_PER_LEVEL:
                spaces = 0
                level += 1
        elif char == "\t":
            level += 1
        else:
            break
        key_start += 1
    return level, key_start


def _key_and_value(line: str, key_start: int) -> tuple[str, str | None]:
    """Split `<key>: <value>#<comment>` exactly as the engine does, dropping the comment."""
    key_length = len(line) - key_start
    value_start = -1
    value_length = 0
    for i, char in enumerate(line):
        if value_start < 0 and char == ":":
            value_start = i + 1
            key_length = i - key_start
            value_length = len(line) - i - 1
        if char == "#" and (i == 0 or line[i - 1] != "\\"):
            # The engine compares the absolute comment start with the indent-relative key
            # length; reproduced as-is so both parsers split odd lines the same way.
            if i + 1 <= key_length:
                key_length = i - key_start
            else:
                value_length = i - value_start
            break

    key = line[key_start : key_start + key_length].strip(_DOTNET_WHITESPACE) if key_length > 0 else ""
    value = (
        line[value_start : value_start + value_length].strip(_DOTNET_WHITESPACE) if value_start >= 0 else ""
    )
    return key, _unguard(value) or None


def _unguard(value: str) -> str:
    """Drop the backslashes that protect leading/trailing whitespace and unescape \\#."""
    if len(value) <= 1:
        return value
    leading = 1 if value[0] == "\\" and value[1] in " \t" else 0
    trailing = 1 if value[-1] == "\\" and value[-2] in " \t" else 0
    return value[leading : len(value) - trailing].replace("\\#", "#")


def read_content_spec(mods_dir: pathlib.Path, mod_id: str) -> list[ContentFile]:
    """Return the files mods_dir/<mod_id> needs in its content folder, sorted by name.

    Raises ContentSpecError if a mod.yaml or a listed installer file can't be read, if either
    has no ModContent (or one the engine would refuse), if the content installer mod names no
    other mod, or if a destination name is unsafe.
    """
    content = _content_mod(mods_dir, mod_id)
    content_yaml = content.path

    prefix = SUPPORT_CONTENT_PREFIX + mod_id + "/"
    packages = _packages_in(content.mod_content, content_yaml)
    required_by_identifier: dict[str, bool] = {}
    sources_by_identifier: dict[str, tuple[str, ...]] = {}
    for package in packages:
        if package.identifier is not None:
            required_by_identifier.setdefault(package.identifier, package.required)
            sources_by_identifier[package.identifier] = package.sources

    # TestFiles name the package first; installer ContentPackages only fill the gaps.
    found: dict[str, ContentFile] = {}
    for package in packages:
        for test_file in package.test_files:
            if test_file.startswith(prefix):  # anything else is some other mod's content
                _add(
                    found,
                    test_file.removeprefix(prefix),
                    package.identifier,
                    package.required,
                    content_yaml,
                    sources=package.sources,
                )

    for path in _installer_paths(content):
        nodes = _read_yaml(path)
        for name, package_name in _destinations_in(nodes, prefix, None, path):
            required = required_by_identifier.get(package_name, False) if package_name else False
            sources = sources_by_identifier.get(package_name, ()) if package_name else ()
            _add(found, name, package_name, required, path, sources=sources)

    return [found[name] for name in sorted(found)]


def read_releases(mods_dir: pathlib.Path, mod_id: str) -> list[Release]:
    """Every top-level node of every installer file, in file then line order.

    Raises ContentSpecError if an installer file can't be read or holds a malformed
    Sources reference, IDFiles entry, Offset or Length, a key the engine would merge,
    inherit or remove, or a copying action whose entries are unsafe or name no source.
    """
    content = _content_mod(mods_dir, mod_id)
    prefix = SUPPORT_CONTENT_PREFIX + mod_id + "/"
    releases: list[Release] = []
    seen: dict[str, pathlib.Path] = {}
    for path in _installer_paths(content):
        for node in _read_yaml(path):
            # MiniYaml.Load merges all installer files, so a key repeated anywhere would merge.
            _refuse_merge_key(node, seen, path, "the installer files")
            _refuse_merges(node.children, path, node.key)
            id_files_node = _find_node(node.children, "IDFiles")
            releases.append(
                Release(
                    key=node.key,
                    title=node.value,
                    id_files=_id_files(id_files_node, path) if id_files_node is not None else (),
                    actions=_release_actions(node),
                    copies=_release_copies(node, prefix, path),
                )
            )
    return releases


def _is_content_package(key: str) -> bool:
    """Whether an Install child with this key is a ContentPackage, as the engine matches it."""
    return key == "ContentPackage" or key.startswith("ContentPackage@")


def _action_key(key: str) -> str:
    """An action's key up to its first "@": the suffix InstallFromSourceLogic drops before lookup."""
    split = key.find("@")
    return key if split < 0 else key[:split]


def _action_nodes(release: YamlNode) -> Iterator[YamlNode]:
    """The action nodes InstallFromSourceLogic runs for this release, in install order."""
    install = _find_node(release.children, "Install")
    if install is None:
        return
    for group in _ACTION_GROUPS:
        for child in install.children:
            # ContentPackage children may carry an @suffix; the other two groups are exact keys.
            matched = child.key == group or (group == "ContentPackage" and _is_content_package(child.key))
            listed = _find_node(child.children, "Actions") if matched else None
            if listed is not None:
                yield from listed.children


def _release_actions(release: YamlNode) -> tuple[str, ...]:
    """The action keys InstallFromSourceLogic runs for this release, in install order."""
    return tuple(_action_key(node.key) for node in _action_nodes(release))


def _release_copies(release: YamlNode, prefix: str, path: pathlib.Path) -> tuple[CopyEntry, ...]:
    """What this release's COPY_ACTIONS install under ^SupportDir|Content/<mod>/."""
    copies: dict[str, CopyEntry] = {}
    for node in _action_nodes(release):
        if _action_key(node.key) not in COPY_ACTIONS:
            continue  # any other action installs nothing this tool can copy
        folder = node.value or ""
        for child in node.children:
            if not child.key.startswith(prefix):
                continue  # another mod's content, which CopySourceAction skips too
            destination = child.key.removeprefix(prefix)
            if child.value is None:
                raise ContentSpecError(
                    f"{path} line {child.line}: Copy of {destination!r} names no source file"
                )
            _check_name(destination, path)
            source = pathlib.PurePosixPath(folder, child.value).as_posix()
            if source.startswith("/") or ".." in re.split(r"[/\\]", source):
                raise ContentSpecError(
                    f"{path} line {child.line}: Copy source {source!r} leaves the release folder"
                )
            # The engine skips a target that already exists, so the first copy of one wins.
            copies.setdefault(destination, CopyEntry(destination=destination, source=source))
    return tuple(copies.values())


@dataclass(frozen=True)
class _ContentMod:
    """The content-installer mod's definitions, as the engine loads them for a game mod."""

    path: pathlib.Path  # its mod.yaml
    mod_content: YamlNode
    aliases: dict[str, pathlib.Path]  # package alias -> mod folder, from `$<mod id>: <alias>`
    not_mods: frozenset[str]  # aliases of mounted packages that are not mods


def _content_mod(mods_dir: pathlib.Path, mod_id: str) -> _ContentMod:
    """Follow the game mod's ContentInstallerMod to the mod.yaml that holds its ModContent.

    The engine's Manifest expands Include nodes and runs MiniYaml.Merge before it reads
    either file. Rather than port that, anything it would change is refused, so what this
    tool reads is exactly what the engine reads.
    """
    game_yaml = mods_dir / mod_id / "mod.yaml"
    file_system = _find_node(_read_manifest(game_yaml), "FileSystem")
    if file_system is None:
        raise ContentSpecError(f"{game_yaml} has no FileSystem section")
    if file_system.value != "ContentInstallerFileSystem":
        raise ContentSpecError(
            f"{game_yaml} line {file_system.line}: "
            f"FileSystem is {file_system.value}, not ContentInstallerFileSystem"
        )
    _refuse_merges(file_system.children, game_yaml, "FileSystem")
    installer = _find_node(file_system.children, "ContentInstallerMod")
    if installer is None or installer.value is None:
        raise ContentSpecError(
            f"{game_yaml} line {file_system.line}: FileSystem names no ContentInstallerMod"
        )
    if not is_plain_name(installer.value):
        raise ContentSpecError(
            f"{game_yaml} line {installer.line}: "
            f"ContentInstallerMod {installer.value!r} is not a plain mod id"
        )

    content_yaml = mods_dir / installer.value / "mod.yaml"
    nodes = _read_manifest(content_yaml)
    mod_content = _find_node(nodes, "ModContent")
    if mod_content is None:
        raise ContentSpecError(f"{content_yaml} has no ModContent section")
    _refuse_merges(mod_content.children, content_yaml, "ModContent")
    _check_installs_for(mod_content, mod_id, content_yaml)
    aliases, not_mods = _mounted_mods(nodes, mods_dir, content_yaml)
    return _ContentMod(content_yaml, mod_content, aliases, not_mods)


def _read_manifest(path: pathlib.Path) -> list[YamlNode]:
    """A mod.yaml's top-level nodes, refusing what Manifest's Include or Merge would change."""
    nodes = _read_yaml(path)
    include = _find_node(nodes, "Include")
    if include is not None:
        raise ContentSpecError(f"{path} line {include.line}: 'Include' is not supported by this tool")
    # Merge resolves Inherits, removals and repeated keys at the top level too.
    _refuse_merges(nodes, path, "mod.yaml")
    return nodes


def _check_installs_for(mod_content: YamlNode, mod_id: str, content_yaml: pathlib.Path) -> None:
    """Refuse a ModContent whose required Mod field is absent or names another mod."""
    mod = _find_node(mod_content.children, "Mod")
    if mod is None or mod.value is None:
        raise ContentSpecError(f"{content_yaml} line {mod_content.line}: ModContent names no Mod")
    if mod.value != mod_id:
        raise ContentSpecError(
            f"{content_yaml} line {mod.line}: "
            f"ModContent installs content for mod {mod.value!r}, not {mod_id!r}"
        )


def _mounted_mods(
    nodes: list[YamlNode], mods_dir: pathlib.Path, content_yaml: pathlib.Path
) -> tuple[dict[str, pathlib.Path], frozenset[str]]:
    """The content mod's FileSystem packages as (alias -> mod folder, aliases that aren't mods).

    FileSystem.Mount resolves a leading "$" to that mod's own folder; any other package
    (`^EngineDir|mods/common-content: content`, say) is outside what this tool can resolve.
    """
    aliases: dict[str, pathlib.Path] = {}
    not_mods: set[str] = set()
    file_system = _find_node(nodes, "FileSystem")
    packages = _find_node(file_system.children, "Packages") if file_system is not None else None
    for child in packages.children if packages is not None else []:
        if child.value is None:
            continue  # mounted without an alias, so no Sources reference can name it
        if not child.key.startswith("$"):
            not_mods.add(child.value)
        elif is_plain_name(child.key[1:]):
            aliases.setdefault(child.value, mods_dir / child.key[1:])
        else:
            raise ContentSpecError(
                f"{content_yaml} line {child.line}: package {child.key!r} is not a plain mod id"
            )
    return aliases, frozenset(not_mods)


def _refuse_merges(siblings: list[YamlNode], path: pathlib.Path, parent: str) -> None:
    """Refuse sibling keys MiniYaml.Merge would combine, inherit or remove."""
    seen: dict[str, pathlib.Path] = {}
    for node in siblings:
        _refuse_merge_key(node, seen, path, parent)


def _refuse_merge_key(node: YamlNode, seen: dict[str, pathlib.Path], path: pathlib.Path, parent: str) -> None:
    """Refuse node if its key repeats one in seen, inherits or removes; then record it."""
    _refuse_inherit_or_removal(node, path, parent)
    if node.key in seen:
        raise ContentSpecError(
            f"{path} line {node.line}: {node.key!r} is defined twice under {parent} "
            f"(first in {seen[node.key].name}); the engine would merge or refuse them"
        )
    seen[node.key] = path


def _refuse_inherit_or_removal(node: YamlNode, path: pathlib.Path, parent: str) -> None:
    """Refuse a key MiniYaml.Merge would inherit from another file or remove outright."""
    if node.key == "Inherits" or node.key.startswith(("Inherits@", "-")):
        raise ContentSpecError(
            f"{path} line {node.line}: {node.key!r} under {parent} needs MiniYaml.Merge, "
            "which this tool does not model"
        )


def _add(
    found: dict[str, ContentFile],
    name: str,
    package: str | None,
    required: bool,
    source: pathlib.Path,
    *,
    sources: tuple[str, ...],
) -> None:
    """Record name unless it is already known, refusing unsafe names and case-only twins."""
    _check_name(name, source)
    if name in found:
        return
    twin = next((other for other in found if other.casefold() == name.casefold()), None)
    if twin is not None:
        # One file on a case-insensitive disk (APFS by default), so one would overwrite the other.
        raise ContentSpecError(f"content file names {twin!r} and {name!r} in {source} differ only in case")
    found[name] = ContentFile(name=name, package=package, required=required, sources=sources)


def _read_yaml(path: pathlib.Path) -> list[YamlNode]:
    """Read and parse one YAML file, naming it in any error."""
    try:
        data = path.read_bytes()
    except OSError as error:
        raise ContentSpecError(f"Could not read {path}: {error}") from error
    # As the engine's StreamReader for UTF-8: drop the byte-order mark, replace bad bytes.
    # StreamReader also detects UTF-16/32 marks; such a file parses into keys nothing
    # matches here, so it fails closed ("no ModContent section").
    text = data.decode("utf-8", errors="replace").removeprefix("\ufeff")
    return parse_miniyaml(text, filename=str(path))


def _find_node(nodes: list[YamlNode], key: str) -> YamlNode | None:
    """Return the first node with this exact key."""
    for node in nodes:
        if node.key == key:
            return node
    return None


def _child_value(node: YamlNode, key: str) -> str | None:
    """The value of the first child with this exact key."""
    for child in node.children:
        if child.key == key:
            return child.value
    return None


def _string_list(node: YamlNode | None, source: pathlib.Path) -> tuple[str, ...]:
    """Split a list field like FieldLoader: drop empty parts, then trim; a blank part is an error.

    FieldLoader would keep a whitespace-only part as "", which names nothing the engine finds.
    """
    if node is None or node.value is None:
        return ()
    items: list[str] = []
    for part in (part for part in node.value.split(",") if part):
        item = part.strip(_DOTNET_WHITESPACE)
        if not item:
            raise ContentSpecError(f"{source} line {node.line}: {node.key} has a blank entry")
        items.append(item)
    return tuple(items)


def _packages_in(mod_content: YamlNode, mod_yaml: pathlib.Path) -> list[_Package]:
    """Every child of ModContent/Packages, as the engine's ModContent.LoadPackages reads it."""
    section = _find_node(mod_content.children, "Packages")
    if section is None:
        return []
    # The engine adds each package to a Dictionary and loads its fields through one, so a
    # repeated package or field stops the mod loading.
    _refuse_merges(section.children, mod_yaml, "Packages")
    packages: list[_Package] = []
    for child in section.children:
        _refuse_merges(child.children, mod_yaml, child.key)
        packages.append(
            _Package(
                identifier=_child_value(child, "Identifier"),
                test_files=_string_list(_find_node(child.children, "TestFiles"), mod_yaml),
                required=_parse_required(child, mod_yaml),
                sources=_string_list(_find_node(child.children, "Sources"), mod_yaml),
            )
        )
    return packages


def _parse_required(package: YamlNode, mod_yaml: pathlib.Path) -> bool:
    """Read Required like the engine's FieldLoader: absent is false, anything but true/false is an error."""
    node = _find_node(package.children, "Required")
    if node is None or node.value is None:
        return False
    value = node.value
    if value.lower() not in ("true", "false"):
        raise ContentSpecError(f"{mod_yaml} line {node.line}: Required must be true or false, not {value!r}")
    return value.lower() == "true"


def _installer_paths(content: _ContentMod) -> list[pathlib.Path]:
    """Resolve ModContent/Sources' child keys `<alias>|<path>` against the mods the content mod mounts."""
    section = _find_node(content.mod_content.children, "Sources")
    if section is None:
        return []
    paths: list[pathlib.Path] = []
    # Only child keys count, as in the engine's ModContent.LoadSources; a value lists nothing.
    for child in section.children:
        alias, separator, path = child.key.partition("|")
        relative = pathlib.PurePosixPath(path)
        if (
            not separator
            or not is_plain_name(alias)
            or not path
            or relative.is_absolute()
            or ".." in relative.parts
        ):
            raise ContentSpecError(
                f"Source reference {child.key!r} on line {child.line} is not <mod>|<path inside that mod>"
            )
        if alias in content.not_mods:
            raise ContentSpecError(
                f"Source reference {child.key!r} on line {child.line}: {alias!r} is not a mod package"
            )
        folder = content.aliases.get(alias)
        if folder is None:
            raise ContentSpecError(
                f"Source reference {child.key!r} on line {child.line}: "
                f"{alias!r} is not a package the content mod mounts"
            )
        resolved = folder / relative
        if not resolved.is_file():
            raise ContentSpecError(f"Installer file {resolved} does not exist")
        paths.append(resolved)
    return paths


def _destinations_in(
    nodes: list[YamlNode], prefix: str, package: str | None, source: pathlib.Path
) -> list[tuple[str, str | None]]:
    """Every node under this prefix as (name, nearest enclosing ContentPackage Name)."""
    found: list[tuple[str, str | None]] = []
    for node in nodes:
        if node.key.startswith(prefix):
            found.append((node.key.removeprefix(prefix), package))
        # A ContentPackage names only its own subtree, never the siblings after it. The engine
        # matches "ContentPackage" or anything starting with "ContentPackage@" (InstallFromSourceLogic).
        inner = package
        if _is_content_package(node.key):
            names = [child for child in node.children if child.key == "Name"]
            if len(names) > 1:
                # NodeWithKeyOrDefault throws on a repeated key, so the second one stops the load.
                raise ContentSpecError(
                    f"{source} line {names[1].line}: 'Name' is defined twice in a ContentPackage"
                )
            inner = (names[0].value if names else None) or package
        found.extend(_destinations_in(node.children, prefix, inner, source))
    return found


def _check_name(name: str, source: pathlib.Path) -> None:
    """Reject names that could escape the content folder or that mean something else on disk."""
    parts = name.split("/")
    if "\\" in name or any(part in ("", ".", "..") for part in parts):
        raise ContentSpecError(f"unsafe content file name {name!r} in {source}")


def is_plain_name(name: str) -> bool:
    """A single path segment: not empty, not . or .., no separators."""
    return name not in ("", ".", "..") and "/" not in name and "\\" not in name


def _id_files(node: YamlNode, source: pathlib.Path) -> tuple[IdFile, ...]:
    """The children of one IDFiles node as IdFiles, refusing malformed entries."""
    files: list[IdFile] = []
    for child in node.children:
        _check_id_path(child, source)
        sha1 = (child.value or "").lower()
        if not re.fullmatch(r"[0-9a-f]{40}", sha1):
            raise ContentSpecError(f"{source} line {child.line}: IDFiles entry {child.key!r} is no SHA-1")
        files.append(
            IdFile(
                path=child.key,
                sha1=sha1,
                offset=_number(child, "Offset", source),
                length=_number(child, "Length", source),
            )
        )
    return tuple(files)


def _number(node: YamlNode, key: str, source: pathlib.Path) -> int | None:
    """The value of node's first `key` child as a non-negative integer, or None without one."""
    child = _find_node(node.children, key)
    if child is None:
        return None
    # ASCII digits only: str.isdecimal would also take digits .NET's long.Parse refuses.
    if child.value is None or not re.fullmatch(r"[0-9]+", child.value):
        raise ContentSpecError(
            f"{source} line {child.line}: {key} must be a non-negative integer, not {child.value!r}"
        )
    return int(child.value)


def _check_id_path(node: YamlNode, source: pathlib.Path) -> None:
    """Refuse an IDFiles path that leaves the release folder.

    No `_check_name` here: installers written for Windows may separate folders with
    backslashes, which install_content treats as separators too.
    """
    name = node.key
    if name.startswith(("/", "\\")) or ".." in name.replace("\\", "/").split("/"):
        raise ContentSpecError(f"{source} line {node.line}: IDFiles path {name!r} leaves the release folder")
