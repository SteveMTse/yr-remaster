"""Tests for tools/ios/import_stage.py: what ImportTests keeps of the game's files on a device."""

from __future__ import annotations

import json
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "ios"))

import import_stage as stage

REPO = pathlib.Path(__file__).resolve().parents[2]

BASE = [
    "Content/yr/ra2.mix",
    "Content/yr/language.mix",
    "Content/yr/ra2md.mix",
    "Content/yr/langmd.mix",
    "Content/yr/expandmd01.mix",
]

MOD_YAML = """\
ModContent:
\tMod: yr
\tPackages:
\t\tContentPackage@base:
\t\t\tTitle: modcontent-package-basefiles
\t\t\tTestFiles: ^SupportDir|Content/yr/a.mix, ^SupportDir|Content/yr/b.mix
\t\t\tRequired: true
\t\tContentPackage@music:
\t\t\tTestFiles: ^SupportDir|Content/yr/theme.mix
\t\t\tSources: origin
\t\tContentPackage@films:
\t\t\tTestFiles: ^SupportDir|Content/yr/movies.mix
\t\t\tRequired: false
\tSources:
\t\tRequired: true
"""


def listing(files: dict[str, int], folders: tuple[str, ...] = ()) -> dict[str, object]:
    """A listing as devicectl writes it, of these files and folders."""
    entries = [
        {"relativePath": path, "resources": {"isDirectory": False}, "metadata": {"size": size}}
        for path, size in files.items()
    ]
    entries += [
        {"relativePath": path, "resources": {"isDirectory": True}, "metadata": {}} for path in folders
    ]
    return {"result": {"files": entries}}


def write_listing(path: pathlib.Path, files: dict[str, int], folders: tuple[str, ...] = ()) -> pathlib.Path:
    """A listing written to a file, as device-test.sh has devicectl write it."""
    path.write_text(json.dumps(listing(files, folders)), encoding="utf-8")
    return path


def write_files(folder: pathlib.Path, files: dict[str, int]) -> pathlib.Path:
    """A folder of files of these sizes."""
    for path, size in files.items():
        (folder / path).parent.mkdir(parents=True, exist_ok=True)
        (folder / path).write_bytes(b"x" * size)
    return folder


def test_the_archives_are_those_of_yr_contents_required_packages() -> None:
    with (REPO / "mods" / "yr-content" / "mod.yaml").open(encoding="utf-8") as mod_yaml:
        assert stage.required_test_files(mod_yaml) == BASE


def test_only_a_required_package_gives_its_test_files() -> None:
    assert stage.required_test_files(MOD_YAML.splitlines(keepends=True)) == [
        "Content/yr/a.mix",
        "Content/yr/b.mix",
    ]


def test_an_empty_item_of_a_list_of_test_files_names_no_file() -> None:
    mod_yaml = MOD_YAML.replace("Content/yr/b.mix", "Content/yr/b.mix, ,")
    assert stage.required_test_files(mod_yaml.splitlines(keepends=True)) == [
        "Content/yr/a.mix",
        "Content/yr/b.mix",
    ]


def test_a_comment_after_a_field_is_no_part_of_its_value() -> None:
    mod_yaml = MOD_YAML.replace("\t\t\tRequired: false", "\t\t\tRequired: true # the films, \\#2")
    mod_yaml = mod_yaml.replace(
        "\t\t\tRequired: true\n\t\tContentPackage@music",
        "\t\t\tRequired: true # yes\n\t\tContentPackage@music",
    )
    assert stage.required_test_files(mod_yaml.splitlines(keepends=True)) == [
        "Content/yr/a.mix",
        "Content/yr/b.mix",
        "Content/yr/movies.mix",
    ]


def test_a_package_is_required_in_any_case() -> None:
    lines = [
        "\t\tContentPackage@base:\n",
        "\t\t\tTestFiles: ^SupportDir|Content/yr/a.mix\n",
        "\t\t\tRequired: True\n",
    ]
    assert stage.required_test_files(lines) == ["Content/yr/a.mix"]


