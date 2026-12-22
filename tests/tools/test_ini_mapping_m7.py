"""The rows the committed mapping table gives M7's missions: the crate with money, the triggers' blast and
how far a unit sees (docs/design/mission-player.md)."""

from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))

import rules_from_ini as r

MAPPING = r.load_mapping(
    (pathlib.Path(__file__).resolve().parents[2] / "tools" / "import" / "ini_mapping.toml").read_text(
        encoding="utf-8"
    )
)


def test_a_missions_crate_with_money_pays_the_sum_that_the_original_gives_in_missions() -> None:
    row = r.GeneralRow(
        "SoloCrateMoney",
        "GiveCashCrateAction",
        "Amount",
        "integer",
        section="CrateRules",
        actor="crate.money",
    )
    assert row in MAPPING.general_rows


def test_nobody_sees_farther_than_the_original_has_them_see() -> None:
    assert {row.conversion for row in MAPPING.actor_rows if row.ini == "Sight"} == {"sight"}


def test_a_triggers_blast_takes_the_warhead_that_the_engine_fires_it_with() -> None:
    assert r.EngineWeaponRow("MissionBlast", "HE") in MAPPING.engine_weapon_rows
