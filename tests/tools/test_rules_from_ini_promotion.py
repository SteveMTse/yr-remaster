"""Tests for what tools/import/rules_from_ini.py makes of promotion.

That is, what a unit has to destroy for each rank and what each rank brings it (docs/design/promotion.md), on
small rules and indexes of ours with made-up values.
"""

from __future__ import annotations

import json
import pathlib
import sys
from typing import Any

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import conversions as c
import rules_from_ini as r
from test_rules_from_ini import _import_with, _node

ROOT = pathlib.Path(__file__).resolve().parents[2]
COMMITTED = r.load_mapping((ROOT / "tools" / "import" / "ini_mapping.toml").read_text(encoding="utf-8"))

RANK_TRAITS = (
    "SpeedMultiplier",
    "DamageMultiplier",
    "FirepowerMultiplier",
    "ReloadDelayMultiplier",
    "RevealsShroudMultiplier",
)

MAPPING = """actor_lists = ["InfantryTypes"]
damage_warheads = []

[[promotion]]
ratio = "VeteranRatio"
experience = "GainsExperience"
heals = "SELF_HEAL"
healing = "ChangesHealth@ELITE"
left_out = ["SCATTER"]

[[rank_bonus]]
ability = "FASTER"
ini = "VeteranSpeed"
trait = "SpeedMultiplier"
conversion = "rank_percent"

[[rank_bonus]]
ability = "STRONGER"
ini = "VeteranArmor"
trait = "DamageMultiplier"
conversion = "reciprocal_percent"

[[rank_bonus]]
ability = "FIREPOWER"
ini = "VeteranCombat"
trait = "FirepowerMultiplier"
conversion = "rank_percent"

[[rank_bonus]]
ability = "ROF"
ini = "VeteranROF"
trait = "ReloadDelayMultiplier"
conversion = "rank_percent"

[[rank_bonus]]
ability = "SIGHT"
ini = "VeteranSight"
trait = "RevealsShroudMultiplier"
conversion = "rank_percent"
sight = "Sight"
"""

GENERAL = """[General]
VeteranRatio=1.5
VeteranSpeed=1.3
VeteranArmor=2
VeteranCombat=1.2
VeteranROF=.8
VeteranSight=1.5
"""


def _trainee() -> dict[str, Any]:
    """An actor of ours with every trait that a rank sets, at placeholder values."""
    traits: dict[str, Any] = {"GainsExperience": _node(), "ChangesHealth@ELITE": _node(Step=_node("1"))}
    for trait in RANK_TRAITS:
        for rank in ("VETERAN", "ELITE"):
            traits[f"{trait}@{rank}"] = _node(Modifier=_node("111"))
    return _node(**traits)


def _promote(
    section: str, general: str = GENERAL, actor: dict[str, Any] | None = None
) -> tuple[dict[str, Any], list[str]]:
    """What the import writes for the soldier TINF, whose section's lines are `section`, and what it kept."""
    index = json.dumps({"actors": {"tinf": actor or _trainee()}, "weapons": {}})
    rules = f"[InfantryTypes]\n1=TINF\n\n[TINF]\n{section}\n\n{general}"
    actors, _, summary = _import_with(MAPPING, rules, index)
    return actors.get("tinf", {}), summary.kept


def _modifiers(written: dict[str, Any], trait: str) -> tuple[str | None, str | None]:
    veteran, elite = (written.get(f"{trait}@{rank}", {}).get("Modifier") for rank in ("VETERAN", "ELITE"))
    return veteran, elite


def test_an_elite_unit_has_what_a_veteran_has_and_what_its_own_rank_adds() -> None:
    written, kept = _promote("Cost=100\nVeteranAbilities=FASTER\nEliteAbilities=STRONGER,FIREPOWER")
    assert _modifiers(written, "SpeedMultiplier") == ("130", "130")
    assert _modifiers(written, "DamageMultiplier") == ("100", "50")
    assert _modifiers(written, "FirepowerMultiplier") == ("100", "120")
    assert _modifiers(written, "ReloadDelayMultiplier") == ("100", "100")
    assert kept == []


