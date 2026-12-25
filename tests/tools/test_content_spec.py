"""Tests for tools/import/content_spec.py against mod folders built in tmp_path."""

from __future__ import annotations

import pathlib
import re
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))

import content_spec

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
MOD_ID = "ra2"


def _write(path: pathlib.Path, text: str) -> None:
    """Write a file under tmp_path, creating its parent folders."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


CONTENT_MOD_ID = "ra2-content"

# The game mod as the release-20250330 engine lays it out: content comes from the content mod.
GAME_MOD_YAML = f"FileSystem: ContentInstallerFileSystem\n\tContentInstallerMod: {CONTENT_MOD_ID}\n"

# Appended to every content mod.yaml so `ra2|...` source references resolve to mods/ra2/.
CONTENT_FILE_SYSTEM = f"FileSystem: DefaultFileSystem\n\tPackages:\n\t\t${MOD_ID}: {MOD_ID}\n"


def _mods_dir(
    tmp_path: pathlib.Path,
    mod_yaml: str | None,
    installers: dict[str, str] | None = None,
) -> pathlib.Path:
    """Write the game mod, its content mod with mod_yaml (None omits it) and installer files.

    The content mod's file-system block goes after mod_yaml, so line numbers in mod_yaml hold.
    """
    root = tmp_path / "mods"
    _write(root / MOD_ID / "mod.yaml", GAME_MOD_YAML)
    if mod_yaml is not None:
        separator = "" if not mod_yaml or mod_yaml.endswith("\n") else "\n"
        _write(root / CONTENT_MOD_ID / "mod.yaml", mod_yaml + separator + CONTENT_FILE_SYSTEM)
    for name, text in (installers or {}).items():
        _write(root / MOD_ID / name, text)
    return root


def test_support_content_prefix_constant() -> None:
    assert content_spec.SUPPORT_CONTENT_PREFIX == "^SupportDir|Content/"


# --- parse_miniyaml ---------------------------------------------------------


def test_tabs_build_the_tree_with_one_based_lines() -> None:
    nodes = content_spec.parse_miniyaml("Root:\n\tAlpha: one\n\tBeta\n")

    assert len(nodes) == 1
    root = nodes[0]
    assert (root.key, root.value, root.line) == ("Root", None, 1)
    assert [(c.key, c.value, c.line) for c in root.children] == [
        ("Alpha", "one", 2),
        ("Beta", None, 3),
    ]


def test_four_spaces_are_one_level_and_mix_with_tabs() -> None:
    nodes = content_spec.parse_miniyaml("Root:\n\tTabbed\n    Spaced\n")

    assert len(nodes) == 1
    assert [c.key for c in nodes[0].children] == ["Tabbed", "Spaced"]


def test_comments_and_blank_lines_produce_no_nodes() -> None:
    text = (
        "# a whole-line comment\n"
        "\n"
        "Root:\t# trailing on a key-only line\n"
        "\tKey: value # trailing comment\n"
        "\tEscaped: a\\#b\n"
        "\n"
        "\tOther: 2\n"
    )

    nodes = content_spec.parse_miniyaml(text)
    assert len(nodes) == 1
    root = nodes[0]
    assert (root.key, root.value) == ("Root", None)
    assert [(c.key, c.value) for c in root.children] == [
        ("Key", "value"),
        ("Escaped", "a#b"),
        ("Other", "2"),
    ]
    assert [c.line for c in root.children] == [4, 5, 7]


def test_key_and_value_split_at_the_first_colon() -> None:
    text = (
        "Root:\n\t^SupportDir|Content/ra2/a.mix :  Red Alert 2\\RA2\\a.mix \n\tMore: first:second\n\tBare:\n"
    )

    nodes = content_spec.parse_miniyaml(text)
    assert [(c.key, c.value) for c in nodes[0].children] == [
        ("^SupportDir|Content/ra2/a.mix", "Red Alert 2\\RA2\\a.mix"),
        ("More", "first:second"),
        ("Bare", None),
    ]


def test_crlf_line_endings_parse_like_lf() -> None:
    lf = "Root:\n\tKey: value\n\tOther\n"
    crlf = lf.replace("\n", "\r\n")

    assert content_spec.parse_miniyaml(crlf) == content_spec.parse_miniyaml(lf)
    nodes = content_spec.parse_miniyaml(crlf)
    assert [(c.key, c.value) for c in nodes[0].children] == [("Key", "value"), ("Other", None)]


def test_two_levels_deeper_is_a_bad_indent_error() -> None:
    text = "Root:\n\tAlpha\n\t\tBeta\n\t\t\t\tGamma\n"

    # The message names the file and the 1-based line, in either order.
    with pytest.raises(content_spec.ContentSpecError, match=r"(deep\.yaml.*\b4\b|\b4\b.*deep\.yaml)"):
        content_spec.parse_miniyaml(text, filename="deep.yaml")


@pytest.mark.parametrize(
    ("text", "line"),
    [
        # A comment or whitespace-only line still sets the indent level and closes deeper levels.
        ("A:\n\tB: 1\n# c\n\tC: 2", 4),
        ("A:\n\tB:\n\t# c\n\t\tC: 2", 4),
        ("A:\n\t\t\t\n\tB: 1", 2),
    ],
)
def test_lines_without_a_key_still_count_for_indentation(text: str, line: int) -> None:
    with pytest.raises(content_spec.ContentSpecError, match=rf"^Bad indent in miniyaml at f\.yaml:{line}$"):
        content_spec.parse_miniyaml(text, filename="f.yaml")


@pytest.mark.parametrize(
    ("value", "parsed"),
    [
        ("\\ padded \\", " padded "),
        ("\\ lead", " lead"),
        ("trail \\", "trail "),
        ("a\\b", "a\\b"),
        ("a\\#b", "a#b"),
        ("\\", "\\"),
    ],
)
def test_value_guards_and_escapes(value: str, parsed: str) -> None:
    (node,) = content_spec.parse_miniyaml(f"A: {value}")
    assert node.value == parsed


def test_comment_ends_the_value_unless_escaped() -> None:
    (node,) = content_spec.parse_miniyaml("A:\n\tKey: a\\#b # c")
    assert node.children[0].value == "a#b"


def test_comment_before_the_colon_ends_the_key() -> None:
    assert [(n.key, n.value) for n in content_spec.parse_miniyaml("A # c: d\nB:# c")] == [
        ("A", None),
        ("B", None),
    ]


@pytest.mark.parametrize("text", ["", "\n\n", "# only\n", " \n   \n"])
def test_text_without_keys_has_no_nodes(text: str) -> None:
    assert content_spec.parse_miniyaml(text) == []


def test_byte_order_mark_is_ignored(tmp_path: pathlib.Path) -> None:
    _mods_dir(tmp_path, None)
    mod_yaml = tmp_path / "mods" / CONTENT_MOD_ID / "mod.yaml"
    mod_yaml.parent.mkdir(parents=True)
    mod_yaml.write_bytes("\ufeffModContent:\n\tMod: ra2\n".encode())
    assert content_spec.read_content_spec(tmp_path / "mods", MOD_ID) == []


def test_test_files_are_trimmed_like_fieldloader(tmp_path: pathlib.Path) -> None:
    """FieldLoader splits on commas, drops empty parts, then trims with .NET's whitespace set."""
    mod_yaml = (
        "ModContent:\n\tMod: ra2\n\tPackages:\n\t\tbase:\n"
        "\t\t\tTestFiles: ^SupportDir|Content/ra2/a.mix\x1c, ^SupportDir|Content/ra2/b.mix\u3000\n"
    )
    names = [f.name for f in content_spec.read_content_spec(_mods_dir(tmp_path, mod_yaml), MOD_ID)]
    assert names == ["a.mix\x1c", "b.mix"]


