"""Tests for tools/import/run_imports.py."""

from __future__ import annotations

import collections.abc
import pathlib
import re
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))

import building_sequences
import civilian_buildings
import extract_game_files
import music_from_ini
import output_paths
import run_imports
import sequences_from_art
import tilesets
import ui_art


def _step(name: str, code: int, calls: list[tuple[str, list[str]]]) -> run_imports.Step:
    def run(argv: list[str]) -> int:
        calls.append((name, argv))
        return code

    return run_imports.Step(name, run)


def test_steps_run_in_order_with_the_same_arguments(capsys: pytest.CaptureFixture[str]) -> None:
    calls: list[tuple[str, list[str]]] = []
    steps = [_step("a", 0, calls), _step("b", 0, calls)]

    assert run_imports.run_steps(steps, ["--dry-run"]) == 0

    assert calls == [("a", ["--dry-run"]), ("b", ["--dry-run"])]
    lines = capsys.readouterr().out.splitlines()
    assert [line.split(" ")[0] for line in lines] == ["[a]", "[b]", "all"]
    assert lines[-1].startswith("all 2 imports done in ")


def test_the_first_failure_stops_the_run(capsys: pytest.CaptureFixture[str]) -> None:
    calls: list[tuple[str, list[str]]] = []
    steps = [_step("a", 2, calls), _step("b", 0, calls)]

    assert run_imports.run_steps(steps, []) == 2

    assert [name for name, _ in calls] == ["a"]
    assert "step 'a' failed with exit code 2" in capsys.readouterr().err


def test_each_step_gets_its_own_argument_list() -> None:
    seen: list[list[str]] = []

    def mutate(argv: list[str]) -> int:
        seen.append(argv)
        argv.append("changed")
        return 0

    run_imports.run_steps([run_imports.Step("a", mutate), run_imports.Step("b", mutate)], ["x"])
    assert seen == [["x", "changed"], ["x", "changed"]]
    assert seen[0] is not seen[1]


def test_placeholders_are_valid_and_never_overwrite(tmp_path: pathlib.Path) -> None:
    written = run_imports.write_placeholders(tmp_path)

    imported = tmp_path / "mods" / "yr"
    ftl = imported / "fluent" / "imported" / "game.ftl"
    sequences = imported / "sequences" / "imported" / "infantry.yaml"
    structures = imported / "sequences" / "imported" / "structures.yaml"
    assert written == [
        ftl,
        imported / "rules" / "imported" / "civilians.yaml",
        imported / "rules" / "imported" / "values.yaml",
        imported / "weapons" / "imported" / "values.yaml",
        imported / "audio" / "imported" / "voices.yaml",
        imported / "audio" / "imported" / "music.yaml",
        imported / "rules" / "imported" / "sounds.yaml",
        imported / "rules" / "imported" / "particle-systems.yaml",
        imported / "weapons" / "imported" / "sounds.yaml",
        imported / "sequences" / "imported" / "civilians.yaml",
        imported / "sequences" / "imported" / "particles.yaml",
        sequences,
        structures,
        imported / "sequences" / "imported" / "effects.yaml",
        *(imported / "tilesets" / "imported" / theater.file for theater in tilesets.THEATERS),
        imported / "uibits" / "imported" / "flags.png",
        imported / "uibits" / "imported" / "radar-yuri.png",
    ]
    for path in written[:9]:
        # Fluent and MiniYaml both read lines starting with "#" as comments.
        assert all(line.startswith("#") for line in path.read_text(encoding="utf-8").splitlines())

    listed = sequences_from_art.load_list(sequences_from_art.LIST.read_text(encoding="utf-8"))
    soldiers = [
        line
        for soldier in sorted(listed.soldiers, key=lambda soldier: soldier.image)
        for line in (
            f"{soldier.image}:",
            *(f"\t{name}:" for name in sequences_from_art.SEQUENCE_NAMES if name not in soldier.unused),
        )
    ]
    buildings = [
        line
        for building in sorted(listed.buildings, key=lambda building: building.image)
        for line in (f"{building.image}:", *(f"\t{sequence.name}:" for sequence in building.sequences))
    ]
    for path, expected in ((sequences, soldiers), (structures, buildings)):
        text = path.read_text(encoding="utf-8")
        assert text.startswith(run_imports.PLACEHOLDER_HEADER), (
            "check-imports knows a placeholder by its first line"
        )
        assert [line for line in text.splitlines() if line and not line.startswith("#")] == expected

    ftl.write_text("real\n", encoding="utf-8")
    assert run_imports.write_placeholders(tmp_path) == []
    assert ftl.read_text(encoding="utf-8") == "real\n"


