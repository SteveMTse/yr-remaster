"""Tests for tools/import/sequences_from_art.py, with a list and art rules of our own making."""

from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))
import content_spec
import ini
import miniyaml
import rules_from_ini as r
import sequences_from_art as s
import shp
from building_sequences import Building, BuildingSequence
from effect_sequences import Effect
from particles import AnimationKey

GOOD_LIST = """\
[ticks]
stand = 80
undeploy = 60

[[infantry]]
image = "tgi"
art = "TGIART"

[[infantry]]
image = "tdog"
art = "TDOGART"

[[building]]
image = "tb"
art = "TBART"

[[building.sequence]]
name = "make"
key = "Buildup"
file = "tbmk.shp"

[[building.sequence]]
name = "dish"
key = "ActiveAnim"
file = "tb_a.shp"
"""

ART = """\
[TGIART]
Sequence=TGISequence

[TDOGART]
Sequence=TDogSequence

[TGISequence]
Ready=0,1,1
Walk=8,6,6
FireUp=20,2,6
Deploy=100,4,0

[TDogSequence]
Ready=0,1,1

[TBART]
Foundation=2x3
Buildup=TBMK
ActiveAnim=TB_A

[TB_A]
LoopStart=2
LoopEnd=6
Shadow=yes
"""

# The building's two files: 20 frames of build-up and shadows, 16 of loop and shadows.
FRAME_COUNTS = {"tbmk.shp": 20, "tb_a.shp": 16}

EXPECTED_BUILDINGS = """
tb:
\tDefaults:
\t\tOffset: 15, -37, 37
\tmake:
\t\tLength: 10
\t\tShadowStart: 10
\tdish:
\t\tStart: 2
\t\tLength: 4
\t\tShadowStart: 10
\t\tTick: 40
"""


EXPECTED_RENDER = """
tdog:
\tstand:
\t\tStart: 0
\t\tLength: 1
\t\tFacings: 8
\t\tTick: 80

tgi:
\tstand:
\t\tStart: 0
\t\tLength: 1
\t\tFacings: 8
\t\tTick: 80
\trun:
\t\tStart: 8
\t\tLength: 6
\t\tFacings: 8
\tshoot:
\t\tStart: 20
\t\tLength: 2
\t\tFacings: 8
\t\tStride: 6
\tdeploy:
\t\tStart: 100
\t\tLength: 4
\tundeploy:
\t\tFrames: 103, 102, 101, 100
\t\tLength: 4
\t\tTick: 60
"""


def load_error(text: str) -> str:
    """The message `load_list` refuses `text` with."""
    with pytest.raises(s.SequenceImportError) as caught:
        s.load_list(text)
    return str(caught.value)


def art(text: str = ART) -> ini.IniFile:
    """Art rules read from `text`."""
    return ini.parse_ini(text, "artmd.ini")


TICKS = "[ticks]\nstand = 80\nundeploy = 60\n\n"
ROW = '[[infantry]]\nimage = "tgi"\nart = "TGIART"\n'
BUILDING = """
[[building]]
image = "tb"
art = "TBART"

[[building.sequence]]
name = "make"
key = "Buildup"
file = "tbmk.shp"
"""


def test_a_good_list_loads() -> None:
    """The list's speeds and its soldiers, in file order, are what the importer works from."""
    loaded = s.load_list(GOOD_LIST)
    assert loaded.ticks == {"stand": 80, "undeploy": 60}
    assert loaded.soldiers == (s.Soldier("tgi", "TGIART"), s.Soldier("tdog", "TDOGART"))
    assert loaded.buildings == (
        Building(
            "tb",
            "TBART",
            (
                BuildingSequence("make", "Buildup", "tbmk.shp"),
                BuildingSequence("dish", "ActiveAnim", "tb_a.shp"),
            ),
        ),
    )


def test_text_that_isnt_toml_is_refused() -> None:
    """A broken list is reported as the list's fault, not as a TOML error the importer doesn't catch."""
    assert load_error("[ticks").startswith("list: ")


TABLES = "list: expected the tables building, infantry and ticks, and maybe effect, found"


