"""Read which original game files a mod needs from its own content definitions.

See docs/design/install-content.md ("Where the file list comes from" and
"MiniYAML subset"). Standard library only.
"""

from __future__ import annotations

import pathlib
import re
from dataclasses import dataclass, field

SUPPORT_CONTENT_PREFIX = "^SupportDir|Content/"
_SPACES_PER_LEVEL = 4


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


@dataclass(frozen=True)
class IdFile:
    """One IDFiles entry: a file of the release and the SHA-1 of (part of) it."""

    path: str  # as written in the YAML, relative to the release folder
    sha1: str  # lower-case hex
    offset: int | None  # from an `Offset` child, else None
    length: int | None  # from a `Length` child, else None


@dataclass(frozen=True)
class Release:
    """One install source from the installer files ModContent/Sources lists."""

    key: str  # the top-level key, e.g. "origin"
    title: str | None  # its value
    id_files: tuple[IdFile, ...]  # empty when it has no IDFiles


@dataclass(frozen=True)
class _Package:
    """One child of mod.yaml's ModContent/Packages (the engine's ModPackage)."""

    identifier: str | None
    test_files: tuple[str, ...]
    required: bool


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

    key = line[key_start : key_start + key_length].strip() if key_length > 0 else ""
    value = line[value_start : value_start + value_length].strip() if value_start >= 0 else ""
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

    Raises ContentSpecError if mod.yaml or a listed installer file can't be read,
    if mod.yaml has no ModContent or one the engine would refuse, or if a
    destination name is unsafe.
    """
    mod_yaml, mod_content = _mod_content(mods_dir, mod_id)

    prefix = SUPPORT_CONTENT_PREFIX + mod_id + "/"
    packages = _packages_in(mod_content, mod_yaml)
    required_by_identifier: dict[str, bool] = {}
    for package in packages:
        if package.identifier is not None:
            required_by_identifier.setdefault(package.identifier, package.required)

    # TestFiles name the package first; installer ContentPackages only fill the gaps.
    found: dict[str, ContentFile] = {}
    for package in packages:
        for test_file in package.test_files:
            if test_file.startswith(prefix):  # anything else is some other mod's content
                _add(found, test_file.removeprefix(prefix), package.identifier, package.required, mod_yaml)

    for path in _installer_paths(mod_content, mods_dir):
        for name, package_name in _destinations_in(_read_yaml(path), prefix, None):
            required = required_by_identifier.get(package_name, False) if package_name else False
            _add(found, name, package_name, required, path)

    return [found[name] for name in sorted(found)]


def read_releases(mods_dir: pathlib.Path, mod_id: str) -> list[Release]:
    """Every top-level node of every installer file, in file then line order.

    Raises ContentSpecError if an installer file can't be read or holds a malformed
    Sources reference, IDFiles entry, Offset or Length.
    """
    _, mod_content = _mod_content(mods_dir, mod_id)
    releases: list[Release] = []
    for path in _installer_paths(mod_content, mods_dir):
        for node in _read_yaml(path):
            # The engine reads source.IDFiles as one ModSource field, so only the first counts.
            id_files_node = _find_node(node.children, "IDFiles")
            releases.append(
                Release(
                    key=node.key,
                    title=node.value,
                    id_files=_id_files(id_files_node, path) if id_files_node is not None else (),
                )
            )
    return releases


def _mod_content(mods_dir: pathlib.Path, mod_id: str) -> tuple[pathlib.Path, YamlNode]:
    """The path of mods_dir/<mod_id>/mod.yaml and its ModContent node."""
    mod_yaml = mods_dir / mod_id / "mod.yaml"
    mod_content = _find_node(_read_yaml(mod_yaml), "ModContent")
    if mod_content is None:
        raise ContentSpecError(f"{mod_yaml} has no ModContent section")
    return mod_yaml, mod_content


def _add(
    found: dict[str, ContentFile], name: str, package: str | None, required: bool, source: pathlib.Path
) -> None:
    """Record name unless it is already known, refusing unsafe names and case-only twins."""
    _check_name(name, source)
    if name in found:
        return
    twin = next((other for other in found if other.casefold() == name.casefold()), None)
    if twin is not None:
        # One file on a case-insensitive disk (APFS by default), so one would overwrite the other.
        raise ContentSpecError(f"content file names {twin!r} and {name!r} in {source} differ only in case")
    found[name] = ContentFile(name=name, package=package, required=required)


def _read_yaml(path: pathlib.Path) -> list[YamlNode]:
    """Read and parse one YAML file, naming it in any error."""
    try:
        # utf-8-sig: the engine's StreamReader drops a byte-order mark too.
        text = path.read_text(encoding="utf-8-sig")
    except OSError as error:
        raise ContentSpecError(f"Could not read {path}: {error}") from error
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


def _test_file_names(value: str | None) -> tuple[str, ...]:
    """Split a TestFiles value on commas, dropping empty parts."""
    if value is None:
        return ()
    return tuple(part.strip() for part in value.split(",") if part.strip())


def _packages_in(mod_content: YamlNode, mod_yaml: pathlib.Path) -> list[_Package]:
    """Every child of the first ModContent/Packages, as the engine's ModContent.LoadPackages reads it."""
    section = _find_node(mod_content.children, "Packages")
    if section is None:
        return []
    packages: list[_Package] = []
    seen: set[str] = set()
    for child in section.children:
        if child.key in seen:
            # The engine adds each key to a Dictionary, so a repeated key stops the mod loading.
            raise ContentSpecError(f"{mod_yaml} line {child.line}: package {child.key!r} is defined twice")
        seen.add(child.key)
        packages.append(
            _Package(
                identifier=_child_value(child, "Identifier"),
                test_files=_test_file_names(_child_value(child, "TestFiles")),
                required=_parse_required(child, mod_yaml),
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


def _installer_paths(mod_content: YamlNode, mods_dir: pathlib.Path) -> list[pathlib.Path]:
    """Resolve the first ModContent/Sources' child keys `<mod>|<path>` against mods_dir."""
    section = _find_node(mod_content.children, "Sources")
    if section is None:
        return []
    paths: list[pathlib.Path] = []
    # Only child keys count, as in the engine's ModContent.LoadSources; a value lists nothing.
    for child in section.children:
        mod, separator, path = child.key.partition("|")
        relative = pathlib.PurePosixPath(path)
        if (
            not separator
            or not _is_plain_name(mod)
            or not path
            or relative.is_absolute()
            or ".." in relative.parts
        ):
            raise ContentSpecError(
                f"Source reference {child.key!r} on line {child.line} is not <mod>|<path inside that mod>"
            )
        resolved = mods_dir / mod / relative
        if not resolved.is_file():
            raise ContentSpecError(f"Installer file {resolved} does not exist")
        paths.append(resolved)
    return paths


def _destinations_in(nodes: list[YamlNode], prefix: str, package: str | None) -> list[tuple[str, str | None]]:
    """Every node under this prefix as (name, nearest enclosing ContentPackage Name)."""
    found: list[tuple[str, str | None]] = []
    for node in nodes:
        if node.key.startswith(prefix):
            found.append((node.key.removeprefix(prefix), package))
        # A ContentPackage names only its own subtree, never the siblings after it. The engine
        # matches the exact key (InstallFromSourceLogic), so ContentPackage@x names nothing.
        inner = package
        if node.key == "ContentPackage":
            inner = _child_value(node, "Name") or package
        found.extend(_destinations_in(node.children, prefix, inner))
    return found


def _check_name(name: str, source: pathlib.Path) -> None:
    """Reject names that could escape the content folder or that mean something else on disk."""
    parts = name.split("/")
    if "\\" in name or any(part in ("", ".", "..") for part in parts):
        raise ContentSpecError(f"unsafe content file name {name!r} in {source}")


def _is_plain_name(name: str) -> bool:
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
