"""Read which original game files a mod needs from its own content definitions.

See docs/design/install-content.md ("Where the file list comes from" and
"MiniYAML subset"). Standard library only.
"""

from __future__ import annotations

import pathlib
from dataclasses import dataclass, field

SUPPORT_CONTENT_PREFIX = "^SupportDir|Content/"
_SPACES_PER_LEVEL = 4


class ContentSpecError(ValueError):
    """The mod's content definitions are missing, malformed or unsafe."""


@dataclass(frozen=True)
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
class _Package:
    """One `ContentPackage` child of mod.yaml's ModContent/Packages."""

    identifier: str
    test_files: tuple[str, ...]
    required: bool


def parse_miniyaml(text: str, filename: str = "<text>") -> list[YamlNode]:
    """Parse MiniYAML text into its top-level nodes.

    Raises ContentSpecError naming the file and line on bad indentation.
    """
    roots: list[YamlNode] = []
    stack: list[tuple[int, YamlNode]] = []
    for number, raw in enumerate(text.split("\n"), start=1):
        line = raw.removesuffix("\r")  # CRLF files parse exactly like LF ones
        level = _indent_level(line)
        key, value = _split_key_value(line.lstrip())
        if not key:
            continue  # blank and comment-only lines carry no node

        node = YamlNode(key=key, value=value, line=number)
        while stack and stack[-1][0] >= level:
            stack.pop()
        if level > len(stack):
            raise ContentSpecError(f"Bad indent in miniyaml at {filename}:{number}")
        if stack:
            stack[-1][1].children.append(node)
        else:
            roots.append(node)
        stack.append((level, node))
    return roots


def read_content_spec(mods_dir: pathlib.Path, mod_id: str) -> list[ContentFile]:
    """Return the files mods_dir/<mod_id> needs in its content folder, sorted by name.

    Raises ContentSpecError if mod.yaml or a listed installer file can't be read,
    if mod.yaml has no ModContent, or if a destination name is unsafe.
    """
    mod_yaml = mods_dir / mod_id / "mod.yaml"
    nodes = _read_yaml(mod_yaml)
    mod_content = _find_node(nodes, "ModContent")
    if mod_content is None:
        raise ContentSpecError(f"{mod_yaml} has no ModContent section")

    prefix = SUPPORT_CONTENT_PREFIX + mod_id + "/"
    packages = _packages_in(mod_content)
    by_identifier: dict[str, _Package] = {}
    for package in packages:
        by_identifier.setdefault(package.identifier, package)

    # TestFiles name the package first; installer ContentPackages only fill the gaps.
    names: dict[str, str | None] = {}
    for package in packages:
        for test_file in package.test_files:
            if not test_file.startswith(prefix):
                continue  # some other mod's content folder
            name = test_file.removeprefix(prefix)
            _check_name(name, mod_yaml)
            names.setdefault(name, package.identifier)

    for path in _installer_paths(mod_content, mods_dir):
        for name, package_name in _destinations_in(_read_yaml(path), prefix, None):
            _check_name(name, path)
            names.setdefault(name, package_name)

    return [
        ContentFile(name=name, package=package, required=_is_required(by_identifier, package))
        for name, package in sorted(names.items())
    ]


def _indent_level(line: str) -> int:
    """Count indentation levels: one per tab and one per four spaces."""
    level = 0
    spaces = 0
    for char in line:
        if char == "\t":
            level += 1
        elif char == " ":
            spaces += 1
            if spaces == _SPACES_PER_LEVEL:
                level += 1
                spaces = 0
        else:
            break
    return level


def _unescaped_hash(line: str) -> int | None:
    """Index of the first `#` not preceded by a backslash, if there is one."""
    for index, char in enumerate(line):
        if char == "#" and (index == 0 or line[index - 1] != "\\"):
            return index
    return None


def _split_key_value(line: str) -> tuple[str, str | None]:
    """Split a content line at the first `:`; an unescaped `#` starts a comment."""
    colon = line.find(":")
    comment = _unescaped_hash(line)
    if colon == -1 or (comment is not None and comment < colon):
        # No value: the key ends at the comment, or there is no comment at all.
        return line[: comment if comment is not None else len(line)].strip(), None

    end = comment if comment is not None else len(line)
    value = line[colon + 1 : end].strip()
    return line[:colon].strip(), value.replace("\\#", "#") or None


def _read_yaml(path: pathlib.Path) -> list[YamlNode]:
    """Read and parse one YAML file, naming it in any error."""
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as error:
        raise ContentSpecError(f"Could not read {path}: {error}") from error
    return parse_miniyaml(text, filename=str(path))


def _find_node(nodes: list[YamlNode], key: str) -> YamlNode | None:
    """Return the first node with this exact key."""
    for node in nodes:
        if node.key == key:
            return node
    return None


def _children_named(node: YamlNode, key: str) -> list[YamlNode]:
    """The children of `node` with this exact key."""
    return [child for child in node.children if child.key == key]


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


def _packages_in(mod_content: YamlNode) -> list[_Package]:
    """Every ContentPackage under ModContent/Packages that names an identifier."""
    packages: list[_Package] = []
    for section in _children_named(mod_content, "Packages"):
        for child in section.children:
            if not _is_content_package(child):
                continue
            identifier = _child_value(child, "Identifier")
            if not identifier:
                continue
            required = (_child_value(child, "Required") or "").lower() == "true"
            packages.append(
                _Package(
                    identifier=identifier,
                    test_files=_test_file_names(_child_value(child, "TestFiles")),
                    required=required,
                )
            )
    return packages


def _installer_paths(mod_content: YamlNode, mods_dir: pathlib.Path) -> list[pathlib.Path]:
    """Resolve ModContent/Sources child keys `<mod>|<path>` against mods_dir."""
    paths: list[pathlib.Path] = []
    for section in _children_named(mod_content, "Sources"):
        # Only child keys count, as in the engine's ModContent.LoadSources; a value lists nothing.
        for child in section.children:
            mod, separator, path = child.key.partition("|")
            if not separator or not mod or not path:
                raise ContentSpecError(
                    f"Source reference {child.key!r} on line {child.line} is not <mod>|<path>"
                )
            resolved = mods_dir / mod / path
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
        # A ContentPackage names only its own subtree, never the siblings after it.
        inner = package
        if _is_content_package(node):
            inner = _child_value(node, "Name") or package
        found.extend(_destinations_in(node.children, prefix, inner))
    return found


def _is_content_package(node: YamlNode) -> bool:
    """`ContentPackage`, or `ContentPackage@<id>` as mod.yaml spells it."""
    return node.key == "ContentPackage" or node.key.startswith("ContentPackage@")


def _check_name(name: str, source: pathlib.Path) -> None:
    """Reject names that could escape the content folder."""
    if not name or name.startswith("/") or any(part == ".." for part in name.split("/")):
        raise ContentSpecError(f"unsafe content file name {name!r} in {source}")


def _is_required(packages: dict[str, _Package], package: str | None) -> bool:
    """Required comes from the mod.yaml package with this identifier, if there is one."""
    found = packages.get(package) if package is not None else None
    return found is not None and found.required