def test_a_blank_or_deeper_line_leaves_a_package_open() -> None:
    lines = [
        "\t\tContentPackage@base:\n",
        "\t\t\tTestFiles: ^SupportDir|Content/yr/a.mix\n",
        "\n",
        "\t\t\t\tNested: value\n",
        "\t\t\tRequired: true\n",
    ]
    assert stage.required_test_files(lines) == ["Content/yr/a.mix"]


def test_a_shallower_line_ends_a_package() -> None:
    lines = ["\t\tContentPackage@base:\n", "\t\t\tTestFiles: ^SupportDir|Content/yr/a.mix\n", "\tOther:\n"]
    lines.append("\t\t\tRequired: true\n")
    assert stage.required_test_files(lines) == []


def test_a_test_file_outside_the_apps_data_is_refused() -> None:
    lines = ["\t\tContentPackage@base:\n", "\t\t\tTestFiles: ^EngineDir|a.mix\n", "\t\t\tRequired: true\n"]
    with pytest.raises(stage.StageError, match="isn't in the app's data"):
        stage.required_test_files(lines)


def test_a_listing_gives_its_files_with_their_sizes() -> None:
    files = stage.listed_files(listing({"settings.yaml": 10, "Logs/debug.log": 5}, folders=("Logs",)))
    assert files == {"settings.yaml": 10, "Logs/debug.log": 5}


def test_a_listing_of_another_shape_is_refused() -> None:
    with pytest.raises(stage.StageError, match="not a listing"):
        stage.listed_files({"result": {"files": [{"relativePath": "a"}]}})


def test_a_folder_gives_its_files_hidden_ones_too(tmp_path: pathlib.Path) -> None:
    write_files(tmp_path, {"a.yaml": 3, "Logs/b.log": 2, "empty/.stage": 0})
    (tmp_path / "Saves").mkdir()
    assert stage.folder_files(tmp_path) == {"a.yaml": 3, "Logs/b.log": 2, "empty/.stage": 0}


def test_a_missing_folder_is_refused(tmp_path: pathlib.Path) -> None:
    with pytest.raises(stage.StageError, match="isn't a folder"):
        stage.folder_files(tmp_path / "missing")


def test_an_entry_goes_whole_unless_an_archive_lies_below_it() -> None:
    files = {
        "settings.yaml": 10,
        "Logs/debug.log": 5,
        "Saves/yr/1/autosave.orasav": 7,
        "Content/yr/ra2.mix": 100,
        "Content/yr/theme.mix": 50,
        "Content/yr/other/notes.txt": 1,
        "Content/yr-hd/units/a.png": 2,
        "Content/yr-hd/units/b.png": 2,
    }
    assert stage.entries_to_keep(files, {"Content/yr/ra2.mix"}) == [
        "Content/yr-hd",
        "Content/yr/other",
        "Content/yr/theme.mix",
        "Logs",
        "Saves",
        "settings.yaml",
    ]


def test_nothing_is_kept_of_a_folder_of_archives_alone() -> None:
    assert stage.entries_to_keep({"Content/yr/ra2.mix": 100}, {"Content/yr/ra2.mix"}) == []


def test_without_archives_every_entry_goes_whole() -> None:
    assert stage.entries_to_keep({"Content/yr/theme.mix": 50, "Logs/debug.log": 5}, set()) == [
        "Content",
        "Logs",
    ]


def test_copies_alike_differ_in_nothing() -> None:
    assert stage.differing({"a": 1, "b/c": 2}, {"a": 1, "b/c": 2}) == []


def test_a_copy_of_another_size_or_missing_or_extra_differs() -> None:
    on_device = {"a": 1, "b": 2, "c": 3}
    in_folder = {"a": 1, "b": 20, "d": 4}
    assert stage.differing(on_device, in_folder) == ["b", "c", "d"]


