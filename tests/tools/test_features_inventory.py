"""Tests for tools/import/features_inventory.py, on small rules of our own."""

from __future__ import annotations

import json
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))

import features_inventory as f
import ini

RULES = """\
[Countries]
1=Northland
2=Eastland
3=Mindland
4=Nobody
5=Ghost

[Northland]
Side=GDI

[Eastland]
Side=Nod

[Mindland]
Side=ThirdSide

[Nobody]
Flag=none

[InfantryTypes]
1=TINFANTRY
2=TSEER
3=TCIVILIAN

[TINFANTRY]
Owner=Northland, Eastland,Mindland
ForbiddenHouses= Eastland

[TSEER]
Owner=Northland,Mindland
RequiredHouses=Mindland , Nowhere

[VehicleTypes]
1=TCRAWLER

[TCRAWLER]
Owner=Eastland,Atlantis

[SuperWeaponTypes]
1=TBlastSpecial
"""


def _rules(text: str = RULES) -> ini.IniFile:
    return ini.parse_ini(text, "rulesmd.ini")


def _owners(name: str) -> tuple[str, ...]:
    rules = _rules()
    section = rules.section(name)
    assert section is not None
    return f.owner_sides(section, f.country_sides(rules))


def test_country_sides() -> None:
    assert f.country_sides(_rules()) == {"northland": "GDI", "eastland": "Nod", "mindland": "ThirdSide"}


def test_owner_sides_follow_owner_required_and_forbidden_houses() -> None:
    assert _owners("TINFANTRY") == ("GDI", "ThirdSide")
    assert _owners("TSEER") == ("ThirdSide",)
    assert _owners("TCRAWLER") == ("Nod",), "unknown countries are skipped"


def test_sides_are_ordered_known_first_then_alphabetically() -> None:
    rules = _rules(
        "[Countries]\n1=A\n2=B\n3=C\n4=D\n[A]\nSide=Zeta\n[B]\nSide=ThirdSide\n[C]\nSide=GDI\n[D]\nSide=Alpha\n"
        "[X]\nOwner=A,B,C,D,C\n"
    )
    section = rules.section("X")
    assert section is not None
    assert f.owner_sides(section, f.country_sides(rules)) == ("GDI", "ThirdSide", "Alpha", "Zeta")


def test_build_without_notes() -> None:
    document = f.build(_rules(), {"tinfantry", "tcrawler"}, {})
    assert document.startswith(f.HEADER)
    assert document.endswith(" |\n")
    assert not document.endswith("\n\n")
    lines = document.splitlines()
    assert "## Infantry (3 types)" in lines
    assert "## Aircraft (0 types)" in lines
    assert "## Countries (5 types)" in lines
    assert "| `TINFANTRY` | GDI, ThirdSide | Y |  |  | todo |" in lines
    assert "| `TSEER` | ThirdSide | N |  |  | todo |" in lines
    assert "| `TCIVILIAN` | — | N |  |  | todo |" in lines
    assert "| `TBlastSpecial` | — | N |  |  | todo |" in lines
    assert "| `Eastland` | Nod | — |  |  | todo |" in lines
    assert "| `Nobody` | — | — |  |  | todo |" in lines
    assert "| `Ghost` | — | — |  |  | todo |" in lines
    header = "| " + " | ".join(f.COLUMNS) + " |"
    assert lines.count(header) == len(f.SECTIONS) + 1


def test_notes_survive_a_rebuild() -> None:
    first = f.build(_rules(), set(), {})
    edited = first.replace(
        "| `TSEER` | ThirdSide | N |  |  | todo |",
        "| `TSEER` | ThirdSide | N | mind control | M4 | missing |",
    ).replace("| `Eastland` | Nod | — |  |  | todo |", "| `Eastland` | Nod | — | faction | M3 | upstream |")
    notes = f.read_notes(edited)
    assert notes[("Infantry", "TSEER")] == ("mind control", "M4", "missing")
    assert notes[("Countries", "Eastland")] == ("faction", "M3", "upstream")
    assert notes[("Infantry", "TINFANTRY")] == ("", "", "todo")
    rebuilt = f.build(_rules(), {"tseer"}, notes)
    assert "| `TSEER` | ThirdSide | Y | mind control | M4 | missing |" in rebuilt.splitlines()