@pytest.mark.parametrize(
    ("text", "message"),
    [
        pytest.param("", f"{TABLES} nothing", id="empty"),
        pytest.param("[ticks]\nstand = 80\n", f"{TABLES} ticks", id="no infantry"),
        pytest.param(TICKS + ROW, f"{TABLES} infantry, ticks", id="no building"),
        pytest.param(
            GOOD_LIST + "\n[extra]\nx = 1\n", f"{TABLES} building, extra, infantry, ticks", id="extra table"
        ),
        pytest.param("ticks = 5\n\n" + ROW + BUILDING, "list: ticks: not a table", id="ticks not a table"),
        pytest.param(
            "[ticks]\nwalk = 80\n\n" + ROW + BUILDING,
            "list: ticks: walk: not a sequence name",
            id="unknown tick",
        ),
        *(
            pytest.param(
                f"[ticks]\nstand = {value}\n\n" + ROW + BUILDING,
                "list: ticks: stand: not a whole number above 0",
                id=f"tick {value}",
            )
            for value in ("0", "-5", "true", "1.5", '"80"')
        ),
        pytest.param("infantry = []\n\n" + TICKS + BUILDING, "list: infantry: no rows", id="no rows"),
        pytest.param(
            "infantry = [1, 2]\n\n" + TICKS + BUILDING,
            "list: infantry: not a list of tables",
            id="rows not tables",
        ),
        pytest.param(
            TICKS + '[infantry]\nimage = "tgi"\nart = "TGIART"\n' + BUILDING,
            "list: infantry: not a list of tables",
            id="one table",
        ),
        pytest.param(
            TICKS + '[[infantry]]\nimage = "tgi"\n' + BUILDING,
            "list: infantry row 1: expected the keys art and image, and maybe unused, found image",
            id="no art",
        ),
        pytest.param(
            TICKS + ROW + 'extra = "x"\n' + BUILDING,
            "list: infantry row 1: expected the keys art and image, and maybe unused, "
            "found art, extra, image",
            id="extra key",
        ),
        pytest.param(
            TICKS + '[[infantry]]\nimage = ""\nart = "TGIART"\n' + BUILDING,
            "list: infantry row 1: image: not a non-empty string",
            id="empty image",
        ),
        pytest.param(
            TICKS + '[[infantry]]\nimage = "tgi"\nart = 5\n' + BUILDING,
            "list: infantry row 1: art: not a non-empty string",
            id="art not text",
        ),
        pytest.param(
            TICKS + ROW + '\n[[infantry]]\nimage = "TGI"\nart = "TGIART"\n' + BUILDING,
            "list: infantry row 2: image TGI repeats row 1",
            id="image twice",
        ),
        pytest.param(
            TICKS + ROW + 'unused = "deploy"\n' + BUILDING,
            "list: infantry row 1: unused: not a list of sequence names",
            id="unused not a list",
        ),
        pytest.param(
            TICKS + ROW + 'unused = ["Deploy"]\n' + BUILDING,
            "list: infantry row 1: unused: not a list of sequence names",
            id="unused names no sequence",
        ),
    ],
)
def test_a_bad_list_is_refused(text: str, message: str) -> None:
    """Each fault is refused with a message naming it, so a broken list never half-imports."""
    assert load_error(text) == message


def building(*, row: str = 'image = "tb"\nart = "TBART"\n', sequences: str = "") -> str:
    """A valid list whose one building is `row`, followed by `sequences` or else one good sequence."""
    sequence = sequences or '[[building.sequence]]\nname = "make"\nkey = "Buildup"\nfile = "tbmk.shp"\n'
    return TICKS + ROW + "\n[[building]]\n" + row + "\n" + sequence


SEQUENCE = '[[building.sequence]]\nname = "{name}"\nkey = "{key}"\nfile = "tbmk.shp"\n'