def test_the_games_folder_holds_each_archive_as_the_device_does(tmp_path: pathlib.Path) -> None:
    write_files(tmp_path, {"ra2.mix": 4, "language.mix": 2})
    on_device = {"Content/yr/ra2.mix": 4, "Content/yr/language.mix": 2}
    assert (
        stage.unmatched_sources(on_device, tmp_path, ["Content/yr/ra2.mix", "Content/yr/language.mix"]) == []
    )


def test_an_archive_missing_from_the_games_folder_or_of_another_size_is_unmatched(
    tmp_path: pathlib.Path,
) -> None:
    write_files(tmp_path, {"ra2.mix": 4})
    on_device = {"Content/yr/ra2.mix": 5, "Content/yr/language.mix": 2}
    archives = ["Content/yr/ra2.mix", "Content/yr/language.mix"]
    assert stage.unmatched_sources(on_device, tmp_path, archives) == archives


def test_an_archive_that_the_device_lacks_may_come_from_the_games_folder(tmp_path: pathlib.Path) -> None:
    write_files(tmp_path, {"ra2.mix": 4})
    assert stage.unmatched_sources({}, tmp_path, ["Content/yr/ra2.mix"]) == []


def test_main_prints_the_archives(tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    mod_yaml = tmp_path / "mod.yaml"
    mod_yaml.write_text(MOD_YAML, encoding="utf-8")
    assert stage.main(["archives", str(mod_yaml)]) == stage.EXIT_OK
    assert capsys.readouterr().out.splitlines() == ["Content/yr/a.mix", "Content/yr/b.mix"]


def test_main_refuses_a_mod_without_required_test_files(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    mod_yaml = tmp_path / "mod.yaml"
    mod_yaml.write_text("ModContent:\n\tMod: yr\n", encoding="utf-8")
    assert stage.main(["archives", str(mod_yaml)]) == stage.EXIT_ERROR
    assert "names no file that a required package tests for" in capsys.readouterr().err


def test_main_refuses_a_missing_mod_yaml(tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert stage.main(["archives", str(tmp_path / "mod.yaml")]) == stage.EXIT_ERROR
    assert "can't be read" in capsys.readouterr().err


def test_main_prints_what_to_keep(tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    documents = write_listing(tmp_path / "documents.json", {"settings.yaml": 1, "Content/yr/ra2.mix": 9})
    assert stage.main(["keep", str(documents), "Content/yr/ra2.mix"]) == stage.EXIT_OK
    assert capsys.readouterr().out.splitlines() == ["settings.yaml"]


def test_main_compares_a_listing_but_for_the_paths_left_out(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    documents = write_listing(tmp_path / "documents.json", {"settings.yaml": 1, "Content/yr/ra2.mix": 9})
    kept = write_files(tmp_path / "kept", {"settings.yaml": 1})
    assert stage.main(["compare", str(documents), str(kept), "Content/yr/ra2.mix"]) == stage.EXIT_OK
    assert capsys.readouterr().out == ""


def test_main_prints_what_a_copy_misses(tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    documents = write_listing(tmp_path / "documents.json", {"settings.yaml": 1, "Logs/a.log": 2})
    kept = write_files(tmp_path / "kept", {"settings.yaml": 1})
    assert stage.main(["compare", str(documents), str(kept)]) == stage.EXIT_DIFFERENT
    assert capsys.readouterr().out.splitlines() == ["Logs/a.log"]


def test_main_checks_the_games_folder_against_a_folder_on_a_simulator(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    documents = write_files(tmp_path / "Documents", {"Content/yr/ra2.mix": 4})
    original = write_files(tmp_path / "RA2", {"ra2.mix": 3})
    assert (
        stage.main(["sources", str(documents), str(original), "Content/yr/ra2.mix"]) == stage.EXIT_DIFFERENT
    )
    assert capsys.readouterr().out.splitlines() == ["Content/yr/ra2.mix"]


def test_main_refuses_a_listing_that_isnt_json(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    documents = tmp_path / "documents.json"
    documents.write_text("not json", encoding="utf-8")
    assert stage.main(["keep", str(documents)]) == stage.EXIT_ERROR
    assert "can't be read as a listing" in capsys.readouterr().err
