"""Tests for tools/fidelity/report.py: the committed report states no value; the private one does."""

from __future__ import annotations

import pathlib
import sys
from dataclasses import replace

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "fidelity"))

from combat import Case, Duel, Expected, Measured, Outcome
from findings import Finding, Verdict
from report import render_combat_private, render_combat_public, render_private, render_public

SENTINEL = "SENTINEL-VALUE-7731"


def _findings() -> list[Finding]:
    """One finding of each kind, every private field holding SENTINEL."""
    findings = [
        Finding(Verdict.MATCH, subject="tsoldier", path="Health.HP"),
        Finding(Verdict.OVERRIDDEN, subject="tsoldier", path="Valued.Cost", key="Cost"),
        Finding(Verdict.UNMAPPED, key="Explodes", count=12),
        Finding(Verdict.LOST, subject="tguard", path="Mobile.Speed").explained("upstream's locomotor"),
    ]
    return [replace(f, ours=SENTINEL, original=SENTINEL, source=SENTINEL) for f in findings]


def test_public_report_states_no_private_value() -> None:
    assert SENTINEL not in render_public(_findings())


def test_public_report_names_no_type_field_key_or_reason() -> None:
    res = render_public(_findings())
    for name in ("tsoldier", "tguard", "Health.HP", "Valued.Cost", "Explodes", "upstream's locomotor", "12"):
        assert name not in res


def test_public_report_tallies_each_verdict() -> None:
    res = render_public(_findings())
    assert "| match | 1 |" in res
    assert "| overridden | 1 |" in res
    assert "| unmapped | 1 |" in res
    assert "| explained | 1 |" in res


def test_public_report_tallies_explained_findings_by_the_verdict_they_replaced() -> None:
    findings = [Finding(Verdict.LOST).explained("a"), Finding(Verdict.LOST).explained("b")]
    assert "| Was | Findings |\n| --- | --- |\n| lost | 2 |\n" in render_public(findings)


def test_public_report_counts_what_still_needs_work() -> None:
    assert "Findings needing a fix or an explanation: 2.\n" in render_public(_findings())


def test_public_report_says_none_when_nothing_is_explained() -> None:
    res = render_public([Finding(Verdict.MATCH, subject="tsoldier")])
    assert "### Explained, by the verdict each replaced\n\nNone.\n" in res
    assert "Findings needing a fix or an explanation: 0.\n" in res


def test_public_report_leaves_out_the_verdicts_without_findings() -> None:
    assert render_public([Finding(Verdict.MATCH), Finding(Verdict.LOST).explained("r")]) == (
        "## Rules diff\n\n"
        "| Verdict | Findings |\n"
        "| --- | --- |\n"
        "| match | 1 |\n"
        "| explained | 1 |\n\n"
        "### Explained, by the verdict each replaced\n\n"
        "| Was | Findings |\n"
        "| --- | --- |\n"
        "| lost | 1 |\n\n"
        "Findings needing a fix or an explanation: 0.\n"
    )


def test_private_listing_says_none_when_every_value_matches() -> None:
    assert render_private([Finding(Verdict.MATCH)]).endswith("\n\nMatching values: 1\n\nNone.\n")


def test_private_listing_is_a_table_in_the_verdicts_order_then_by_name() -> None:
    findings = [
        Finding(Verdict.LOST, subject="tb"),
        Finding(Verdict.LOST, subject="ta", path="Mobile"),
        Finding(Verdict.LOST, subject="ta", path="Health"),
        Finding(Verdict.OVERRIDDEN, subject="tz"),
    ]
    lines = render_private(findings).splitlines()
    table = [line.split(" | ")[:3] for line in lines if line.startswith("| ")]
    assert table == [
        ["| Verdict", "Actor or weapon", "Field"],
        ["| ---", "---", "---"],
        ["| overridden", "tz", "—"],
        ["| lost", "ta", "Health"],
        ["| lost", "ta", "Mobile"],
        ["| lost", "tb", "—"],
    ]


def test_private_listing_gives_a_finding_a_row_of_its_parts() -> None:
    finding = Finding(
        Verdict.OVERRIDDEN,
        subject="tsoldier",
        path="Valued.Cost",
        key="Cost",
        reason="why",
        ours="1",
        original="2",
        source="[TSOLDIER] Cost",
    )
    assert render_private([finding]).endswith(
        "\n\nMatching values: 0\n\n"
        "| Verdict | Actor or weapon | Field | INI key | Sections | Ours | Original | Source | Reason |\n"
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |\n"
        "| overridden | tsoldier | Valued.Cost | Cost | — | 1 | 2 | [TSOLDIER] Cost | why |\n"
    )


def test_private_listing_dashes_every_part_that_a_finding_has_none_of() -> None:
    assert render_private([Finding(Verdict.UNMATCHED, subject="TGONE")]).endswith(
        "\n| unmatched | TGONE | — | — | — | — | — | — | — |\n"
    )


def test_private_listing_has_the_values() -> None:
    text = render_private(_findings())
    assert text.startswith("# Rules diff, with values (private: never commit)\n")
    assert "Matching values: 1" in text
    assert text.count(SENTINEL) == 9


def test_private_listing_escapes_pipes_and_dashes_empty_cells() -> None:
    text = render_private([Finding(Verdict.LOST, subject="a|b", ours="x\ny")])
    assert "| lost | a\\|b | — |" in text
    assert "x y" in text


def test_private_listing_counts_the_sections_of_an_unmapped_key() -> None:
    text = render_private(
        [Finding(Verdict.UNMAPPED, key="Explodes", count=12), Finding(Verdict.LOST, subject="t")]
    )
    assert "| unmapped | — | — | Explodes | 12 |" in text
    assert "| lost | t | — | — | — |" in text


def test_combat_public_tallies_outcomes_only() -> None:
    text = render_combat_public([Outcome.PASS, Outcome.PASS, Outcome.TIME], timed=2, log="combat-x.lua.log")
    assert "Played: `combat-x.lua.log`." in text
    assert "Passing: 2 of 3 duels." in text
    assert "| pass | 2 |" in text
    assert "| time | 1 |" in text
    assert "| hits |" not in text


@pytest.mark.parametrize(
    ("timed", "line"),
    [
        (39, "Fewer than 40 of those that pass time their weapon's reload."),
        (40, "At least 40 of those that pass time their weapon's reload."),
    ],
)
def test_combat_public_says_whether_enough_duels_time_a_reload_but_not_how_many(
    timed: int, line: str
) -> None:
    text = render_combat_public([Outcome.PASS] * 54, timed=timed, log="combat-x.lua.log")
    assert line in text.splitlines()
    assert "39" not in text


def test_combat_private_lists_each_duel_with_its_numbers() -> None:
    case = Case(name="tgun_vs_twall", attacker="tgun", target="twall", distance=3)
    expectation = Expected(shots=4, ticks=60, reloads=3)
    duels = [
        Duel(case, Outcome.TIME, expectation, Measured(hits=4, first=10, dead=90)),
        Duel(case, Outcome.TIMEOUT, expectation, Measured(hits=1, first=None, dead=None)),
        Duel(case, Outcome.UNPLAYED, expectation, None),
    ]
    rows = render_combat_private(duels).splitlines()
    assert "| tgun_vs_twall | tgun | twall | time | 4 | 4 | 3 | 60 | 80 |" in rows
    assert "| tgun_vs_twall | tgun | twall | timeout | 4 | 1 | 3 | 60 | — |" in rows
    assert "| tgun_vs_twall | tgun | twall | unplayed | 4 | — | 3 | 60 | — |" in rows