@pytest.mark.parametrize(
    ("text", "message"),
    [
        pytest.param("building = []\n\n" + TICKS + ROW, "list: building: no rows", id="no rows"),
        pytest.param(
            "building = [1]\n\n" + TICKS + ROW, "list: building: not a list of tables", id="rows not tables"
        ),
        pytest.param(
            TICKS + ROW + '\n[[building]]\nimage = "tb"\nart = "TBART"\n',
            "list: building row 1: expected the keys art, image and sequence, found art, image",
            id="no sequence",
        ),
        pytest.param(
            building(row='image = ""\nart = "TBART"\n'),
            "list: building row 1: image: not a non-empty string",
            id="empty image",
        ),
        pytest.param(
            building(row='image = "tb"\nart = ["TBART"]\n'),
            "list: building row 1: art: not a non-empty string",
            id="art not text",
        ),
        pytest.param(
            building()
            + '\n[[building]]\nimage = "TB"\nart = "TBART"\n\n'
            + SEQUENCE.format(name="make", key="Buildup"),
            "list: building row 2: image TB repeats row 1",
            id="image twice",
        ),
        pytest.param(
            TICKS + ROW + '\n[[building]]\nimage = "tb"\nart = "TBART"\nsequence = []\n',
            "list: building row 1: sequence: no rows",
            id="no sequences",
        ),
        pytest.param(
            TICKS + ROW + '\n[[building]]\nimage = "tb"\nart = "TBART"\nsequence = "make"\n',
            "list: building row 1: sequence: not a list of tables",
            id="sequences not tables",
        ),
        pytest.param(
            building(sequences='[[building.sequence]]\nname = "make"\nkey = "Buildup"\n'),
            "list: building row 1 sequence 1: expected the keys file, key and name, found key, name",
            id="no file",
        ),
        pytest.param(
            building(sequences='[[building.sequence]]\nname = "make"\nkey = 5\nfile = "tbmk.shp"\n'),
            "list: building row 1 sequence 1: key: not a non-empty string",
            id="key not text",
        ),
        pytest.param(
            building(
                sequences=SEQUENCE.format(name="make", key="Buildup")
                + "\n"
                + SEQUENCE.format(name="make", key="ActiveAnim")
            ),
            "list: building row 1 sequence 2: name make repeats sequence 1",
            id="name twice",
        ),
        pytest.param(
            building(sequences=SEQUENCE.format(name="dish", key="ActiveAnim") + "whole = false\n"),
            "list: building row 1 sequence 1: whole: not true",
            id="whole false",
        ),
        pytest.param(
            building(sequences=SEQUENCE.format(name="make", key="Buildup") + "whole = true\n"),
            "list: building row 1 sequence 1: whole: Buildup is no animation with a loop",
            id="whole build-up",
        ),
        pytest.param(
            building(sequences=SEQUENCE.format(name="idle", key="Body") + "whole = true\n"),
            "list: building row 1 sequence 1: whole: Body is no animation with a loop",
            id="whole body",
        ),
        pytest.param(
            building(sequences=SEQUENCE.format(name="idle", key="Body") + "depth = 0\n"),
            "list: building row 1 sequence 1: depth: not a whole number above 0",
            id="depth zero",
        ),
        pytest.param(
            building(sequences=SEQUENCE.format(name="idle", key="Body") + "depth = true\n"),
            "list: building row 1 sequence 1: depth: not a whole number above 0",
            id="depth true",
        ),
    ],
)
def test_a_bad_building_row_is_refused(text: str, message: str) -> None:
    """A building the list can't describe is refused before any of its art is read."""
    assert load_error(text) == message


def test_sequence_names_differing_in_case_are_two_sequences() -> None:
    """The engine finds a building's sequences by their exact names, so only an exact repeat collides."""
    sequences = (
        SEQUENCE.format(name="make", key="Buildup") + "\n" + SEQUENCE.format(name="Make", key="ActiveAnim")
    )
    loaded = s.load_list(building(sequences=sequences))
    assert [sequence.name for sequence in loaded.buildings[0].sequences] == ["make", "Make"]


def test_a_sequence_is_whole_only_when_its_row_says_so() -> None:
    sequences = (
        SEQUENCE.format(name="walls", key="SpecialAnim")
        + "whole = true\n\n"
        + SEQUENCE.format(name="dish", key="ActiveAnim")
    )
    loaded = s.load_list(building(sequences=sequences))
    assert [sequence.whole for sequence in loaded.buildings[0].sequences] == [True, False]


