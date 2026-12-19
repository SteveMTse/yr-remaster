"""Tests that the importers' command lines and committed tables reach the code that reads them."""

from __future__ import annotations

import json
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import miniyaml
import rules_from_ini as r
import run_imports
import sequences_from_art as s
from ini import parse_ini
from test_rules_from_ini import _art_file, _csf_file, _node, _plain
from test_sequences_from_art import write_inputs

ROOT = pathlib.Path(__file__).resolve().parents[2]

PSIONIC_RULES = """\
[InfantryTypes]
1=TSIRE
2=TSCION

[TSIRE]
ImmuneToPsionics=yes

[TSCION]
ImmuneToPsionics=yes
"""

GAS_RULES = """\
[General]
InfantryVirus=TANIM

[TGASA]
BehavesLike=Gas
Image=tpuffa
EndStateAI=8
StateAIAdvance=2
MaxEC=30
MaxDC=6
Damage=7
NextParticle=TGASB

[TGASB]
BehavesLike=Gas
Image=tpuffb
EndStateAI=4
StateAIAdvance=3
MaxEC=20
MaxDC=5
Damage=3
"""

GAS_ART = "[TANIM]\nSpawnsParticle=TGASA\nNumParticles=3\n"


def test_the_rules_importer_reads_what_each_actor_inherits(tmp_path: pathlib.Path) -> None:
    """A trait goes once, from the actor that declares it: a second removal would stop the rules loading."""
    rules = tmp_path / "rulesmd.ini"
    rules.write_text(PSIONIC_RULES, encoding="utf-8")
    index = tmp_path / "index.json"
    actors = {name: _node(Berserkable=_node()) for name in ("tsire", "tscion")}
    shapes = {"tsire": [["Berserkable", None]], "tscion": [["Inherits", "tsire"]]}
    index.write_text(json.dumps({"actors": actors, "weapons": {}, "shapes": shapes}), encoding="utf-8")
    output = tmp_path / "out" / "rules.yaml"

    code = r.main(
        [
            "--rules", str(rules), "--art", str(_art_file(tmp_path)), "--csf", str(_csf_file(tmp_path)),
            "--index", str(index), "--rules-output", str(output),
            "--weapons-output", str(tmp_path / "out" / "weapons.yaml"),
        ]
    )  # fmt: skip

    assert code == 0
    text = output.read_text(encoding="utf-8")
    assert "tsire:\n\t-Berserkable:\n" in text
    assert "tscion" not in text


@pytest.mark.parametrize("option", ["--output", "--buildings-output", "--effects-output"])
def test_the_art_importer_refuses_an_output_git_would_track(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str], option: str
) -> None:
    """Each output holds the game's data, so none may go where a commit would take it."""
    tracked = ROOT / "mods" / "yr" / "sequences" / "x.yaml"

    code = s.main([*write_inputs(tmp_path), option, str(tracked), "--dry-run"])

    assert code == 1
    assert capsys.readouterr().err.startswith("sequences_from_art: ")


def test_the_placeholders_name_every_effect_the_list_names(tmp_path: pathlib.Path) -> None:
    """Without the game's files, the mod's lint must still find the sequences the effects' weapons name."""
    outputs = run_imports.placeholder_outputs(tmp_path)
    text = outputs[tmp_path / "mods/yr/sequences/imported/effects.yaml"].decode("utf-8")

    listed = s.load_list(s.LIST.read_text(encoding="utf-8"))
    images = sorted(effect.image for effect in listed.effects)
    assert images
    assert [line for line in text.splitlines() if line and not line.startswith("#")] == [
        line for image in images for line in (f"{image}:", "\tidle:", f"\t\tFilename: {image}.shp")
    ]


def test_the_committed_gas_rows_give_each_cloud_its_own_particle() -> None:
    """The first cloud takes the chain's first particle and the late cloud its second."""
    cloud = _node(**{"Warhead@1Gas": _node("SpawnGas")})
    pulse = _node(**{"Warhead@1Dam": _node("CellDamage", Damage=_node("10"))})
    weapons = {"VirusCloud": cloud, "VirusCloudLate": cloud, "VirusPuff": pulse, "VirusPuffLate": pulse}
    _, weapon_nodes = r.index_from_json(json.dumps({"actors": {}, "weapons": weapons}))
    mapping = r.load_mapping((ROOT / "tools" / "import" / "ini_mapping.toml").read_text(encoding="utf-8"))
    tree: miniyaml.Tree = {}

    r.import_gas(
        parse_ini(GAS_RULES), parse_ini(GAS_ART), mapping, weapon_nodes,
        tree=tree, summary=r.ImportSummary(), string_keys=frozenset(),
    )  # fmt: skip

    written = _plain(tree)
    first = written["VirusCloud"]["Warhead@1Gas"][1]
    late = written["VirusCloudLate"]["Warhead@1Gas"][1]
    assert (first["Lifetime"], first["Count"]) == ("30", "3")
    assert late["Lifetime"] == "20"
    assert "Count" not in late
    assert written["VirusPuff"]["Warhead@1Dam"][1]["Damage"] == "7"
    assert written["VirusPuffLate"]["Warhead@1Dam"][1]["Damage"] == "3"