def test_a_blank_test_file_entry_is_an_error(tmp_path: pathlib.Path) -> None:
    """FieldLoader keeps a whitespace-only entry as "", a path the engine can never find."""
    mod_yaml = (
        "ModContent:\n\tMod: ra2\n\tPackages:\n\t\tbase:\n"
        "\t\t\tTestFiles: ^SupportDir|Content/ra2/a.mix, \u3000 ,\n"
    )
    with pytest.raises(content_spec.ContentSpecError, match=r"line 5: TestFiles has a blank entry"):
        content_spec.read_content_spec(_mods_dir(tmp_path, mod_yaml), MOD_ID)


def test_undecodable_bytes_are_replaced_like_the_engine(tmp_path: pathlib.Path) -> None:
    """StreamReader substitutes invalid UTF-8 instead of failing, so the tool must not crash."""
    _mods_dir(tmp_path, None)
    mod_yaml = tmp_path / "mods" / CONTENT_MOD_ID / "mod.yaml"
    mod_yaml.parent.mkdir(parents=True)
    mod_yaml.write_bytes(b"# caf\xe9\nModContent:\n\tMod: ra2\n")
    assert content_spec.read_content_spec(tmp_path / "mods", MOD_ID) == []


@pytest.mark.parametrize("char", ["\x1c", "\x1d", "\x1e", "\x1f"])
def test_separator_controls_are_not_whitespace_like_dotnet(char: str) -> None:
    """Python's str.strip removes these; .NET's Trim keeps them."""
    (node,) = content_spec.parse_miniyaml(f"A{char}: b{char}")
    assert (node.key, node.value) == (f"A{char}", f"b{char}")


def test_every_engine_and_mod_yaml_file_parses() -> None:
    """The port must accept everything the engine itself loads (MiniYAML lives in .yaml files)."""
    files = sorted((REPO_ROOT / "mods").rglob("*.yaml")) + sorted(
        (REPO_ROOT / "engine" / "mods").rglob("*.yaml")
    )
    if not files:
        pytest.skip("no engine checkout")
    for path in files:
        content_spec.parse_miniyaml(path.read_text(encoding="utf-8-sig"), filename=str(path))


def test_dedenting_several_levels_attaches_to_the_right_parent() -> None:
    text = "A:\n\tB:\n\t\tC:\n\t\t\tD\n\tF\n\tG:\n\t\tH\n"

    nodes = content_spec.parse_miniyaml(text)
    assert [c.key for c in nodes] == ["A"]
    root = nodes[0]
    b, f, g = root.children
    assert [c.key for c in root.children] == ["B", "F", "G"]
    assert [c.key for c in b.children] == ["C"]
    assert [c.key for c in b.children[0].children] == ["D"]
    assert f.children == []
    assert [c.key for c in g.children] == ["H"]


# --- read_content_spec -------------------------------------------------------


def test_ra2_like_definitions(tmp_path: pathlib.Path) -> None:
    mod_yaml = (
        "ModContent:\n\tMod: ra2\n"
        "\tSources:\n"
        "\t\tra2|installer/origin.yaml\n"
        "\t\tra2|installer/music.yaml\n"
        "\tPackages:\n"
        "\t\tContentPackage@base:\n"
        "\t\t\tIdentifier: base\n"
        "\t\t\tTestFiles: ^SupportDir|Content/ra2/language.mix,"
        "^SupportDir|Content/ra2/ra2.mix\n"
        "\t\t\tRequired: true\n"
        "\t\tContentPackage@music:\n"
        "\t\t\tIdentifier: music\n"
        "\t\t\tTestFiles: ^SupportDir|Content/ra2/theme.mix\n"
    )
    origin = (
        "Install:\n"
        "\tContentPackage:\n"
        "\t\tName: base\n"
        "\t\tActions:\n"
        "\t\t\tCopy: .\n"
        "\t\t\t\t^SupportDir|Content/ra2/language.mix : Red Alert 2\\language.mix\n"
        "\t\t\t\t^SupportDir|Content/ra2/ra2.mix : Red Alert 2\\ra2.mix\n"
    )
    music = (
        "Install:\n"
        "\textract-iscab:\n"
        "\t\tName: iscab\n"
        "\t\tActions:\n"
        "\t\t\tExtract:\n"
        "\t\t\t\t^SupportDir|Content/ra2/theme.mix : Themes\\mix.dat\n"
    )
    mods = _mods_dir(tmp_path, mod_yaml, {"installer/origin.yaml": origin, "installer/music.yaml": music})

    assert content_spec.read_content_spec(mods, MOD_ID) == [
        content_spec.ContentFile("language.mix", "base", True),
        content_spec.ContentFile("ra2.mix", "base", True),
        content_spec.ContentFile("theme.mix", "music", False),
    ]


def test_installer_only_package_name_is_used(tmp_path: pathlib.Path) -> None:
    mod_yaml = (
        "ModContent:\n\tMod: ra2\n"
        "\tSources:\n"
        "\t\tra2|installer/origin.yaml\n"
        "\tPackages:\n"
        "\t\tContentPackage@base:\n"
        "\t\t\tIdentifier: base\n"
        "\t\t\tTestFiles: ^SupportDir|Content/ra2/language.mix\n"
        "\t\t\tRequired: true\n"
    )
    origin = (
        "Install:\n"
        "\tContentPackage:\n"
        "\t\tName: bonus\n"
        "\t\tActions:\n"
        "\t\t\tCopy: .\n"
        "\t\t\t\t^SupportDir|Content/ra2/language.mix : Red Alert 2\\language.mix\n"
        "\t\t\t\t^SupportDir|Content/ra2/extra.mix : Red Alert 2\\extra.mix\n"
    )
    mods = _mods_dir(tmp_path, mod_yaml, {"installer/origin.yaml": origin})

    assert content_spec.read_content_spec(mods, MOD_ID) == [
        content_spec.ContentFile("extra.mix", "bonus", False),
        content_spec.ContentFile("language.mix", "base", True),
    ]