def test_notes_belong_to_their_section() -> None:
    text = "## Vehicles (1 types)\n\n| `TINFANTRY` | — | N | tank note | M3 | x |\n"
    assert f.read_notes(text) == {("Vehicles", "TINFANTRY"): ("tank note", "M3", "x")}
    rebuilt = f.build(_rules(), set(), f.read_notes(text))
    assert "| `TINFANTRY` | GDI, ThirdSide | N |  |  | todo |" in rebuilt.splitlines()


def test_read_notes_ignores_other_lines_and_checks_rows() -> None:
    assert f.read_notes("# Title\n\n| ID | a |\n| --- |\ntext\n") == {}
    with pytest.raises(f.InventoryError, match="line 2: expected 6 cells"):
        f.read_notes("## Infantry\n| `TINFANTRY` | a | b |\n")


@pytest.mark.parametrize("note", ["a | b", "a\nb"])
def test_notes_must_fit_a_cell(note: str) -> None:
    with pytest.raises(f.InventoryError, match="can't contain"):
        f.build(_rules(), set(), {("Infantry", "TINFANTRY"): (note, "", "")})


def test_main(tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    rules = tmp_path / "rulesmd.ini"
    rules.write_bytes(RULES.encode("cp1252"))
    index = tmp_path / "index.json"
    index.write_text(json.dumps({"actors": {"tinfantry": {}}, "weapons": {}}), encoding="utf-8")
    output = tmp_path / "FEATURES.md"
    arguments = ["--rules", str(rules), "--index", str(index), "--output", str(output)]

    assert f.main([*arguments, "--dry-run"]) == 0
    assert not output.exists()
    assert capsys.readouterr().out == f"10 rows, 0 with notes kept -> {output} (dry run)\n"

    assert f.main(arguments) == 0
    assert capsys.readouterr().out == f"10 rows, 0 with notes kept -> {output}\n"
    assert "| `TINFANTRY` | GDI, ThirdSide | Y |" in output.read_text(encoding="utf-8")

    output.write_text(
        output.read_text(encoding="utf-8").replace(
            "| `TCRAWLER` | Nod | N |  |  | todo |", "| `TCRAWLER` | Nod | N | x | M3 | y |"
        ),
        encoding="utf-8",
    )
    assert f.main(arguments) == 0
    assert capsys.readouterr().out == f"10 rows, 10 with notes kept -> {output}\n"
    assert "| `TCRAWLER` | Nod | N | x | M3 | y |" in output.read_text(encoding="utf-8")


def test_main_reports_errors(tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert f.main(["--rules", str(tmp_path / "none.ini"), "--index", str(tmp_path / "none.json")]) == 1
    assert capsys.readouterr().err.startswith("features_inventory: ")


@pytest.mark.parametrize("damaged", ["index.json", "FEATURES.md"])
def test_main_names_a_file_in_another_encoding(
    damaged: str, tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The index and the inventory it keeps the notes of are UTF-8; the inventory is left as it is."""
    rules = tmp_path / "rulesmd.ini"
    rules.write_bytes(RULES.encode("cp1252"))
    index = tmp_path / "index.json"
    index.write_text(json.dumps({"actors": {}, "weapons": {}}), encoding="utf-8")
    output = tmp_path / "FEATURES.md"
    broken = tmp_path / damaged
    broken.write_bytes(b"| \xfc |")

    assert f.main(["--rules", str(rules), "--index", str(index), "--output", str(output)]) == 1
    assert capsys.readouterr().err == f"features_inventory: {broken}: not UTF-8 text, at byte 2\n"
    assert broken.read_bytes() == b"| \xfc |"


def test_main_asks_the_engine_for_the_actors(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[pathlib.Path, str, str]] = []

    def load_index(
        repo_root: pathlib.Path, *, mod: str, dotnet: str
    ) -> tuple[dict[str, object], dict[str, object]]:
        calls.append((repo_root, mod, dotnet))
        return {"TCRAWLER": object()}, {}

    monkeypatch.setattr(f, "load_index", load_index)
    rules = tmp_path / "rulesmd.ini"
    rules.write_bytes(RULES.encode("cp1252"))
    output = tmp_path / "FEATURES.md"
    assert f.main(["--rules", str(rules), "--output", str(output), "--mod", "m", "--dotnet", "dn"]) == 0
    assert calls == [(f.REPO_ROOT, "m", "dn")]
    assert "| `TCRAWLER` | Nod | Y |" in output.read_text(encoding="utf-8")