def test_the_placeholder_strings_declare_the_keys_the_rules_name(tmp_path: pathlib.Path) -> None:
    rules = tmp_path / "mods" / "yr" / "rules"
    (rules / "imported").mkdir(parents=True)
    (rules / "a.yaml").write_text("use: csf-name-b\nalso: csf-name-b\nname: csf-name-a\n", encoding="utf-8")
    (rules / "imported" / "values.yaml").write_text("use: csf-name-c\n", encoding="utf-8")

    assert run_imports.referenced_string_keys(tmp_path) == ["csf-name-a", "csf-name-b"]
    ftl = run_imports.placeholder_outputs(tmp_path)[tmp_path / "mods/yr/fluent/imported/game.ftl"]
    expected = run_imports.PLACEHOLDER_HEADER + "csf-name-a = csf-name-a\ncsf-name-b = csf-name-b\n"
    assert ftl == expected.encode("utf-8")


def test_the_placeholder_images_are_upstreams_layout_with_the_note(tmp_path: pathlib.Path) -> None:
    """An image placeholder is what ui_art makes without the game's art, as a PNG whose text chunk holds
    the note that check-imports looks for."""
    art = ui_art.load_list(ui_art.LIST.read_text(encoding="utf-8"))
    upstream = ui_art.load_upstream(
        ui_art.UPSTREAM_CHROME.read_text(encoding="utf-8"), ui_art.UPSTREAM_BUTTONS.read_bytes()
    )
    images = ui_art.placeholder_images(art, tmp_path / "mods/yr/uibits/imported", upstream)
    outputs = run_imports.placeholder_outputs(tmp_path)

    assert images, "the art list names at least one image"
    for path, image in images.items():
        assert ui_art.read_png(outputs[path]) == image
        assert run_imports.PLACEHOLDER_NOTE.encode("latin-1") in outputs[path]


def test_every_placeholder_is_somewhere_importers_may_write(tmp_path: pathlib.Path) -> None:
    for path in run_imports.placeholder_outputs(tmp_path):
        output_paths.check_output_path(path, tmp_path)


