"""tools/import/music_from_ini.py: our list of the expansion's music, from made-up tracks."""

from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))

import music_from_ini
from ini import parse_ini
from miniyaml import Node
from music_from_ini import Track, entries_of, tracks_of
from test_csf import _table

THEMES = """
[Themes]
1=Marching
2=Resting
3=Waiting
4=Drumming

[Marching]
Name=THEME:Marching
Sound=MarchGo
Normal=yes

[Resting]
Name=THEME:Resting
Sound=resting
Normal=no
Repeat=yes

[Drumming]
Name=THEME:Drumming
Normal=yes
"""


def track(name: str, key: str, *, is_shown: bool = True) -> Track:
    return Track(name, key, f"theme:{name}", is_shown)


def titles_of(*tracks: Track, **titles: str) -> dict[str, tuple[str | None, bool]]:
    """Each entry's title, and whether it is hidden."""
    entries, _ = entries_of(tracks, {f"theme:{name}": title for name, title in titles.items()})
    assert all(entry.nodes["Extension"].value == "wav" for entry in entries.values())
    return {key: (entry.value, "Hidden" in entry.nodes) for key, entry in entries.items()}


def test_the_tracks_with_a_file_are_read_in_the_lists_order() -> None:
    tracks, left_out = tracks_of(parse_ini(THEMES, "themes.ini"))
    assert tracks == [
        Track("Marching", "marchgo", "theme:marching", True),
        Track("Resting", "resting", "theme:resting", False),
    ]
    assert left_out == ["track Waiting: no section", "track Drumming: no Sound"]


@pytest.mark.parametrize(
    ("lines", "is_shown"),
    [
        pytest.param("Normal=yes\n", True, id="yes"),
        pytest.param("Normal=1\n", True, id="one"),
        pytest.param("Normal=false\n", False, id="no"),
        pytest.param("Normal=perhaps\n", True, id="what is neither"),
        pytest.param("", True, id="it doesn't say"),
    ],
)
def test_the_music_player_shows_a_track_that_doesnt_refuse_it(lines: str, is_shown: bool) -> None:
    tracks, _ = tracks_of(parse_ini(f"[Themes]\n1=Song\n[Song]\nSound=song\n{lines}", "themes.ini"))
    assert tracks == [Track("Song", "song", "", is_shown)]


def test_a_list_without_tracks_gives_none() -> None:
    assert tracks_of(parse_ini("[Other]\n1=Song\n", "themes.ini")) == ([], [])


def test_a_track_is_known_by_its_file_and_shown_by_its_title() -> None:
    assert titles_of(track("song", "sng01"), song=" The \r\n Song ") == {"sng01": ("The Song", False)}


@pytest.mark.parametrize(
    ("is_shown", "titles", "title", "told"),
    [
        pytest.param(False, {"theme:song": "The Song"}, "The Song", [], id="not shown"),
        pytest.param(False, {}, "sng01", [], id="not shown and no title"),
        pytest.param(True, {}, "sng01", ["track song: no title"], id="no title"),
        pytest.param(True, {"theme:song": " "}, "sng01", ["track song: no title"], id="an empty title"),
    ],
)
def test_a_track_that_the_music_player_has_no_use_for_is_hidden(
    is_shown: bool, titles: dict[str, str], title: str, told: list[str]
) -> None:
    entries, untitled = entries_of([track("song", "sng01", is_shown=is_shown)], titles)
    hidden = Node(title, {"Extension": Node("wav", {}), "Hidden": Node("true", {})})
    assert (entries, untitled) == ({"sng01": hidden}, told)


FIRST, SECOND = track("first", "same"), track("second", "same")
FIRST_HIDDEN, SECOND_HIDDEN = (track(name, "same", is_shown=False) for name in ("first", "second"))
OTHER = track("other", "another")


@pytest.mark.parametrize(
    ("tracks", "entry"),
    [
        pytest.param([FIRST, SECOND], ("First", False), id="both shown"),
        pytest.param([FIRST, SECOND_HIDDEN], ("First", False), id="the first shown"),
        pytest.param([FIRST_HIDDEN, SECOND], ("Second", False), id="the second shown"),
        pytest.param([FIRST_HIDDEN, SECOND_HIDDEN], ("First", True), id="none shown"),
    ],
)
def test_two_tracks_with_one_file_are_one_entry(tracks: list[Track], entry: tuple[str, bool]) -> None:
    entries = titles_of(*tracks, OTHER, first="First", second="Second", other="Other")
    assert entries == {"same": entry, "another": ("Other", False)}


@pytest.mark.parametrize("tracks", [[FIRST, SECOND], [SECOND, FIRST]])
def test_a_track_without_a_title_isnt_hidden_where_its_file_is_shown(tracks: list[Track]) -> None:
    entries, untitled = entries_of([*tracks, OTHER], {"theme:first": "First"})
    assert (entries["same"].value, "Hidden" in entries["same"].nodes) == ("First", False)
    assert untitled == ["track other: no title"]