def test_destination_outside_any_package_has_no_package(tmp_path: pathlib.Path) -> None:
    mod_yaml = (
        "ModContent:\n\tMod: ra2\n"
        "\tSources:\n"
        "\t\tra2|installer/origin.yaml\n"
        "\tPackages:\n"
        "\t\tContentPackage@base:\n"
        "\t\t\tIdentifier: base\n"
        "\t\t\tTestFiles: ^SupportDir|Content/ra2/language.mix\n"
        "\t\t\tRequired: true\n"
    )
    origin = (
        "Install:\n"
        "\tCopy: .\n"
        "\t\t^SupportDir|Content/ra2/language.mix : Red Alert 2\\language.mix\n"
        "\t\t^SupportDir|Content/ra2/loose.mix : Red Alert 2\\loose.mix\n"
    )
    mods = _mods_dir(tmp_path, mod_yaml, {"installer/origin.yaml": origin})

    assert content_spec.read_content_spec(mods, MOD_ID) == [
        content_spec.ContentFile("language.mix", "base", True),
        content_spec.ContentFile("loose.mix", None, False),
    ]


def test_package_name_covers_only_its_own_subtree(tmp_path: pathlib.Path) -> None:
    """A ContentPackage's Name must not leak to the sibling actions that follow it."""
    mod_yaml = "ModContent:\n\tMod: ra2\n\tSources:\n\t\tra2|installer/origin.yaml\n"
    origin = (
        "Install:\n"
        "\tContentPackage:\n"
        "\t\tName: music\n"
        "\t\tActions:\n"
        "\t\t\tCopy: .\n"
        "\t\t\t\t^SupportDir|Content/ra2/theme.mix: theme.mix\n"
        "\tCopy: .\n"
        "\t\t^SupportDir|Content/ra2/loose.mix: loose.mix\n"
    )
    mods = _mods_dir(tmp_path, mod_yaml, {"installer/origin.yaml": origin})

    assert content_spec.read_content_spec(mods, MOD_ID) == [
        content_spec.ContentFile("loose.mix", None, False),
        content_spec.ContentFile("theme.mix", "music", False),
    ]


def test_every_packages_child_is_a_package_like_the_engine(tmp_path: pathlib.Path) -> None:
    """ModContent.LoadPackages loads every child whatever its key, with or without an Identifier."""
    mod_yaml = (
        "ModContent:\n\tMod: ra2\n"
        "\tPackages:\n"
        "\t\tNotAPackage:\n"
        "\t\t\tIdentifier: bogus\n"
        "\t\t\tTestFiles: ^SupportDir|Content/ra2/bogus.mix\n"
        "\t\tContentPackage@anonymous:\n"
        "\t\t\tTestFiles: ^SupportDir|Content/ra2/anonymous.mix\n"
        "\t\tContentPackage@empty:\n"
        "\t\t\tIdentifier: empty\n"
        "\t\tContentPackage@base:\n"
        "\t\t\tIdentifier: base\n"
        "\t\t\tTestFiles: ^SupportDir|Content/other/x.mix,,^SupportDir|Content/ra2/a.mix,\n"
        "\t\t\tRequired: true\n"
    )
    mods = _mods_dir(tmp_path, mod_yaml)

    assert content_spec.read_content_spec(mods, MOD_ID) == [
        content_spec.ContentFile("a.mix", "base", True),
        content_spec.ContentFile("anonymous.mix", None, False),
        content_spec.ContentFile("bogus.mix", "bogus", False),
    ]


@pytest.mark.parametrize(
    ("mod_yaml", "line", "what"),
    [
        # Manifest expands Include and MiniYaml.Merge combines repeated sections before
        # ModContent is read; the tool refuses what it would otherwise read differently.
        ("Include: content.yaml\nModContent:\n\tMod: ra2\n", 1, "Include"),
        ("ModContent:\n\tMod: ra2\n\tPackages:\nModContent:\n\tMod: ra2\n\tSources:\n", 4, "ModContent"),
        ("ModContent:\n\tMod: ra2\n\tPackages:\n\tPackages:\n", 4, "Packages"),
        ("ModContent:\n\tMod: ra2\n\tSources:\n\tSources:\n", 4, "Sources"),
        ("ModContent:\n\tMod: ra2\n\tInherits: ^Base\n", 3, "Inherits"),
        ("ModContent:\n\tMod: ra2\n\tInherits@x: ^Base\n", 3, "Inherits@x"),
        ("ModContent:\n\tMod: ra2\n\t-Packages:\n", 3, "-Packages"),
        # The top level of mod.yaml goes through ResolveInherits too.
        ("ModContent:\n\tMod: ra2\n\tPackages:\n-ModContent:\n", 4, "-ModContent"),
        ("^B:\n\tModContent:\nModContent:\n\tMod: ra2\nInherits@a: ^B\n", 5, "Inherits@a"),
        ("Inherits: ^B\nModContent:\n\tMod: ra2\n", 1, "Inherits"),
    ],
)
def test_what_the_engine_would_merge_is_refused(
    tmp_path: pathlib.Path, mod_yaml: str, line: int, what: str
) -> None:
    mods = _mods_dir(tmp_path, mod_yaml)
    with pytest.raises(content_spec.ContentSpecError, match=rf"line {line}: {re.escape(repr(what))}"):
        content_spec.read_content_spec(mods, MOD_ID)


def test_a_field_twice_in_one_package_is_an_error(tmp_path: pathlib.Path) -> None:
    """FieldLoader builds a dictionary from the package's lines, so a repeated field stops the mod."""
    mod_yaml = (
        "ModContent:\n\tMod: ra2\n\tPackages:\n\t\tContentPackage@base:\n"
        "\t\t\tRequired: false\n\t\t\tRequired: true\n"
    )
    mods = _mods_dir(tmp_path, mod_yaml)
    with pytest.raises(content_spec.ContentSpecError, match=r"line 6: 'Required' is defined twice"):
        content_spec.read_content_spec(mods, MOD_ID)


