"""The rows the committed mapping table gives the crates of the later missions
(docs/design/mission-player.md), whose reach the skirmish crate shares (D-413)."""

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


def test_each_crate_that_gives_to_all_around_it_reaches_as_far_as_the_original_has_it_reach() -> None:
    radius = ("CrateRules", "CrateRadius", "Range", "cells")
    reach = {
        (row.actor, row.trait)
        for row in MAPPING.general_rows
        if (row.section, row.ini, row.field, row.conversion) == radius
    }
    assert reach == {
        ("crate.armor", "GrantConditionAroundCrateAction"),
        ("crate.firepower", "GrantConditionAroundCrateAction"),
        ("crate.speed", "GrantConditionAroundCrateAction"),
        ("crate.veteran", "LevelUpAroundCrateAction"),
        ("crate", "GrantConditionAroundCrateAction@armor"),
        ("crate", "GrantConditionAroundCrateAction@firepower"),
        ("crate", "GrantConditionAroundCrateAction@speed"),
        ("crate", "LevelUpAroundCrateAction@veteran"),
    }