def test_a_sequence_has_a_depth_of_its_own_only_when_its_row_says_so() -> None:
    sequences = (
        SEQUENCE.format(name="idle", key="Body")
        + "depth = 2\n\n"
        + SEQUENCE.format(name="dish", key="ActiveAnim")
    )
    loaded = s.load_list(building(sequences=sequences))
    assert [sequence.depth for sequence in loaded.buildings[0].sequences] == [2, None]


def test_listed_soldiers_get_their_art_sequences_and_speeds() -> None:
    """Each soldier gets its art frames at the list's speeds, and an undeploy that reverses its deploy."""
    assert miniyaml.render(s.import_sequences(art(), s.load_list(GOOD_LIST)), "") == EXPECTED_RENDER


@pytest.mark.parametrize(
    ("art_section", "art_text", "message"),
    [
        pytest.param("NOART", ART, "tgi: no art section NOART", id="no art section"),
        pytest.param(
            "TGIART", "[TGIART]\nImage=TGI\n", "tgi: art section TGIART names no Sequence", id="no Sequence"
        ),
        pytest.param(
            "TGIART", "[TGIART]\nSequence=Missing\n", "tgi: no sequence section Missing", id="no sequence"
        ),
    ],
)
def test_art_that_doesnt_lead_to_a_sequence_section_is_refused(
    art_section: str, art_text: str, message: str
) -> None:
    """A soldier whose frames can't be found stops the import, instead of a soldier drawn with nothing."""
    infantry = s.ArtList(ticks={}, soldiers=(s.Soldier("tgi", art_section),), buildings=())
    with pytest.raises(s.SequenceImportError) as caught:
        s.import_sequences(art(art_text), infantry)
    assert str(caught.value) == message


def test_a_sequence_that_ours_never_show_is_left_out() -> None:
    """The art rules may list frames on which the image's file shows nothing."""
    listed = s.load_list(TICKS + ROW + 'unused = ["shoot"]\n' + BUILDING)
    assert list(s.import_sequences(art(ART), listed)["tgi"].nodes) == ["stand", "run", "deploy", "undeploy"]
    assert "shoot" not in s.placeholder_tree(listed)["tgi"].nodes


def test_an_unused_sequence_may_be_one_that_the_section_lacks() -> None:
    without, listed = (s.load_list(TICKS + ROW + u + BUILDING) for u in ("", 'unused = ["cheer"]\n'))
    assert s.import_sequences(art(ART), listed) == s.import_sequences(art(ART), without)


def test_placeholders_name_every_sequence_with_no_frames() -> None:
    """Without the game's files, the mod's lint must still find every sequence the soldiers' traits name."""
    tree = s.placeholder_tree(s.load_list(GOOD_LIST))
    assert list(tree) == ["tgi", "tdog"]
    for node in tree.values():
        assert node.value is None
        assert list(node.nodes) == list(s.SEQUENCE_NAMES)
        assert all(child == miniyaml.Node(None, {}) for child in node.nodes.values())


def write_inputs(tmp_path: pathlib.Path, art_text: str = ART) -> list[str]:
    """Options naming art rules, rules, a list and buildings' files written under `tmp_path`, and outputs."""
    art_file = tmp_path / "artmd.ini"
    art_file.write_text(art_text, encoding="utf-8")
    rules_file = tmp_path / "rulesmd.ini"
    rules_file.write_text("", encoding="utf-8")
    list_file = tmp_path / "list.toml"
    list_file.write_text(GOOD_LIST, encoding="utf-8")
    files = tmp_path / "extract"
    files.mkdir()
    for name, frames in FRAME_COUNTS.items():
        (files / name).write_bytes(shp.HEADER.pack(0, 60, 48, frames) + bytes(frames * shp.FRAME_HEADER_SIZE))
    return [
        "--art", str(art_file), "--rules", str(rules_file), "--list", str(list_file), "--files", str(files),
        "--output", str(output(tmp_path)), "--buildings-output", str(buildings_output(tmp_path)),
        "--effects-output", str(effects_output(tmp_path)),
    ]  # fmt: skip


def output(tmp_path: pathlib.Path) -> pathlib.Path:
    """Where `write_inputs` sends the soldiers' sequences, in a folder the importer has to make."""
    return tmp_path / "out" / "infantry.yaml"