def test_repeated_keys_deeper_in_installers_are_fine(tmp_path: pathlib.Path) -> None:
    """Merge only combines a node's direct children; origin.yaml repeats ContentPackage under Install."""
    mod_yaml = "ModContent:\n\tMod: ra2\n\tSources:\n\t\tra2|installer/origin.yaml\n"
    origin = (
        "origin: Origin\n"
        "\tInstall:\n"
        "\t\tContentPackage:\n"
        "\t\t\tName: base\n"
        "\t\t\tActions:\n"
        "\t\t\t\tCopy: .\n"
        "\t\t\t\t\t^SupportDir|Content/ra2/ra2.mix: ra2.mix\n"
        "\t\tContentPackage:\n"
        "\t\t\tName: music\n"
        "\t\t\tActions:\n"
        "\t\t\t\tCopy: .\n"
        "\t\t\t\t\t^SupportDir|Content/ra2/theme.mix: theme.mix\n"
    )
    mods = _mods_dir(tmp_path, mod_yaml, {"installer/origin.yaml": origin})

    assert [f.name for f in content_spec.read_content_spec(mods, MOD_ID)] == ["ra2.mix", "theme.mix"]
    (release,) = content_spec.read_releases(mods, MOD_ID)
    assert release.actions == ("Copy", "Copy")


def test_a_package_key_defined_twice_is_an_error(tmp_path: pathlib.Path) -> None:
    mod_yaml = (
        "ModContent:\n\tMod: ra2\n"
        "\tPackages:\n"
        "\t\tContentPackage@base:\n"
        "\t\t\tIdentifier: base\n"
        "\t\tContentPackage@base:\n"
        "\t\t\tIdentifier: again\n"
    )
    mods = _mods_dir(tmp_path, mod_yaml)

    with pytest.raises(content_spec.ContentSpecError, match=r"line 6.*defined twice"):
        content_spec.read_content_spec(mods, MOD_ID)


@pytest.mark.parametrize("value", ["yes", "1", "on"])
def test_required_must_be_a_boolean(tmp_path: pathlib.Path, value: str) -> None:
    mod_yaml = (
        "ModContent:\n\tMod: ra2\n"
        "\tPackages:\n"
        "\t\tContentPackage@base:\n"
        "\t\t\tIdentifier: base\n"
        f"\t\t\tRequired: {value}\n"
    )
    mods = _mods_dir(tmp_path, mod_yaml)

    with pytest.raises(content_spec.ContentSpecError, match=rf"line 6.*Required.*{value!r}"):
        content_spec.read_content_spec(mods, MOD_ID)


@pytest.mark.parametrize(("key", "package"), [("ContentPackage@music", "music"), ("ContentPackageX", None)])
def test_installer_package_keys_match_the_engine(
    tmp_path: pathlib.Path, key: str, package: str | None
) -> None:
    """InstallFromSourceLogic runs `ContentPackage` and `ContentPackage@<anything>` nodes, nothing else."""
    mod_yaml = "ModContent:\n\tMod: ra2\n\tSources:\n\t\tra2|installer/origin.yaml\n"
    origin = (
        "Install:\n"
        f"\t{key}:\n"
        "\t\tName: music\n"
        "\t\tActions:\n"
        "\t\t\tCopy: .\n"
        "\t\t\t\t^SupportDir|Content/ra2/theme.mix: theme.mix\n"
    )
    mods = _mods_dir(tmp_path, mod_yaml, {"installer/origin.yaml": origin})

    assert content_spec.read_content_spec(mods, MOD_ID) == [
        content_spec.ContentFile("theme.mix", package, False)
    ]


def test_a_content_package_with_two_names_is_an_error(tmp_path: pathlib.Path) -> None:
    """The engine reads Name with NodeWithKeyOrDefault, which throws on a duplicate key."""
    mod_yaml = "ModContent:\n\tMod: ra2\n\tSources:\n\t\tra2|installer/origin.yaml\n"
    origin = "Install:\n\tContentPackage@a:\n\t\tName: base\n\t\tName: music\n"
    mods = _mods_dir(tmp_path, mod_yaml, {"installer/origin.yaml": origin})
    with pytest.raises(content_spec.ContentSpecError, match=r"origin\.yaml line 4: 'Name' is defined twice"):
        content_spec.read_content_spec(mods, MOD_ID)


# --- the game mod and its content-installer mod (release-20250330) -----------


def _game_mod(tmp_path: pathlib.Path, game_yaml: str) -> pathlib.Path:
    """A mods folder whose game mod.yaml is game_yaml and whose content mod is minimal."""
    mods = _mods_dir(tmp_path, "ModContent:\n\tMod: ra2\n")
    _write(mods / MOD_ID / "mod.yaml", game_yaml)
    return mods


@pytest.mark.parametrize(
    ("game_yaml", "message"),
    [
        ("Metadata:\n", r"mods/ra2/mod\.yaml has no FileSystem section"),
        (
            "FileSystem: DefaultFileSystem\n",
            r"line 1: FileSystem is DefaultFileSystem, not ContentInstallerFileSystem",
        ),
        ("FileSystem: ContentInstallerFileSystem\n", r"line 1: FileSystem names no ContentInstallerMod"),
        (
            "FileSystem: ContentInstallerFileSystem\n\tContentInstallerMod: ../x\n",
            r"line 2: .*not a plain mod id",
        ),
        ("Include: x.yaml\nFileSystem: ContentInstallerFileSystem\n", r"line 1: 'Include'"),
        (
            "FileSystem: ContentInstallerFileSystem\nFileSystem: ContentInstallerFileSystem\n",
            r"line 2: 'FileSystem' is defined twice",
        ),
        (
            "FileSystem: ContentInstallerFileSystem\n\tContentInstallerMod: a\n\tContentInstallerMod: b\n",
            r"line 3: 'ContentInstallerMod' is defined twice",
        ),
    ],
)
def test_game_mod_must_name_its_content_installer_mod(
    tmp_path: pathlib.Path, game_yaml: str, message: str
) -> None:
    mods = _game_mod(tmp_path, game_yaml)
    with pytest.raises(content_spec.ContentSpecError, match=message):
        content_spec.read_content_spec(mods, MOD_ID)


def test_content_comes_from_the_named_content_mod(tmp_path: pathlib.Path) -> None:
    mods = _game_mod(tmp_path, "FileSystem: ContentInstallerFileSystem\n\tContentInstallerMod: other\n")
    _write(
        mods / "other" / "mod.yaml",
        "ModContent:\n\tMod: ra2\n\tPackages:\n\t\tbase:\n\t\t\tTestFiles: ^SupportDir|Content/ra2/a.mix\n",
    )
    assert [f.name for f in content_spec.read_content_spec(mods, MOD_ID)] == ["a.mix"]


def test_missing_content_mod_is_an_error(tmp_path: pathlib.Path) -> None:
    mods = _game_mod(tmp_path, "FileSystem: ContentInstallerFileSystem\n\tContentInstallerMod: gone\n")
    with pytest.raises(content_spec.ContentSpecError, match=r"gone/mod\.yaml"):
        content_spec.read_content_spec(mods, MOD_ID)


