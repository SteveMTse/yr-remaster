"""Tests for tools/import/content_spec.py against mod folders built in tmp_path."""

from __future__ import annotations

import pathlib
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


def _mods_dir(
    tmp_path: pathlib.Path,
    mod_yaml: str | None,
    installers: dict[str, str] | None = None,
) -> pathlib.Path:
    """Write mods/<MOD_ID> with the given mod.yaml (None omits it) and installer files."""
    root = tmp_path / "mods"
    if mod_yaml is not None:
        _write(root / MOD_ID / "mod.yaml", mod_yaml)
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
        "ModContent:\n"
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
        "\tContentPackage@base:\n"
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
        "ModContent:\n"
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
        "\tContentPackage@bonus:\n"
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
        "ModContent:\n"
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
    mod_yaml = "ModContent:\n\tSources:\n\t\tra2|installer/origin.yaml\n"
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


def test_packages_skip_what_the_engine_would_not_load(tmp_path: pathlib.Path) -> None:
    """Non-package children, packages without an Identifier or TestFiles, other mods' files."""
    mod_yaml = (
        "ModContent:\n"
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
        "\t\t\tTestFiles: ^SupportDir|Content/other/x.mix, ,^SupportDir|Content/ra2/a.mix,\n"
        "\t\t\tRequired: true\n"
    )
    mods = _mods_dir(tmp_path, mod_yaml)

    assert content_spec.read_content_spec(mods, MOD_ID) == [content_spec.ContentFile("a.mix", "base", True)]


@pytest.mark.parametrize("value", ["true", "True", "TRUE"])
def test_required_accepts_any_case(tmp_path: pathlib.Path, value: str) -> None:
    mod_yaml = (
        "ModContent:\n"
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
        "ModContent:\n"
        "\tPackages:\n"
        "\t\tContentPackage@base:\n"
        "\t\t\tIdentifier: base\n"
        "\t\t\tTestFiles: ^SupportDir|Content/ra2/a.mix\n"
    )
    mods = _mods_dir(tmp_path, mod_yaml)

    assert content_spec.read_content_spec(mods, MOD_ID) == [content_spec.ContentFile("a.mix", "base", False)]


def test_testfiles_entry_without_installer_is_included(tmp_path: pathlib.Path) -> None:
    mod_yaml = (
        "ModContent:\n"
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
        "\tContentPackage@base:\n"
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
        "ModContent:\n"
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
        "\tContentPackage@other:\n"
        "\t\tName: other\n"
        "\t\tActions:\n"
        "\t\t\tCopy: .\n"
        "\t\t\t\t^SupportDir|Content/ra2/a.mix : Red Alert 2\\a.mix\n"
        "\t\t\t\t^SupportDir|Content/ra2/b.mix : Red Alert 2\\b.mix\n"
        "\tContentPackage@third:\n"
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
        "ModContent:\n"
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
        "\tContentPackage@base:\n"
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
        "ModContent:\n"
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
        "\tContentPackage@base:\n"
        "\t\tName: base\n"
        "\t\tActions:\n"
        "\t\t\tCopy: .\n"
        "\t\t\t\t^SupportDir|Content/ra2/a.mix : Red Alert 2\\a.mix\n"
        "\t\t\t\t^SupportDir|Content/ra2/b.mix : Red Alert 2\\b.mix\n"
    )
    mods = _mods_dir(tmp_path, mod_yaml)
    _write(mods / "othermod" / "installer" / "x.yaml", other)

    assert content_spec.read_content_spec(mods, MOD_ID) == [
        content_spec.ContentFile("a.mix", "base", True),
        content_spec.ContentFile("b.mix", "base", True),
    ]


def test_sources_given_as_a_value_are_ignored_like_the_engine(tmp_path: pathlib.Path) -> None:
    """The engine reads Sources from child keys only, so a value lists nothing."""
    mod_yaml = (
        "ModContent:\n"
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
    mods = _mods_dir(tmp_path, "ModContent:\n\tSources:\n\t\tinstaller/origin.yaml\n")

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
    mods = _mods_dir(tmp_path, "ModContent:\n\tSources:\n\t\tra2|installer/missing.yaml\n")

    with pytest.raises(content_spec.ContentSpecError, match=r"missing\.yaml"):
        content_spec.read_content_spec(mods, MOD_ID)


@pytest.mark.parametrize(
    ("raw", "pattern"),
    [
        ("^SupportDir|Content/ra2/../evil.mix", r"\.\.|unsafe"),
        ("^SupportDir|Content/ra2//evil.mix", r"evil\.mix|absolute|leading|unsafe"),
        ("^SupportDir|Content/ra2/", r"empty|nothing|unsafe"),
    ],
)
def test_unsafe_destination_names_are_errors(tmp_path: pathlib.Path, raw: str, pattern: str) -> None:
    mod_yaml = (
        "ModContent:\n"
        "\tPackages:\n"
        "\t\tContentPackage@base:\n"
        "\t\t\tIdentifier: base\n"
        f"\t\t\tTestFiles: {raw}\n"
    )
    mods = _mods_dir(tmp_path, mod_yaml)

    with pytest.raises(content_spec.ContentSpecError, match=pattern):
        content_spec.read_content_spec(mods, MOD_ID)


# --- the real repository -----------------------------------------------------


def test_real_ra2_mod_definitions() -> None:
    files = content_spec.read_content_spec(REPO_ROOT / "mods", MOD_ID)

    assert files == [
        content_spec.ContentFile("language.mix", "base", True),
        content_spec.ContentFile("ra2.mix", "base", True),
        content_spec.ContentFile("theme.mix", "music", False),
    ]