def test_an_ability_in_both_lists_counts_once() -> None:
    written, _ = _promote("Cost=100\nVeteranAbilities=ROF\nEliteAbilities=ROF")
    assert _modifiers(written, "ReloadDelayMultiplier") == ("80", "80")


def test_a_unit_without_abilities_takes_none() -> None:
    written, kept = _promote("Cost=100\nVeteranAbilities=none\n")
    for trait in RANK_TRAITS:
        assert _modifiers(written, trait) == ("100", "100")
    assert kept == []


@pytest.mark.parametrize(
    ("sight", "expected"),
    [
        ("Sight=4", "150"),
        ("Sight=8", "125"),
        ("Sight=7", "142"),
        ("Sight=12", "100"),
        ("Sight=0", "150"),
        ("", "150"),
    ],
)
def test_sight_grows_by_its_share_but_no_further_than_ten_cells(sight: str, expected: str) -> None:
    written, _ = _promote(f"Cost=100\n{sight}\nVeteranAbilities=SIGHT")
    assert _modifiers(written, "RevealsShroudMultiplier") == (expected, expected)


@pytest.mark.parametrize(
    ("abilities", "condition"),
    [
        ("VeteranAbilities=SELF_HEAL", "rank-veteran"),
        ("EliteAbilities=SELF_HEAL", "rank-elite"),
        ("VeteranAbilities=SELF_HEAL\nEliteAbilities=SELF_HEAL", "rank-veteran"),
        ("VeteranAbilities=FASTER", "false"),
    ],
)
def test_healing_works_from_the_first_rank_that_brings_it(abilities: str, condition: str) -> None:
    written, _ = _promote(f"Cost=100\n{abilities}")
    assert written["ChangesHealth@ELITE"]["RequiresCondition"] == condition


@pytest.mark.parametrize(
    ("cost", "ratio", "worth"),
    [("700", "1.5", "1050"), ("333", ".5", "167"), ("333", "1.25", "417"), ("90", "3", "270")],
)
def test_a_rank_takes_the_units_own_cost_times_the_ratio(cost: str, ratio: str, worth: str) -> None:
    written, _ = _promote(f"Cost={cost}", GENERAL.replace("VeteranRatio=1.5", f"VeteranRatio={ratio}"))
    assert written["GainsExperience"]["ExperienceModifier"] == worth


def test_a_unit_without_a_cost_keeps_what_it_has_to_destroy() -> None:
    written, kept = _promote("VeteranAbilities=FASTER")
    assert "ExperienceModifier" not in written.get("GainsExperience", {})
    assert kept == ["[TINF] Cost: missing, so what it has to destroy for a rank stays ours"]


@pytest.mark.parametrize(
    ("key", "trait", "share"),
    [
        *(
            (key, trait, share)
            for key, trait in (
                ("VeteranSpeed", "SpeedMultiplier"),
                ("VeteranCombat", "FirepowerMultiplier"),
                ("VeteranROF", "ReloadDelayMultiplier"),
                ("VeteranSight", "RevealsShroudMultiplier"),
            )
            for share in ("0", "-1", "0.004")
        ),
        ("VeteranArmor", "DamageMultiplier", "0"),
        ("VeteranArmor", "DamageMultiplier", "-1"),
    ],
)
def test_a_rank_that_would_take_everything_away_brings_nothing(key: str, trait: str, share: str) -> None:
    general = "\n".join(
        f"{key}={share}" if line.startswith(f"{key}=") else line for line in GENERAL.split("\n")
    )
    written, kept = _promote(
        "Cost=100\nSight=4\nVeteranAbilities=FASTER,STRONGER,FIREPOWER,ROF,SIGHT", general
    )
    assert f"{trait}@VETERAN" not in written
    assert f"{trait}@ELITE" not in written
    assert any(line.startswith(f"[General] {key}={share}") for line in kept)