@pytest.mark.parametrize(
    ("mod_content", "message"),
    [
        ("ModContent:\n\tPackages:\n", r"line 1: ModContent names no Mod"),
        ("ModContent:\n\tMod: ts\n", r"line 2: ModContent installs content for mod 'ts', not 'ra2'"),
    ],
)
def test_content_mod_must_name_this_mod(tmp_path: pathlib.Path, mod_content: str, message: str) -> None:
    mods = _mods_dir(tmp_path, mod_content)
    with pytest.raises(content_spec.ContentSpecError, match=message):
        content_spec.read_content_spec(mods, MOD_ID)


def test_sources_resolve_through_the_content_mods_package_aliases(tmp_path: pathlib.Path) -> None:
    """`ra2content|installer/x.yaml` is a path inside whatever `$ra2-content: ra2content` mounts."""
    mods = _mods_dir(tmp_path, "ModContent:\n\tMod: ra2\n\tSources:\n\t\tra2content|installer/x.yaml\n")
    content_yaml = mods / CONTENT_MOD_ID / "mod.yaml"
    content_yaml.write_text(
        content_yaml.read_text(encoding="utf-8") + f"\t\t${CONTENT_MOD_ID}: ra2content\n", encoding="utf-8"
    )
    _write(
        mods / CONTENT_MOD_ID / "installer" / "x.yaml",
        "x:\n\tInstall:\n\t\tContentPackage@a:\n\t\t\tActions:\n\t\t\t\tCopy: .\n"
        "\t\t\t\t\t^SupportDir|Content/ra2/a.mix: a.mix\n",
    )
    assert [f.name for f in content_spec.read_content_spec(mods, MOD_ID)] == ["a.mix"]
    assert [r.key for r in content_spec.read_releases(mods, MOD_ID)] == ["x"]


@pytest.mark.parametrize(
    ("alias_line", "reference", "message"),
    [
        ("", "nowhere|installer/x.yaml", r"'nowhere' is not a package the content mod mounts"),
        (
            "\t\t^EngineDir|mods/common-content: content\n",
            "content|x.yaml",
            r"'content' is not a mod package",
        ),
    ],
)
def test_unresolvable_source_aliases_are_errors(
    tmp_path: pathlib.Path, alias_line: str, reference: str, message: str
) -> None:
    mods = _mods_dir(tmp_path, f"ModContent:\n\tMod: ra2\n\tSources:\n\t\t{reference}\n")
    content_yaml = mods / CONTENT_MOD_ID / "mod.yaml"
    content_yaml.write_text(content_yaml.read_text(encoding="utf-8") + alias_line, encoding="utf-8")
    with pytest.raises(content_spec.ContentSpecError, match=message):
        content_spec.read_content_spec(mods, MOD_ID)


def test_files_carry_their_packages_sources(tmp_path: pathlib.Path) -> None:
    """ModPackage.Sources lists the releases that can install the package (FieldLoader string[])."""
    mod_yaml = (
        "ModContent:\n\tMod: ra2\n\tPackages:\n"
        "\t\tbase:\n\t\t\tIdentifier: base\n\t\t\tTestFiles: ^SupportDir|Content/ra2/a.mix\n"
        "\t\t\tSources: ra2-disk,  origin ,,tfd\n\t\t\tRequired: true\n"
        "\t\tmusic:\n\t\t\tIdentifier: music\n\t\t\tTestFiles: ^SupportDir|Content/ra2/b.mix\n"
    )
    files = content_spec.read_content_spec(_mods_dir(tmp_path, mod_yaml), MOD_ID)
    assert files == [
        content_spec.ContentFile("a.mix", "base", True, ("ra2-disk", "origin", "tfd")),
        content_spec.ContentFile("b.mix", "music", False, ()),
    ]


def test_names_that_differ_only_in_case_are_an_error(tmp_path: pathlib.Path) -> None:
    mod_yaml = (
        "ModContent:\n\tMod: ra2\n"
        "\tPackages:\n"
        "\t\tContentPackage@base:\n"
        "\t\t\tIdentifier: base\n"
        "\t\t\tTestFiles: ^SupportDir|Content/ra2/ra2.mix, ^SupportDir|Content/ra2/RA2.MIX\n"
    )
    mods = _mods_dir(tmp_path, mod_yaml)

    with pytest.raises(content_spec.ContentSpecError, match=r"'ra2\.mix' and 'RA2\.MIX'.*only in case"):
        content_spec.read_content_spec(mods, MOD_ID)


@pytest.mark.parametrize(
    "reference", ["ra2|/etc/x.yaml", "ra2|../other/x.yaml", "..|x.yaml", "ra2|a/../../x.yaml"]
)
def test_source_references_must_stay_inside_their_mod(tmp_path: pathlib.Path, reference: str) -> None:
    mods = _mods_dir(tmp_path, f"ModContent:\n\tMod: ra2\n\tSources:\n\t\t{reference}\n")

    with pytest.raises(content_spec.ContentSpecError, match=r"line 4 is not <mod>\|<path inside that mod>"):
        content_spec.read_content_spec(mods, MOD_ID)


@pytest.mark.parametrize("value", ["true", "True", "TRUE"])
def test_required_accepts_any_case(tmp_path: pathlib.Path, value: str) -> None:
    mod_yaml = (
        "ModContent:\n\tMod: ra2\n"
        "\tPackages:\n"
        "\t\tContentPackage@base:\n"
        "\t\t\tIdentifier: base\n"
        "\t\t\tTestFiles: ^SupportDir|Content/ra2/a.mix,^SupportDir|Content/ra2/b.mix\n"
        f"\t\t\tRequired: {value}\n"
    )
    mods = _mods_dir(tmp_path, mod_yaml)

    assert content_spec.read_content_spec(mods, MOD_ID) == [
        content_spec.ContentFile("a.mix", "base", True),
        content_spec.ContentFile("b.mix", "base", True),
    ]


def test_absent_required_means_false(tmp_path: pathlib.Path) -> None:
    mod_yaml = (
        "ModContent:\n\tMod: ra2\n"
        "\tPackages:\n"
        "\t\tContentPackage@base:\n"
        "\t\t\tIdentifier: base\n"
        "\t\t\tTestFiles: ^SupportDir|Content/ra2/a.mix\n"
    )
    mods = _mods_dir(tmp_path, mod_yaml)

    assert content_spec.read_content_spec(mods, MOD_ID) == [content_spec.ContentFile("a.mix", "base", False)]


