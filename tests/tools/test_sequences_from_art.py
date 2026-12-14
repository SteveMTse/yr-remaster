"""Tests for tools/import/sequences_from_art.py, with a list and art rules of our own making."""

from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))
import ini
import miniyaml
import sequences_from_art as s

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


def test_a_good_list_loads() -> None:
    """The list's speeds and its soldiers, in file order, are what the importer works from."""
    loaded = s.load_list(GOOD_LIST)
    assert loaded.ticks == {"stand": 80, "undeploy": 60}
    assert loaded.images == (("tgi", "TGIART"), ("tdog", "TDOGART"))


def test_text_that_isnt_toml_is_refused() -> None:
    """A broken list is reported as the list's fault, not as a TOML error the importer doesn't catch."""
    assert load_error("[ticks").startswith("list: ")


@pytest.mark.parametrize(
    ("text", "message"),
    [
        pytest.param("", "list: expected the tables infantry and ticks, found nothing", id="empty"),
        pytest.param(
            "[ticks]\nstand = 80\n",
            "list: expected the tables infantry and ticks, found ticks",
            id="no infantry",
        ),
        pytest.param(
            GOOD_LIST + "\n[extra]\nx = 1\n",
            "list: expected the tables infantry and ticks, found extra, infantry, ticks",
            id="extra table",
        ),
        pytest.param("ticks = 5\n\n" + ROW, "list: ticks: not a table", id="ticks not a table"),
        pytest.param(
            "[ticks]\nwalk = 80\n\n" + ROW, "list: ticks: walk: not a sequence name", id="unknown tick"
        ),
        *(
            pytest.param(
                f"[ticks]\nstand = {value}\n\n" + ROW,
                "list: ticks: stand: not a whole number above 0",
                id=f"tick {value}",
            )
            for value in ("0", "-5", "true", "1.5", '"80"')
        ),
        pytest.param("infantry = []\n\n" + TICKS, "list: infantry: no rows", id="no rows"),
        pytest.param(
            "infantry = [1, 2]\n\n" + TICKS, "list: infantry: not a list of tables", id="rows not tables"
        ),
        pytest.param(
            TICKS + '[infantry]\nimage = "tgi"\nart = "TGIART"\n',
            "list: infantry: not a list of tables",
            id="one table",
        ),
        pytest.param(
            TICKS + '[[infantry]]\nimage = "tgi"\n',
            "list: infantry row 1: expected the keys art and image, found image",
            id="no art",
        ),
        pytest.param(
            TICKS + ROW + 'extra = "x"\n',
            "list: infantry row 1: expected the keys art and image, found art, extra, image",
            id="extra key",
        ),
        pytest.param(
            TICKS + '[[infantry]]\nimage = ""\nart = "TGIART"\n',
            "list: infantry row 1: image: not a non-empty string",
            id="empty image",
        ),
        pytest.param(
            TICKS + '[[infantry]]\nimage = "tgi"\nart = 5\n',
            "list: infantry row 1: art: not a non-empty string",
            id="art not text",
        ),
        pytest.param(
            TICKS + ROW + '\n[[infantry]]\nimage = "TGI"\nart = "TGIART"\n',
            "list: infantry row 2: image TGI repeats row 1",
            id="image twice",
        ),
    ],
)
def test_a_bad_list_is_refused(text: str, message: str) -> None:
    """Each fault is refused with a message naming it, so a broken list never half-imports."""
    assert load_error(text) == message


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
    infantry = s.InfantryList(ticks={}, images=(("tgi", art_section),))
    with pytest.raises(s.SequenceImportError) as caught:
        s.import_sequences(art(art_text), infantry)
    assert str(caught.value) == message


def test_placeholders_name_every_sequence_with_no_frames() -> None:
    """Without the game's files, the mod's lint must still find every sequence the soldiers' traits name."""
    tree = s.placeholder_tree(s.load_list(GOOD_LIST))
    assert list(tree) == ["tgi", "tdog"]
    for node in tree.values():
        assert node.value is None
        assert list(node.nodes) == list(s.SEQUENCE_NAMES)
        assert all(child == miniyaml.Node(None, {}) for child in node.nodes.values())


def write_inputs(tmp_path: pathlib.Path, art_text: str = ART) -> list[str]:
    """Command-line options naming art rules and a list written under `tmp_path`, and an output there."""
    art_file = tmp_path / "artmd.ini"
    art_file.write_text(art_text, encoding="utf-8")
    list_file = tmp_path / "list.toml"
    list_file.write_text(GOOD_LIST, encoding="utf-8")
    return ["--art", str(art_file), "--list", str(list_file), "--output", str(output(tmp_path))]


def output(tmp_path: pathlib.Path) -> pathlib.Path:
    """Where `write_inputs` sends the sequences, in a folder the importer has to make."""
    return tmp_path / "out" / "infantry.yaml"


def test_main_writes_the_sequences(tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    """The file the mod loads is the header and the imported sequences, and the summary counts them."""
    assert s.main(write_inputs(tmp_path)) == 0
    assert output(tmp_path).read_text(encoding="utf-8") == s.HEADER + EXPECTED_RENDER
    assert capsys.readouterr().out.splitlines() == ["2 images, 6 sequences", f"wrote {output(tmp_path)}"]


def test_main_dry_run_writes_nothing(tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    """A dry run reports what it would write and leaves the mod's file alone."""
    assert s.main([*write_inputs(tmp_path), "--dry-run"]) == 0
    assert not output(tmp_path).parent.exists()
    assert capsys.readouterr().out.splitlines() == [
        "2 images, 6 sequences",
        f"would write {output(tmp_path)}",
    ]


def test_main_reports_missing_art_rules(tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Without the art rules the importer fails with its own message and writes nothing."""
    options = write_inputs(tmp_path)
    (tmp_path / "artmd.ini").unlink()
    assert s.main(options) == 1
    assert not output(tmp_path).parent.exists()
    assert capsys.readouterr().err.startswith("sequences_from_art: ")