@pytest.mark.parametrize(
    ("tracks", "keys"),
    [
        pytest.param([FIRST, OTHER, SECOND], ["same", "another"], id="the first shown"),
        pytest.param([FIRST_HIDDEN, OTHER, SECOND], ["another", "same"], id="the second shown"),
        pytest.param([FIRST_HIDDEN, OTHER, SECOND_HIDDEN], ["same", "another"], id="none shown"),
    ],
)
def test_the_entry_of_two_tracks_stands_where_the_one_does_that_counts(
    tracks: list[Track], keys: list[str]
) -> None:
    assert list(titles_of(*tracks, first="First", second="Second", other="Other")) == keys


# Command line -----------------------------------------------------------------


@pytest.fixture
def repo(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> pathlib.Path:
    """A checkout with what the extract step takes out of the game's archives."""
    monkeypatch.setattr(music_from_ini, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(music_from_ini, "EXTRACTED", tmp_path / "generated/extract")
    monkeypatch.setattr(music_from_ini, "OUTPUT", tmp_path / "mods/yr/audio/imported/music.yaml")
    extracted = tmp_path / "generated/extract"
    extracted.mkdir(parents=True)
    (extracted / "thememd.ini").write_text(THEMES, encoding="utf-8")
    strings = _table([("THEME:Marching", [("The March", None)]), ("THEME:Resting", [("A Rest", None)])])
    (extracted / "ra2md.csf").write_bytes(strings)
    return tmp_path


def test_the_command_writes_the_list(repo: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert music_from_ini.main([]) == 0
    assert (repo / "mods/yr/audio/imported/music.yaml").read_text(encoding="utf-8") == (
        music_from_ini.HEADER
        + "\nmarchgo: The March\n\tExtension: wav\n"
        + "\nresting: A Rest\n\tExtension: wav\n\tHidden: true\n"
    )
    assert capsys.readouterr().out.splitlines() == [
        "left out: track Waiting: no section",
        "left out: track Drumming: no Sound",
        "wrote 2 tracks, 1 of them hidden",
    ]


def test_the_command_tells_which_track_has_no_title(
    repo: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    themes = THEMES + "[Waiting]\nSound=waiting\n[Drumming]\nSound=resting\n"
    (repo / "generated/extract/thememd.ini").write_text(themes, encoding="utf-8")
    assert music_from_ini.main([]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "hidden: track Waiting: no title",
        "hidden: track Drumming: no title",
        "wrote 3 tracks, 2 of them hidden",
    ]


def test_the_files_may_lie_elsewhere_and_the_list_keeps_its_order(repo: pathlib.Path) -> None:
    themes, output = repo / "other.ini", repo / "mods/yr/audio/imported/other.yaml"
    swapped = THEMES.replace("1=Marching\n2=Resting\n", "1=Resting\n2=Marching\n")
    themes.write_text(swapped, encoding="utf-8")
    strings = (repo / "generated/extract/ra2md.csf").rename(repo / "other.csf")
    files = ["--themes", str(themes), "--strings", str(strings), "--output", str(output)]
    assert music_from_ini.main(files) == 0
    text = output.read_text(encoding="utf-8")
    assert text.index("\nresting: A Rest\n") < text.index("\nmarchgo: The March\n")


def test_a_dry_run_writes_nothing(repo: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert music_from_ini.main(["--dry-run"]) == 0
    assert "would write 2 tracks" in capsys.readouterr().out
    assert not (repo / "mods").exists()


@pytest.mark.parametrize("file", ["thememd.ini", "ra2md.csf"])
def test_a_file_that_isnt_there_is_an_error(
    repo: pathlib.Path, capsys: pytest.CaptureFixture[str], file: str
) -> None:
    (repo / "generated/extract" / file).unlink()
    assert music_from_ini.main([]) == 1
    error = capsys.readouterr().err
    assert error.startswith("music_from_ini: ")
    assert file in error
    assert not (repo / "mods").exists()


@pytest.mark.parametrize(
    ("file", "content", "message"),
    [
        pytest.param("ra2md.csf", b"no table", "expected tag b' FSC'", id="the strings"),
        pytest.param(
            "thememd.ini", THEMES.replace("MarchGo", "a:b").encode(), "cannot write 'a:b'", id="a name"
        ),
        pytest.param(
            "thememd.ini",
            THEMES.replace("[Marching]", "[MARCHING]\nSound=other\n[marching]").encode(),
            "matches 'MARCHING' and 'marching' only by letter case",
            id="a track with two sections",
        ),
    ],
)
def test_what_cant_be_understood_is_an_error(
    repo: pathlib.Path, capsys: pytest.CaptureFixture[str], file: str, content: bytes, message: str
) -> None:
    (repo / "generated/extract" / file).write_bytes(content)
    assert music_from_ini.main([]) == 1
    error = capsys.readouterr().err
    assert error.startswith("music_from_ini: ")
    assert message in error
    assert not (repo / "mods").exists()


def test_nothing_is_written_where_git_would_see_it(
    repo: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert music_from_ini.main(["--output", str(repo / "mods/yr/audio/music.yaml")]) == 1
    assert "importers write only under" in capsys.readouterr().err
    assert not (repo / "mods").exists()