def test_testfiles_entry_without_installer_is_included(tmp_path: pathlib.Path) -> None:
    mod_yaml = (
        "ModContent:\n\tMod: ra2\n"
        "\tSources:\n"
        "\t\tra2|installer/origin.yaml\n"
        "\tPackages:\n"
        "\t\tContentPackage@base:\n"
        "\t\t\tIdentifier: base\n"
        "\t\t\tTestFiles: ^SupportDir|Content/ra2/a.mix,^SupportDir|Content/ra2/b.mix\n"
        "\t\t\tRequired: true\n"
    )
    origin = (
        "Install:\n"
        "\tContentPackage:\n"
        "\t\tName: base\n"
        "\t\tActions:\n"
        "\t\t\tCopy: .\n"
        "\t\t\t\t^SupportDir|Content/ra2/a.mix : Red Alert 2\\a.mix\n"
    )
    mods = _mods_dir(tmp_path, mod_yaml, {"installer/origin.yaml": origin})

    assert content_spec.read_content_spec(mods, MOD_ID) == [
        content_spec.ContentFile("a.mix", "base", True),
        content_spec.ContentFile("b.mix", "base", True),
    ]


def test_same_name_from_several_places_appears_once(tmp_path: pathlib.Path) -> None:
    mod_yaml = (
        "ModContent:\n\tMod: ra2\n"
        "\tSources:\n"
        "\t\tra2|installer/origin.yaml\n"
        "\tPackages:\n"
        "\t\tContentPackage@base:\n"
        "\t\t\tIdentifier: base\n"
        "\t\t\tTestFiles: ^SupportDir|Content/ra2/a.mix\n"
        "\t\t\tRequired: true\n"
    )
    origin = (
        "Install:\n"
        "\tContentPackage:\n"
        "\t\tName: other\n"
        "\t\tActions:\n"
        "\t\t\tCopy: .\n"
        "\t\t\t\t^SupportDir|Content/ra2/a.mix : Red Alert 2\\a.mix\n"
        "\t\t\t\t^SupportDir|Content/ra2/b.mix : Red Alert 2\\b.mix\n"
        "\tContentPackage:\n"
        "\t\tName: third\n"
        "\t\tActions:\n"
        "\t\t\tCopy: .\n"
        "\t\t\t\t^SupportDir|Content/ra2/a.mix : Red Alert 2\\a.mix\n"
    )
    mods = _mods_dir(tmp_path, mod_yaml, {"installer/origin.yaml": origin})

    assert content_spec.read_content_spec(mods, MOD_ID) == [
        content_spec.ContentFile("a.mix", "base", True),
        content_spec.ContentFile("b.mix", "other", False),
    ]


def test_other_mod_and_unprefixed_keys_are_ignored(tmp_path: pathlib.Path) -> None:
    mod_yaml = (
        "ModContent:\n\tMod: ra2\n"
        "\tSources:\n"
        "\t\tra2|installer/origin.yaml\n"
        "\tPackages:\n"
        "\t\tContentPackage@base:\n"
        "\t\t\tIdentifier: base\n"
        "\t\t\tTestFiles: ^SupportDir|Content/ra2/a.mix\n"
        "\t\t\tRequired: true\n"
    )
    origin = (
        "Install:\n"
        "\tContentPackage:\n"
        "\t\tName: base\n"
        "\t\tActions:\n"
        "\t\t\tCopy: .\n"
        "\t\t\t\t^SupportDir|Content/ra2/a.mix : Red Alert 2\\a.mix\n"
        "\t\t\t\t^SupportDir|Content/other/x.mix : Red Alert 2\\x.mix\n"
        "\t\t\t\ta.mix : Red Alert 2\\copy-of-a.mix\n"
    )
    mods = _mods_dir(tmp_path, mod_yaml, {"installer/origin.yaml": origin})

    assert content_spec.read_content_spec(mods, MOD_ID) == [content_spec.ContentFile("a.mix", "base", True)]


def test_sources_entries_resolve_relative_to_mods_dir(tmp_path: pathlib.Path) -> None:
    mod_yaml = (
        "ModContent:\n\tMod: ra2\n"
        "\tSources:\n"
        "\t\tothermod|installer/x.yaml\n"
        "\tPackages:\n"
        "\t\tContentPackage@base:\n"
        "\t\t\tIdentifier: base\n"
        "\t\t\tTestFiles: ^SupportDir|Content/ra2/a.mix\n"
        "\t\t\tRequired: true\n"
    )
    other = (
        "Install:\n"
        "\tContentPackage:\n"
        "\t\tName: base\n"
        "\t\tActions:\n"
        "\t\t\tCopy: .\n"
        "\t\t\t\t^SupportDir|Content/ra2/a.mix : Red Alert 2\\a.mix\n"
        "\t\t\t\t^SupportDir|Content/ra2/b.mix : Red Alert 2\\b.mix\n"
    )
    mods = _mods_dir(tmp_path, mod_yaml)
    content_yaml = mods / CONTENT_MOD_ID / "mod.yaml"
    content_yaml.write_text(
        content_yaml.read_text(encoding="utf-8") + "\t\t$othermod: othermod\n", encoding="utf-8"
    )
    _write(mods / "othermod" / "installer" / "x.yaml", other)

    assert content_spec.read_content_spec(mods, MOD_ID) == [
        content_spec.ContentFile("a.mix", "base", True),
        content_spec.ContentFile("b.mix", "base", True),
    ]


def test_sources_given_as_a_value_are_ignored_like_the_engine(tmp_path: pathlib.Path) -> None:
    """The engine reads Sources from child keys only, so a value lists nothing."""
    mod_yaml = (
        "ModContent:\n\tMod: ra2\n"
        "\tSources: ra2|installer/missing.yaml\n"
        "\tPackages:\n"
        "\t\tContentPackage@base:\n"
        "\t\t\tIdentifier: base\n"
        "\t\t\tTestFiles: ^SupportDir|Content/ra2/a.mix\n"
    )
    mods = _mods_dir(tmp_path, mod_yaml)

    assert content_spec.read_content_spec(mods, MOD_ID) == [content_spec.ContentFile("a.mix", "base", False)]


# --- errors ------------------------------------------------------------------


def test_source_reference_without_a_mod_is_an_error(tmp_path: pathlib.Path) -> None:
    mods = _mods_dir(tmp_path, "ModContent:\n\tMod: ra2\n\tSources:\n\t\tinstaller/origin.yaml\n")

    with pytest.raises(content_spec.ContentSpecError, match=r"installer/origin\.yaml"):
        content_spec.read_content_spec(mods, MOD_ID)


def test_missing_mod_yaml_is_an_error(tmp_path: pathlib.Path) -> None:
    root = tmp_path / "mods"
    _write(root / MOD_ID / "installer" / "origin.yaml", "Install:\n")

    with pytest.raises(content_spec.ContentSpecError, match=r"mod\.yaml"):
        content_spec.read_content_spec(root, MOD_ID)


def test_mod_yaml_without_modcontent_is_an_error(tmp_path: pathlib.Path) -> None:
    mods = _mods_dir(tmp_path, "Generic:\n\tName: Red Alert 2\n")

    with pytest.raises(content_spec.ContentSpecError, match="ModContent"):
        content_spec.read_content_spec(mods, MOD_ID)