def buildings_output(tmp_path: pathlib.Path) -> pathlib.Path:
    """Where `write_inputs` sends the buildings' sequences."""
    return tmp_path / "out" / "structures.yaml"


def effects_output(tmp_path: pathlib.Path) -> pathlib.Path:
    """Where `write_inputs` sends the effects' sequences."""
    return tmp_path / "out" / "effects.yaml"


def test_main_writes_the_sequences(tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    """The files the mod loads are the header and the imported sequences, and the summary counts them."""
    assert s.main(write_inputs(tmp_path)) == 0
    assert output(tmp_path).read_text(encoding="utf-8") == s.HEADER + EXPECTED_RENDER
    assert buildings_output(tmp_path).read_text(encoding="utf-8") == s.HEADER + EXPECTED_BUILDINGS
    assert effects_output(tmp_path).read_text(encoding="utf-8") == s.HEADER
    assert capsys.readouterr().out.splitlines() == [
        "2 images, 6 sequences",
        "1 buildings, 2 sequences",
        "0 effects",
        f"wrote {output(tmp_path)}, {buildings_output(tmp_path)} and {effects_output(tmp_path)}",
    ]


def test_main_dry_run_writes_nothing(tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    """A dry run reports what it would write and leaves the mod's files alone."""
    assert s.main([*write_inputs(tmp_path), "--dry-run"]) == 0
    assert not output(tmp_path).parent.exists()
    assert capsys.readouterr().out.splitlines() == [
        "2 images, 6 sequences",
        "1 buildings, 2 sequences",
        "0 effects",
        f"would write {output(tmp_path)}, {buildings_output(tmp_path)} and {effects_output(tmp_path)}",
    ]


def test_main_reports_missing_art_rules(tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Without the art rules the importer fails with its own message and writes nothing."""
    options = write_inputs(tmp_path)
    (tmp_path / "artmd.ini").unlink()
    assert s.main(options) == 1
    assert not output(tmp_path).parent.exists()
    assert capsys.readouterr().err.startswith("sequences_from_art: ")


def test_main_names_a_list_in_another_encoding(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    options = write_inputs(tmp_path)
    broken = tmp_path / "list.toml"
    broken.write_bytes(b"# \xfc\n")
    assert s.main(options) == 1
    assert not output(tmp_path).parent.exists()
    assert capsys.readouterr().err == f"sequences_from_art: {broken}: not UTF-8 text, at byte 2\n"


def test_main_names_a_buildings_file_that_isnt_an_shp(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A bad file stops the whole import, the soldiers' file too, with a message naming the file."""
    options = write_inputs(tmp_path)
    (tmp_path / "extract" / "tb_a.shp").write_bytes(b"\x01\x00" + bytes(30))
    assert s.main(options) == 1
    assert not output(tmp_path).parent.exists()
    assert capsys.readouterr().err == ("sequences_from_art: tb_a.shp: not an SHP in Tiberian Sun's format\n")


def test_main_reports_a_missing_buildings_file(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The extract step takes the listed files out; one it didn't is an error, not a frameless building."""
    options = write_inputs(tmp_path)
    (tmp_path / "extract" / "tbmk.shp").unlink()
    assert s.main(options) == 1
    assert not output(tmp_path).parent.exists()
    assert "tbmk.shp" in capsys.readouterr().err


COMMITTED_SEQUENCES = s.REPO_ROOT / "mods" / "yr" / "sequences"
UPSTREAM_SEQUENCES = s.REPO_ROOT / "mods" / "ra2" / "sequences"


def _fields(node: content_spec.YamlNode) -> dict[str, str | None]:
    """A sequence's fields. Where each ground has a file of its own, the temperate one is the `Filename`."""
    fields = {field.key: field.value for field in node.children}
    for field in node.children:
        if field.key == "TilesetFilenames":
            fields.update(("Filename", file.value) for file in field.children if file.key == "TEMPERATE")
    return fields


def _committed_sequences() -> dict[str, dict[str, dict[str, str | None]]]:
    """Each committed sequence's fields over its image's defaults, by image and sequence."""
    images: dict[str, dict[str, dict[str, str | None]]] = {}
    for path in sorted(COMMITTED_SEQUENCES.glob("*.yaml")):
        for image in content_spec.parse_miniyaml(path.read_text(encoding="utf-8"), str(path)):
            defaults = next((_fields(node) for node in image.children if node.key == "Defaults"), {})
            sequences = images.setdefault(image.key, {})
            for node in image.children:
                if node.key != "Defaults" and not node.key.startswith(("Inherits", "-")):
                    sequences[node.key] = defaults | _fields(node)

    return images


def test_each_listed_building_sequence_plays_the_listed_file() -> None:
    """The importer counts the listed file's frames; were the committed sequence to play another, its frame
    numbers would fit the wrong file."""
    committed = _committed_sequences()
    for building in s.load_list(s.LIST.read_text(encoding="utf-8")).buildings:
        for sequence in building.sequences:
            played = committed.get(building.image, {}).get(sequence.name, {}).get("Filename")
            assert played == sequence.file, f"{building.image} {sequence.name} plays {played}"


@pytest.mark.parametrize("name", ["idle", "damaged-idle", "make"])
def test_the_bunkers_plate_follows_the_grounds_depth(name: str) -> None:
    """A plate in the ground is drawn under whatever drives onto it only if its depth is the ground's from its
    top to its bottom: with a `ZRamp` of 1 and without the depth sprite that upstream's structures inherit.
    The build-up needs the same, as a sale plays it backwards while the vehicle inside drives out."""
    plate = _committed_sequences()["natbnk"][name]
    assert plate.get("ZRamp") == "1"
    assert plate.get("DepthSprite", "inherited") is None


def _images(path: pathlib.Path) -> list[content_spec.YamlNode]:
    return content_spec.parse_miniyaml(path.read_text(encoding="utf-8"), str(path))


def test_every_piece_of_a_low_bridge_gets_the_lift() -> None:
    """Upstream lifts a low bridge's pieces half a pixel above the ground, where HD showed the ground through
    every other row, and yr's defaults lift its template a pixel more (D-169). That reaches a piece only while
    it inherits the template and sets no offset of its own, so an upstream that renamed the template, or moved
    a piece off it, would undo the lift without an error."""
    upstream = [image for path in sorted(UPSTREAM_SEQUENCES.glob("*.yaml")) for image in _images(path)]
    inherits = {(image.key, f.value) for image in upstream for f in image.children if f.key == "Inherits"}
    heirs = [image for image in upstream if (image.key, "^bridge") in inherits]
    pieces = {image.key for image in upstream if image.key.startswith("lobrd")}
    assert pieces and {image.key for image in heirs} == pieces
    for image in heirs:
        for node in image.children:
            assert all(f.key != "Offset" for f in node.children), f"{image.key} {node.key} sets an offset"
    template = next(node for node in _images(COMMITTED_SEQUENCES / "defaults.yaml") if node.key == "^bridge")
    defaults = next(node for node in template.children if node.key == "Defaults")
    assert _fields(defaults).get("Offset") == "0, 0, 1.5"


def test_each_listed_soldier_has_committed_sequences() -> None:
    """The importer's frames complete the committed sequences; on their own they name no file."""
    committed = _committed_sequences()
    for soldier in s.load_list(s.LIST.read_text(encoding="utf-8")).soldiers:
        assert soldier.image in committed


def _images_shown(weapon: content_spec.YamlNode, warhead_type: str) -> list[str | None]:
    """The images that a weapon's warheads of one type show."""
    warheads = [node for node in weapon.children if node.value == warhead_type]
    return [field.value for warhead in warheads for field in warhead.children if field.key == "Image"]


def test_each_gas_weapon_shows_the_particle_whose_keys_it_takes() -> None:
    """A puff lives and pulses by its [[gas]] row's particle and looks like its image's [[effect]] row: were
    the two to name different links of the chain, a puff would last another particle's time."""
    mapping = r.load_mapping(s.LIST.with_name("ini_mapping.toml").read_text(encoding="utf-8"))
    effects = {effect.image: effect for effect in s.load_list(s.LIST.read_text(encoding="utf-8")).effects}
    path = s.REPO_ROOT / "mods" / "yr" / "weapons" / "virus.yaml"
    weapons = {
        node.key: node for node in content_spec.parse_miniyaml(path.read_text(encoding="utf-8"), str(path))
    }
    for row in mapping.gas_rows:
        [image] = _images_shown(weapons[row.weapon], "SpawnGas")
        assert image is not None
        assert effects[image] == Effect(image, row.animation, row.link)


EFFECTS = """
[[effect]]
image = "tdeath"
animation = "[General] TDeathKey"

[[effect]]
image = "tpuff"
animation = "[General] TDeathKey"
link = 1
"""


def test_good_list_has_no_effects() -> None:
    """A list without [[effect]] rows has no effects."""
    assert s.load_list(GOOD_LIST).effects == ()


def test_effects_rows_become_effects() -> None:
    """Each [[effect]] row becomes an Effect in file order."""
    assert s.load_list(GOOD_LIST + EFFECTS).effects == (
        Effect("tdeath", AnimationKey("General", "TDeathKey"), 0),
        Effect("tpuff", AnimationKey("General", "TDeathKey"), 1),
    )


def test_an_effect_row_may_name_its_image_alone() -> None:
    listed = s.load_list(GOOD_LIST + '\n[[effect]]\nimage = "tarrow"\n')
    assert listed.effects == (Effect("tarrow", None, 0),)


@pytest.mark.parametrize(
    ("row", "message"),
    [
        pytest.param(
            '\n[[effect]]\nimage = "tdeath"\nlink = 1\n',
            "list: effect row 1: expected the key image, and maybe animation and then link, "
            "found image, link",
            id="link of no animation",
        ),
        pytest.param(
            '\n[[effect]]\nimage = "tdeath"\nanimation = "[General] K"\nspeed = 2\n',
            "list: effect row 1: expected the key image, and maybe animation and then link, "
            "found animation, image, speed",
            id="unknown key",
        ),
        pytest.param(
            '\n[[effect]]\nimage = ""\nanimation = "[General] K"\n',
            "list: effect row 1: image: not a non-empty string",
            id="empty image",
        ),
        pytest.param(
            '\n[[effect]]\nimage = "tdeath"\nanimation = "TDeathAnim"\n',
            "list: effect row 1: animation: expected a rules key as [Section] Key, found 'TDeathAnim'",
            id="animation without section",
        ),
        pytest.param(
            '\n[[effect]]\nimage = "tdeath"\nanimation = "[General]TDeathKey"\n',
            "list: effect row 1: animation: expected a rules key as "
            "[Section] Key, found '[General]TDeathKey'",
            id="animation without space",
        ),
        pytest.param(
            '\n[[effect]]\nimage = "tdeath"\nanimation = "[General] K"\nlink = 3\n',
            "list: effect row 1: link: not one of 0, 1, 2",
            id="link 3",
        ),
        pytest.param(
            '\n[[effect]]\nimage = "tdeath"\nanimation = "[General] K"\nlink = -1\n',
            "list: effect row 1: link: not one of 0, 1, 2",
            id="link -1",
        ),
        pytest.param(
            '\n[[effect]]\nimage = "tdeath"\nanimation = "[General] K"\nlink = true\n',
            "list: effect row 1: link: not one of 0, 1, 2",
            id="link true",
        ),
        pytest.param(
            '\n[[effect]]\nimage = "tdeath"\nanimation = "[General] K"\nlink = "1"\n',
            "list: effect row 1: link: not one of 0, 1, 2",
            id="link quoted",
        ),
        pytest.param(
            EFFECTS + '\n[[effect]]\nimage = "TDEATH"\nanimation = "[General] K"\n',
            "list: effect row 3: image TDEATH repeats row 1",
            id="image repeats in another case",
        ),
    ],
)
def test_bad_effect_rows_are_refused(row: str, message: str) -> None:
    """An effect row missing or mis-typing a key is refused."""
    assert load_error(GOOD_LIST + row) == message


def test_effect_key_not_a_list_of_tables() -> None:
    """Effects that aren't a list of tables are refused; the key comes first, since TOML gives a key after a
    table header to that table."""
    assert load_error("effect = [1, 2]\n\n" + GOOD_LIST) == "list: effect: not a list of tables"