def test_an_ability_nothing_of_ours_does_is_reported_unless_it_is_left_out() -> None:
    _, kept = _promote("Cost=100\nVeteranAbilities=SCATTER,SENSORS\nEliteAbilities=Cloak")
    assert kept == [
        "[TINF] VeteranAbilities: nothing of ours does SENSORS",
        "[TINF] EliteAbilities: nothing of ours does CLOAK",
    ]


def test_a_missing_general_key_leaves_its_bonus_as_it_is() -> None:
    written, kept = _promote(
        "Cost=100\nVeteranAbilities=FASTER,ROF", GENERAL.replace("VeteranSpeed=1.3\n", "")
    )
    assert "SpeedMultiplier@VETERAN" not in written
    assert _modifiers(written, "ReloadDelayMultiplier") == ("80", "80")
    assert kept == ["[General] VeteranSpeed: missing, so what it stands for in promotion stays hand-written"]


def test_without_a_general_section_promotion_stays_as_it_is() -> None:
    written, kept = _promote("Cost=100\nVeteranAbilities=FASTER", general="")
    assert written == {}
    assert kept == ["[General]: missing, so what promotes a unit and what that brings stay hand-written"]


def test_an_actor_without_ranks_takes_nothing() -> None:
    written, kept = _promote("Cost=100\nVeteranAbilities=FASTER", actor=_node(Health=_node()))
    assert written == {}
    assert kept == []


def test_an_actor_takes_the_bonuses_of_only_the_ranks_it_has() -> None:
    actor = _node(GainsExperience=_node(), **{"SpeedMultiplier@ELITE": _node(Modifier=_node("111"))})
    written, _ = _promote("Cost=100\nVeteranAbilities=FASTER", actor=actor)
    assert written == {
        "GainsExperience": {"ExperienceModifier": "150"},
        "SpeedMultiplier@ELITE": {"Modifier": "130"},
    }


@pytest.mark.parametrize("ratio", ["0", "-1.5"])
def test_a_ratio_of_nothing_or_less_is_refused(ratio: str) -> None:
    written, kept = _promote("Cost=100", GENERAL.replace("VeteranRatio=1.5", f"VeteranRatio={ratio}"))
    assert "ExperienceModifier" not in written.get("GainsExperience", {})
    assert any(line.startswith(f"[General] VeteranRatio={ratio}") for line in kept)


def test_a_row_with_a_sight_needs_a_share_in_percent() -> None:
    wrong = MAPPING.replace(
        'conversion = "rank_percent"\nsight = "Sight"', 'conversion = "reciprocal_percent"\nsight = "Sight"'
    )
    with pytest.raises(r.RulesImportError, match="needs the conversion rank_percent"):
        r.load_mapping(wrong)


def test_the_mapping_has_one_promotion_row() -> None:
    row = MAPPING[MAPPING.index("[[promotion]]") : MAPPING.index("[[rank_bonus]]")]
    with pytest.raises(r.RulesImportError, match="promotion must have one row"):
        r.load_mapping(MAPPING + "\n" + row)


def test_the_committed_table_imports_every_bonus_and_whether_a_unit_is_trainable() -> None:
    promotion = COMMITTED.promotion
    assert promotion is not None
    assert (promotion.ratio, promotion.experience, promotion.healing) == (
        "VeteranRatio",
        "GainsExperience",
        "ChangesHealth@ELITE",
    )
    assert {row.trait for row in COMMITTED.rank_bonus_rows} == set(RANK_TRAITS)
    trainable = [row for row in COMMITTED.actor_rows if row.ini == "Trainable"]
    assert [(row.trait, row.conversion, row.default) for row in trainable] == [
        ("GainsExperienceMultiplier@trainable", "yes_percent", "yes")
    ]


@pytest.mark.parametrize(
    ("text", "expected"), [("yes", 100), ("no", 0), ("true", 100), ("False", 0), ("?", 100)]
)
def test_trainable_is_the_whole_unless_it_says_no(text: str, expected: int) -> None:
    assert c.yes_percent(text) == expected


def test_a_unit_that_costs_nothing_is_refused() -> None:
    with pytest.raises(c.ConversionError, match="costs nothing"):
        c.promotion_worth("0", c.promotion_ratio("2"))