def test_listed_installer_file_must_exist(tmp_path: pathlib.Path) -> None:
    mods = _mods_dir(tmp_path, "ModContent:\n\tMod: ra2\n\tSources:\n\t\tra2|installer/missing.yaml\n")

    with pytest.raises(content_spec.ContentSpecError, match=r"missing\.yaml"):
        content_spec.read_content_spec(mods, MOD_ID)


@pytest.mark.parametrize(
    "name",
    [
        "../evil.mix",
        "/evil.mix",
        "",
        "sub/",
        "sub//evil.mix",
        "./evil.mix",
        "sub/./evil.mix",
        "sub/../../evil.mix",
        "sub\\evil.mix",
    ],
)
def test_unsafe_destination_names_are_errors(tmp_path: pathlib.Path, name: str) -> None:
    mod_yaml = (
        "ModContent:\n\tMod: ra2\n"
        "\tPackages:\n"
        "\t\tContentPackage@base:\n"
        "\t\t\tIdentifier: base\n"
        f"\t\t\tTestFiles: ^SupportDir|Content/ra2/{name}\n"
    )
    mods = _mods_dir(tmp_path, mod_yaml)

    with pytest.raises(
        content_spec.ContentSpecError, match=rf"^unsafe content file name {re.escape(repr(name))} in "
    ):
        content_spec.read_content_spec(mods, MOD_ID)


# --- releases ---------------------------------------------------------------

RELEASES_MOD_YAML = (
    "ModContent:\n\tMod: ra2\n\tSources:\n\t\tra2|installer/a.yaml\n\t\tra2|installer/b.yaml\n"
)


def test_releases_come_in_source_then_line_order(tmp_path: pathlib.Path) -> None:
    a = (
        "first: First release\n"
        "\tIDFiles:\n"
        "\t\tdata\\one.bin: 0123456789abcdef0123456789ABCDEF01234567\n"
        "\t\t\tOffset: 16\n"
        "\t\t\tLength: 32\n"
        "\t\ttwo.bin: ffffffffffffffffffffffffffffffffffffffff\n"
        "second:\n"
    )
    b = "third: Third\n\tIDFiles:\n\t\tx.bin: 1111111111111111111111111111111111111111\n\t\t\tLength: 0\n"
    mods = _mods_dir(tmp_path, RELEASES_MOD_YAML, {"installer/a.yaml": a, "installer/b.yaml": b})

    assert content_spec.read_releases(mods, MOD_ID) == [
        content_spec.Release(
            "first",
            "First release",
            (
                content_spec.IdFile("data\\one.bin", "0123456789abcdef0123456789abcdef01234567", 16, 32),
                content_spec.IdFile("two.bin", "ffffffffffffffffffffffffffffffffffffffff", None, None),
            ),
        ),
        content_spec.Release("second", None, ()),
        content_spec.Release(
            "third",
            "Third",
            (content_spec.IdFile("x.bin", "1111111111111111111111111111111111111111", None, 0),),
        ),
    ]


@pytest.mark.parametrize(
    ("entry", "line"),
    [
        ("\t\tx.bin:\n", 3),
        ("\t\tx.bin: 1234\n", 3),
        ("\t\tx.bin: zzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzz\n", 3),
        ("\t\tx.bin: 1111111111111111111111111111111111111111\n\t\t\tOffset: -1\n", 4),
        ("\t\tx.bin: 1111111111111111111111111111111111111111\n\t\t\tLength: ten\n", 4),
        ("\t\tx.bin: 1111111111111111111111111111111111111111\n\t\t\tOffset:\n", 4),
        ("\t\t/etc/x.bin: 1111111111111111111111111111111111111111\n", 3),
        ("\t\t..\\x.bin: 1111111111111111111111111111111111111111\n", 3),
        ("\t\tsub/../../x.bin: 1111111111111111111111111111111111111111\n", 3),
    ],
)
def test_bad_id_files_are_errors_naming_the_line(tmp_path: pathlib.Path, entry: str, line: int) -> None:
    a = "first:\n\tIDFiles:\n" + entry
    mods = _mods_dir(tmp_path, RELEASES_MOD_YAML, {"installer/a.yaml": a, "installer/b.yaml": ""})

    with pytest.raises(content_spec.ContentSpecError, match=rf"a\.yaml line {line}: "):
        content_spec.read_releases(mods, MOD_ID)


@pytest.mark.parametrize(
    ("a", "b", "where"),
    [
        # MiniYaml.Load merges every installer file into one tree.
        ("first:\n", "first:\n", r"b\.yaml line 1: 'first'"),
        ("first:\n\tIDFiles:\n\tIDFiles:\n", "", r"a\.yaml line 3: 'IDFiles'"),
        ("first:\n\tInherits: ^x\n", "", r"a\.yaml line 2: 'Inherits'"),
    ],
)
def test_installer_keys_the_engine_would_merge_are_refused(
    tmp_path: pathlib.Path, a: str, b: str, where: str
) -> None:
    mods = _mods_dir(tmp_path, RELEASES_MOD_YAML, {"installer/a.yaml": a, "installer/b.yaml": b})
    with pytest.raises(content_spec.ContentSpecError, match=where):
        content_spec.read_releases(mods, MOD_ID)


def test_release_copies_join_the_copy_folder_and_source_name(tmp_path: pathlib.Path) -> None:
    """Our own CopyWhole reads its entries as the engine's Copy does."""
    a = (
        "disc:\n"
        "\tInstall:\n"
        "\t\tContentPackage:\n"
        "\t\t\tActions:\n"
        "\t\t\t\tCopy: .\n"
        "\t\t\t\t\t^SupportDir|Content/ra2/ra2.mix: RA2.MIX\n"
        "\t\t\t\t\t^SupportDir|Content/other/x.mix: x.mix\n"
        "\t\t\t\tCopyWhole: Data/Music\n"
        "\t\t\t\t\t^SupportDir|Content/ra2/theme.mix: SCORES.MIX\n"
        "\t\t\t\t\t^SupportDir|Content/ra2/ra2.mix: later.mix\n"
        "\t\t\t\tExtractMscab: x.cab\n"
        "\t\t\t\t\t^SupportDir|Content/ra2/language.mix: language.mix\n"
    )
    mods = _mods_dir(tmp_path, RELEASES_MOD_YAML, {"installer/a.yaml": a, "installer/b.yaml": ""})

    (disc,) = content_spec.read_releases(mods, MOD_ID)
    # Only what is copied for this mod; the engine skips a target that already exists, so the first wins.
    assert disc.copies == (
        content_spec.CopyEntry(destination="ra2.mix", source="RA2.MIX"),
        content_spec.CopyEntry(destination="theme.mix", source="Data/Music/SCORES.MIX"),
    )