def test_main_placeholders(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(run_imports, "REPO_ROOT", tmp_path)
    assert run_imports.main(["--placeholders"]) == 0
    assert capsys.readouterr().out.startswith("placeholder -> ")
    assert run_imports.main(["--placeholders"]) == 0
    assert capsys.readouterr().out == "placeholders: every output already exists\n"


def test_a_broken_list_of_soldiers_is_reported(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The placeholders read the committed list, whose mistakes are an error message, not a traceback."""
    broken = tmp_path / "list.toml"
    broken.write_text("[ticks]\n", encoding="utf-8")
    monkeypatch.setattr(sequences_from_art, "LIST", broken)
    monkeypatch.setattr(run_imports, "REPO_ROOT", tmp_path)

    assert run_imports.main(["--placeholders"]) == 1
    assert (
        capsys.readouterr().err
        == "run_imports: list: expected the tables building, infantry and ticks, and maybe effect, "
        "found ticks\n"
    )
    assert not (tmp_path / "mods").exists()


def test_the_extract_step_takes_out_the_listed_buildings_files(monkeypatch: pytest.MonkeyPatch) -> None:
    """The art importer reads each listed building's files where the extract step writes the game's files."""
    calls: list[list[str]] = []

    def extract(argv: list[str]) -> int:
        calls.append(argv)
        return 0

    monkeypatch.setattr(extract_game_files, "main", extract)
    assert run_imports.STEPS[0].name == "extract"
    assert run_imports.STEPS[0].run(["--dry-run"]) == 0

    listed = sequences_from_art.load_list(sequences_from_art.LIST.read_text(encoding="utf-8"))
    files = building_sequences.files(listed.buildings)
    assert files, "the committed list names at least one building"
    assert calls == [["--dry-run", *extract_game_files.GAME_FILES, *tilesets.INIS, *files]]


@pytest.fixture
def civilians(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> pathlib.Path:
    """The folder of the game's files, with a list of one building that has two pictures."""
    monkeypatch.setattr(civilian_buildings, "EXTRACTED", tmp_path)
    listed = tmp_path / "list.toml"
    listed.write_text(
        'one_picture = []\n[theaters]\ncahut = "ta"\n[animations]\n[templates]\n', encoding="utf-8"
    )
    monkeypatch.setattr(civilian_buildings, "LIST", listed)
    return tmp_path


def test_the_second_step_takes_out_the_pictures_that_the_rules_name(
    civilians: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[list[str]] = []

    def extract(argv: list[str]) -> int:
        calls.append(argv)
        return 0

    monkeypatch.setattr(extract_game_files, "main", extract)
    (civilians / "rulesmd.ini").write_text("[CAHUT]\nImage=CASHED\n", encoding="utf-8")

    assert run_imports.STEPS[1].name == "civilian pictures"
    assert run_imports.STEPS[1].run(["--dry-run"]) == 0
    assert calls == [["--dry-run", "ctshed.shp", "cashed.shp"]]


@pytest.mark.usefixtures("civilians")
def test_the_second_step_reports_rules_that_arent_there(capsys: pytest.CaptureFixture[str]) -> None:
    assert run_imports.STEPS[1].run([]) == 1
    assert "rulesmd.ini" in capsys.readouterr().err


def test_the_extract_step_reports_a_broken_list(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A dry run reads the list first in the extract step, whose mistakes are a message, not a traceback."""
    broken = tmp_path / "list.toml"
    broken.write_text("[ticks]\n", encoding="utf-8")
    monkeypatch.setattr(sequences_from_art, "LIST", broken)

    assert run_imports.STEPS[0].run(["--dry-run"]) == 1
    assert capsys.readouterr().err.startswith("run_imports: list: expected the tables")


def test_a_file_of_ours_in_another_encoding_is_named(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The flags' list and upstream's chrome, for the placeholder images, and the rules, for the strings."""
    monkeypatch.setattr(run_imports, "REPO_ROOT", tmp_path)
    broken = tmp_path / "mods" / "yr" / "broken"
    broken.parent.mkdir(parents=True)
    broken.write_bytes(b"# \xfc\n")
    for name in ("LIST", "UPSTREAM_CHROME"):
        with monkeypatch.context() as patch:
            patch.setattr(ui_art, name, broken)
            assert run_imports.main(["--placeholders"]) == 1
        assert capsys.readouterr().err == f"run_imports: {broken}: not UTF-8 text, at byte 2\n"

    rules = broken.rename(broken.with_suffix(".yaml"))
    assert run_imports.main(["--placeholders"]) == 1
    assert capsys.readouterr().err == f"run_imports: {rules}: not UTF-8 text, at byte 2\n"
    assert list((tmp_path / "mods" / "yr").iterdir()) == [rules]


def test_a_list_in_another_encoding_is_named_by_both_its_readers(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    broken = tmp_path / "list.toml"
    broken.write_bytes(b"# \xfc\n")
    monkeypatch.setattr(sequences_from_art, "LIST", broken)
    monkeypatch.setattr(run_imports, "REPO_ROOT", tmp_path)

    assert run_imports.main(["--placeholders"]) == 1
    assert run_imports.STEPS[0].run(["--dry-run"]) == 1
    assert capsys.readouterr().err == f"run_imports: {broken}: not UTF-8 text, at byte 2\n" * 2
    assert not (tmp_path / "mods").exists()


def _have_the_engine_list(monkeypatch: pytest.MonkeyPatch, blank: str) -> list[list[str]]:
    """Have the engine's utility print `blank`; returns the commands that it is given."""
    commands: list[list[str]] = []

    def utility_stdout(repo_root: pathlib.Path, mod: str, arguments: collections.abc.Sequence[str]) -> str:
        assert (repo_root, mod) == (run_imports.REPO_ROOT, "yr")
        commands.append(list(arguments))
        return blank

    monkeypatch.setattr(extract_game_files, "utility_stdout", utility_stdout)
    return commands


def test_the_last_step_passes_when_every_sequence_shows_something(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    commands = _have_the_engine_list(monkeypatch, "")

    assert run_imports.STEPS[-1].name == "blank sequences"
    assert run_imports.STEPS[-1].run([]) == 0
    assert commands == [["--list-blank-sequences"]]
    assert capsys.readouterr().err == ""


def test_the_last_step_names_the_sequences_that_show_nothing(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _have_the_engine_list(monkeypatch, "SNOW: bunker.idle\nURBAN: bunker.make\n")

    assert run_imports.STEPS[-1].run([]) == 1
    assert capsys.readouterr().err == (
        "run_imports: no frame of these sequences shows anything:\n"
        "  SNOW: bunker.idle\n"
        "  URBAN: bunker.make\n"
    )


def test_the_last_step_reports_an_engine_that_fails(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def utility_stdout(*_arguments: object) -> str:
        raise extract_game_files.UtilityError("dotnet not found")

    monkeypatch.setattr(extract_game_files, "utility_stdout", utility_stdout)

    assert run_imports.STEPS[-1].run([]) == 1
    assert capsys.readouterr().err == "run_imports: dotnet not found\n"


def test_the_last_step_has_nothing_to_look_at_in_a_dry_run(monkeypatch: pytest.MonkeyPatch) -> None:
    commands = _have_the_engine_list(monkeypatch, "SNOW: bunker.idle\n")

    assert run_imports.STEPS[-1].run(["--dry-run"]) == 0
    assert commands == []


def test_main_runs_the_steps(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(run_imports, "REPO_ROOT", tmp_path)
    calls: list[tuple[str, list[str]]] = []
    monkeypatch.setattr(run_imports, "STEPS", (_step("a", 0, calls),))
    ftl = tmp_path / "mods" / "yr" / "fluent" / "imported" / "game.ftl"

    assert run_imports.main(["--dry-run"]) == 0
    assert calls == [("a", ["--dry-run"])]
    assert not ftl.exists()

    assert run_imports.main([]) == 0
    assert calls[-1] == ("a", [])
    assert ftl.exists(), "a real run lets the mod load before its first step"


def _makefile() -> str:
    """The repository's Makefile."""
    return (pathlib.Path(__file__).resolve().parents[2] / "Makefile").read_text(encoding="utf-8")


def test_the_makefile_recognises_a_placeholder() -> None:
    """check-imports looks for a phrase that each kind of placeholder holds: the text files' header and the
    images' note."""
    marker = re.search(r"grep -q -F '([^']+)'", _makefile())
    assert marker is not None, "check-imports greps for the placeholder note"
    assert marker.group(1) in run_imports.PLACEHOLDER_HEADER
    assert marker.group(1) in run_imports.PLACEHOLDER_NOTE


def test_the_steps_write_the_ground_before_what_stands_on_it() -> None:
    assert [step.name for step in run_imports.STEPS] == [
        "extract",
        "civilian pictures",
        "strings",
        "tilesets",
        "civilian buildings",
        "rules",
        "sounds",
        "music",
        "sequences",
        "particle systems",
        "ui art",
        "blank sequences",
    ]
    assert run_imports.STEPS[3].run is tilesets.main
    assert run_imports.STEPS[7].run is music_from_ini.main


def test_the_mod_loads_every_list_that_the_imports_write(tmp_path: pathlib.Path) -> None:
    """One that mod.yaml doesn't name, or names under another heading, would be written for nothing. Each is
    behind upstream's, over which it goes. The strings have a package of their own there, and the pictures
    are named in other files."""
    mod = (pathlib.Path(__file__).resolve().parents[2] / "mods/yr/mod.yaml").read_text(encoding="utf-8")
    loaded: dict[str, list[str]] = {}
    for line in mod.splitlines():
        if key := re.match(r"\w+(?=:)", line):
            files = loaded.setdefault(key[0].lower(), [])
        elif re.fullmatch(r"\t(ra2|yr)\|\S+\.yaml", line):
            files.append(line.strip())

    written: dict[str, set[str]] = {}
    for path in run_imports.placeholder_outputs(tmp_path):
        if path.suffix == ".yaml":
            folder = path.parents[1].name  # which is called as the heading is, but for the lists of sounds
            file = path.relative_to(tmp_path / "mods/yr").as_posix()
            written.setdefault(path.stem if folder == "audio" else folder, set()).add(f"yr|{file}")
    imported = {
        heading: [number for number, file in enumerate(files) if "/imported/" in file]
        for heading, files in loaded.items()
    }
    assert {
        heading: {loaded[heading][number] for number in numbers}
        for heading, numbers in imported.items()
        if numbers
    } == written
    for heading in written:
        behind = loaded[heading][imported[heading][0] :]
        assert not [file for file in behind if file.startswith("ra2|")], heading


def test_the_makefile_requires_every_imported_file(tmp_path: pathlib.Path) -> None:
    """check-imports refuses to build without any file the mod loads, which are the files a placeholder run
    writes; a file it doesn't list would stop the game where the mod first reads it instead."""
    listed = re.search(r"^IMPORTED_FILES = ((?:.*\\\n)*.*)$", _makefile(), re.MULTILINE)
    assert listed is not None, "the Makefile lists the imported files"
    required = set(listed.group(1).replace("\\\n", " ").split())
    placeholders = {
        path.relative_to(tmp_path).as_posix() for path in run_imports.placeholder_outputs(tmp_path)
    }
    assert required == placeholders