@pytest.mark.parametrize(
    ("copy", "message"),
    [
        (
            "Copy: .\n\t\t\t\t\t^SupportDir|Content/ra2/ra2.mix:\n",
            r"line 6: Copy of 'ra2.mix' names no source file",
        ),
        (
            "Copy: ..\n\t\t\t\t\t^SupportDir|Content/ra2/ra2.mix: ra2.mix\n",
            r"line 6: Copy source '\.\./ra2\.mix' leaves",
        ),
        (
            "Copy: .\n\t\t\t\t\t^SupportDir|Content/ra2/ra2.mix: /etc/ra2.mix\n",
            r"line 6: Copy source '/etc/ra2\.mix' leaves",
        ),
        ("Copy: a\\..\\..\n\t\t\t\t\t^SupportDir|Content/ra2/ra2.mix: x\n", r"line 6: Copy source .* leaves"),
    ],
)
def test_bad_copy_entries_are_errors(tmp_path: pathlib.Path, copy: str, message: str) -> None:
    a = "disc:\n\tInstall:\n\t\tContentPackage:\n\t\t\tActions:\n\t\t\t\t" + copy
    mods = _mods_dir(tmp_path, RELEASES_MOD_YAML, {"installer/a.yaml": a, "installer/b.yaml": ""})
    with pytest.raises(content_spec.ContentSpecError, match=message):
        content_spec.read_releases(mods, MOD_ID)


def test_release_actions_are_what_the_engine_runs(tmp_path: pathlib.Path) -> None:
    """Only the Actions of ContentPackage, BeforeInstall and AfterInstall run (InstallFromSourceLogic)."""
    a = (
        "disc:\n"
        "\tInstall:\n"
        "\t\tBeforeInstall:\n"
        "\t\t\tActions:\n"
        "\t\t\t\tDelete: x\n"
        "\t\tContentPackage:\n"
        "\t\t\tActions:\n"
        "\t\t\t\tExtractMscab: INSTALL/Game1.CAB\n"
        "\t\textract-iscab: data1.hdr\n"
        "\t\tAfterInstall:\n"
        "\t\t\tActions:\n"
        "\t\t\t\tCopy: .\n"
        "none:\n"
    )
    mods = _mods_dir(tmp_path, RELEASES_MOD_YAML, {"installer/a.yaml": a, "installer/b.yaml": ""})

    disc, none = content_spec.read_releases(mods, MOD_ID)
    assert disc.actions == ("Delete", "ExtractMscab", "Copy")
    assert none.actions == ()


def test_releases_need_mod_content(tmp_path: pathlib.Path) -> None:
    mods = _mods_dir(tmp_path, "Metadata:\n")
    with pytest.raises(content_spec.ContentSpecError, match="has no ModContent section"):
        content_spec.read_releases(mods, MOD_ID)


# --- the real repository -----------------------------------------------------


def test_real_ra2_mod_definitions() -> None:
    files = content_spec.read_content_spec(REPO_ROOT / "mods", MOD_ID)

    assert files == [
        content_spec.ContentFile("language.mix", "base", True, ("ra2-disk", "origin", "tfd")),
        content_spec.ContentFile("ra2.mix", "base", True, ("ra2-disk", "origin", "tfd")),
        content_spec.ContentFile("theme.mix", "music", False, ("ra2-disk", "origin", "tfd")),
    ]


def test_real_ra2_releases() -> None:
    releases = content_spec.read_releases(REPO_ROOT / "mods", MOD_ID)

    assert [release.key for release in releases] == ["ra2-disk", "origin", "tfd"]
    origin = releases[1]
    assert origin.id_files == (
        content_spec.IdFile("theme.mix", "184f99e3292ab19c71c08a1ad7097ce739396190", None, None),
    )
    assert all(release.id_files for release in releases)


def test_real_yr_mod_definitions() -> None:
    """The yr mod's content comes from its own installer mod, from Wenbo's release only."""
    files = content_spec.read_content_spec(REPO_ROOT / "mods", "yr")

    base = ["expandmd01.mix", "langmd.mix", "language.mix", "ra2.mix", "ra2md.mix"]
    music = ["theme.mix", "thememd.mix"]
    missions = ["maps01.mix", "maps02.mix", "mapsmd03.mix"]
    films = ["movies01.mix", "movies02.mix", "movmd03.mix"]
    assert files == sorted(
        [content_spec.ContentFile(name, "base", True, ("origin",)) for name in base]
        + [content_spec.ContentFile(name, "music", False, ("origin",)) for name in music]
        + [content_spec.ContentFile(name, "missions", False, ("origin",)) for name in missions]
        + [content_spec.ContentFile(name, "films", False, ("origin",)) for name in films],
        key=lambda file: file.name,
    )


def test_real_yr_release_copies_every_file() -> None:
    (origin,) = content_spec.read_releases(REPO_ROOT / "mods", "yr")

    assert origin.key == "origin"
    assert [id_file.path for id_file in origin.id_files] == ["ra2md.mix"]
    assert set(origin.actions) == {"CopyWhole"}
    names = [file.name for file in content_spec.read_content_spec(REPO_ROOT / "mods", "yr")]
    assert sorted(copy.destination for copy in origin.copies) == names
    assert all(copy.source == copy.destination for copy in origin.copies)


def test_suffixed_actions_count_as_their_action(tmp_path: pathlib.Path) -> None:
    """InstallFromSourceLogic strips `@suffix` before creating the `<key>SourceAction`."""
    a = (
        "disc:\n\tInstall:\n\t\tContentPackage@base:\n\t\t\tActions:\n"
        "\t\t\t\tCopy@1: .\n\t\t\t\t\t^SupportDir|Content/ra2/ra2.mix: ra2.mix\n"
        "\t\t\t\tCopy@2: data\n\t\t\t\t\t^SupportDir|Content/ra2/b.mix: B.MIX\n"
    )
    mods = _mods_dir(tmp_path, RELEASES_MOD_YAML, {"installer/a.yaml": a, "installer/b.yaml": ""})
    (disc,) = content_spec.read_releases(mods, MOD_ID)
    assert disc.actions == ("Copy", "Copy")
    assert [c.source for c in disc.copies] == ["ra2.mix", "data/B.MIX"]


def test_a_mounted_mod_package_must_be_a_plain_mod_id(tmp_path: pathlib.Path) -> None:
    mods = _mods_dir(tmp_path, "ModContent:\n\tMod: ra2\n")
    content_yaml = mods / CONTENT_MOD_ID / "mod.yaml"
    content_yaml.write_text(content_yaml.read_text(encoding="utf-8") + "\t\t$../up: up\n", encoding="utf-8")
    with pytest.raises(
        content_spec.ContentSpecError, match=r"line 6: package '\$\.\./up' is not a plain mod id"
    ):
        content_spec.read_content_spec(mods, MOD_ID)
